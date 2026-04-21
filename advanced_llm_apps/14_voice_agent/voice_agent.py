"""A voice turn is audio in, audio out: speech to text, the agent, then text to speech.
Both speech calls go through the OpenAI audio endpoints. The part worth studying is what happens
between them, because spoken answers need different text than written ones."""

import os
import re
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from langchain_core.chat_history import BaseChatMessageHistory
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage, HumanMessage, SystemMessage

from agentforge.errors import ToolExecutionError
from agentforge.guardrails import Guard
from agentforge.memory.history import SQLiteChatHistory
from agentforge.memory.window import window_messages
from agentforge.tools.http import ToolHttp, get_key

AUDIO_EXTENSIONS = {"flac", "mp3", "mp4", "mpeg", "mpga", "m4a", "ogg", "wav", "webm"}
MAX_AUDIO_BYTES = 25_000_000  # the transcription api rejects anything bigger
MAX_SPEECH_CHARS = 4096
VOICES = {"alloy", "ash", "ballad", "coral", "echo", "fable", "nova", "onyx", "sage", "shimmer", "verse"}
SPEECH_FORMATS = {
    "mp3": "audio/mpeg",
    "opus": "audio/ogg",
    "aac": "audio/aac",
    "flac": "audio/flac",
    "wav": "audio/wav",
}
CONTENT_TYPES = {
    "audio/mpeg": "mp3",
    "audio/mp3": "mp3",
    "audio/wav": "wav",
    "audio/x-wav": "wav",
    "audio/webm": "webm",
    "audio/ogg": "ogg",
    "audio/mp4": "m4a",
    "audio/m4a": "m4a",
    "audio/flac": "flac",
}

SYSTEM = (
    "You are a voice assistant. Your answers are read aloud, so use short plain sentences, "
    "no lists, no markdown and no links. Two or three sentences is usually enough."
)
DIDNT_CATCH = "Sorry, I did not catch that. Could you say it again?"
REFUSAL = "I can't help with that request."


def extension_for(filename: str = "", content_type: str = "") -> str:
    ext = Path(filename).suffix.lstrip(".").lower() if filename else ""
    ext = ext or CONTENT_TYPES.get(content_type.split(";")[0].strip().lower(), "")
    if ext not in AUDIO_EXTENSIONS:
        raise ToolExecutionError(f"unsupported audio type, use one of: {', '.join(sorted(AUDIO_EXTENSIONS))}")
    return ext


class SpeechClient:
    def __init__(
        self,
        api_key: str | None = None,
        http: ToolHttp | None = None,
        base_url: str | None = None,
        stt_model: str = "gpt-4o-mini-transcribe",
        tts_model: str = "gpt-4o-mini-tts",
        voice: str = "alloy",
    ):
        self.api_key = api_key
        self.http = http or ToolHttp(timeout=60, max_bytes=30_000_000)
        self.root = (base_url or os.environ.get("OPENAI_BASE_URL") or "https://api.openai.com/v1").rstrip("/")
        self.stt_model, self.tts_model, self.voice = stt_model, tts_model, voice

    def _auth(self) -> dict[str, str]:
        return {"Authorization": f"Bearer {get_key('OPENAI_API_KEY', self.api_key)}"}

    def transcribe(self, audio: bytes, filename: str = "audio.wav", language: str | None = None) -> str:
        if not audio:
            raise ToolExecutionError("the audio is empty")
        if len(audio) > MAX_AUDIO_BYTES:
            raise ToolExecutionError("the audio is bigger than 25 MB")
        ext = extension_for(filename)
        data = {"model": self.stt_model, "response_format": "json"}
        if language:
            data["language"] = language
        out = self.http.json(
            "POST",
            f"{self.root}/audio/transcriptions",
            headers=self._auth(),
            data=data,
            files={"file": (f"audio.{ext}", audio)},
        )
        return str(out.get("text", "")).strip()

    def synthesize(self, text: str, voice: str | None = None, fmt: str = "mp3") -> bytes:
        if not text.strip():
            raise ToolExecutionError("nothing to say")
        chosen = voice or self.voice
        if chosen not in VOICES:
            raise ToolExecutionError(f"unknown voice {chosen}")
        if fmt not in SPEECH_FORMATS:
            raise ToolExecutionError(f"unknown audio format {fmt}")
        resp = self.http.request(
            "POST",
            f"{self.root}/audio/speech",
            headers=self._auth(),
            json={"model": self.tts_model, "input": text[:MAX_SPEECH_CHARS], "voice": chosen, "response_format": fmt},
        )
        if not resp.content:
            raise ToolExecutionError("the speech api returned no audio")
        return resp.content


def spoken_text(text: str, max_chars: int = 700) -> str:
    """turn written text into something that sounds fine read aloud"""
    text = re.sub(r"```.*?```", " (code left out) ", text, flags=re.S)
    text = re.sub(r"`([^`]*)`", r"\1", text)
    text = re.sub(r"!\[[^\]]*\]\([^)]*\)", "", text)
    text = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", text)  # keep the link text, drop the url
    text = re.sub(r"https?://\S+", "a link", text)
    text = re.sub(r"^\s*[-*+]\s+", "", text, flags=re.M)
    text = re.sub(r"^\s*#+\s*", "", text, flags=re.M)
    text = re.sub(r"[*_~]{1,3}", "", text)
    text = re.sub(r"\s+", " ", text).strip()
    if len(text) <= max_chars:
        return text
    cut = text[:max_chars]
    # stop at the last full sentence so the voice does not trail off in the middle of one
    end = max(cut.rfind(". "), cut.rfind("? "), cut.rfind("! "))
    return cut[: end + 1] if end > max_chars // 3 else cut.rsplit(" ", 1)[0] + "."


@dataclass
class VoiceReply:
    transcript: str
    answer: str
    audio: bytes
    audio_format: str
    blocked: bool = False


class VoiceAgent:
    def __init__(
        self,
        llm: BaseChatModel,
        speech: SpeechClient,
        history_factory: Callable[[str], BaseChatMessageHistory] | None = None,
        guard: Guard | None = None,
        window: int = 8,
        audio_format: str = "mp3",
    ):
        self.llm, self.speech = llm, speech
        self.history_factory = history_factory or (lambda sid: SQLiteChatHistory(sid, "voice_history.db"))
        self.guard = guard or Guard()
        self.window, self.audio_format = window, audio_format

    def _say(self, transcript: str, answer: str, blocked: bool = False) -> VoiceReply:
        audio = self.speech.synthesize(spoken_text(answer), fmt=self.audio_format)
        return VoiceReply(transcript, answer, audio, self.audio_format, blocked)

    def turn(
        self, session_id: str, audio: bytes, filename: str = "audio.wav", language: str | None = None
    ) -> VoiceReply:
        transcript = self.speech.transcribe(audio, filename, language)
        if not transcript:
            return self._say("", DIDNT_CATCH)
        return self.reply_to(session_id, transcript)

    def reply_to(self, session_id: str, transcript: str) -> VoiceReply:
        verdict = self.guard.check_input(transcript)
        if not verdict.allowed:
            return self._say(transcript, REFUSAL, blocked=True)
        history = self.history_factory(session_id)
        human = HumanMessage(content=verdict.text)
        past = window_messages(history.messages, self.window)
        raw = str(self.llm.invoke([SystemMessage(content=SYSTEM), *past, human]).content)
        answer = self.guard.check_output(raw).text
        # the history keeps the written answer, only the audio uses the cleaned up version
        history.add_messages([human, AIMessage(content=answer)])
        return self._say(verdict.text, answer)
