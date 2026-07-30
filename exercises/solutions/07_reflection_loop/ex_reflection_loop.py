from typing import TypedDict

from langchain_core.language_models.chat_models import BaseChatModel
from langgraph.graph import END, START, StateGraph


class State(TypedDict):
    task: str
    draft: str
    feedback: str
    rounds: int


def build_reflection_graph(llm: BaseChatModel, max_rounds: int = 3):
    """write -> critique -> (revise -> critique)* -> end, with at most max_rounds revisions."""

    def write(state: State) -> dict:
        reply = llm.invoke([("system", "Write a short answer."), ("human", state["task"])])
        return {"draft": str(reply.content), "rounds": 0, "feedback": ""}

    def critique(state: State) -> dict:
        reply = llm.invoke(
            [
                (
                    "system",
                    "You review drafts. Reply with exactly APPROVED if it is good, otherwise give short feedback.",
                ),
                ("human", f"Task: {state['task']}\n\nDraft:\n{state['draft']}"),
            ]
        )
        return {"feedback": str(reply.content).strip()}

    def revise(state: State) -> dict:
        reply = llm.invoke(
            [
                ("system", "Improve the draft using the feedback. Reply with the new draft only."),
                ("human", f"Task: {state['task']}\n\nDraft:\n{state['draft']}\n\nFeedback:\n{state['feedback']}"),
            ]
        )
        return {"draft": str(reply.content), "rounds": state["rounds"] + 1}

    def route(state: State) -> str:
        if state["feedback"] == "APPROVED" or state["rounds"] >= max_rounds:
            return "done"
        return "revise"

    graph = StateGraph(State)
    graph.add_node("write", write)
    graph.add_node("critique", critique)
    graph.add_node("revise", revise)
    graph.add_edge(START, "write")
    graph.add_edge("write", "critique")
    graph.add_conditional_edges("critique", route, {"revise": "revise", "done": END})
    graph.add_edge("revise", "critique")
    return graph.compile()
