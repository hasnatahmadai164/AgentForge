"""Run model written python in a restricted subprocess."""

import ast
import os
import subprocess
import sys
import tempfile
from dataclasses import dataclass

from langchain_core.tools import BaseTool, tool

BLOCKED_MODULES = {
    "os",
    "sys",
    "subprocess",
    "socket",
    "shutil",
    "ctypes",
    "multiprocessing",
    "importlib",
    "pathlib",
    "requests",
    "urllib",
    "http",
}
BLOCKED_CALLS = {"eval", "exec", "compile", "open", "__import__", "input", "breakpoint"}
MAX_OUTPUT = 8000


def check_code(code: str) -> list[str]:
    """static screen before running. it catches honest mistakes, it is not a security boundary"""
    try:
        tree = ast.parse(code)
    except SyntaxError as exc:
        return [f"syntax error on line {exc.lineno}: {exc.msg}"]
    problems = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            names = [a.name.split(".")[0] for a in node.names]
        elif isinstance(node, ast.ImportFrom):
            names = [(node.module or "").split(".")[0]]
        else:
            names = []
        problems += [f"import of '{n}' is not allowed" for n in names if n in BLOCKED_MODULES]
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in BLOCKED_CALLS:
            problems.append(f"call to {node.func.id}() is not allowed")
        if (
            isinstance(node, ast.Attribute)
            and node.attr.startswith("__")
            and node.attr.endswith("__")
            and node.attr not in {"__name__", "__init__"}
        ):
            problems.append(f"dunder attribute {node.attr} is not allowed")
    return problems


@dataclass
class RunResult:
    ok: bool
    output: str
    error: str = ""
    timed_out: bool = False


class PythonSandbox:
    """subprocess with limits. for untrusted users run this inside a container or a microvm as well"""

    def __init__(self, timeout: float = 5.0, memory_mb: int = 256):
        self.timeout = timeout
        self.memory_mb = memory_mb

    def _limits(self) -> None:
        import resource

        mem = self.memory_mb * 1024 * 1024
        resource.setrlimit(resource.RLIMIT_AS, (mem, mem))
        resource.setrlimit(resource.RLIMIT_CPU, (int(self.timeout) + 1, int(self.timeout) + 1))
        resource.setrlimit(resource.RLIMIT_FSIZE, (1_000_000, 1_000_000))
        resource.setrlimit(resource.RLIMIT_NPROC, (32, 32))

    def run(self, code: str) -> RunResult:
        problems = check_code(code)
        if problems:
            return RunResult(False, "", "rejected before running: " + "; ".join(problems))
        with tempfile.TemporaryDirectory() as cwd:
            try:
                proc = subprocess.run(
                    [sys.executable, "-I", "-c", code],
                    capture_output=True,
                    text=True,
                    timeout=self.timeout,
                    cwd=cwd,
                    env={"PATH": "/usr/bin:/bin"},
                    preexec_fn=self._limits if os.name == "posix" else None,
                )
            except subprocess.TimeoutExpired:
                return RunResult(False, "", f"timed out after {self.timeout}s", timed_out=True)
        if proc.returncode != 0:
            last_lines = "\n".join(proc.stderr.strip().splitlines()[-6:])
            return RunResult(False, proc.stdout[:MAX_OUTPUT], last_lines or f"exit code {proc.returncode}")
        return RunResult(True, proc.stdout[:MAX_OUTPUT])


def make_python_tool(sandbox: PythonSandbox | None = None) -> BaseTool:
    box = sandbox or PythonSandbox()

    @tool
    def run_python(code: str) -> str:
        """Run a short python 3 program and return what it prints. Standard library only, no files or network.
        Print the answer with print()."""
        result = box.run(code)
        if result.ok:
            return result.output or "(the program printed nothing)"
        return f"error: {result.error}\n{result.output}".strip()

    return run_python
