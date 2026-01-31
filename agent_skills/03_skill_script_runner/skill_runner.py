import os
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path

from langchain_core.tools import BaseTool, tool

from agentforge.errors import ToolExecutionError

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "01_skill_loader"))
from skill_loader import SkillError, SkillRegistry

MAX_OUTPUT = 20_000


@dataclass
class RunResult:
    exit_code: int
    stdout: str
    stderr: str
    timed_out: bool = False

    @property
    def ok(self) -> bool:
        return self.exit_code == 0 and not self.timed_out


def _limits(cpu_seconds: int, memory_mb: int):
    def apply() -> None:
        import resource

        resource.setrlimit(resource.RLIMIT_CPU, (cpu_seconds, cpu_seconds))
        resource.setrlimit(resource.RLIMIT_AS, (memory_mb * 1024 * 1024, memory_mb * 1024 * 1024))
        resource.setrlimit(resource.RLIMIT_NPROC, (64, 64))

    return apply


class ScriptRunner:
    """runs only python files that live in a skill's scripts folder, in a throwaway working directory"""

    def __init__(self, registry: SkillRegistry, timeout: float = 10.0, memory_mb: int = 512):
        self.registry = registry
        self.timeout = timeout
        self.memory_mb = memory_mb

    def resolve(self, skill_name: str, script: str) -> Path:
        skill = self.registry.get(skill_name)
        allowed = {p.name: p for p in skill.scripts if p.suffix == ".py"}
        # lookup by bare name only, so there is no path to traverse
        if script not in allowed:
            raise ToolExecutionError(f"{skill_name} has no script named {script}. Available: {sorted(allowed)}")
        return allowed[script]

    def run(self, skill_name: str, script: str, args: list[str] | None = None, stdin: str = "") -> RunResult:
        path = self.resolve(skill_name, script)
        env = {"PATH": "/usr/bin:/bin", "PYTHONIOENCODING": "utf-8", "PYTHONDONTWRITEBYTECODE": "1"}
        preexec = _limits(int(self.timeout) + 1, self.memory_mb) if os.name == "posix" else None
        with tempfile.TemporaryDirectory() as workdir:
            try:
                proc = subprocess.run(
                    [sys.executable, "-I", str(path), *(args or [])],
                    input=stdin,
                    capture_output=True,
                    text=True,
                    timeout=self.timeout,
                    cwd=workdir,
                    env=env,
                    preexec_fn=preexec,
                )
            except subprocess.TimeoutExpired as exc:
                out = exc.stdout.decode() if isinstance(exc.stdout, bytes) else (exc.stdout or "")
                return RunResult(-1, out[:MAX_OUTPUT], f"timed out after {self.timeout}s", timed_out=True)
        return RunResult(proc.returncode, proc.stdout[:MAX_OUTPUT], proc.stderr[:MAX_OUTPUT])


def make_script_tool(runner: ScriptRunner) -> BaseTool:
    @tool
    def run_skill_script(skill: str, script: str, stdin: str = "") -> str:
        """Run a script that belongs to a skill, passing text on standard input, and return its output."""
        try:
            result = runner.run(skill, script, stdin=stdin)
        except (SkillError, ToolExecutionError) as exc:
            return f"error: {exc}"
        if result.ok:
            return result.stdout
        return f"script failed (exit {result.exit_code}): {result.stderr or result.stdout}"

    return run_skill_script
