from pathlib import Path

import pytest
from PIL import Image

from inspiration_mcp import embed
from inspiration_mcp.ingest.pipeline import THUMB_MAX, IngestError, ingest
from inspiration_mcp.store.db import get_screen, init_db, knn
from inspiration_mcp.tagger.fake import FakeTagger


class CountingTagger(FakeTagger):
    calls = 0

    def tag(self, image_path: Path):
        self.calls += 1
        return super().tag(image_path)


def make_image(path: Path, size=(400, 800), fmt=None) -> Path:
    Image.new("RGB", size, "#4F46E5").save(path, format=fmt)
    return path


@pytest.fixture
def env(tmp_path):
    return init_db(tmp_path / "inspo.db"), tmp_path / "data", CountingTagger()


def run(env, path, note="clean login", project=None):
    conn, data_dir, tagger = env
    return ingest(conn, path, note, project, tagger=tagger, data_dir=data_dir)


def test_ingest_stores_screen_files_and_vector(env, tmp_path):
    conn, data_dir, _ = env
    screen = run(env, make_image(tmp_path / "shot.png"), project="inspo")

    assert screen == get_screen(conn, screen.id)
    assert screen.note == "clean login"
    assert screen.screen_type == "login" and screen.tags == ["minimal"]
    assert screen.projects == ["inspo"]
    original, thumb = data_dir / screen.path, data_dir / screen.thumb_path
    assert original.read_bytes() == (tmp_path / "shot.png").read_bytes()
    assert original.name == f"{screen.sha256}.png"
    assert thumb.name == f"{screen.sha256}.thumb.webp"
    assert knn(conn, embed.embed_query("login screen"), k=1)[0][0] == screen.id


def test_thumbnail_capped_and_never_upscaled(env, tmp_path):
    _, data_dir, _ = env
    big = run(env, make_image(tmp_path / "big.png", size=(2000, 1000)))
    small = run(env, make_image(tmp_path / "small.png", size=(300, 200)))
    with Image.open(data_dir / big.thumb_path) as im:
        assert im.format == "WEBP" and max(im.size) == THUMB_MAX
    with Image.open(data_dir / small.thumb_path) as im:
        assert im.size == (300, 200)


def test_duplicate_returns_existing_and_links_new_project(env, tmp_path):
    _, _, tagger = env
    path = make_image(tmp_path / "shot.png")
    first = run(env, path, project="alpha")
    again = run(env, path, note="different note", project="beta")
    assert again.id == first.id
    assert again.note == "clean login"
    assert again.projects == ["alpha", "beta"]
    assert tagger.calls == 1  # no re-tagging, no API cost


@pytest.mark.parametrize("note", ["", "   "])
def test_empty_note_rejected_before_tagging(env, tmp_path, note):
    with pytest.raises(IngestError, match="note"):
        run(env, make_image(tmp_path / "shot.png"), note=note)
    assert env[2].calls == 0


def test_non_image_rejected(env, tmp_path):
    text = tmp_path / "notes.png"
    text.write_text("not an image")
    with pytest.raises(IngestError, match="not an image"):
        run(env, text)


def test_unsupported_format_rejected(env, tmp_path):
    with pytest.raises(IngestError, match="BMP"):
        run(env, make_image(tmp_path / "shot.bmp"))


def test_missing_file_rejected(env, tmp_path):
    with pytest.raises(IngestError, match="not found"):
        run(env, tmp_path / "nope.png")


def test_open_library_backfills_note_vectors(tmp_path):
    from inspiration_mcp.ingest.pipeline import open_library
    from inspiration_mcp.store.db import Screen, insert_screen, missing_note_vectors

    conn = open_library(tmp_path)
    insert_screen(
        conn,
        Screen(
            path="x",
            thumb_path="y",
            sha256="s",
            note="neon aurora blob",
            description="d",
            platform="web",
            screen_type="login",
            palette=[],
        ),
        [0.0] * 384,
    )
    assert missing_note_vectors(conn)
    conn = open_library(tmp_path)
    assert missing_note_vectors(conn) == []
