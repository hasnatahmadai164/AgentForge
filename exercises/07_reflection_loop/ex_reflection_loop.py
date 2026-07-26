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
        # TODO: ask the model to review the draft. It must answer APPROVED or give feedback.
        raise NotImplementedError

    def revise(state: State) -> dict:
        # TODO: ask the model for an improved draft using the feedback, and add 1 to rounds
        raise NotImplementedError

    def route(state: State) -> str:
        # TODO: return "revise" or "done"
        raise NotImplementedError

    graph = StateGraph(State)
    graph.add_node("write", write)
    graph.add_node("critique", critique)
    graph.add_node("revise", revise)
    graph.add_edge(START, "write")
    graph.add_edge("write", "critique")
    graph.add_conditional_edges("critique", route, {"revise": "revise", "done": END})
    graph.add_edge("revise", "critique")
    return graph.compile()
