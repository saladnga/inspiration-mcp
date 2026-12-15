import os
from pathlib import Path

import pytest
from PIL import Image
from typer.testing import CliRunner

from inspiration_mcp import cli
from inspiration_mcp.store.db import get_screen, init_db
from inspiration_mcp.tagger.claude import TaggerError
from inspiration_mcp.tagger.fake import FakeTagger

runner = CliRunner()


@pytest.fixture
def data_dir(tmp_path, monkeypatch):
    monkeypatch.setattr(cli, "DATA_DIR", tmp_path / "data")
    monkeypatch.setattr(cli, "make_tagger", FakeTagger)
    return tmp_path / "data"


def image(path: Path, size=(400, 800)) -> str:
    Image.new("RGB", size, "#4F46E5").save(path)
    return str(path)


def add(*args):
    return runner.invoke(cli.app, ["add", *args])


def test_add_prints_id_and_tags_and_stores(data_dir, tmp_path):
    result = add(image(tmp_path / "a.png"), "--note", "clean login", "--project", "inspo")
    assert result.exit_code == 0, result.output
    assert "#1" in result.stdout and "login" in result.stdout and "minimal" in result.stdout
    screen = get_screen(init_db(data_dir / cli.DB_NAME), 1)
    assert screen.note == "clean login" and screen.projects == ["inspo"]


def test_add_several_paths(data_dir, tmp_path):
    a, b = image(tmp_path / "a.png"), image(tmp_path / "b.png", size=(500, 900))
    result = add(a, b, "--note", "onboarding flow")
    assert result.exit_code == 0, result.output
    assert "#1" in result.stdout and "#2" in result.stdout


def test_missing_file_exits_non_zero_but_saves_the_rest(data_dir, tmp_path):
    good = image(tmp_path / "a.png")
    result = add(str(tmp_path / "nope.png"), good, "--note", "x")
    assert result.exit_code == 1
    assert "not found" in result.stderr
    assert "#1" in result.stdout


def test_note_is_required(data_dir, tmp_path):
    assert add(image(tmp_path / "a.png")).exit_code != 0


def test_tall_image_warns_but_saves(data_dir, tmp_path):
    result = add(image(tmp_path / "page.png", size=(1440, 6000)), "--note", "long page")
    assert result.exit_code == 0
    assert "sections" in result.stderr
    assert "#1" in result.stdout


def test_normal_image_has_no_warning(data_dir, tmp_path):
    assert add(image(tmp_path / "a.png", size=(400, 1200)), "--note", "x").stderr == ""


def test_tagger_setup_error_is_clean(data_dir, tmp_path, monkeypatch):
    def no_credentials():
        raise TaggerError("No Anthropic credentials: set ANTHROPIC_API_KEY")

    monkeypatch.setattr(cli, "make_tagger", no_credentials)
    result = add(image(tmp_path / "a.png"), "--note", "x")
    assert result.exit_code == 1
    assert "ANTHROPIC_API_KEY" in result.stderr
    assert "Traceback" not in result.output


def search_ids(data_dir, query):
    from inspiration_mcp import embed
    from inspiration_mcp.store.db import search

    return [i for i, _ in search(init_db(data_dir / cli.DB_NAME), embed.embed_query(query))]


def test_note_updates_search(data_dir, tmp_path):
    add(image(tmp_path / "a.png"), "--note", "plain login screen")
    add(image(tmp_path / "b.png", size=(500, 900)), "--note", "neon aurora gradient blob")
    assert search_ids(data_dir, "neon aurora gradient blob")[0] == 2

    assert runner.invoke(cli.app, ["note", "2", "plain login screen again"]).exit_code == 0
    result = runner.invoke(cli.app, ["note", "1", "neon aurora gradient blob"])
    assert result.exit_code == 0, result.output
    assert search_ids(data_dir, "neon aurora gradient blob")[0] == 1
    assert get_screen(init_db(data_dir / cli.DB_NAME), 1).note == "neon aurora gradient blob"


def test_note_type_only(data_dir, tmp_path):
    add(image(tmp_path / "a.png"), "--note", "keep me")
    result = runner.invoke(cli.app, ["note", "1", "--type", "landing-hero"])
    assert result.exit_code == 0, result.output
    screen = get_screen(init_db(data_dir / cli.DB_NAME), 1)
    assert (screen.screen_type, screen.note) == ("landing-hero", "keep me")


