import asyncio
import base64
import io
import subprocess
import sys
from pathlib import Path

import pytest
from fastmcp import Client
from PIL import Image

from inspiration_mcp import DB_NAME, server
from inspiration_mcp.ingest.pipeline import ingest
from inspiration_mcp.server import mcp
from inspiration_mcp.store.db import init_db
from inspiration_mcp.tagger.base import TagResult
from inspiration_mcp.tagger.claude import TaggerError
from inspiration_mcp.tagger.fake import FakeTagger


def test_import_writes_nothing_to_stdout():
    # stdout is the JSON-RPC channel; any stray print breaks the protocol.
    out = subprocess.run(
        [sys.executable, "-c", "import inspiration_mcp.server"],
        capture_output=True,
        text=True,
        check=True,
    )
    assert out.stdout == ""


def call(tool, **args):
    async def run():
        async with Client(mcp) as client:
            return await client.call_tool(tool, args)

    return asyncio.run(run())


def screen_result(description, platform="mobile", screen_type="login"):
    return TagResult(
        description=description,
        platform=platform,
        screen_type=screen_type,
        components=["button"],
        palette=["#111111"],
        tags=["minimal"],
    )


@pytest.fixture
def library(tmp_path, monkeypatch):
    data_dir = tmp_path / "data"
    monkeypatch.setattr(server, "DATA_DIR", data_dir)
    data_dir.mkdir()
    conn = init_db(data_dir / DB_NAME)
    seeds = [
        ("Mobile login with email and password", "mobile", "login", "alpha"),
        ("Web login page with social sign-in buttons", "web", "login", None),
        ("Pricing page comparing three plans", "web", "pricing", "alpha"),
        ("Dashboard with charts and KPI cards", "web", "dashboard", None),
        ("Mobile settings list with toggles", "mobile", "settings", None),
        ("Editorial landing hero with oversized serif type", "web", "landing-hero", None),
    ]
    for n, (desc, platform, screen_type, project) in enumerate(seeds):
        path = tmp_path / f"{n}.png"
        Image.new("RGB", (400, 800), (n * 40, 0, 0)).save(path)
        tagger = FakeTagger(screen_result(desc, platform, screen_type))
        ingest(conn, path, f"note {n}", project, tagger=tagger, data_dir=data_dir)
    return data_dir


def test_search_screens_ranks_by_meaning(library):
    hits = call("search_screens", query="big editorial headline hero").structured_content["result"]
    assert hits[0]["screen_type"] == "landing-hero"
    assert Path(hits[0]["path"]).is_absolute() and Path(hits[0]["path"]).exists()
    assert {"id", "note", "description", "tags", "platform", "score"} <= hits[0].keys()


def test_search_screens_filters(library):
    def types(**filters):
        hits = call("search_screens", query="login", **filters).structured_content["result"]
        return [(h["platform"], h["screen_type"]) for h in hits]

    assert types(platform="web", screen_type="login") == [("web", "login")]
    assert {p for p, _ in types(platform="mobile")} == {"mobile"}
    assert len(types(project="alpha")) == 2


def test_search_screens_respects_limit(library):
    assert len(call("search_screens", query="screen", limit=3).structured_content["result"]) == 3


def test_search_screens_empty_library(tmp_path, monkeypatch):
    monkeypatch.setattr(server, "DATA_DIR", tmp_path / "empty")
    assert call("search_screens", query="anything").structured_content["result"] == []


@pytest.fixture
def empty_library(tmp_path, monkeypatch):
    monkeypatch.setattr(server, "DATA_DIR", tmp_path / "data")
    monkeypatch.setattr(server, "make_tagger", FakeTagger)
    return tmp_path / "data"


def test_add_screen_returns_id_and_tags_and_is_searchable(empty_library, tmp_path):
    path = tmp_path / "shot.png"
    Image.new("RGB", (400, 800), "#4F46E5").save(path)
    added = call("add_screen", image_path=str(path), note="clean login", project="inspo")
    added = added.structured_content
    assert added["id"] == 1
    assert added["screen_type"] == "login" and added["tags"] == ["minimal"]
    assert added["projects"] == ["inspo"]
    hits = call("search_screens", query="login").structured_content["result"]
    assert [h["id"] for h in hits] == [1]


@pytest.mark.parametrize(
    "args, message",
    [
        ({"image_path": "/nope/missing.png", "note": "x"}, "not found"),
        ({"image_path": __file__, "note": "x"}, "not an image"),
        ({"image_path": "/nope/missing.png", "note": "  "}, "note"),
    ],
)
def test_add_screen_bad_input_is_a_tool_error(empty_library, args, message):
    async def run():
        async with Client(mcp) as client:
            return await client.call_tool("add_screen", args, raise_on_error=False)

    result = asyncio.run(run())
    assert result.is_error
    assert message in result.content[0].text


