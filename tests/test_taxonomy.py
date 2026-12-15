import pytest
from pydantic import TypeAdapter, ValidationError

from inspiration_mcp.taxonomy import BUILTIN_TYPES, Platform, ScreenType, TypesError, load_types

SPEC_SCREEN_TYPES = (
    "onboarding login signup dashboard settings profile checkout cart empty-state pricing "
    "landing-hero search list-feed detail form error notifications chat modal-sheet navigation "
    "case-study portfolio-grid about footer section menu-overlay"
).split()


def test_builtin_types_match_spec_and_have_definitions():
    assert list(BUILTIN_TYPES) == SPEC_SCREEN_TYPES
    assert all(definition.strip() for definition in BUILTIN_TYPES.values())
    assert set(SPEC_SCREEN_TYPES) <= {t.value for t in ScreenType}


def test_platforms():
    assert {p.value for p in Platform} == {"mobile", "web"}


@pytest.mark.parametrize("enum, bad", [(ScreenType, "homepage"), (Platform, "desktop")])
def test_unknown_value_rejected(enum, bad):
    with pytest.raises(ValidationError):
        TypeAdapter(enum).validate_python(bad)


def test_no_types_file_means_builtins(tmp_path):
    assert load_types(tmp_path) == BUILTIN_TYPES


def test_custom_types_are_added(tmp_path):
    (tmp_path / "types.toml").write_text('[types]\nlab = "Playground page"\n')
    types = load_types(tmp_path)
    assert types["lab"] == "Playground page" and list(types)[:-1] == list(BUILTIN_TYPES)


@pytest.mark.parametrize(
    "content, message",
    [
        ('[types]\nLab = "x"\n', "lowercase-hyphenated"),
        ('[types]\nlogin = "x"\n', "built-in"),
        ('[types]\nlab = ""\n', "definition"),
        ('[types]\nlab = "x\n', "line 2"),
    ],
)
def test_bad_types_file_is_a_clear_error(tmp_path, content, message):
    (tmp_path / "types.toml").write_text(content)
    with pytest.raises(TypesError, match=message):
        load_types(tmp_path)