@pytest.mark.parametrize(
    "args",
    [["note", "1"], ["note", "1", "   "], ["note", "1", "--type", "homepage"], ["note", "9", "x"]],
)
def test_note_bad_input_fails(data_dir, tmp_path, args):
    add(image(tmp_path / "a.png"), "--note", "keep me")
    assert runner.invoke(cli.app, args).exit_code != 0
    assert get_screen(init_db(data_dir / cli.DB_NAME), 1).note == "keep me"


def test_remove_deletes_everything_and_allows_re_adding(data_dir, tmp_path):
    path = image(tmp_path / "a.png")
    add(path, "--note", "doomed")
    screen = get_screen(init_db(data_dir / cli.DB_NAME), 1)
    result = runner.invoke(cli.app, ["remove", "1"], input="y\n")
    assert result.exit_code == 0, result.output
    assert "doomed" in result.stdout  # shown before confirming
    assert get_screen(init_db(data_dir / cli.DB_NAME), 1) is None
    assert not (data_dir / screen.path).exists() and not (data_dir / screen.thumb_path).exists()
    again = add(path, "--note", "back again")
    assert (
        again.exit_code == 0 and "back again" == get_screen(init_db(data_dir / cli.DB_NAME), 1).note
    )


def test_remove_answer_no_changes_nothing(data_dir, tmp_path):
    add(image(tmp_path / "a.png"), "--note", "keep me")
    result = runner.invoke(cli.app, ["remove", "1"], input="n\n")
    assert result.exit_code != 0
    assert get_screen(init_db(data_dir / cli.DB_NAME), 1) is not None


def test_remove_yes_skips_prompt(data_dir, tmp_path):
    add(image(tmp_path / "a.png"), "--note", "x")
    assert runner.invoke(cli.app, ["remove", "1", "--yes"]).exit_code == 0
    assert get_screen(init_db(data_dir / cli.DB_NAME), 1) is None


def test_remove_unknown_id_fails(data_dir):
    result = runner.invoke(cli.app, ["remove", "9", "--yes"])
    assert result.exit_code == 1 and "9" in result.stderr


def test_list_newest_first_with_projects(data_dir, tmp_path):
    add(image(tmp_path / "a.png"), "--note", "first one", "--project", "site")
    add(image(tmp_path / "b.png", size=(500, 900)), "--note", "second one")
    result = runner.invoke(cli.app, ["list"])
    assert result.exit_code == 0, result.output
    lines = result.stdout.splitlines()
    assert lines[0].startswith("#2") and "second one" in lines[0]
    assert lines[1].startswith("#1") and "mobile/login" in lines[1]
    assert "site (1)" in result.stdout


def test_list_filters(data_dir, tmp_path):
    add(image(tmp_path / "a.png"), "--note", "first one", "--project", "site")
    add(image(tmp_path / "b.png", size=(500, 900)), "--note", "second one")
    out = runner.invoke(cli.app, ["list", "--project", "site"]).stdout
    assert "first one" in out and "second one" not in out
    assert "#" not in runner.invoke(cli.app, ["list", "--type", "pricing"]).stdout


def test_list_empty_library_hints(data_dir):
    result = runner.invoke(cli.app, ["list"])
    assert result.exit_code == 0 and "inspo add" in result.stdout


def test_add_says_which_model_tags(data_dir, tmp_path, monkeypatch):
    class Named(FakeTagger):
        model = "claude-test-model"

    monkeypatch.setattr(cli, "make_tagger", Named)
    result = add(image(tmp_path / "a.png"), "--note", "x")
    assert "tagging with claude-test-model" in result.stderr


def test_list_unknown_project_lists_existing(data_dir, tmp_path):
    add(image(tmp_path / "a.png"), "--note", "x", "--project", "site")
    result = runner.invoke(cli.app, ["list", "--project", "stie"])
    assert result.exit_code == 1 and "stie" in result.stderr and "site" in result.stderr


