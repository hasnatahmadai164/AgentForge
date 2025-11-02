from langchain_core.messages import AIMessage

from agentforge.graph import build_react_graph, run_react
from agentforge.llm.fake import FakeChatModel
from agentforge.tools.math_tools import calculator


def test_react_loop_calls_tool_then_answers():
    call = AIMessage(content="", tool_calls=[{"name": "calculator", "args": {"expression": "6*7"}, "id": "c1"}])
    llm = FakeChatModel.scripted([call, "The answer is 42"])
    graph = build_react_graph(llm, [calculator])
    assert run_react(graph, "what is 6*7?") == "The answer is 42"
    # second model call must have seen the tool result
    tool_msgs = [m for m in llm.calls[1] if m.type == "tool"]
    assert tool_msgs and tool_msgs[0].content == "42"


def test_graph_without_tools_answers_directly():
    graph = build_react_graph(FakeChatModel.scripted(["hi there"]), [])
    assert run_react(graph, "hello") == "hi there"
