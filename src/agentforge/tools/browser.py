"""A small headless browser for pages that need javascript or clicks. Uses playwright.

Playwright's sync api is tied to the thread that started it, so use one BrowserSession from one thread."""

import os
from collections.abc import Callable, Sequence
from typing import Any
from urllib.parse import urlparse

from langchain_core.tools import BaseTool, tool

from agentforge.errors import ToolExecutionError
from agentforge.tools.http import Resolver, assert_public_url, safe

MAX_TEXT = 8000


class BrowserSession:
    def __init__(
        self,
        allowed_domains: set[str] | None = None,
        executable_path: str | None = None,
        launch_args: Sequence[str] = (),
        resolver: Resolver | None = None,
        timeout_ms: int = 15_000,
    ):
        self.allowed = {d.lower() for d in allowed_domains or set()}
        self.executable_path = executable_path or os.environ.get("AGENTFORGE_BROWSER_PATH") or None
        self.launch_args = list(launch_args)
        self.resolver = resolver
        self.timeout_ms = timeout_ms
        self._pw: Any = None
        self._browser: Any = None
        self._page: Any = None

    def _url_ok(self, url: str) -> bool:
        host = (urlparse(url).hostname or "").lower()
        if urlparse(url).scheme in {"data", "blob", "about"}:
            return True
        if self.allowed:
            return any(host == d or host.endswith("." + d) for d in self.allowed)
        try:
            assert_public_url(url, *([self.resolver] if self.resolver else []))
        except ToolExecutionError:
            return False
        return True

    def _route(self, route: Any) -> None:
        # every request the page makes goes through the same check, not only the first url
        if self._url_ok(route.request.url):
            route.continue_()
        else:
            route.abort()

    @property
    def page(self) -> Any:
        if self._page is None:
            try:
                from playwright.sync_api import sync_playwright
            except ImportError as exc:
                raise ToolExecutionError("install playwright: pip install 'agentforge[browser]'") from exc
            self._pw = sync_playwright().start()
            try:
                self._browser = self._pw.chromium.launch(executable_path=self.executable_path, args=self.launch_args)
            except Exception as exc:
                self._pw.stop()
                self._pw = None
                raise ToolExecutionError(
                    "could not start the browser, run 'playwright install chromium' or set AGENTFORGE_BROWSER_PATH"
                ) from exc
            self._page = self._browser.new_page()
            self._page.set_default_timeout(self.timeout_ms)
            self._page.route("**/*", self._route)
        return self._page

    def close(self) -> None:
        if self._browser:
            self._browser.close()
        if self._pw:
            self._pw.stop()
        self._pw = self._browser = self._page = None


def browser_tools(session: BrowserSession) -> list[BaseTool]:
    def guarded(action: Callable[[], str]) -> str:
        try:
            return action()
        except ToolExecutionError:
            raise
        except Exception as exc:  # playwright raises its own timeout and target errors
            raise ToolExecutionError(f"browser action failed: {str(exc).splitlines()[0][:160]}") from exc

    @tool
    @safe
    def browser_open(url: str) -> str:
        """Open a web page in a real browser and return its title. Use browser_read to get the text."""
        if not session._url_ok(url):
            raise ToolExecutionError("that url is not allowed")
        return guarded(lambda: _open(session, url))

    @tool
    @safe
    def browser_read() -> str:
        """Return the visible text of the current page."""
        return guarded(lambda: session.page.inner_text("body")[:MAX_TEXT] or "the page is empty")

    @tool
    @safe
    def browser_links() -> str:
        """List links on the current page."""

        def run() -> str:
            links = session.page.eval_on_selector_all(
                "a[href]", "els => els.slice(0, 40).map(e => [e.innerText.trim().slice(0, 60), e.href])"
            )
            return "\n".join(f"{text or '(no text)'}: {href}" for text, href in links) or "no links found"

        return guarded(run)

    @tool
    @safe
    def browser_click(selector: str) -> str:
        """Click an element by css selector, for example 'text=Next' or '#submit'."""

        def run() -> str:
            session.page.click(selector)
            session.page.wait_for_load_state()
            return f"clicked, now on {session.page.url}"

        return guarded(run)

    @tool
    @safe
    def browser_type(selector: str, text: str) -> str:
        """Type text into an input field found by css selector."""
        return guarded(lambda: (session.page.fill(selector, text[:500]), f"typed into {selector}")[1])

    return [browser_open, browser_read, browser_links, browser_click, browser_type]


def _open(session: BrowserSession, url: str) -> str:
    session.page.goto(url)
    return f"opened {session.page.url}\ntitle: {session.page.title()}"
