"""Save one screenshot: validate, dedupe, tag, embed, store files and rows."""

import hashlib
import io
import sqlite3
from pathlib import Path

from PIL import Image, UnidentifiedImageError

from inspiration_mcp import DATA_DIR, DB_NAME
from inspiration_mcp.embed import embed_documents
from inspiration_mcp.store.db import (
    Screen,
    add_note_vectors,
    find_by_sha256,
    get_screen,
    init_db,
    insert_screen,
    link_project,
    missing_note_vectors,
)
from inspiration_mcp.tagger.base import Tagger

# Formats Claude's vision API accepts, mapped to the stored file extension.
FORMATS = {"PNG": "png", "JPEG": "jpg", "GIF": "gif", "WEBP": "webp"}
THUMB_MAX = 768  # longest side, px


class IngestError(ValueError):
    pass


def search_text(description: str, note: str, components: list[str], tags: list[str]) -> str:
    """What a screen's search vector is built from (ingest and note edits must agree)."""
    return "\n".join([description, note, ", ".join(components), ", ".join(tags)])


def open_library(data_dir: Path = DATA_DIR) -> sqlite3.Connection:
    """Open (creating if needed) the library, adding note vectors that are missing."""
    data_dir.mkdir(parents=True, exist_ok=True)
    conn = init_db(data_dir / DB_NAME)
    if missing := missing_note_vectors(conn):
        vectors = embed_documents([note for _, note in missing])
        add_note_vectors(conn, {sid: v for (sid, _), v in zip(missing, vectors, strict=True)})
    return conn


def ingest(
    conn: sqlite3.Connection,
    path: Path | str,
    note: str,
    project: str | None = None,
    *,
    tagger: Tagger,
    data_dir: Path = DATA_DIR,
) -> Screen:
    path, note = Path(path), note.strip()
    if not note:
        raise IngestError("A note is required: say why you saved this screen.")
    if not path.is_file():
        raise IngestError(f"File not found: {path}")
    data = path.read_bytes()
    try:
        with Image.open(io.BytesIO(data)) as im:
            fmt = im.format
            im.verify()
    except (UnidentifiedImageError, OSError, SyntaxError) as e:
        raise IngestError(f"{path} is not an image") from e
    if fmt not in FORMATS:
        raise IngestError(f"{fmt} images are not supported; use PNG, JPEG, GIF or WebP.")

    sha256 = hashlib.sha256(data).hexdigest()
    if (existing := find_by_sha256(conn, sha256)) is not None:
        if project:
            link_project(conn, existing, project)
        return get_screen(conn, existing)

    result = tagger.tag(path)
    vector, note_vector = embed_documents(
        [search_text(result.description, note, result.components, result.tags), note]
    )

    # Files are named by content hash, so a failed insert leaves nothing a retry won't reuse.
    rel, thumb_rel = (
        Path("screens", f"{sha256}.{FORMATS[fmt]}"),
        Path("screens", f"{sha256}.thumb.webp"),
    )
    (data_dir / "screens").mkdir(parents=True, exist_ok=True)
    (data_dir / rel).write_bytes(data)
    with Image.open(io.BytesIO(data)) as im:
        im = im.convert("RGBA" if "A" in im.getbands() or "transparency" in im.info else "RGB")
        im.thumbnail((THUMB_MAX, THUMB_MAX))
        im.save(data_dir / thumb_rel, "WEBP")

    screen = Screen(
        path=str(rel),  # relative to data_dir, so moving the repo keeps paths valid
        thumb_path=str(thumb_rel),
        sha256=sha256,
        note=note,
        **result.model_dump(),
        projects=[project] if project else [],
    )
    return get_screen(conn, insert_screen(conn, screen, vector, note_vector))
