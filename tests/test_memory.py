from langchain_core.messages import AIMessage, HumanMessage, SystemMessage

from agentforge.llm.fake import FakeChatModel
from agentforge.memory import SQLiteChatHistory, SummaryMemory, window_messages


def test_history_persists_between_instances(tmp_path):
    db = tmp_path / "h.db"
    SQLiteChatHistory("s1", db).add_messages([HumanMessage(content="hi"), AIMessage(content="hello")])
    again = SQLiteChatHistory("s1", db)
    assert [m.content for m in again.messages] == ["hi", "hello"]
    assert SQLiteChatHistory("other", db).messages == []


def test_history_clear(tmp_path):
    h = SQLiteChatHistory("s", tmp_path / "h.db")
    h.add_messages([HumanMessage(content="x")])
    h.clear()
    assert h.messages == []


def test_window_keeps_system_and_starts_on_human():
    msgs = [SystemMessage(content="sys")]
    for i in range(6):
        msgs += [HumanMessage(content=f"q{i}"), AIMessage(content=f"a{i}")]
    out = window_messages(msgs, keep_last=4)
    assert out[0].type == "system"
    assert out[1].type == "human"
    assert out[-1].content == "a5"
    assert len(out) <= 5


def test_summary_memory_compresses():
    llm = FakeChatModel.scripted(["short summary"])
    mem = SummaryMemory(llm, keep_last=2)
    for i in range(6):
        mem.add(HumanMessage(content=f"m{i}"))
    assert mem.summary == "short summary"
    assert len(mem.recent) <= 4
    assert mem.context()[0].content.startswith("Conversation so far")
