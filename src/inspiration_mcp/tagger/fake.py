"""Offline Tagger for tests: returns a fixed result, never touches the image."""

from pathlib import Path

from inspiration_mcp.tagger.base import TagResult

DEFAULT = TagResult(
    description="Mobile login screen with email and password fields",
    platform="mobile",
    screen_type="login",
    components=["text-field", "button"],
    palette=["#0F172A", "#F8FAFC"],
    tags=["minimal"],
)


class FakeTagger:
    def __init__(self, result: TagResult = DEFAULT):
        self.result = result

    def tag(self, image_path: Path) -> TagResult:
        return self.result
