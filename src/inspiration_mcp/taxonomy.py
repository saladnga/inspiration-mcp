"""Shared screen vocabulary: fixed taxonomy (docs/SPEC.md, Open decisions) and color format."""

from enum import StrEnum
from typing import Annotated

from pydantic import StringConstraints

HexColor = Annotated[str, StringConstraints(pattern=r"^#[0-9A-Fa-f]{6}$")]


class Platform(StrEnum):
    MOBILE = "mobile"
    WEB = "web"


class ScreenType(StrEnum):
    ONBOARDING = "onboarding"
    LOGIN = "login"
    SIGNUP = "signup"
    DASHBOARD = "dashboard"
    SETTINGS = "settings"
    PROFILE = "profile"
    CHECKOUT = "checkout"
    CART = "cart"
    EMPTY_STATE = "empty-state"
    PRICING = "pricing"
    LANDING_HERO = "landing-hero"
    SEARCH = "search"
    LIST_FEED = "list-feed"
    DETAIL = "detail"
    FORM = "form"
    ERROR = "error"
    NOTIFICATIONS = "notifications"
    CHAT = "chat"
    MODAL_SHEET = "modal-sheet"
    NAVIGATION = "navigation"
    CASE_STUDY = "case-study"
    PORTFOLIO_GRID = "portfolio-grid"
    ABOUT = "about"
    FOOTER = "footer"
    SECTION = "section"
    MENU_OVERLAY = "menu-overlay"
