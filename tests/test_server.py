import asyncio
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
