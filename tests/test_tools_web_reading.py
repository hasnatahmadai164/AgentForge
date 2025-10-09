import json

import httpx
import pytest

from agentforge.errors import ToolExecutionError
from agentforge.tools.http import ToolHttp, assert_public_url
from agentforge.tools.knowledge import arxiv_tool, parse_arxiv, wikipedia_tool
from agentforge.tools.scrape import firecrawl_tools, html_to_text, read_article_tool


def http_with(handler):
    calls = []

    def wrapped(request):
        calls.append(request)
        return handler(request)

    return ToolHttp(httpx.Client(transport=httpx.MockTransport(wrapped))), calls


PAGE = """<html><head><title>  A Good   Post </title><style>.x{}</style></head>
<body><nav>Home About Contact</nav><script>var a = 1;</script>
<article><h1>Headline here</h1><p>This is the first paragraph of the article and it is long enough to keep.</p>
<p>Menu</p><p>Second paragraph that also carries real information for the reader to use.</p></article>
<footer>copyright text that is very long but lives in a footer so it must be removed from output</footer></body></html>"""


def public_resolver(host, port):
    return [(2, 1, 6, "", ("93.184.216.34", port))]


def test_html_to_text_drops_chrome_and_short_labels():
    title, text = html_to_text(PAGE)
    assert title == "A Good Post"
    assert "first paragraph" in text and "Second paragraph" in text
    assert "Menu" not in text
    assert "Home About" not in text and "var a" not in text and "footer" not in text and "copyright" not in text


def test_read_article_fetches_and_extracts():
    http, calls = http_with(lambda r: httpx.Response(200, text=PAGE, headers={"content-type": "text/html"}))
    out = read_article_tool(http, public_resolver).invoke({"url": "https://blog.test/post"})
    assert out.startswith("A Good Post") and "first paragraph" in out
    assert calls[0].url.host == "blog.test"


@pytest.mark.parametrize(
    "url",
    [
        "http://127.0.0.1/admin",
        "http://169.254.169.254/latest/meta-data",
        "http://10.0.0.5/",
        "file:///etc/passwd",
        "ftp://x.test/a",
    ],
)
def test_private_and_odd_urls_are_refused(url):
    def resolve(host, port):
        return [(2, 1, 6, "", (host if host[0].isdigit() else "93.184.216.34", port))]

    with pytest.raises(ToolExecutionError):
        assert_public_url(url, resolve)
    http, calls = http_with(lambda r: httpx.Response(200, text="x"))
    out = read_article_tool(http, resolve).invoke({"url": url})
    assert out.startswith("error:") and calls == []


def test_read_article_rejects_non_html():
    http, _ = http_with(lambda r: httpx.Response(200, content=b"%PDF", headers={"content-type": "application/pdf"}))
    assert "not an html page" in read_article_tool(http, public_resolver).invoke({"url": "https://a.test/f.pdf"})


def test_firecrawl_scrape_and_search():
    def handler(request):
        if request.url.path.endswith("/scrape"):
            assert json.loads(request.content)["formats"] == ["markdown"]
            return httpx.Response(200, json={"success": True, "data": {"markdown": "# Title\nbody"}})
        return httpx.Response(200, json={"data": [{"title": "T", "url": "https://f.test", "description": "d"}]})

    http, calls = http_with(handler)
    scrape, search = firecrawl_tools("fk", http)
    assert scrape.invoke({"url": "https://x.test"}) == "# Title\nbody"
    assert "https://f.test" in search.invoke({"query": "q"})
    assert calls[0].headers["authorization"] == "Bearer fk"


def test_firecrawl_failure_flag():
    http, _ = http_with(lambda r: httpx.Response(200, json={"success": False, "error": "blocked by site"}))
    assert firecrawl_tools("k", http)[0].invoke({"url": "https://x.test"}) == "error: blocked by site"


def test_wikipedia_two_step_lookup():
    def handler(request):
        if request.url.path == "/w/api.php":
            return httpx.Response(200, json=["q", ["Alan Turing"], [""], [""]])
        assert request.url.path.endswith("/Alan_Turing")
        return httpx.Response(
            200,
            json={
                "title": "Alan Turing",
                "extract": "English mathematician.",
                "content_urls": {"desktop": {"page": "https://w.test/Alan"}},
            },
        )

    out = wikipedia_tool(http_with(handler)[0]).invoke({"query": "turing"})
    assert "English mathematician." in out and "https://w.test/Alan" in out


def test_wikipedia_no_match():
    http, _ = http_with(lambda r: httpx.Response(200, json=["q", [], [], []]))
    assert "no wikipedia article" in wikipedia_tool(http).invoke({"query": "zzzzzz"})


ARXIV = """<?xml version="1.0"?>
<feed xmlns="http://www.w3.org/2005/Atom">
 <entry><id>https://arxiv.org/abs/1</id><title>Attention
  Is Useful</title><summary>We study   attention.</summary>
  <author><name>A One</name></author><author><name>B Two</name></author></entry>
</feed>"""


def test_arxiv_parse_and_tool():
    papers = parse_arxiv(ARXIV)
    assert papers[0]["title"] == "Attention Is Useful" and "A One, B Two" in papers[0]["snippet"]
    http, calls = http_with(lambda r: httpx.Response(200, text=ARXIV))
    out = arxiv_tool(http).invoke({"query": "attention: (is) all!", "max_results": 3})
    assert "https://arxiv.org/abs/1" in out
    assert calls[0].url.params["search_query"] == "all:attention is all"


def test_arxiv_bad_xml_and_empty_query():
    http, _ = http_with(lambda r: httpx.Response(200, text="not xml"))
    assert "not xml" in arxiv_tool(http).invoke({"query": "x"})
    assert arxiv_tool(http).invoke({"query": "!!!"}) == "error: empty query"