def test_add_screen_missing_credentials_is_a_tool_error(empty_library, monkeypatch, tmp_path):
    def no_credentials():
        raise TaggerError("No Anthropic credentials: set ANTHROPIC_API_KEY")

    monkeypatch.setattr(server, "make_tagger", no_credentials)
    path = tmp_path / "shot.png"
    Image.new("RGB", (400, 800)).save(path)

    async def run():
        async with Client(mcp) as client:
            return await client.call_tool(
                "add_screen", {"image_path": str(path), "note": "x"}, raise_on_error=False
            )

    result = asyncio.run(run())
    assert result.is_error and "ANTHROPIC_API_KEY" in result.content[0].text


def test_get_screen_returns_thumbnail_image_and_details(library):
    result = call("get_screen", screen_id=1)
    image, *_ = result.content
    assert image.type == "image" and image.mime_type == "image/webp"
    with Image.open(io.BytesIO(base64.b64decode(image.data))) as im:
        assert im.format == "WEBP" and max(im.size) <= 768
    details = result.structured_content
    assert details["id"] == 1 and details["note"] == "note 0"
    assert details["palette"] == ["#111111"] and details["projects"] == ["alpha"]
    assert Path(details["path"]).is_absolute() and Path(details["path"]).exists()


def test_get_screen_unknown_id_is_a_tool_error(library):
    async def run():
        async with Client(mcp) as client:
            return await client.call_tool("get_screen", {"screen_id": 999}, raise_on_error=False)

    result = asyncio.run(run())
    assert result.is_error and "999" in result.content[0].text


def test_tools_share_screen_fields(library):
    hit = call("search_screens", query="login").structured_content["result"][0]
    details = call("get_screen", screen_id=hit["id"]).structured_content
    assert hit.keys() - {"score"} == details.keys()


def test_search_unknown_project_lists_existing(library):
    async def run():
        async with Client(mcp) as client:
            return await client.call_tool(
                "search_screens", {"query": "x", "project": "alhpa"}, raise_on_error=False
            )

    result = asyncio.run(run())
    assert result.is_error and "alhpa" in result.content[0].text
    assert "alpha" in result.content[0].text


def test_tool_descriptions_guide_agents():
    async def run():
        async with Client(mcp) as client:
            return {t.name: t for t in await client.list_tools()}

    tools = asyncio.run(run())
    note = tools["add_screen"].input_schema["properties"]["note"]["description"]
    assert "user's own" in note and "ask" in note
    schemas = str(tools["search_screens"].output_schema) + str(tools["get_screen"].description)
    assert "owner" not in schemas
    assert "ranking" in str(tools["search_screens"].output_schema)


def test_add_screen_from_url(empty_library, monkeypatch):
    def fake_capture(url, out):
        Image.new("RGB", (1440, 900), "#123456").save(out)
        return out

    monkeypatch.setattr(server, "capture", fake_capture)
    added = call("add_screen_from_url", url="https://example.com", note="lovely hero")
    assert added.structured_content["note"] == "lovely hero"


def test_add_screen_from_url_rejects_file_urls(empty_library):
    async def run():
        async with Client(mcp) as client:
            return await client.call_tool(
                "add_screen_from_url",
                {"url": "file:///etc/passwd", "note": "x"},
                raise_on_error=False,
            )

    result = asyncio.run(run())
    assert result.is_error and "http" in result.content[0].text


def summary(**args):
    return call("taste_summary", **args).content[0].text


def test_taste_summary_counts_and_notes(library):
    text = summary()
    assert "login (2)" in text and "web (4)" in text and "mobile (2)" in text
    assert "minimal (6)" in text and "#111111 (6)" in text
    assert "#1 note 0" in text and "#6 note 5" in text
    assert "alpha (2)" in text


def test_taste_summary_project_filter(library):
    text = summary(project="alpha")
    assert "#1 note 0" in text and "#3 note 2" in text and "#2 note 1" not in text


def test_taste_summary_empty_library(empty_library):
    assert "empty" in summary()


def test_taste_summary_truncates_long_notes(empty_library, tmp_path):
    path = tmp_path / "a.png"
    Image.new("RGB", (400, 800)).save(path)
    call("add_screen", image_path=str(path), note="word " * 100)
    line = next(line for line in summary().splitlines() if line.startswith("#1 "))
    assert len(line) <= 130
