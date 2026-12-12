from pathlib import Path

import pytest
from pydantic import ValidationError

from inspiration_mcp.tagger.base import Tagger, TagResult
from inspiration_mcp.tagger.fake import FakeTagger

VALID = dict(
    description="Pricing page with three tiers",
    platform="web",
    screen_type="pricing",
    components=["card", "toggle"],
    palette=["#111827"],
    tags=["minimal"],
)


def test_valid_result_parses():
    assert TagResult(**VALID).screen_type == "pricing"


@pytest.mark.parametrize("field, bad", [("screen_type", "homepage"), ("palette", ["red"])])
def test_invalid_result_rejected(field, bad):
    with pytest.raises(ValidationError):
        TagResult(**(VALID | {field: bad}))


def test_fake_tagger_is_a_tagger():
    assert isinstance(FakeTagger(), Tagger)


def test_fake_tagger_is_deterministic():
    tagger = FakeTagger()
    assert tagger.tag(Path("a.png")) == tagger.tag(Path("a.png"))


def test_fake_tagger_returns_given_result():
    result = TagResult(**VALID)
    assert FakeTagger(result).tag(Path("a.png")) is result
