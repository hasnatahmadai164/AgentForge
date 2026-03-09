import os
from functools import lru_cache

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sql_analyst import SqlAnalyst, create_demo_db

from agentforge.api import create_app
from agentforge.api.deps import get_llm

router = APIRouter(prefix="/analyst", tags=["sql-analyst"])


class Question(BaseModel):
    question: str = Field(min_length=5, max_length=1000)


@lru_cache
def get_analyst() -> SqlAnalyst:
    db = create_demo_db(os.environ.get("ANALYST_DB", "analyst_demo.db"))
    return SqlAnalyst(get_llm(), db)


@router.post("/ask")
def ask(body: Question, analyst: SqlAnalyst = Depends(get_analyst)) -> dict:
    return analyst.ask(body.question)


@router.get("/schema")
def schema(analyst: SqlAnalyst = Depends(get_analyst)) -> dict[str, str]:
    from agentforge.tools.sql import describe_schema

    return {"schema": describe_schema(analyst.db_path)}


app = create_app("SQL Analyst Agent", [router])
