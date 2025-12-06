from functools import lru_cache

from fastapi import APIRouter, Depends, Request
from fastapi.responses import StreamingResponse
from stream_chat import StreamChat

from agentforge.api import create_app
from agentforge.api.deps import get_llm
from agentforge.api.schemas import ChatRequest

router = APIRouter(prefix="/stream", tags=["streaming"])


@lru_cache
def get_streamer() -> StreamChat:
    return StreamChat(get_llm())


@router.post("")
async def stream(body: ChatRequest, request: Request, chat: StreamChat = Depends(get_streamer)) -> StreamingResponse:
    gen = chat.sse_stream(body.message, request.is_disconnected)
    # x-accel-buffering stops nginx from holding tokens back
    return StreamingResponse(
        gen, media_type="text/event-stream", headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"}
    )


app = create_app("Streaming Chat", [router])
