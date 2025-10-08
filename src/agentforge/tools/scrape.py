"""Tools that read web pages: Firecrawl for clean markdown, and a plain article reader that needs no key."""

import re
from html.parser import HTMLParser

from langchain_core.tools import BaseTool, tool

from agentforge.errors import ToolExecutionError
from agentforge.tools.http import Resolver, ToolHttp, assert_public_url, format_results, get_key, safe

MAX_TEXT = 8000


def firecrawl_tools(api_key: str | None = None, http: ToolHttp | None = None) -> list[BaseTool]:
    client = http or ToolHttp(max_bytes=2_000_000)

    @tool
    @safe
    def firecrawl_scrape(url: str) -> str:
        """Scrape one web page with Firecrawl and return its main content as markdown. Handles javascript pages."""
        key = get_key("FIRECRAWL_API_KEY", api_key)
        data = client.json(
            "POST",
            "https://api.firecrawl.dev/v1/scrape",
            headers={"Authorization": f"Bearer {key}"},
            json={"url": url, "formats": ["markdown"], "onlyMainContent": True},
        )
        if not data.get("success", True):
            raise ToolExecutionError(str(data.get("error") or "firecrawl could not scrape that page"))
        body = (data.get("data") or {}).get("markdown") or ""
        return body[:MAX_TEXT] or "the page had no readable content"

    @tool
    @safe
    def firecrawl_search(query: str, limit: int = 5) -> str:
        """Search the web with Firecrawl and return titles, urls and descriptions."""
        key = get_key("FIRECRAWL_API_KEY", api_key)
        data = client.json(
            "POST",
            "https://api.firecrawl.dev/v1/search",
            headers={"Authorization": f"Bearer {key}"},
            json={"query": query, "limit": max(1, min(int(limit), 10))},
        )
        return format_results(
            [
                {"title": r.get("title"), "url": r.get("url"), "snippet": r.get("description")}
                for r in data.get("data", [])
            ]
        )

    return [firecrawl_scrape, firecrawl_search]


class _TextExtractor(HTMLParser):
    """pulls readable text out of html without any dependency. good enough for articles, not for apps"""

    SKIP = {"script", "style", "noscript", "nav", "footer", "header", "aside", "form", "svg"}
    BLOCKS = {"p", "div", "br", "li", "h1", "h2", "h3", "h4", "article", "section", "tr"}

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []
        self.title = ""
        self._skip_depth = 0
        self._in_title = False

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in self.SKIP:
            self._skip_depth += 1
        elif tag == "title":
            self._in_title = True
        elif tag in self.BLOCKS:
            self.parts.append("\n")

    def handle_endtag(self, tag: str) -> None:
        if tag in self.SKIP and self._skip_depth:
            self._skip_depth -= 1
        elif tag == "title":
            self._in_title = False
        elif tag in self.BLOCKS:
            self.parts.append("\n")

    def handle_data(self, data: str) -> None:
        if self._in_title:
            self.title += data
        elif not self._skip_depth:
            self.parts.append(data)


def html_to_text(html: str) -> tuple[str, str]:
    parser = _TextExtractor()
    parser.feed(html)
    text = "".join(parser.parts)
    lines = [re.sub(r"[ \t]+", " ", ln).strip() for ln in text.splitlines()]
    # short lines are usually menus and buttons, keep real sentences
    body = "\n".join(ln for ln in lines if len(ln) > 40 or ln.endswith((".", "?", "!", ":")))
    return " ".join(parser.title.split()), re.sub(r"\n{3,}", "\n\n", body).strip()


def read_article_tool(http: ToolHttp | None = None, resolver: Resolver | None = None) -> BaseTool:
    client = http or ToolHttp(max_bytes=2_000_000)
    check = (lambda u: assert_public_url(u, resolver)) if resolver else assert_public_url

    @tool
    @safe
    def read_article(url: str) -> str:
        """Download a public article or blog post and return its title and main text. Needs no api key."""
        check(url)
        resp = client.request("GET", url, headers={"User-Agent": "agentforge-reader/0.1"})
        if "html" not in resp.headers.get("content-type", "html"):
            raise ToolExecutionError("that url is not an html page")
        title, text = html_to_text(resp.text)
        if not text:
            return "the page had no readable text"
        return f"{title}\n\n{text[:MAX_TEXT]}".strip()

    return read_article
