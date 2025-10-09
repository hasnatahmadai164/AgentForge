"""Reference lookups that need no api key: Wikipedia and arXiv."""

import re
import xml.etree.ElementTree as ET
from urllib.parse import quote

from langchain_core.tools import BaseTool, tool

from agentforge.errors import ToolExecutionError
from agentforge.tools.http import ToolHttp, format_results, safe

ATOM = {"a": "http://www.w3.org/2005/Atom"}


def wikipedia_tool(http: ToolHttp | None = None, lang: str = "en") -> BaseTool:
    client = http or ToolHttp()
    host = f"https://{lang}.wikipedia.org"

    @tool
    @safe
    def wikipedia(query: str) -> str:
        """Look a topic up on Wikipedia and return the summary of the best matching article."""
        hits = client.json(
            "GET",
            f"{host}/w/api.php",
            params={"action": "opensearch", "search": query, "limit": 1, "format": "json"},
        )
        titles = hits[1] if isinstance(hits, list) and len(hits) > 1 else []
        if not titles:
            return f"no wikipedia article found for {query}"
        page = client.json("GET", f"{host}/api/rest_v1/page/summary/{quote(titles[0].replace(' ', '_'))}")
        url = ((page.get("content_urls") or {}).get("desktop") or {}).get("page", "")
        return f"{page.get('title', titles[0])}\n{url}\n\n{(page.get('extract') or '')[:2500]}".strip()

    return wikipedia


def parse_arxiv(xml_text: str) -> list[dict[str, str]]:
    try:
        root = ET.fromstring(xml_text)
    except ET.ParseError as exc:
        raise ToolExecutionError("arxiv returned something that is not xml") from exc
    papers = []
    for entry in root.findall("a:entry", ATOM):
        authors = [a.findtext("a:name", "", ATOM) for a in entry.findall("a:author", ATOM)]
        papers.append(
            {
                "title": " ".join((entry.findtext("a:title", "", ATOM)).split()),
                "url": entry.findtext("a:id", "", ATOM).strip(),
                "snippet": f"{', '.join(authors[:3])}{' et al' if len(authors) > 3 else ''}. "
                + " ".join((entry.findtext("a:summary", "", ATOM)).split()),
            }
        )
    return papers


def arxiv_tool(http: ToolHttp | None = None) -> BaseTool:
    client = http or ToolHttp()

    @tool
    @safe
    def arxiv_search(query: str, max_results: int = 5) -> str:
        """Search arXiv for research papers. Returns title, link, authors and the start of the abstract."""
        clean = " ".join(re.sub(r"[^\w\s\-\.]", " ", query).split())
        if not clean:
            raise ToolExecutionError("empty query")
        resp = client.request(
            "GET",
            "https://export.arxiv.org/api/query",
            params={"search_query": f"all:{clean}", "start": 0, "max_results": max(1, min(int(max_results), 10))},
        )
        return format_results(parse_arxiv(resp.text), empty="no papers found")

    return arxiv_search
