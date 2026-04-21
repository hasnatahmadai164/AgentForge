import base64
from functools import lru_cache

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, Field
from voice_agent import MAX_AUDIO_BYTES, SPEECH_FORMATS, SpeechClient, VoiceAgent, extension_for

from agentforge.api import create_app
from agentforge.api.deps import get_llm
from agentforge.config import get_settings
from agentforge.errors import ToolExecutionError

router = APIRouter(prefix="/voice", tags=["voice"])


@lru_cache
def get_speech() -> SpeechClient:
    key = get_settings().openai_api_key
    return SpeechClient(key.get_secret_value() if key else None)


@lru_cache
def get_agent() -> VoiceAgent:
    return VoiceAgent(get_llm(), get_speech())


class SpeakIn(BaseModel):
    text: str = Field(min_length=1, max_length=4096)
    voice: str | None = None
    format: str = "mp3"


async def read_audio(request: Request) -> tuple[bytes, str]:
    """the audio is sent as the raw request body, so no multipart parsing is needed"""
    body = await request.body()
    try:
        ext = extension_for(request.headers.get("x-filename", ""), request.headers.get("content-type", ""))
    except ToolExecutionError as exc:
        raise HTTPException(status_code=415, detail=str(exc)) from exc
    if not body or len(body) > MAX_AUDIO_BYTES:
        raise HTTPException(status_code=413 if body else 400, detail="audio is empty or larger than 25 MB")
    return body, f"audio.{ext}"


@router.post("/transcribe")
async def transcribe(request: Request, speech: SpeechClient = Depends(get_speech)) -> dict[str, str]:
    audio, name = await read_audio(request)
    return {"text": speech.transcribe(audio, name, request.query_params.get("language"))}


@router.post("/speak")
def speak(body: SpeakIn, speech: SpeechClient = Depends(get_speech)) -> Response:
    if body.format not in SPEECH_FORMATS:
        raise HTTPException(status_code=422, detail="unknown audio format")
    return Response(speech.synthesize(body.text, body.voice, body.format), media_type=SPEECH_FORMATS[body.format])


@router.post("/turn/{session_id}")
async def turn(session_id: str, request: Request, agent: VoiceAgent = Depends(get_agent)) -> dict[str, object]:
    audio, name = await read_audio(request)
    reply = agent.turn(session_id, audio, name, request.query_params.get("language"))
    return {
        "transcript": reply.transcript,
        "answer": reply.answer,
        "blocked": reply.blocked,
        "audio_format": reply.audio_format,
        "audio_base64": base64.b64encode(reply.audio).decode(),
    }


# audio bodies are bigger than the default request limit
app = create_app("Voice Agent", [router], settings=get_settings().model_copy(update={"max_request_bytes": 26_000_000}))
