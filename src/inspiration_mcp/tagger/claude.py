"""Tagger backed by Claude Haiku vision with structured output."""

import base64
import io
import mimetypes
import os
from pathlib import Path

import anthropic
from PIL import Image

from inspiration_mcp.tagger.base import TagResult
from inspiration_mcp.taxonomy import describe_types

MODEL = "claude-haiku-5-5"  # default; INSPO_TAGGER_MODEL overrides
SUPPORTED_TYPES = {"image/png", "image/jpeg", "image/gif", "image/webp"}
MAX_SIDE = 1568  # Claude downsizes larger images anyway; also keeps us under the 10 MB limit

PROMPT = f"""This is a UI screenshot saved as a design reference. Tag it:
- description: one or two sentences on what the screen shows and how it is laid out.
- platform: mobile or web.
- screen_type: the single closest type from this list:
{describe_types()}
- components: visible UI components, lowercase-hyphenated (e.g. text-field, tab-bar).
- palette: 3 to 6 dominant colors as #RRGGBB.
- tags: a few free-form style descriptors (e.g. minimal, dark, playful)."""


class TaggerError(Exception):
    pass


def _encode_png(path: Path) -> str:
    """Base64 PNG, shrunk to MAX_SIDE on the longest side (never upscaled)."""
    with Image.open(path) as im:
        if im.mode not in ("RGB", "RGBA", "L", "LA", "P"):
            im = im.convert("RGB")  # e.g. CMYK JPEG, which PNG can't hold
        im.thumbnail((MAX_SIDE, MAX_SIDE))
        buffer = io.BytesIO()
        im.save(buffer, "PNG")
    return base64.standard_b64encode(buffer.getvalue()).decode()


class ClaudeTagger:
    def __init__(self, client: anthropic.Anthropic | None = None):
        if client is None:
            try:
                client = anthropic.Anthropic()  # credentials from env or `ant auth login`
            except anthropic.CredentialsError as e:
                raise TaggerError(
                    "No Anthropic credentials: run `ant auth login` or set ANTHROPIC_API_KEY."
                    " To save without tagging, use --no-tag --platform <p> --type <t>."
                ) from e
        self.client = client
        self.model = os.environ.get("INSPO_TAGGER_MODEL") or MODEL

    def tag(self, image_path: Path) -> TagResult:
        media_type, _ = mimetypes.guess_type(image_path)
        if media_type not in SUPPORTED_TYPES:
            raise TaggerError(f"Unsupported image type {media_type!r} for {image_path}")
        data = _encode_png(Path(image_path))
        try:
            response = self._parse(data)
        except anthropic.NotFoundError as e:
            raise TaggerError(
                f"Model {self.model!r} not found ({e}). Set INSPO_TAGGER_MODEL to a current"
                " Claude model that accepts images, or unset it for the default."
            ) from e
        if response.stop_reason != "end_turn":  # refusal has no fallback on Haiku 5.5
            raise TaggerError(f"Tagging {image_path} stopped early: {response.stop_reason}")
        return response.parsed_output

    def _parse(self, data: str):
        return self.client.messages.parse(
            model=self.model,
            max_tokens=4096,
            output_config={"effort": "low"},  # extraction task; keeps tagging fast
            output_format=TagResult,
            messages=[
                {
                    "role": "user",
                    "content": [
                        {
                            "type": "image",
                            "source": {"type": "base64", "media_type": "image/png", "data": data},
                        },
                        {"type": "text", "text": PROMPT},
                    ],
                }
            ],
        )
