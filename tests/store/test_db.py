import pytest
from pydantic import ValidationError

from inspiration_mcp.store.db import (
    EMBEDDING_DIM,
    Screen,
    delete_screen,
    find_by_sha256,
    get_screen,
    init_db,
    insert_screen,
    insert_vector,
    knn,
    link_project,
    list_screens,
    missing_note_vectors,
    project_counts,
    search,
    update_screen,
)
from inspiration_mcp.taxonomy import Platform, ScreenType


def make_screen(**overrides) -> Screen:
    fields = dict(
        path="data/screens/1.png",
        thumb_path="data/screens/1.thumb.png",
        sha256="a" * 64,
        note="clean two-step login",
        description="Login screen with email and password fields",
        platform=Platform.MOBILE,
        screen_type=ScreenType.LOGIN,
        palette=["#0F172A", "#F8FAFC"],
        components=["text-field", "button"],
        tags=["minimal", "dark"],
        projects=["inspo"],
    )
    return Screen(**(fields | overrides))


@pytest.fixture
def conn(tmp_path):
    return init_db(tmp_path / "inspo.db")


def test_round_trip(conn):
    screen_id = insert_screen(conn, make_screen())
    got = get_screen(conn, screen_id)
    assert got.id == screen_id
    assert got.created_at is not None
    assert got.model_dump(exclude={"id", "created_at"}) == make_screen().model_dump(
        exclude={"id", "created_at"}
    )


def test_ids_are_integers(conn):
    first = insert_screen(conn, make_screen())
    second = insert_screen(conn, make_screen(sha256="b" * 64))
    assert (first, second) == (1, 2)


def test_get_missing_returns_none(conn):
    assert get_screen(conn, 999) is None


def test_init_db_twice_is_harmless(tmp_path):
    db = tmp_path / "inspo.db"
    screen_id = insert_screen(init_db(db), make_screen())
    assert get_screen(init_db(db), screen_id) is not None


def test_duplicate_sha256_rejected(conn):
    insert_screen(conn, make_screen())
    with pytest.raises(Exception, match="UNIQUE"):
        insert_screen(conn, make_screen())


def test_delete_cascades_links(conn):
    screen_id = insert_screen(conn, make_screen())
    conn.execute("DELETE FROM screens WHERE id = ?", (screen_id,))
    for table in ("screen_tags", "screen_projects"):
        assert conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0] == 0


@pytest.mark.parametrize("bad", ["0F172A", "#FFF", "#GGGGGG", "red"])
def test_palette_must_be_hex(bad):
    with pytest.raises(ValidationError):
        make_screen(palette=[bad])


def test_knn_orders_by_distance(conn):
    near = [1.0] + [0.0] * (EMBEDDING_DIM - 1)
    far = [0.0, 1.0] + [0.0] * (EMBEDDING_DIM - 2)
    insert_vector(conn, 7, far)
    insert_vector(conn, 3, near)
    assert [screen_id for screen_id, _ in knn(conn, near, k=2)] == [3, 7]


def test_insert_screen_with_vector_is_atomic(conn):
    vector = [1.0] + [0.0] * (EMBEDDING_DIM - 1)
    screen_id = insert_screen(conn, make_screen(), vector)
    assert knn(conn, vector, k=1)[0][0] == screen_id
    with pytest.raises(Exception, match="UNIQUE"):
        insert_screen(conn, make_screen(), vector)  # duplicate sha256
    assert conn.execute("SELECT COUNT(*) FROM screen_vectors").fetchone()[0] == 1


def test_find_by_sha256(conn):
    screen_id = insert_screen(conn, make_screen())
    assert find_by_sha256(conn, "a" * 64) == screen_id
    assert find_by_sha256(conn, "b" * 64) is None


def test_link_project_is_idempotent(conn):
    screen_id = insert_screen(conn, make_screen(projects=[]))
    link_project(conn, screen_id, "alpha")
    link_project(conn, screen_id, "alpha")
    assert get_screen(conn, screen_id).projects == ["alpha"]


def test_components_round_trip(conn):
    screen_id = insert_screen(conn, make_screen())
    assert get_screen(conn, screen_id).components == ["text-field", "button"]


def unit(i: int) -> list[float]:
    v = [0.0] * EMBEDDING_DIM
    v[i] = 1.0
    return v


