from pathlib import Path

from fastapi import APIRouter, Depends
from langchain_core.language_models.chat_models import BaseChatModel
from skill_eval import choose_with_keywords, choose_with_llm, evaluate_triggers, load_cases
from skill_loader import SkillRegistry

from agentforge.api import create_app
from agentforge.api.deps import get_llm

router = APIRouter(prefix="/trigger-eval", tags=["skill-eval"])
CASES = Path(__file__).with_name("trigger_cases.jsonl")


@router.get("/baseline")
def baseline() -> dict:
    registry = SkillRegistry.discover()
    report = evaluate_triggers(choose_with_keywords(registry), load_cases(CASES))
    return {"accuracy": report.accuracy, "per_skill": report.per_skill, "mistakes": report.mistakes}


@router.get("/model")
def model(llm: BaseChatModel = Depends(get_llm)) -> dict:
    registry = SkillRegistry.discover()
    report = evaluate_triggers(choose_with_llm(llm, registry), load_cases(CASES))
    return {"accuracy": report.accuracy, "per_skill": report.per_skill, "mistakes": report.mistakes}


app = create_app("Skill Trigger Evaluation", [router])
