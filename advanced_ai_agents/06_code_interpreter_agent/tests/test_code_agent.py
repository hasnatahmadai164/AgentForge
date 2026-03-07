import pytest
from code_agent import CodeAgent, extract_code
from code_agent_api import app, get_agent
from fastapi.testclient import TestClient

from agentforge.llm.fake import FakeChatModel
from agentforge.tools.code_sandbox import PythonSandbox, check_code


def block(code):
    return f"here you go\n```python\n{code}\n```"


def test_extract_code_prefers_fenced_block():
    assert extract_code(block("print(1)")) == "print(1)"
    assert extract_code("print(2)") == "print(2)"


@pytest.mark.parametrize(
    "code",
    [
        "import os",
        "from subprocess import run",
        "import socket",
        "eval('1+1')",
        "open('/etc/passwd')",
        "().__class__.__bases__",
        "def f(:",
    ],
)
def test_static_check_flags_dangerous_or_broken_code(code):
    assert check_code(code)


def test_static_check_allows_plain_code():
    assert check_code("import math\nprint(math.sqrt(16))\nprint(__name__)") == []


def test_sandbox_runs_and_captures_output():
    res = PythonSandbox().run("print(sum(range(10)))")
    assert res.ok and res.output.strip() == "45"


def test_sandbox_reports_runtime_errors_briefly():
    res = PythonSandbox().run("x = 1 / 0")
    assert not res.ok and "ZeroDivisionError" in res.error


def test_sandbox_blocks_before_running():
    res = PythonSandbox().run("import os\nprint(os.listdir('/'))")
    assert not res.ok and "rejected before running" in res.error


def test_sandbox_kills_infinite_loops():
    res = PythonSandbox(timeout=0.5).run("while True:\n    pass")
    assert not res.ok and (res.timed_out or "exit code" in res.error or res.error)


def test_sandbox_environment_is_empty():
    res = PythonSandbox().run("print(len(__import__('builtins').__dict__) > 0)")
    assert not res.ok  # __import__ is blocked


def test_memory_limit_stops_huge_allocations():
    res = PythonSandbox(memory_mb=64).run("data = bytearray(500 * 1024 * 1024)\nprint(len(data))")
    assert not res.ok


def test_agent_fixes_its_own_bug():
    llm = FakeChatModel.scripted([block("print(1 / 0)"), block("print(sum(range(1, 11)))"), "The sum is 55."])
    out = CodeAgent(llm).run("add the numbers from one to ten")
    assert out["ok"] and out["attempts"] == 2 and out["answer"] == "The sum is 55."
    fix_prompt = str(llm.calls[1][-1].content)
    assert "ZeroDivisionError" in fix_prompt and "print(1 / 0)" in fix_prompt


def test_agent_gives_up_after_max_attempts():
    llm = FakeChatModel.scripted([block("import os")])
    out = CodeAgent(llm, max_attempts=2).run("list the root directory")
    assert not out["ok"] and out["attempts"] == 2 and "could not get a working program" in out["answer"]


def test_api():
    agent = CodeAgent(FakeChatModel.scripted([block("print(6 * 7)"), "It is 42."]))
    app.dependency_overrides[get_agent] = lambda: agent
    client = TestClient(app)
    assert client.post("/code/solve", json={"task": "multiply six and seven"}).json()["answer"] == "It is 42."
    assert client.post("/code/run", json={"code": "print('hi')"}).json()["output"].strip() == "hi"
    assert client.post("/code/run", json={"code": "import os"}).json()["ok"] is False
    app.dependency_overrides.clear()
