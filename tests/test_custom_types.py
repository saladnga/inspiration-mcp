"""Custom types end to end: each run is a fresh process with INSPO_DATA_DIR set,
because the type list is fixed when inspiration_mcp.taxonomy is imported."""

import os
import subprocess
import sys

ADD_LAB_SCREEN = """
from inspiration_mcp import DATA_DIR, DB_NAME
from inspiration_mcp.store.db import Screen, init_db, insert_screen
conn = init_db(DATA_DIR / DB_NAME)
insert_screen(conn, Screen(path="x.png", thumb_path="x.webp", sha256="a", note="n",
    description="d", platform="web", screen_type="lab", palette=[]))
"""


def run(data_dir, code=None, args=None):
    env = os.environ | {"INSPO_DATA_DIR": str(data_dir)}
    cmd = [sys.executable, "-c", code] if code else [sys.executable, "-m", *args]
    return subprocess.run(cmd, capture_output=True, text=True, env=env)


def write_types(data_dir, body='lab = "Experimental playground page"'):
    data_dir.mkdir(exist_ok=True)
    (data_dir / "types.toml").write_text(f"[types]\n{body}\n")


def test_custom_type_reaches_prompt_schema_and_cli(tmp_path):
    write_types(tmp_path)
    out = run(
        tmp_path,
        "from inspiration_mcp.tagger.claude import PROMPT\n"
        "from inspiration_mcp.tagger.base import TagResult\n"
        "import asyncio, json\n"
        "from fastmcp import Client\n"
        "from inspiration_mcp.server import mcp\n"
        "async def tools():\n"
        "    async with Client(mcp) as c:\n"
        "        return {t.name: t for t in await c.list_tools()}\n"
        "schema = json.dumps(asyncio.run(tools())['search_screens'].input_schema)\n"
        "print('lab: Experimental' in PROMPT, 'lab' in json.dumps(TagResult.model_json_schema()),"
        " '\"lab\"' in schema, 'landing-hero: The first screen' in schema)",
    )
    assert out.stdout.split() == ["True"] * 4, out.stderr
    assert run(tmp_path, ADD_LAB_SCREEN).returncode == 0
    listed = run(tmp_path, args=["inspiration_mcp.cli", "list", "--type", "lab"])
    assert "web/lab" in listed.stdout, listed.stderr


def test_note_can_set_a_custom_type(tmp_path):
    write_types(tmp_path, 'lab = "Playground"\nother = "Another"')
    run(tmp_path, ADD_LAB_SCREEN)
    result = run(tmp_path, args=["inspiration_mcp.cli", "note", "1", "--type", "other"])
    assert result.returncode == 0 and "web/other" in result.stdout, result.stderr


def test_removing_an_in_use_custom_type_is_a_named_error(tmp_path):
    write_types(tmp_path)
    run(tmp_path, ADD_LAB_SCREEN)
    (tmp_path / "types.toml").unlink()
    result = run(tmp_path, args=["inspiration_mcp.cli", "list"])
    assert result.returncode == 1
    assert "lab" in result.stderr and "1 screen" in result.stderr
    assert "Traceback" not in result.stderr
