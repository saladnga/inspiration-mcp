"""Exit-gate check: run the test queries and print the top matches for each.

Usage: uv run python scripts/check_queries.py [queries file]   (default: data/queries.txt)
Judge by eye: v1 passes when at least 7 of 10 queries have a useful screen in the top 5.
"""

import sqlite3
import sys
from pathlib import Path

from inspiration_mcp import DATA_DIR
from inspiration_mcp.embed import embed_query
from inspiration_mcp.ingest.pipeline import open_library
from inspiration_mcp.store.db import get_screen, search


def read_queries(path: Path) -> list[str]:
    lines = (line.strip() for line in path.read_text().splitlines())
    return [line for line in lines if line and not line.startswith("#")]


def report(conn: sqlite3.Connection, queries: list[str], top: int = 5) -> list[str]:
    lines = []
    for n, query in enumerate(queries, 1):
        lines.append(f"{n}. {query}")
        for screen_id, distance in search(conn, embed_query(query), limit=top):
            screen = get_screen(conn, screen_id)
            score = 1 - distance
            lines.append(
                f"   #{screen.id:<3} {score:.2f}  {screen.screen_type:<14} {screen.note[:70]}"
            )
        lines.append("")
    return lines


def main() -> None:
    path = Path(sys.argv[1]) if len(sys.argv) > 1 else DATA_DIR / "queries.txt"
    queries = read_queries(path)
    print("\n".join(report(open_library(DATA_DIR), queries)))
    print(f"Count the queries with a useful screen in the top 5: gate passes at 7/{len(queries)}.")


if __name__ == "__main__":
    main()
