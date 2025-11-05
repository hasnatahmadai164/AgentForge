from fastapi import APIRouter, Depends
from fastapi.responses import StreamingResponse
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import HumanMessage, SystemMessage

from agentforge.api.deps import get_llm
from agentforge.api.schemas import ChatRequest, ChatResponse
from agentforge.graph.streaming import stream_chunks

router = APIRouter(prefix="/v1", tags=["chat"])

SYSTEM = "You are a concise, helpful assistant."


@router.post("/chat", response_model=ChatResponse)
def chat(body: ChatRequest, llm: BaseChatModel = Depends(get_llm)) -> ChatResponse:
    reply = llm.invoke([SystemMessage(content=SYSTEM), HumanMessage(content=body.message)])
    return ChatResponse(answer=str(reply.content), session_id=body.session_id)


@router.post("/chat/stream")
def chat_stream(body: ChatRequest, llm: BaseChatModel = Depends(get_llm)) -> StreamingResponse:
    chunks = llm.stream([SystemMessage(content=SYSTEM), HumanMessage(content=body.message)])
    return StreamingResponse(stream_chunks(chunks), media_type="text/event-stream")