def test_add_several_paths_hints_shared_note(data_dir, tmp_path):
    a, b = image(tmp_path / "a.png"), image(tmp_path / "b.png", size=(500, 900))
    assert "same note" in add(a, b, "--note", "x").stderr
    assert "same note" not in add(a, "--note", "x").stderr


def test_no_tag_saves_without_claude_and_is_searchable(data_dir, tmp_path, monkeypatch):
    def boom():
        raise AssertionError("tagger must not be created with --no-tag")

    monkeypatch.setattr(cli, "make_tagger", boom)
    result = add(
        image(tmp_path / "a.png"),
        "--note",
        "neon aurora gradient blob behind giant type",
        "--no-tag",
        "--platform",
        "web",
        "--type",
        "landing-hero",
    )
    assert result.exit_code == 0, result.output
    screen = get_screen(init_db(data_dir / cli.DB_NAME), 1)
    assert (screen.platform, screen.screen_type, screen.description) == ("web", "landing-hero", "")
    assert screen.tags == [] and screen.palette == []
    assert search_ids(data_dir, "aurora gradient blob") == [1]


@pytest.mark.parametrize("missing", [["--platform", "web"], ["--type", "login"], []])
def test_no_tag_needs_platform_and_type(data_dir, tmp_path, missing):
    result = add(image(tmp_path / "a.png"), "--note", "x", "--no-tag", *missing)
    assert result.exit_code != 0 and "--platform" in result.output + result.stderr
    db = data_dir / cli.DB_NAME
    assert not db.exists() or get_screen(init_db(db), 1) is None


def test_add_url_captures_and_saves(data_dir, monkeypatch):
    seen = {}

    def fake_capture(url, out):
        seen["url"] = url
        Image.new("RGB", (1440, 900), "#123456").save(out)
        return out

    monkeypatch.setattr(cli, "capture", fake_capture)
    result = runner.invoke(
        cli.app, ["add-url", "https://example.com", "--note", "lovely hero", "--project", "site"]
    )
    assert result.exit_code == 0, result.output
    assert seen["url"] == "https://example.com"
    screen = get_screen(init_db(data_dir / cli.DB_NAME), 1)
    assert screen.note == "lovely hero" and screen.projects == ["site"]


def test_add_url_rejects_non_http(data_dir):
    result = runner.invoke(cli.app, ["add-url", "file:///etc/passwd", "--note", "x"])
    assert result.exit_code == 1 and "http" in result.stderr


@pytest.fixture
def inbox(data_dir, monkeypatch):
    monkeypatch.setattr(cli, "show_image", lambda path: None)
    folder = data_dir / "inbox"
    folder.mkdir(parents=True)
    for n, name in enumerate(["first.png", "second.png", "third.png"]):
        image(folder / name, size=(400 + n, 800))
        os.utime(folder / name, (1_000 + n, 1_000 + n))  # oldest first
    return folder


def test_inbox_saves_skips_and_quits(inbox, data_dir):
    result = runner.invoke(cli.app, ["inbox"], input="loved the grid\n\nq\n")
    assert result.exit_code == 0, result.output
    assert sorted(p.name for p in (inbox / "saved").iterdir()) == ["first.png"]
    assert (inbox / "second.png").exists() and (inbox / "third.png").exists()
    assert get_screen(init_db(data_dir / cli.DB_NAME), 1).note == "loved the grid"
    assert get_screen(init_db(data_dir / cli.DB_NAME), 2) is None


def test_inbox_failed_save_keeps_file_and_continues(inbox, data_dir, monkeypatch):
    real_ingest = cli.ingest

    def flaky(conn, path, *a, **k):
        if path.name == "first.png":
            raise cli.IngestError("boom")
        return real_ingest(conn, path, *a, **k)

    monkeypatch.setattr(cli, "ingest", flaky)
    result = runner.invoke(cli.app, ["inbox"], input="a\nb\nc\n")
    assert (inbox / "first.png").exists() and "boom" in result.stderr
    assert sorted(p.name for p in (inbox / "saved").iterdir()) == ["second.png", "third.png"]


def test_inbox_empty_folder(data_dir):
    result = runner.invoke(cli.app, ["inbox"])
    assert result.exit_code == 0 and "inbox" in result.stdout
    assert (data_dir / "inbox").is_dir()
