import os
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

pytest.importorskip("playwright")

from agentforge.tools.browser import BrowserSession, browser_tools

PAGES = {
    "/": b"<html><title>Home</title><body><h1>Welcome</h1><a href='/next'>Next page</a>"
    b"<input id='q'><img src='http://10.255.255.1/x.png'></body></html>",
    "/next": b"<html><title>Second</title><body><p>You made it to the second page.</p></body></html>",
}


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        body = PAGES.get(self.path)
        self.send_response(200 if body else 404)
        self.send_header("content-type", "text/html")
        self.end_headers()
        self.wfile.write(body or b"missing")

    def log_message(self, *args):
        pass


@pytest.fixture(scope="module")
def site():
    server = HTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{server.server_port}"
    server.shutdown()


@pytest.fixture
def tools(site):
    if not os.environ.get("AGENTFORGE_BROWSER_PATH") and not os.environ.get("PLAYWRIGHT_BROWSERS_PATH"):
        pytest.skip("no browser configured")
    session = BrowserSession(allowed_domains={"127.0.0.1"}, launch_args=["--no-sandbox"])
    try:
        _ = session.page
    except Exception:
        pytest.skip("browser could not start here")
    yield {t.name: t for t in browser_tools(session)}
    session.close()


def test_open_read_click_and_links(tools, site):
    assert "title: Home" in tools["browser_open"].invoke({"url": site})
    assert "Welcome" in tools["browser_read"].invoke({})
    assert f"Next page: {site}/next" in tools["browser_links"].invoke({})
    assert tools["browser_click"].invoke({"selector": "text=Next page"}).endswith("/next")
    assert "second page" in tools["browser_read"].invoke({})
    assert (
        tools["browser_type"].invoke({"selector": "#missing", "text": "x"}).startswith("error: browser action failed")
    )


def test_domains_outside_the_allowlist_are_refused(tools):
    assert tools["browser_open"].invoke({"url": "https://example.org"}) == "error: that url is not allowed"
    assert tools["browser_open"].invoke({"url": "http://10.0.0.5/"}) == "error: that url is not allowed"


def test_without_an_allowlist_private_hosts_are_blocked():
    session = BrowserSession(resolver=lambda host, port: [(2, 1, 6, "", ("127.0.0.1", port))])
    assert session._url_ok("http://localhost:8000") is False
    public = BrowserSession(resolver=lambda host, port: [(2, 1, 6, "", ("93.184.216.34", port))])
    assert public._url_ok("https://example.org") is True
    assert public._url_ok("file:///etc/passwd") is False
