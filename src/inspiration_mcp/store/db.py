"""SQLite store for screens, their free-form tags and project links."""

import json
import sqlite3
from datetime import datetime
from pathlib import Path

import sqlite_vec
from pydantic import BaseModel

from inspiration_mcp.taxonomy import HexColor, Platform, ScreenType

EMBEDDING_DIM = 384  # BAAI/bge-small-en-v1.5

SCHEMA = f"""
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
    components TEXT NOT NULL,  -- JSON list of UI component names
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
CREATE VIRTUAL TABLE IF NOT EXISTS screen_vectors USING vec0(
    screen_id INTEGER PRIMARY KEY,
    embedding float[{EMBEDDING_DIM}] distance_metric=cosine
);
-- The note alone, so a short note isn't drowned out by the longer description.
CREATE VIRTUAL TABLE IF NOT EXISTS note_vectors USING vec0(
    screen_id INTEGER PRIMARY KEY,
    embedding float[{EMBEDDING_DIM}] distance_metric=cosine
);
"""


class LibraryError(RuntimeError):
    """The library can't be opened as is; the message says how to fix it."""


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
    components: list[str] = []
    tags: list[str] = []
    projects: list[str] = []
    created_at: datetime | None = None


def init_db(path: Path | str) -> sqlite3.Connection:
    conn = sqlite3.connect(path, isolation_level=None)  # explicit BEGIN below
    conn.execute("PRAGMA foreign_keys = ON")  # per-connection in SQLite
    if not hasattr(conn, "enable_load_extension"):
        raise LibraryError(
            "This Python was built without SQLite extension support, which sqlite-vec needs."
            " Run inspo through uv (`uv run inspo ...`), which uses a Python that has it."
        )
    conn.enable_load_extension(True)
    sqlite_vec.load(conn)
    conn.enable_load_extension(False)
    conn.executescript(SCHEMA)
    _check_types(conn)
    return conn


def _check_types(conn: sqlite3.Connection) -> None:
    """Fail clearly if saved screens use a type that is no longer defined."""
    known = [t.value for t in ScreenType]
    unknown = conn.execute(
        f"SELECT screen_type, COUNT(*) FROM screens"
        f" WHERE screen_type NOT IN ({', '.join('?' * len(known))}) GROUP BY screen_type",
        known,
    ).fetchall()
    if unknown:
        used = ", ".join(f"{name!r} ({n} screen{'s' * (n != 1)})" for name, n in unknown)
        raise LibraryError(
            f"Saved screens use types missing from types.toml: {used}. Add them back,"
            " re-type those screens with `inspo note <id> --type <type>`, then remove them."
        )


def _link(conn: sqlite3.Connection, screen_id: int, names: list[str], kind: str) -> None:
    # kind is "tag" or "project": tables tags/screen_tags, projects/screen_projects.
    for name in names:
        conn.execute(f"INSERT OR IGNORE INTO {kind}s (name) VALUES (?)", (name,))
        conn.execute(
            f"INSERT OR IGNORE INTO screen_{kind}s (screen_id, {kind}_id) "
            f"SELECT ?, id FROM {kind}s WHERE name = ?",
            (screen_id, name),
        )


def insert_screen(
    conn: sqlite3.Connection,
    screen: Screen,
    vector: list[float] | None = None,
    note_vector: list[float] | None = None,
) -> int:
    with conn:  # one transaction: screen row, its links and its vector together
        conn.execute("BEGIN")
        cur = conn.execute(
            "INSERT INTO screens (path, thumb_path, sha256, note, description, platform,"
            " screen_type, palette, components) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                screen.path,
                screen.thumb_path,
                screen.sha256,
                screen.note,
                screen.description,
                screen.platform,
                screen.screen_type,
                json.dumps(screen.palette),
                json.dumps(screen.components),
            ),
        )
        screen_id = cur.lastrowid
        _link(conn, screen_id, screen.tags, "tag")
        _link(conn, screen_id, screen.projects, "project")
        if vector is not None:
            insert_vector(conn, screen_id, vector)
        if note_vector is not None:
            insert_vector(conn, screen_id, note_vector, "note_vectors")
    return screen_id


def find_by_sha256(conn: sqlite3.Connection, sha256: str) -> int | None:
    row = conn.execute("SELECT id FROM screens WHERE sha256 = ?", (sha256,)).fetchone()
    return row[0] if row else None


def link_project(conn: sqlite3.Connection, screen_id: int, project: str) -> None:
    with conn:
        conn.execute("BEGIN")
        _link(conn, screen_id, [project], "project")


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
        **(dict(row) | {k: json.loads(row[k]) for k in ("palette", "components")}),
        tags=_names(conn, screen_id, "tag"),
        projects=_names(conn, screen_id, "project"),
    )


def insert_vector(
    conn: sqlite3.Connection, screen_id: int, vector: list[float], table: str = "screen_vectors"
) -> None:
    conn.execute(
        f"INSERT INTO {table} (screen_id, embedding) VALUES (?, ?)",
        (screen_id, sqlite_vec.serialize_float32(vector)),
    )


