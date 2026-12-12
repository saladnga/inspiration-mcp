"""The Tagger interface: image in, structured tags out."""

from pathlib import Path
from typing import Protocol, runtime_checkable

from pydantic import BaseModel

from inspiration_mcp.taxonomy import HexColor, Platform, ScreenType


class TagResult(BaseModel):
    description: str
    platform: Platform
    screen_type: ScreenType
    components: list[str]
    palette: list[HexColor]
    tags: list[str]


@runtime_checkable
class Tagger(Protocol):
    def tag(self, image_path: Path) -> TagResult: ...
