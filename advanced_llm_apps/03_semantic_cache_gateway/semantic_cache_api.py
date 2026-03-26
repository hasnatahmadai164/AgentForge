from functools import lru_cache

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from semantic_cache import CachedGateway, SemanticCache

from agentforge.api import create_app
from agentforge.api.deps import get_embedder, get_llm

router = APIRouter(prefix="/gateway", tags=["semantic-cache"])


class AskIn(BaseModel):
    question: str = Field(min_length=2, max_length=4000)
    use_cache: bool = True


@lru_cache
def get_gateway() -> CachedGateway:
    return CachedGateway(get_llm(), SemanticCache(get_embedder()))


@router.post("/ask")
def ask(body: AskIn, gw: CachedGateway = Depends(get_gateway)) -> dict[str, object]:
    return gw.ask(body.question, body.use_cache)


@router.get("/stats")
def stats(gw: CachedGateway = Depends(get_gateway)) -> dict[str, object]:
    s = gw.cache.stats
    return {**vars(s), "hit_rate": s.hit_rate, "entries": len(gw.cache.entries)}


@router.delete("/cache")
def clear(gw: CachedGateway = Depends(get_gateway)) -> dict[str, int]:
    return {"cleared": gw.cache.clear()}


app = create_app("Semantic Cache Gateway", [router])
