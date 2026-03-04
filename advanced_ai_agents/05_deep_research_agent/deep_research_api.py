from functools import lru_cache
from pathlib import Path

from deep_research import CorpusSearcher, DeepResearcher
from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from agentforge.api import create_app
from agentforge.api.deps import get_llm
from agentforge.rag.loaders import load_directory

router = APIRouter(prefix="/research", tags=["deep-research"])
DOCS = Path(__file__).resolve().parents[2] / "data" / "sample_docs"


class Question(BaseModel):
    question: str = Field(min_length=5, max_length=1000)


@lru_cache
def get_researcher() -> DeepResearcher:
    # swap CorpusSearcher for a web search tool to research the open internet
    return DeepResearcher(get_llm(), CorpusSearcher(load_directory(DOCS)))


@router.post("/run")
def run(body: Question, researcher: DeepResearcher = Depends(get_researcher)) -> dict:
    return researcher.run(body.question)


app = create_app("Deep Research Agent", [router])
