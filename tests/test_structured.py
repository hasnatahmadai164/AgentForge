import pytest
from pydantic import BaseModel

from agentforge.llm.fake import FakeChatModel
from agentforge.utils.structured import StructuredOutputError, ask_structured


class Plan(BaseModel):
    steps: list[str]


def test_valid_first_try():
    llm = FakeChatModel.scripted(['{"steps": ["a", "b"]}'])
    assert ask_structured(llm, "sys", "go", Plan).steps == ["a", "b"]
    assert len(llm.calls) == 1


def test_bad_json_is_sent_back_and_fixed():
    llm = FakeChatModel.scripted(["no json here", '```json\n{"steps": ["x"]}\n```'])
    assert ask_structured(llm, "sys", "go", Plan).steps == ["x"]
    retry_prompt = str(llm.calls[1][-1].content)
    assert "did not work" in retry_prompt and "corrected json" in retry_prompt


def test_wrong_shape_is_a_validation_problem():
    llm = FakeChatModel.scripted(['{"steps": "not a list"}', '{"steps": []}'])
    assert ask_structured(llm, "s", "u", Plan).steps == []


def test_custom_check_can_reject_a_valid_answer():
    llm = FakeChatModel.scripted(['{"steps": []}', '{"steps": ["one"]}'])
    out = ask_structured(llm, "s", "u", Plan, check=lambda p: None if p.steps else "need at least one step")
    assert out.steps == ["one"]
    assert "need at least one step" in str(llm.calls[1][-1].content)


def test_gives_up_after_the_retries():
    llm = FakeChatModel.scripted(["nope"])
    with pytest.raises(StructuredOutputError):
        ask_structured(llm, "s", "u", Plan, retries=1)
    assert len(llm.calls) == 2
