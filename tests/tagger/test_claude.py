import base64
import os
from pathlib import Path
from types import SimpleNamespace

import pytest

from inspiration_mcp.tagger.base import Tagger, TagResult
from inspiration_mcp.tagger.claude import MODEL, ClaudeTagger, TaggerError

LOGIN_PNG = Path(__file__).parents[1] / "fixtures" / "login.png"
RESULT = TagResult(
    description="Mobile login screen",
    platform="mobile",
    screen_type="login",
    components=["text-field", "button"],
    palette=["#4F46E5"],
    tags=["minimal"],
)


class FakeMessages:
    def __init__(self, response):
        self.response, self.calls = response, []

    def parse(self, **kwargs):
        self.calls.append(kwargs)
        return self.response


def tagger_returning(stop_reason="end_turn", parsed=RESULT):
    messages = FakeMessages(SimpleNamespace(stop_reason=stop_reason, parsed_output=parsed))
    return ClaudeTagger(client=SimpleNamespace(messages=messages)), messages


def test_is_a_tagger():
    assert isinstance(tagger_returning()[0], Tagger)


def test_sends_image_and_parses_result():
    tagger, messages = tagger_returning()
    assert tagger.tag(LOGIN_PNG) is RESULT
    (call,) = messages.calls
    assert call["model"] == MODEL == "claude-haiku-5-5"
    assert call["output_format"] is TagResult
    image = call["messages"][0]["content"][0]
    assert image["source"]["media_type"] == "image/png"
    assert base64.standard_b64decode(image["source"]["data"]) == LOGIN_PNG.read_bytes()


@pytest.mark.parametrize("stop_reason", ["refusal", "max_tokens"])
def test_unusable_response_raises(stop_reason):
    tagger, _ = tagger_returning(stop_reason=stop_reason)
    with pytest.raises(TaggerError, match=stop_reason):
        tagger.tag(LOGIN_PNG)


def test_unsupported_image_type_raises(tmp_path):
    bmp = tmp_path / "shot.bmp"
    bmp.write_bytes(b"BM")
    with pytest.raises(TaggerError, match="image type"):
        tagger_returning()[0].tag(bmp)


def test_missing_credentials_gives_clear_error(monkeypatch, tmp_path):
    for var in ("ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN", "ANTHROPIC_PROFILE"):
        monkeypatch.delenv(var, raising=False)
    monkeypatch.setenv("ANTHROPIC_CONFIG_DIR", str(tmp_path))  # no stored login profile
    with pytest.raises(TaggerError, match="ANTHROPIC_API_KEY"):
        ClaudeTagger()


@pytest.mark.skipif(not os.environ.get("ANTHROPIC_API_KEY"), reason="live API test needs a key")
def test_live_tags_login_screenshot():
    result = ClaudeTagger().tag(LOGIN_PNG)
    assert result.screen_type == "login"
    assert result.platform == "mobile"


def test_prompt_explains_web_section_types():
    from inspiration_mcp.tagger.claude import PROMPT

    assert "section" in PROMPT and "menu-overlay" in PROMPT
