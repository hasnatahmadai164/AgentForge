import os
from functools import lru_cache

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from research_assistant import ResearchAssistant

from agentforge.api import create_app
from agentforge.api.deps import get_llm
from agentforge.tools.scrape import read_article_tool
from agentforge.tools.search import default_search_tool

router = APIRouter(prefix="/research", tags=["research-assistant"])


class QuestionIn(BaseModel):
    question: str = Field(min_length=3, max_length=500)


@lru_cache
def get_assistant() -> ResearchAssistant:
    # uses Tavily, Exa or SerpApi when a key is set, and DuckDuckGo otherwise
    return ResearchAssistant(get_llm(), default_search_tool(os.environ), read_article_tool())


@router.post("")
def research(body: QuestionIn, assistant: ResearchAssistant = Depends(get_assistant)) -> dict[str, object]:
    report = assistant.research(body.question)
    return {
        "report": report.text,
        "queries": report.queries,
        "sources": [{"id": i, "title": s.title, "url": s.url} for i, s in enumerate(report.sources, start=1)],
        "invalid_citations": report.invalid_citations,
        "dropped_sources": report.dropped,
    }


app = create_app("Research Assistant", [router])
