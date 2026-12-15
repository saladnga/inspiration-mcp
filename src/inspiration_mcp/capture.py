"""Screenshot the first screen of a web page the user named (optional `capture` extra).

One URL at a time, no crawling or link following.
"""

from pathlib import Path
from urllib.parse import urlparse

VIEWPORT = {"width": 1440, "height": 900}
TIMEOUT_MS = 30_000
SETTLE_MS = 1_500  # let intro animations finish
INSTALL = "uv sync --extra capture && uv run playwright install chromium"


class CaptureError(ValueError):
    pass


def check_url(url: str) -> None:
    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        raise CaptureError(f"Only http(s) URLs can be saved, got {url!r}.")


def capture(url: str, out: Path) -> Path:
    """Save a 1440x900 PNG of `url` to `out`."""
    check_url(url)
    try:
        from playwright.sync_api import Error, sync_playwright
        from playwright.sync_api import TimeoutError as PlaywrightTimeout
    except ImportError as e:
        raise CaptureError(f"Saving from a URL needs the capture extra: {INSTALL}") from e
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch()
            try:
                page = browser.new_page(viewport=VIEWPORT)
                page.goto(url, wait_until="load", timeout=TIMEOUT_MS)
                try:  # some sites never go network-idle (analytics, live updates)
                    page.wait_for_load_state("networkidle", timeout=10_000)
                except PlaywrightTimeout:
                    pass
                page.wait_for_timeout(SETTLE_MS)
                page.screenshot(path=str(out))
            finally:
                browser.close()
    except Error as e:
        raise CaptureError(f"Couldn't capture {url}: {e}. If Chromium is missing: {INSTALL}") from e
    return out
