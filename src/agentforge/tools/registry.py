from collections.abc import Iterable

from langchain_core.tools import BaseTool

from agentforge.errors import ToolExecutionError


class ToolRegistry:
    def __init__(self, tools: Iterable[BaseTool] = ()):
        self._tools: dict[str, BaseTool] = {}
        for t in tools:
            self.register(t)

    def register(self, tool: BaseTool) -> None:
        if tool.name in self._tools:
            raise ToolExecutionError(f"tool already registered: {tool.name}")
        self._tools[tool.name] = tool

    def get(self, name: str) -> BaseTool:
        try:
            return self._tools[name]
        except KeyError:
            raise ToolExecutionError(f"unknown tool: {name}") from None

    def all(self) -> list[BaseTool]:
        return list(self._tools.values())

    def names(self) -> list[str]:
        return sorted(self._tools)

    def subset(self, names: Iterable[str]) -> "ToolRegistry":
        return ToolRegistry(self.get(n) for n in names)

    def describe(self) -> str:
        return "\n".join(f"- {t.name}: {t.description.splitlines()[0]}" for t in self.all())
