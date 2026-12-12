import pytest
from pydantic import TypeAdapter, ValidationError

from inspiration_mcp.taxonomy import Platform, ScreenType

SPEC_SCREEN_TYPES = (
    "onboarding login signup dashboard settings profile checkout cart empty-state pricing "
    "landing-hero search list-feed detail form error notifications chat modal-sheet navigation "
    "case-study portfolio-grid about footer section menu-overlay"
).split()


def test_screen_types_match_spec():
    assert [t.value for t in ScreenType] == SPEC_SCREEN_TYPES


def test_platforms():
    assert {p.value for p in Platform} == {"mobile", "web"}


@pytest.mark.parametrize("enum, bad", [(ScreenType, "homepage"), (Platform, "desktop")])
def test_unknown_value_rejected(enum, bad):
    with pytest.raises(ValidationError):
        TypeAdapter(enum).validate_python(bad)
