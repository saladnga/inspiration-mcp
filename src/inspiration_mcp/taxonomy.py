"""Shared screen vocabulary: screen types (built-in plus custom), platforms, color format.

Custom types live in `<data dir>/types.toml`:

    [types]
    lab = "Experimental playground page of small interactive pieces"
"""

import re
import tomllib
from enum import StrEnum
from pathlib import Path
from typing import Annotated

from pydantic import StringConstraints

from inspiration_mcp import DATA_DIR

HexColor = Annotated[str, StringConstraints(pattern=r"^#[0-9A-Fa-f]{6}$")]

TYPES_FILE = "types.toml"
TYPE_NAME = re.compile(r"[a-z][a-z0-9]*(-[a-z0-9]+)*")

BUILTIN_TYPES = {
    "onboarding": "Intro screens that explain an app before or right after sign-up",
    "login": "Sign-in screen",
    "signup": "Account creation screen",
    "dashboard": "Overview of data or activity: stats, charts, widgets",
    "settings": "Preferences and account options",
    "profile": "A person's or account's profile page",
    "checkout": "Payment and order confirmation steps",
    "cart": "Items chosen for purchase, before checkout",
    "empty-state": "A screen or area with no content yet, and what to do about it",
    "pricing": "Plans and prices compared",
    "landing-hero": "The first screen of a site or landing page, before scrolling",
    "search": "Search input and results",
    "list-feed": "A scrolling list or feed of items",
    "detail": "One item shown in full: product, article, record",
    "form": "Data entry other than login or sign-up",
    "error": "Error page or failure state, e.g. 404",
    "notifications": "Alerts, activity or inbox list",
    "chat": "Messaging or conversation interface",
    "modal-sheet": "Dialog, modal or bottom sheet over other content",
    "navigation": "Nav bars, tab bars, sidebars as the main subject",
    "case-study": "A project write-up page in a portfolio",
    "portfolio-grid": "A grid or list of projects or work, as the main content",
    "about": "About page: bio, story, team",
    "footer": "Site footer as the main subject",
    "section": "One content or feature block from further down a longer page",
    "menu-overlay": "Full-screen navigation menu opened over the page",
}


class TypesError(ValueError):
    pass


def load_types(data_dir: Path) -> dict[str, str]:
    """Built-in types plus the custom ones in `<data_dir>/types.toml`, name -> definition."""
    types = dict(BUILTIN_TYPES)
    path = data_dir / TYPES_FILE
    if not path.exists():
        return types
    try:
        custom = tomllib.loads(path.read_text()).get("types", {})
    except tomllib.TOMLDecodeError as e:
        raise TypesError(f"{path}: {e}") from e  # message includes line and column
    if not isinstance(custom, dict):
        raise TypesError(f'{path}: expected a [types] table of name = "definition"')
    for name, definition in custom.items():
        if not TYPE_NAME.fullmatch(name):
            raise TypesError(f"{path}: type {name!r} must be lowercase-hyphenated, e.g. my-type")
        if name in BUILTIN_TYPES:
            raise TypesError(f"{path}: {name!r} is a built-in type; pick another name")
        if not isinstance(definition, str) or not definition.strip():
            raise TypesError(f"{path}: type {name!r} needs a one-line definition")
        types[name] = definition.strip()
    return types


TYPES = load_types(DATA_DIR)
ScreenType = StrEnum("ScreenType", {name.upper().replace("-", "_"): name for name in TYPES})


def describe_types() -> str:
    """One `- name: definition` line per type, for prompts and tool descriptions."""
    return "\n".join(f"- {name}: {definition}" for name, definition in TYPES.items())


class Platform(StrEnum):
    MOBILE = "mobile"
    WEB = "web"
