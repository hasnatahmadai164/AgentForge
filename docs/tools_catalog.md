# Tool catalog

Every tool is a LangChain tool that you can hand to any agent in this repo. List them and see what each one needs:

```bash
agentforge tools
```

Build them in code:

```python
from agentforge.tools.catalog import build_tools

tools = build_tools(["web_search", "wikipedia", "python", "units"])
```

A tool that needs a key or a package that you do not have raises a clear error when you build it. Tool results come back as text, and failures come back as `error: ...` text, so the model can read them and try something else.

## What each tool does

| Group | Catalog name | What it gives the agent | Needs |
| --- | --- | --- | --- |
| search | `web_search` | the best search provider you have a key for, DuckDuckGo otherwise | nothing |
| search | `duckduckgo` | DuckDuckGo search | `pip install 'agentforge[search]'` |
| search | `tavily` | Tavily web search | `TAVILY_API_KEY` |
| search | `exa` | Exa semantic search | `EXA_API_KEY` |
| search | `google_search` | Google results through SerpApi | `SERPAPI_API_KEY` |
| search | `flights` | one way flight search through SerpApi | `SERPAPI_API_KEY` |
| search | `hackernews` | top stories and story search | nothing |
| reading | `firecrawl` | scrape a page to markdown, and Firecrawl search | `FIRECRAWL_API_KEY` |
| reading | `read_article` | download and clean an article, blocks private addresses | nothing |
| knowledge | `wikipedia` | summary of the best matching article | nothing |
| knowledge | `arxiv` | paper search with authors and abstract | nothing |
| finance | `stocks` | quote and price history summary | `pip install 'agentforge[finance]'` |
| code | `python` | run short python in a restricted subprocess | nothing |
| media | `image` | image generation with the OpenAI images api | `OPENAI_API_KEY` |
| reasoning | `reasoning` | `think` and `analyze` scratchpad with a step cap | nothing |
| comms | `email` | send email, dry run unless switched on | `EMAIL_SEND=1`, `EMAIL_ALLOWED`, SMTP settings |
| comms | `zoom` | schedule a Zoom meeting | `ZOOM_ACCESS_TOKEN` |
| browser | `browser` | open, read, click and type in a headless browser | `pip install 'agentforge[browser]'` and `playwright install chromium` |
| data | `dataframe` | describe, filter and aggregate a pandas table | `pip install 'agentforge[data]'`, a dataframe passed in code |
| data | `duckdb` | read only sql over csv files and dataframes | `pip install 'agentforge[data]'`, tables passed in code |
| everyday | `weather` | current weather by city | nothing |
| everyday | `time_zone` | local time in any zone | nothing |
| everyday | `units` | unit conversion, tips, compound interest, areas | nothing |
| everyday | `recipes` | recipe search | nothing |
| everyday | `todos`, `reminders` | in memory todo list and reminders | nothing |
| everyday | `calculator` | safe arithmetic and the current time | nothing |

Data tools need an object, so pass it through `context`:

```python
tools = build_tools(["dataframe", "duckdb"], context={"dataframe": df, "tables": {"sales": df}})
```

## Beyond the catalog

- **MCP servers.** `agentforge.tools.mcp_presets` has connection settings for Firecrawl, Perplexity, GitHub, Airbnb, Google Maps travel planning, Gmail and Google Calendar. Use them with `MultiServerMCPClient` (see `mcp_ai_agents/05_multi_server_agent`). They are community packages started with `npx`, so node must be installed, and the Gmail and Calendar ones log in through a browser the first time.
- **OpenAI hosted tools.** `agentforge.tools.hosted` returns the settings for OpenAI's web search and code interpreter. They only work with the OpenAI provider.
- **Retriever tool.** `agentforge.tools.retrieval.retriever_tool(retriever, name, description)` turns any retriever from the RAG projects into a tool.

## Safety defaults

- `email` does a dry run until you set `EMAIL_SEND=1` and list the addresses or domains it may write to. It rejects header injection.
- `read_article` and `browser` refuse private, loopback and link local addresses. The browser applies the check to every request the page makes.
- `duckdb` copies data into memory and switches external access off, so queries cannot read other files.
- `python` blocks risky imports and calls, and runs with time and memory limits. It reduces accidents, it is not a security boundary.
- Error messages never include response bodies, because some services echo keys back.
- The Toolbox Agent project only offers tools from a server side allowlist, and email, Zoom, browser, image and data tools are not on it by default.

## Honest limits

- These tools were tested with mocked responses shaped like each provider's documented format, and the browser against a local page. They were not run against the live services. If a provider changes its api, the fix is usually a few lines in the matching module.
- `ddgs` and `yfinance` scrape public pages and can break or get blocked without warning.
- Small local models are poor at picking between many tools. Offer a short list.

## Where each tool comes from

| Module | Tools |
| --- | --- |
| `agentforge/tools/search.py` | Tavily, Exa, SerpApi, flights, DuckDuckGo, Hacker News |
| `agentforge/tools/scrape.py` | Firecrawl, article reader |
| `agentforge/tools/knowledge.py` | Wikipedia, arXiv |
| `agentforge/tools/finance.py` | stock quote and history |
| `agentforge/tools/code_sandbox.py` | python sandbox and tool |
| `agentforge/tools/media.py` | image generation |
| `agentforge/tools/reasoning.py` | think and analyze |
| `agentforge/tools/comms.py` | email, Zoom |
| `agentforge/tools/browser.py` | headless browser |
| `agentforge/tools/data.py` | dataframe and duckdb |
| `agentforge/tools/utility.py` | weather, time zones, units, money maths, todos, reminders, recipes |
| `agentforge/tools/retrieval.py` | retriever tool |
| `agentforge/tools/mcp_presets.py` | MCP server presets |
| `agentforge/tools/hosted.py` | OpenAI hosted tools |
| `agentforge/tools/catalog.py` | the list above, plus status checks |