def knn(conn: sqlite3.Connection, vector: list[float], k: int) -> list[tuple[int, float]]:
    """Nearest screens by cosine distance, closest first."""
    return conn.execute(
        "SELECT screen_id, distance FROM screen_vectors"
        " WHERE embedding MATCH ? AND k = ? ORDER BY distance",
        (sqlite_vec.serialize_float32(vector), k),
    ).fetchall()


def search(
    conn: sqlite3.Connection,
    vector: list[float],
    platform: Platform | None = None,
    screen_type: ScreenType | None = None,
    project: str | None = None,
    limit: int = 5,
) -> list[tuple[int, float]]:
    """Closest screens matching every given filter, as (id, cosine distance).

    A screen's distance is the closer of its full vector (description, note, components,
    tags) and its note-only vector. Filters apply before ranking.
    """
    # ponytail: exact full scan over all vectors; fine for hundreds of screens. Move the
    # filters into vec0 metadata columns if the library grows past ~10k.
    return conn.execute(
        """
        SELECT s.id, MIN(
            vec_distance_cosine(v.embedding, :vector),
            CASE WHEN n.embedding IS NULL THEN 2.0  -- sqlite-vec errors on NULL
                 ELSE vec_distance_cosine(n.embedding, :vector) END
        ) AS distance
        FROM screens s JOIN screen_vectors v ON v.screen_id = s.id
        LEFT JOIN note_vectors n ON n.screen_id = s.id
        WHERE (:platform IS NULL OR s.platform = :platform)
          AND (:screen_type IS NULL OR s.screen_type = :screen_type)
          AND (:project IS NULL OR EXISTS (
                SELECT 1 FROM screen_projects sp JOIN projects p ON p.id = sp.project_id
                WHERE sp.screen_id = s.id AND p.name = :project))
        ORDER BY distance
        LIMIT :limit
        """,
        {
            "vector": sqlite_vec.serialize_float32(vector),
            "platform": platform,
            "screen_type": screen_type,
            "project": project,
            "limit": limit,
        },
    ).fetchall()


def update_screen(
    conn: sqlite3.Connection,
    screen_id: int,
    note: str | None = None,
    screen_type: ScreenType | None = None,
    vector: list[float] | None = None,
    note_vector: list[float] | None = None,
) -> None:
    """Change the note, screen type and/or search vectors; other fields stay."""
    with conn:
        conn.execute("BEGIN")
        if note is not None:
            conn.execute("UPDATE screens SET note = ? WHERE id = ?", (note, screen_id))
        if screen_type is not None:
            conn.execute(
                "UPDATE screens SET screen_type = ? WHERE id = ?", (screen_type, screen_id)
            )
        if vector is not None:
            conn.execute("DELETE FROM screen_vectors WHERE screen_id = ?", (screen_id,))
            insert_vector(conn, screen_id, vector)
        if note_vector is not None:
            conn.execute("DELETE FROM note_vectors WHERE screen_id = ?", (screen_id,))
            insert_vector(conn, screen_id, note_vector, "note_vectors")


def delete_screen(conn: sqlite3.Connection, screen_id: int) -> None:
    """Delete a screen's row, vector and links. Image files are the caller's job."""
    with conn:
        conn.execute("BEGIN")
        for table in ("screen_vectors", "note_vectors"):  # vec0 tables don't cascade
            conn.execute(f"DELETE FROM {table} WHERE screen_id = ?", (screen_id,))
        conn.execute("DELETE FROM screens WHERE id = ?", (screen_id,))  # cascades the links


def list_screens(
    conn: sqlite3.Connection, project: str | None = None, screen_type: ScreenType | None = None
) -> list[int]:
    """Screen ids, newest first, matching every given filter."""
    rows = conn.execute(
        """
        SELECT s.id FROM screens s
        WHERE (:screen_type IS NULL OR s.screen_type = :screen_type)
          AND (:project IS NULL OR EXISTS (
                SELECT 1 FROM screen_projects sp JOIN projects p ON p.id = sp.project_id
                WHERE sp.screen_id = s.id AND p.name = :project))
        ORDER BY s.id DESC
        """,
        {"project": project, "screen_type": screen_type},
    )
    return [screen_id for (screen_id,) in rows]


def project_counts(conn: sqlite3.Connection) -> list[tuple[str, int]]:
    """Projects that have screens, with their screen counts, largest first."""
    return conn.execute(
        "SELECT p.name, COUNT(*) FROM projects p JOIN screen_projects sp ON sp.project_id = p.id"
        " GROUP BY p.id ORDER BY COUNT(*) DESC, p.name"
    ).fetchall()


def missing_note_vectors(conn: sqlite3.Connection) -> list[tuple[int, str]]:
    """(id, note) of screens saved before note vectors existed."""
    return conn.execute(
        "SELECT id, note FROM screens WHERE id NOT IN (SELECT screen_id FROM note_vectors)"
    ).fetchall()


def add_note_vectors(conn: sqlite3.Connection, vectors: dict[int, list[float]]) -> None:
    with conn:
        conn.execute("BEGIN")
        for screen_id, vector in vectors.items():
            insert_vector(conn, screen_id, vector, "note_vectors")
