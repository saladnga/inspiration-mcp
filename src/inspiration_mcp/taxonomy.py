"""Fixed taxonomy for screens (docs/SPEC.md, Open decisions). Free-form tags live elsewhere."""

from enum import StrEnum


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
