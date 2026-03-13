from pathlib import Path

from agent_eval import TrajectoryCase, check_case, is_subsequence, load_cases, run_cases, trajectory_from_messages
from agent_eval_api import app
from fastapi.testclient import TestClient
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage

from agentforge.api.deps import get_llm
from agentforge.llm.fake import FakeChatModel

CASES = Path(__file__).resolve().parents[1] / "cases.jsonl"


def msgs(*tools, answer="done"):
    out = [HumanMessage(content="q")]
    for i, name in enumerate(tools):
        out.append(AIMessage(content="", tool_calls=[{"name": name, "args": {"x": i}, "id": f"t{i}"}]))
        out.append(ToolMessage(content="ok", tool_call_id=f"t{i}"))
    out.append(AIMessage(content=answer))
    return out


def test_trajectory_extraction():
    t = trajectory_from_messages(msgs("search", "calculator", answer="42"))
    assert t.tools_used == ["search", "calculator"] and t.answer == "42" and t.model_calls == 3


def test_subsequence_allows_extra_calls_but_not_wrong_order():
    assert is_subsequence(["a", "c"], ["a", "b", "c"])
    assert not is_subsequence(["c", "a"], ["a", "b", "c"])
    assert is_subsequence([], [])


def test_each_check_can_fail_independently():
    case = TrajectoryCase(
        id="x",
        question="q",
        expected_tools=["calculator"],
        forbidden_tools=["delete"],
        answer_contains=["42"],
        max_model_calls=2,
    )
    good = {c.name: c.passed for c in check_case(case, trajectory_from_messages(msgs("calculator", answer="it is 42")))}
    assert all(good.values())
    bad = {
        c.name: c.passed for c in check_case(case, trajectory_from_messages(msgs("delete", "delete", answer="no idea")))
    }
    assert bad == {"expected_tools": False, "forbidden_tools": False, "answer_contains": False, "efficiency": False}


def test_run_cases_counts_failures_and_crashes():
    cases = [
        TrajectoryCase(id="ok", question="a", expected_tools=["calculator"]),
        TrajectoryCase(id="wrong", question="b", expected_tools=["calculator"]),
        TrajectoryCase(id="crash", question="c"),
    ]

    def agent(q):
        if q == "c":
            raise RuntimeError("agent exploded")
        return msgs("calculator") if q == "a" else msgs()

    report = run_cases(agent, cases)
    summary = report.summary(cases)
    assert summary["cases"] == 3 and summary["failed"] == ["wrong", "crash"]
    assert report.results[2].error.startswith("RuntimeError")
    assert summary["tool_recall"] == 0.5


def test_bundled_cases_load():
    cases = load_cases(CASES)
    assert {c.id for c in cases} == {"math", "convert", "chat"}


def test_api_runs_the_bundled_cases_against_a_scripted_model():
    calc = AIMessage(content="", tool_calls=[{"name": "calculator", "args": {"expression": "240*0.15"}, "id": "c"}])
    wc = AIMessage(content="", tool_calls=[{"name": "word_count", "args": {"text": "the quick brown fox"}, "id": "w"}])

    def responder(messages):
        question = str(messages[1].content)
        tool_done = any(m.type == "tool" for m in messages)
        if "15%" in question:
            return "It is 36." if tool_done else calc
        if "words" in question:
            return "There are 4 words." if tool_done else wc
        return "Hello"

    app.dependency_overrides[get_llm] = lambda: FakeChatModel(responder=responder)
    body = TestClient(app).post("/agent-eval/run").json()
    assert body["summary"]["pass_rate"] == 1.0 and body["summary"]["failed"] == []
    app.dependency_overrides.clear()
