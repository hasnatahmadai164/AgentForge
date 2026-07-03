from functools import lru_cache

from data_analyst import MAX_CSV_BYTES, DataAnalyst
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field

from agentforge.api import create_app
from agentforge.api.deps import get_llm
from agentforge.config import get_settings
from agentforge.errors import ToolExecutionError

router = APIRouter(prefix="/analyst", tags=["data-analyst"])


class AskIn(BaseModel):
    question: str = Field(min_length=3, max_length=1000)


@lru_cache
def get_analyst() -> DataAnalyst:
    return DataAnalyst(get_llm())


@router.put("/datasets/{name}")
async def upload(name: str, request: Request, analyst: DataAnalyst = Depends(get_analyst)) -> dict[str, object]:
    """send the csv as the raw request body"""
    body = await request.body()
    try:
        return analyst.add_dataset(name, body.decode("utf-8-sig"))
    except (ToolExecutionError, UnicodeDecodeError) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.delete("/datasets/{name}", status_code=204)
def remove(name: str, analyst: DataAnalyst = Depends(get_analyst)) -> None:
    if not analyst.remove_dataset(name):
        raise HTTPException(status_code=404, detail="no such dataset")


@router.get("/schema")
def schema(analyst: DataAnalyst = Depends(get_analyst)) -> dict[str, str]:
    return {"schema": analyst.schema()}


@router.post("/ask")
def ask(body: AskIn, analyst: DataAnalyst = Depends(get_analyst)) -> dict[str, object]:
    try:
        return vars(analyst.ask(body.question))
    except ToolExecutionError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


app = create_app(
    "Data Analyst App",
    [router],
    settings=get_settings().model_copy(update={"max_request_bytes": MAX_CSV_BYTES + 100_000}),
)
