"""Tagger for free mode (`inspo add --no-tag`): no Claude call, the user sets the type."""

from pathlib import Path

from inspiration_mcp.tagger.base import TagResult
from inspiration_mcp.taxonomy import Platform, ScreenType


class ManualTagger:
    def __init__(self, platform: Platform, screen_type: ScreenType):
        self.result = TagResult(
            description="",
            platform=platform,
            screen_type=screen_type,
            components=[],
            palette=[],
            tags=[],
        )

    def tag(self, image_path: Path) -> TagResult:
        return self.result
