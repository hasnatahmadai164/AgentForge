from pydantic import BaseModel, Field


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=8000)
    session_id: str | None = None


class ChatResponse(BaseModel):
    answer: str
    session_id: str | None = None


class ErrorBody(BaseModel):
    error: str
    detail: str | list[str] | None = None
    request_id: str | None = None


class Health(BaseModel):
    status: str
    provider: str | None = None
    version: str | None = None
