import asyncio
import subprocess
import sys

from fastmcp import Client

from inspiration_mcp.server import mcp


def test_import_writes_nothing_to_stdout():
    # stdout is the JSON-RPC channel; any stray print breaks the protocol.
    out = subprocess.run(
        [sys.executable, "-c", "import inspiration_mcp.server"],
        capture_output=True,
        text=True,
        check=True,
    )
    assert out.stdout == ""


def test_server_starts_with_no_tools():
    async def list_tools():
        async with Client(mcp) as client:
            return await client.list_tools()

    assert asyncio.run(list_tools()) == []
