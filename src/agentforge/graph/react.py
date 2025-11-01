from collections.abc import Sequence
from typing import Any

from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import HumanMessage, SystemMessage
from langchain_core.tools import BaseTool
from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.graph import END, START, MessagesState, StateGraph
from langgraph.prebuilt import ToolNode, tools_condition


def build_react_graph(
    llm: BaseChatModel,
    tools: Sequence[BaseTool],
    system_prompt: str = "You are a helpful assistant.",
    checkpointer: BaseCheckpointSaver | None = None,
) -> Any:
    """plain tool calling loop: model -> tools -> model until no more tool calls"""
    model = llm.bind_tools(list(tools)) if tools else llm

    def call_model(state: MessagesState) -> dict[str, Any]:
        messages = [SystemMessage(content=system_prompt), *state["messages"]]
        return {"messages": [model.invoke(messages)]}

    graph = StateGraph(MessagesState)
    graph.add_node("agent", call_model)
    graph.add_edge(START, "agent")
    if tools:
        graph.add_node("tools", ToolNode(list(tools)))
        graph.add_conditional_edges("agent", tools_condition)
        graph.add_edge("tools", "agent")
    else:
        graph.add_edge("agent", END)
    return graph.compile(checkpointer=checkpointer)


def final_text(result: dict[str, Any]) -> str:
    return str(result["messages"][-1].content)


def run_react(
    graph: Any,
    question: str,
    thread_id: str | None = None,
    recursion_limit: int = 12,
) -> str:
    config: dict[str, Any] = {"recursion_limit": recursion_limit}
    if thread_id:
        config["configurable"] = {"thread_id": thread_id}
    result = graph.invoke({"messages": [HumanMessage(content=question)]}, config)
    return final_text(result)
