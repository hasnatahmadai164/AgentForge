from pathlib import Path

from langchain_core.tools import BaseTool, tool

from agentforge.errors import ToolExecutionError


class Sandbox:
    """every path is resolved against one root, anything that escapes it is refused"""

    def __init__(self, root: str | Path, max_bytes: int = 200_000):
        self.root = Path(root).resolve()
        self.max_bytes = max_bytes
        self.root.mkdir(parents=True, exist_ok=True)

    def resolve(self, relative: str) -> Path:
        target = (self.root / relative).resolve()
        if target != self.root and self.root not in target.parents:
            raise ToolExecutionError("path escapes the sandbox")
        return target

    def read(self, relative: str) -> str:
        path = self.resolve(relative)
        if not path.is_file():
            raise ToolExecutionError(f"no such file: {relative}")
        if path.stat().st_size > self.max_bytes:
            raise ToolExecutionError("file too large")
        return path.read_text(encoding="utf-8")

    def write(self, relative: str, content: str) -> int:
        if len(content.encode()) > self.max_bytes:
            raise ToolExecutionError("content too large")
        path = self.resolve(relative)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
        return len(content)

    def listing(self, relative: str = ".") -> list[str]:
        base = self.resolve(relative)
        if not base.is_dir():
            raise ToolExecutionError(f"not a directory: {relative}")
        return sorted(str(p.relative_to(self.root)) for p in base.rglob("*") if p.is_file())


def make_file_tools(sandbox: Sandbox, writable: bool = False) -> list[BaseTool]:
    @tool
    def list_files(directory: str = ".") -> str:
        """List files under a directory of the workspace."""
        try:
            return "\n".join(sandbox.listing(directory)) or "(empty)"
        except ToolExecutionError as exc:
            return f"error: {exc}"

    @tool
    def read_file(path: str) -> str:
        """Read a text file from the workspace."""
        try:
            return sandbox.read(path)
        except ToolExecutionError as exc:
            return f"error: {exc}"

    tools: list[BaseTool] = [list_files, read_file]

    if writable:

        @tool
        def write_file(path: str, content: str) -> str:
            """Write a text file into the workspace."""
            try:
                return f"wrote {sandbox.write(path, content)} characters to {path}"
            except ToolExecutionError as exc:
                return f"error: {exc}"

        tools.append(write_file)
    return tools