def test_search_filters_before_ranking(conn):
    # The 3 nearest screens are mobile; filtering to web must still fill the limit.
    near = [0.9, 0.1] + [0.0] * (EMBEDDING_DIM - 2)
    for n in range(3):
        insert_screen(conn, make_screen(sha256=f"m{n}" + "0" * 62), near)
    for n in range(3):
        insert_screen(
            conn, make_screen(sha256=f"w{n}" + "0" * 62, platform=Platform.WEB), unit(5 + n)
        )
    hits = search(conn, unit(0), platform=Platform.WEB, limit=3)
    assert len(hits) == 3
    assert {get_screen(conn, i).platform for i, _ in hits} == {"web"}


def test_search_filters_by_type_and_project(conn):
    a = insert_screen(conn, make_screen(sha256="a" * 64, projects=["alpha"]), unit(0))
    insert_screen(conn, make_screen(sha256="b" * 64, screen_type=ScreenType.PRICING), unit(0))
    assert [i for i, _ in search(conn, unit(0), screen_type=ScreenType.LOGIN)] == [a]
    assert [i for i, _ in search(conn, unit(0), project="alpha")] == [a]
    assert search(conn, unit(0), project="nope") == []


def test_search_orders_closest_first(conn):
    far = insert_screen(conn, make_screen(sha256="a" * 64), unit(1))
    near = insert_screen(conn, make_screen(sha256="b" * 64), unit(0))
    assert [i for i, _ in search(conn, unit(0))] == [near, far]


def test_update_screen_changes_note_type_and_vector(conn):
    screen_id = insert_screen(conn, make_screen(), unit(0))
    update_screen(conn, screen_id, note="new note", screen_type=ScreenType.PRICING, vector=unit(1))
    got = get_screen(conn, screen_id)
    assert (got.note, got.screen_type) == ("new note", "pricing")
    assert got.tags == ["minimal", "dark"]  # untouched
    assert search(conn, unit(1))[0] == (screen_id, pytest.approx(0.0, abs=1e-6))
    assert conn.execute("SELECT COUNT(*) FROM screen_vectors").fetchone()[0] == 1


def test_update_screen_partial_keeps_other_fields(conn):
    screen_id = insert_screen(conn, make_screen(), unit(0))
    update_screen(conn, screen_id, screen_type=ScreenType.PRICING)
    assert get_screen(conn, screen_id).note == "clean two-step login"
    assert search(conn, unit(0))[0][0] == screen_id  # vector kept


def test_delete_screen_removes_row_vector_and_links(conn):
    screen_id = insert_screen(conn, make_screen(), unit(0))
    delete_screen(conn, screen_id)
    assert get_screen(conn, screen_id) is None
    for table in ("screen_vectors", "screen_tags", "screen_projects"):
        assert conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0] == 0


def test_list_screens_newest_first_with_filters(conn):
    a = insert_screen(conn, make_screen(sha256="a", projects=["p1"]))
    b = insert_screen(conn, make_screen(sha256="b", screen_type=ScreenType.PRICING))
    assert list_screens(conn) == [b, a]
    assert list_screens(conn, project="p1") == [a]
    assert list_screens(conn, screen_type=ScreenType.PRICING) == [b]


def test_project_counts(conn):
    insert_screen(conn, make_screen(sha256="a", projects=["p1", "p2"]))
    insert_screen(conn, make_screen(sha256="b", projects=["p1"]))
    assert project_counts(conn) == [("p1", 2), ("p2", 1)]


def test_note_vector_can_win_the_ranking(conn):
    # a's description points elsewhere, but its note matches the query exactly.
    a = insert_screen(conn, make_screen(sha256="a"), unit(5), note_vector=unit(1))
    b = insert_screen(conn, make_screen(sha256="b"), [0.6, 0.8] + [0.0] * (EMBEDDING_DIM - 2))
    assert search(conn, unit(1))[0] == (a, pytest.approx(0.0, abs=1e-6))
    assert search(conn, unit(0))[0][0] == b  # screens without a note vector still rank


def test_update_and_delete_handle_note_vectors(conn):
    a = insert_screen(conn, make_screen(), unit(5), note_vector=unit(1))
    update_screen(conn, a, note="new", vector=unit(5), note_vector=unit(2))
    assert search(conn, unit(2))[0] == (a, pytest.approx(0.0, abs=1e-6))
    delete_screen(conn, a)
    assert conn.execute("SELECT COUNT(*) FROM note_vectors").fetchone()[0] == 0


def test_missing_note_vectors(conn):
    a = insert_screen(conn, make_screen(sha256="a"), unit(0))
    insert_screen(conn, make_screen(sha256="b"), unit(0), note_vector=unit(1))
    assert missing_note_vectors(conn) == [(a, "clean two-step login")]
