import re
from typing import Any, TypedDict

from langchain_core.language_models.chat_models import BaseChatModel
from langgraph.graph import END, START, StateGraph

from agentforge.tools.code_sandbox import PythonSandbox, RunResult

WRITE = """[code] Write a python 3 program that solves the task. Rules:
- print the final answer with print()
- standard library only, no file or network access
- reply with one fenced python code block and nothing else

Task: {task}"""

FIX = """[fix] Your program failed. Read the error, fix it and reply with the corrected full program in one fenced python block.

Task: {task}

Program:
```python
{code}
```

Error:
{error}"""

EXPLAIN = """[explain] Answer the user's task in one or two sentences using the program output. Do not invent numbers.

Task: {task}
Program output:
{output}"""

_fence = re.compile(r"```(?:python)?\s*\n(.*?)```", re.DOTALL)


def extract_code(text: str) -> str:
    match = _fence.search(text)
    return (match.group(1) if match else text).strip()


class State(TypedDict, total=False):
    task: str
    code: str
    result: RunResult
    attempts: int
    answer: str


class CodeAgent:
    def __init__(self, llm: BaseChatModel, sandbox: PythonSandbox | None = None, max_attempts: int = 3):
        self.llm = llm
        self.sandbox = sandbox or PythonSandbox()
        self.max_attempts = max_attempts
        self.graph = self._build()

    def write(self, state: State) -> State:
        if state.get("result") and not state["result"].ok:
            prompt = FIX.format(task=state["task"], code=state["code"], error=state["result"].error)
        else:
            prompt = WRITE.format(task=state["task"])
        return {"code": extract_code(str(self.llm.invoke(prompt).content)), "attempts": state.get("attempts", 0) + 1}

    def execute(self, state: State) -> State:
        return {"result": self.sandbox.run(state["code"])}

    def after_run(self, state: State) -> str:
        if state["result"].ok or state["attempts"] >= self.max_attempts:
            return "explain"
        return "write"

    def explain(self, state: State) -> State:
        res = state["result"]
        if not res.ok:
            return {
                "answer": f"I could not get a working program after {state['attempts']} attempts. Last error: {res.error}"
            }
        return {"answer": str(self.llm.invoke(EXPLAIN.format(task=state["task"], output=res.output)).content).strip()}

    def _build(self):
        g = StateGraph(State)
        g.add_node("write", self.write)
        g.add_node("execute", self.execute)
        g.add_node("explain", self.explain)
        g.add_edge(START, "write")
        g.add_edge("write", "execute")
        g.add_conditional_edges("execute", self.after_run, {"write": "write", "explain": "explain"})
        g.add_edge("explain", END)
        return g.compile()

    def run(self, task: str) -> dict[str, Any]:
        out = self.graph.invoke({"task": task})
        res = out["result"]
        return {
            "answer": out["answer"],
            "code": out["code"],
            "output": res.output,
            "ok": res.ok,
            "attempts": out["attempts"],
        }
