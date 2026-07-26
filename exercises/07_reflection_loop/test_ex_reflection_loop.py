from ex_reflection_loop import build_reflection_graph

from agentforge.llm.fake import FakeChatModel


def run(replies, max_rounds=3):
    llm = FakeChatModel.scripted(replies)
    result = build_reflection_graph(llm, max_rounds).invoke(
        {"task": "explain RAG", "draft": "", "feedback": "", "rounds": 0}
    )
    return result, llm


def test_approved_on_the_first_review():
    result, llm = run(["first draft", "APPROVED"])
    assert result["draft"] == "first draft" and result["rounds"] == 0
    assert len(llm.calls) == 2


def test_one_revision():
    result, llm = run(["first draft", "too vague", "better draft", "APPROVED"])
    assert result["draft"] == "better draft" and result["rounds"] == 1
    assert len(llm.calls) == 4


def test_feedback_reaches_the_reviser():
    _, llm = run(["first draft", "add an example", "better draft", "APPROVED"])
    revise_prompt = str(llm.calls[2])
    assert "add an example" in revise_prompt and "first draft" in revise_prompt


def test_stops_at_the_round_limit_even_if_never_approved():
    result, llm = run(["d0", "no", "d1", "no", "d2", "no", "d3", "no"], max_rounds=2)
    assert result["rounds"] == 2 and result["draft"] == "d2"
    # write + critique, then two revise+critique pairs
    assert len(llm.calls) == 6


def test_zero_rounds_means_no_revision():
    result, llm = run(["d0", "needs work"], max_rounds=0)
    assert result["draft"] == "d0" and len(llm.calls) == 2
