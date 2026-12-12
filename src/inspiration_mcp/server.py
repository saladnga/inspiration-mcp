import logging
import sys
from typing import Annotated

from fastmcp import FastMCP
from pydantic import BaseModel, Field

from inspiration_mcp import DATA_DIR, DB_NAME
from inspiration_mcp.embed import embed_query
from inspiration_mcp.store import db
from inspiration_mcp.taxonomy import Platform, ScreenType

# stdout carries JSON-RPC; logs must go to stderr.
logging.basicConfig(stream=sys.stderr, level=logging.INFO)

mcp = FastMCP("inspiration-mcp")


class ScreenHit(BaseModel):
    id: int
    path: str = Field(description="Absolute path to the full-size screenshot.")
    score: float = Field(description="Similarity to the query, 0 to 1; higher is closer.")
    platform: Platform
    screen_type: ScreenType
    description: str
    note: str = Field(description="Why the owner saved this screen.")
    tags: list[str]
    components: list[str]
    projects: list[str]


def _connect():
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    return db.init_db(DATA_DIR / DB_NAME)


@mcp.tool
def search_screens(
    query: Annotated[str, Field(description="Describe the screen you're looking for.")],
    platform: Platform | None = None,
    screen_type: ScreenType | None = None,
    project: str | None = None,
    limit: Annotated[int, Field(ge=1, le=20)] = 5,
) -> list[ScreenHit]:
    """Search saved UI reference screenshots by meaning, with optional filters.

    Returns the closest matches with the owner's note on why each was saved.
    Use get_screen with an id to see the image.
    """
    conn = _connect()
    hits = []
    for screen_id, distance in db.search(
        conn, embed_query(query), platform, screen_type, project, limit
    ):
        screen = db.get_screen(conn, screen_id)
        hits.append(
            ScreenHit(
                **screen.model_dump(exclude={"path", "thumb_path", "sha256", "palette"}),
                path=str(DATA_DIR / screen.path),
                score=round(1 - distance, 3),
            )
        )
    return hits
