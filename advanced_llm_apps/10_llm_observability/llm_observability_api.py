import os
from functools import lru_cache

from fastapi import APIRouter, Depends, HTTPException
from langchain_core.language_models.chat_models import BaseChatModel
from llm_observability import SpanStore, Tracer
from pydantic import BaseModel, Field

from agentforge.api import create_app
from agentforge.api.deps import get_llm

router = APIRouter(prefix="/observe", tags=["observability"])


class AskIn(BaseModel):
    question: str = Field(min_length=1, max_length=4000)


@lru_cache
def get_store() -> SpanStore:
    store = SpanStore("traces.db")
    # set OTEL_EXPORTER_OTLP_ENDPOINT (and OTEL_EXPORTER_OTLP_HEADERS) to also send traces to Langfuse, Tempo, Jaeger...
    if os.environ.get("OTEL_EXPORTER_OTLP_ENDPOINT"):
        from otel_sink import OtelSink, otlp_exporter

        OtelSink(otlp_exporter(), store, service_name=os.environ.get("OTEL_SERVICE_NAME", "agentforge"))
    return store


def get_tracer(store: SpanStore = Depends(get_store)) -> Tracer:
    return Tracer(store)


@router.post("/ask")
def ask(
    body: AskIn,
    tracer: Tracer = Depends(get_tracer),
    llm: BaseChatModel = Depends(get_llm),
) -> dict[str, object]:
    """a traced model call, so there is something to look at"""
    with tracer.span("ask", question=body.question[:80]) as root:
        reply = llm.invoke(body.question, config={"callbacks": [tracer.callback()]})
    return {"answer": str(reply.content), "trace_id": root.trace_id}


@router.get("/traces")
def traces(limit: int = 20, store: SpanStore = Depends(get_store)) -> list[dict[str, object]]:
    return store.recent_traces(min(limit, 100))


@router.get("/traces/{trace_id}")
def trace(trace_id: str, store: SpanStore = Depends(get_store)) -> list[dict[str, object]]:
    spans = store.trace(trace_id)
    if not spans:
        raise HTTPException(status_code=404, detail="trace not found")
    return spans


@router.get("/slowest")
def slowest(store: SpanStore = Depends(get_store)) -> list[dict[str, object]]:
    return store.slowest()


@router.get("/summary")
def summary(store: SpanStore = Depends(get_store)) -> dict[str, object]:
    return store.summary()


app = create_app("LLM Observability", [router])
