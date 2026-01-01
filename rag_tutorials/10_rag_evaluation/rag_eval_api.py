from pathlib import Path

from fastapi import APIRouter, Depends
from langchain_core.embeddings import Embeddings
from pydantic import BaseModel, Field
from rag_eval import RagCase, load_cases, sweep_chunk_sizes

from agentforge.api import create_app
from agentforge.api.deps import get_embedder
from agentforge.rag.loaders import load_directory

router = APIRouter(prefix="/eval", tags=["rag-evaluation"])

HERE = Path(__file__).parent
DOCS_DIR = HERE.parents[1] / "data" / "sample_docs"


class SweepRequest(BaseModel):
    chunk_sizes: list[int] = Field(default=[200, 400, 800], min_length=1, max_length=6)
    ks: list[int] = Field(default=[1, 3, 5], min_length=1)


@router.post("/sweep")
def sweep(body: SweepRequest, embeddings: Embeddings = Depends(get_embedder)) -> dict:
    cases: list[RagCase] = load_cases(HERE / "eval_cases.jsonl")
    results = sweep_chunk_sizes(load_directory(DOCS_DIR), embeddings, cases, tuple(body.chunk_sizes), tuple(body.ks))
    return {str(size): data for size, data in results.items()}


app = create_app("RAG Evaluation", [router])
