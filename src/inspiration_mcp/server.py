import logging
import sys
import tempfile
from collections import Counter
from pathlib import Path
from typing import Annotated

import anthropic
import anyio
from fastmcp import FastMCP
from fastmcp.exceptions import ToolError
from fastmcp.tools.base import ToolResult
from fastmcp.utilities.types import Image
from pydantic import BaseModel, Field

from inspiration_mcp import DATA_DIR, DB_NAME
from inspiration_mcp.capture import CaptureError, capture
from inspiration_mcp.embed import embed_query
from inspiration_mcp.ingest.pipeline import IngestError, ingest
from inspiration_mcp.store import db
from inspiration_mcp.tagger.claude import ClaudeTagger, TaggerError
from inspiration_mcp.taxonomy import HexColor, Platform, ScreenType, describe_types

# stdout carries JSON-RPC; logs must go to stderr.
logging.basicConfig(stream=sys.stderr, level=logging.INFO)

mcp = FastMCP("inspiration-mcp")
make_tagger = ClaudeTagger  # swapped for FakeTagger in tests


class ScreenDetails(BaseModel):
    id: int
    path: str = Field(description="Absolute path to the full-size screenshot.")
    platform: Platform
    screen_type: ScreenType
    description: str
    note: str = Field(description="Why the user saved this screen, in their own words.")
    tags: list[str]
    components: list[str]
    palette: list[HexColor]
    projects: list[str]


class ScreenHit(ScreenDetails):
    score: float = Field(
        description="Similarity to the query, for ranking only: higher is closer. Typical"
        " values are 0.6-0.8; it is not a percentage match."
    )


def _details(screen: db.Screen, **extra) -> dict:
    fields = screen.model_dump(exclude={"thumb_path", "sha256", "created_at"})
    return fields | {"path": str(DATA_DIR / screen.path)} | extra


def _connect():
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    try:
        return db.init_db(DATA_DIR / DB_NAME)
    except db.LibraryError as e:
        raise ToolError(str(e)) from e


def _check_project(conn, project: str | None) -> None:
    if project is None:
        return
    names = [name for name, _ in db.project_counts(conn)]
    if project not in names:
        existing = ", ".join(names) or "none yet"
        raise ToolError(f"No project named {project!r}; existing: {existing}.")


@mcp.tool
def search_screens(
    query: Annotated[str, Field(description="Describe the screen you're looking for.")],
    platform: Platform | None = None,
    screen_type: Annotated[
        ScreenType | None, Field(description="Only this type of screen:\n" + describe_types())
    ] = None,
    project: str | None = None,
    limit: Annotated[int, Field(ge=1, le=20)] = 5,
) -> list[ScreenHit]:
    """Search saved UI reference screenshots by meaning, with optional filters.

    Returns the closest matches with the user's note on why each was saved.
    Use get_screen with an id to see the image.
    """
    conn = _connect()
    _check_project(conn, project)
    return [
        ScreenHit(**_details(db.get_screen(conn, screen_id), score=round(1 - distance, 3)))
        for screen_id, distance in db.search(
            conn, embed_query(query), platform, screen_type, project, limit
        )
    ]


@mcp.tool
def get_screen(screen_id: int) -> ToolResult:
    """Show one saved screen: its thumbnail image plus tags, note and palette."""
    screen = db.get_screen(_connect(), screen_id)
    if screen is None:
        raise ToolError(f"No screen with id {screen_id}.")
    details = ScreenDetails(**_details(screen))
    return ToolResult(
        content=[
            Image(path=DATA_DIR / screen.thumb_path).to_image_content(),
            details.model_dump_json(),
        ],
        structured_content=details.model_dump(mode="json"),
    )


@mcp.tool
def add_screen(
    image_path: Annotated[str, Field(description="Absolute path to a PNG, JPEG, GIF or WebP.")],
    note: Annotated[
        str,
        Field(
            description="Why this screen is worth keeping, in the user's own words. If the"
            " user gave no reason, ask them; never invent one."
        ),
    ],
    project: str | None = None,
) -> ScreenDetails:
    """Save a UI screenshot to the reference library; it is tagged automatically.

    Re-adding an image that is already saved returns the existing screen.
    """
    try:
        screen = ingest(
            _connect(), image_path, note, project, tagger=make_tagger(), data_dir=DATA_DIR
        )
    except (IngestError, TaggerError, anthropic.APIError) as e:
        raise ToolError(str(e)) from e
    return ScreenDetails(**_details(screen))


@mcp.tool
async def add_screen_from_url(
    url: Annotated[str, Field(description="An http(s) page the user asked to save.")],
    note: Annotated[
        str,
        Field(
            description="Why this page is worth keeping, in the user's own words. If the"
            " user gave no reason, ask them; never invent one."
        ),
    ],
    project: str | None = None,
) -> ScreenDetails:
    """Screenshot the first screen (1440x900) of a web page and save it to the library.

    Only for a page the user named; never crawl or follow links.
    """

    def save() -> db.Screen:
        with tempfile.TemporaryDirectory() as tmp:
            shot = capture(url, Path(tmp) / "page.png")
            return ingest(_connect(), shot, note, project, tagger=make_tagger(), data_dir=DATA_DIR)

    try:
        screen = await anyio.to_thread.run_sync(save)  # Playwright's sync API can't share the loop
    except (CaptureError, IngestError, TaggerError, anthropic.APIError) as e:
        raise ToolError(str(e)) from e
    return ScreenDetails(**_details(screen))


@mcp.tool
def taste_summary(project: str | None = None) -> str:
    """Overview of the user's saved references: common types, tags, colours, and every note.

    Call this at the start of a design task, before searching, to learn the user's taste.
    """
    conn = _connect()
    _check_project(conn, project)
    screens = [db.get_screen(conn, i) for i in db.list_screens(conn, project)]
    if not screens:
        return "The library is empty: no saved references yet."

    def top(counter: Counter, n: int = 15) -> str:
        return ", ".join(f"{k} ({v})" for k, v in counter.most_common(n)) or "none"

    lines = [
        f"{len(screens)} saved screens" + (f" in project {project!r}" if project else ""),
        "platforms: " + top(Counter(s.platform.value for s in screens)),
        "screen types: " + top(Counter(s.screen_type.value for s in screens)),
        "tags: " + top(Counter(t for s in screens for t in s.tags), 25),
        "colours: " + top(Counter(c.upper() for s in screens for c in s.palette), 10),
    ]
    if not project and (projects := db.project_counts(conn)):
        lines.append("projects: " + ", ".join(f"{name} ({n})" for name, n in projects))
    lines.append("\nNotes, in the user's words (why each was saved):")
    for s in sorted(screens, key=lambda s: s.id):
        note = " ".join(s.note.split())
        lines.append(f"#{s.id} {note if len(note) <= 120 else note[:117] + '...'}")
    return "\n".join(lines)
