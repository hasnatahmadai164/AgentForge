from chat_memory import MemoryChat
from chat_memory_api import app, get_chat
from fastapi.testclient import TestClient

from agentforge.llm.fake import FakeChatModel


def seen_text(llm, call=-1):
    return " ".join(str(m.content) for m in llm.calls[call])


def test_second_turn_sees_first(tmp_path):
    llm = FakeChatModel.scripted(["nice to meet you", "your name is sam"])
    chat = MemoryChat(llm, str(tmp_path / "c.db"))
    chat.ask("s1", "my name is sam")
    chat.ask("s1", "what is my name?")
    assert "my name is sam" in seen_text(llm)


def test_sessions_are_isolated(tmp_path):
    llm = FakeChatModel.scripted(["ok"])
    chat = MemoryChat(llm, str(tmp_path / "c.db"))
    chat.ask("a", "secret handshake")
    chat.ask("b", "hello")
    assert "secret handshake" not in seen_text(llm)


def test_history_survives_new_instance(tmp_path):
    db = str(tmp_path / "c.db")
    MemoryChat(FakeChatModel.scripted(["hi"]), db).ask("s", "first")
    assert len(MemoryChat(FakeChatModel.scripted(["x"]), db).history("s")) == 2


def test_window_limits_prompt_size(tmp_path):
    llm = FakeChatModel.scripted(["ok"])
    chat = MemoryChat(llm, str(tmp_path / "c.db"), keep_last=2)
    for i in range(6):
        chat.ask("s", f"message number {i}")
    prompt = seen_text(llm)
    assert "message number 5" in prompt
    assert "message number 0" not in prompt
    assert len(chat.history("s")) == 12  # nothing is lost from storage


def test_api_flow(tmp_path):
    chat = MemoryChat(FakeChatModel.scripted(["hello back"]), str(tmp_path / "c.db"))
    app.dependency_overrides[get_chat] = lambda: chat
    client = TestClient(app)
    assert client.post("/chat/u1", json={"message": "hello"}).json()["answer"] == "hello back"
    roles = [m["role"] for m in client.get("/chat/u1/history").json()]
    assert roles == ["human", "ai"]
    assert client.delete("/chat/u1").status_code == 204
    assert client.get("/chat/u1/history").json() == []
    app.dependency_overrides.clear()
