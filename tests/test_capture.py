import functools
import http.server
import sys
import threading

import pytest
from PIL import Image

from inspiration_mcp.capture import VIEWPORT, CaptureError, capture, check_url


@pytest.mark.parametrize("url", ["file:///etc/passwd", "javascript:alert(1)", "example.com", ""])
def test_only_http_urls(url):
    with pytest.raises(CaptureError, match="http"):
        check_url(url)


def test_missing_extra_says_how_to_install(monkeypatch, tmp_path):
    monkeypatch.setitem(sys.modules, "playwright.sync_api", None)
    with pytest.raises(CaptureError, match="--extra capture"):
        capture("https://example.com", tmp_path / "x.png")


def chromium_available() -> bool:
    try:
        from playwright.sync_api import sync_playwright

        with sync_playwright() as p:
            p.chromium.launch().close()
        return True
    except Exception:
        return False


@pytest.mark.skipif(not chromium_available(), reason="needs the capture extra and Chromium")
def test_captures_first_screen_of_a_local_page(tmp_path):
    (tmp_path / "index.html").write_text(
        "<body style='margin:0;background:#ff0000'><h1>hello</h1></body>"
    )
    handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=tmp_path)
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        out = capture(f"http://127.0.0.1:{server.server_port}/", tmp_path / "shot.png")
    finally:
        server.shutdown()
    with Image.open(out) as im:
        assert im.size == (VIEWPORT["width"], VIEWPORT["height"])
        assert im.convert("RGB").getpixel((700, 800)) == (255, 0, 0)
