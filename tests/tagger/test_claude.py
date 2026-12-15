import base64
import io
import os
from pathlib import Path
from types import SimpleNamespace

import pytest
from PIL import Image

from inspiration_mcp.tagger.base import Tagger, TagResult
from inspiration_mcp.tagger.claude import MAX_SIDE, MODEL, ClaudeTagger, TaggerError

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
    assert sent_image(call).size == Image.open(LOGIN_PNG).size  # small: not upscaled


def sent_image(call) -> Image.Image:
    source = call["messages"][0]["content"][0]["source"]
    assert source["media_type"] == "image/png"
    return Image.open(io.BytesIO(base64.standard_b64decode(source["data"])))


def test_large_screenshot_is_downscaled_under_api_limit(tmp_path):
    # Noise compresses badly: this PNG is well over the API's 10 MB base64 limit.
    big = tmp_path / "retina.png"
    Image.frombytes("RGB", (3584, 1962), os.urandom(3584 * 1962 * 3)).save(big)
    assert big.stat().st_size * 4 / 3 > 10 * 1024 * 1024
    tagger, messages = tagger_returning()
    tagger.tag(big)
    (call,) = messages.calls
    assert max(sent_image(call).size) == MAX_SIDE
    assert len(call["messages"][0]["content"][0]["source"]["data"]) < 10 * 1024 * 1024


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


def test_model_comes_from_env(monkeypatch):
    monkeypatch.setenv("INSPO_TAGGER_MODEL", "claude-sonnet-5-5")
    tagger, messages = tagger_returning()
    tagger.tag(LOGIN_PNG)
    assert tagger.model == messages.calls[0]["model"] == "claude-sonnet-5-5"


def test_unknown_model_is_a_clear_tagger_error(monkeypatch):
    import anthropic
    import httpx

    monkeypatch.setenv("INSPO_TAGGER_MODEL", "claude-nope")
    request = httpx.Request("POST", "https://api.anthropic.com/v1/messages")

    class Missing:
        def parse(self, **kwargs):
            raise anthropic.NotFoundError(
                "model: claude-nope", response=httpx.Response(404, request=request), body=None
            )

    tagger = ClaudeTagger(client=SimpleNamespace(messages=Missing()))
    with pytest.raises(TaggerError, match="claude-nope.*INSPO_TAGGER_MODEL"):
        tagger.tag(LOGIN_PNG)


def test_missing_credentials_suggests_free_mode(monkeypatch):
    import anthropic

    def no_creds(*a, **k):
        raise anthropic.CredentialsError("no credentials")

    monkeypatch.setattr(anthropic, "Anthropic", no_creds)
    with pytest.raises(TaggerError, match="--no-tag"):
        ClaudeTagger()
