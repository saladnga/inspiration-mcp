"""SQLite store for screens, their free-form tags and project links."""

import json
import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Annotated

from pydantic import BaseModel, StringConstraints

from inspiration_mcp.taxonomy import Platform, ScreenType

HexColor = Annotated[str, StringConstraints(pattern=r"^#[0-9A-Fa-f]{6}$")]

SCHEMA = """
CREATE TABLE IF NOT EXISTS screens (
    id INTEGER PRIMARY KEY,
    path TEXT NOT NULL,
    thumb_path TEXT NOT NULL,
    sha256 TEXT NOT NULL UNIQUE,
    note TEXT NOT NULL,
    description TEXT NOT NULL,
    platform TEXT NOT NULL,
    screen_type TEXT NOT NULL,
    palette TEXT NOT NULL,  -- JSON list of hex colors
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS tags (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL UNIQUE
);
CREATE TABLE IF NOT EXISTS screen_tags (
    screen_id INTEGER NOT NULL REFERENCES screens(id) ON DELETE CASCADE,
    tag_id INTEGER NOT NULL REFERENCES tags(id) ON DELETE CASCADE,
    PRIMARY KEY (screen_id, tag_id)
);
CREATE TABLE IF NOT EXISTS projects (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL UNIQUE
);
CREATE TABLE IF NOT EXISTS screen_projects (
    screen_id INTEGER NOT NULL REFERENCES screens(id) ON DELETE CASCADE,
    project_id INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    PRIMARY KEY (screen_id, project_id)
);
"""


class Screen(BaseModel):
    id: int | None = None
    path: str
    thumb_path: str
    sha256: str
    note: str
    description: str
    platform: Platform
    screen_type: ScreenType
    palette: list[HexColor]
    tags: list[str] = []
    projects: list[str] = []
    created_at: datetime | None = None


def init_db(path: Path | str) -> sqlite3.Connection:
    conn = sqlite3.connect(path, isolation_level=None)  # explicit BEGIN below
    conn.execute("PRAGMA foreign_keys = ON")  # per-connection in SQLite
    conn.executescript(SCHEMA)
    return conn


def _link(conn: sqlite3.Connection, screen_id: int, names: list[str], kind: str) -> None:
    # kind is "tag" or "project": tables tags/screen_tags, projects/screen_projects.
    for name in names:
        conn.execute(f"INSERT OR IGNORE INTO {kind}s (name) VALUES (?)", (name,))
        conn.execute(
            f"INSERT OR IGNORE INTO screen_{kind}s (screen_id, {kind}_id) "
            f"SELECT ?, id FROM {kind}s WHERE name = ?",
            (screen_id, name),
        )


def insert_screen(conn: sqlite3.Connection, screen: Screen) -> int:
    with conn:  # one transaction: screen row and its links together
        conn.execute("BEGIN")
        cur = conn.execute(
            "INSERT INTO screens (path, thumb_path, sha256, note, description, platform,"
            " screen_type, palette) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (
                screen.path,
                screen.thumb_path,
                screen.sha256,
                screen.note,
                screen.description,
                screen.platform,
                screen.screen_type,
                json.dumps(screen.palette),
            ),
        )
        screen_id = cur.lastrowid
        _link(conn, screen_id, screen.tags, "tag")
        _link(conn, screen_id, screen.projects, "project")
    return screen_id


def _names(conn: sqlite3.Connection, screen_id: int, kind: str) -> list[str]:
    rows = conn.execute(
        f"SELECT k.name FROM {kind}s k JOIN screen_{kind}s l ON l.{kind}_id = k.id"
        f" WHERE l.screen_id = ? ORDER BY l.rowid",
        (screen_id,),
    )
    return [name for (name,) in rows]


def get_screen(conn: sqlite3.Connection, screen_id: int) -> Screen | None:
    conn.row_factory = sqlite3.Row
    row = conn.execute("SELECT * FROM screens WHERE id = ?", (screen_id,)).fetchone()
    conn.row_factory = None
    if row is None:
        return None
    return Screen(
        **(dict(row) | {"palette": json.loads(row["palette"])}),
        tags=_names(conn, screen_id, "tag"),
        projects=_names(conn, screen_id, "project"),
    )
