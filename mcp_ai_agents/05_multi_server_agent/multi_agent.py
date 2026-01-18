import fnmatch
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import HumanMessage
from langchain_core.tools import BaseTool
from langchain_mcp_adapters.client import MultiServerMCPClient

from agentforge.graph import build_react_graph

ROOT = Path(__file__).resolve().parents[1]
NOTES_SERVER = ROOT / "01_first_mcp_server" / "notes_server.py"
SQL_SERVER = ROOT / "04_sqlite_mcp_server" / "sql_server.py"

# least privilege: each role only sees the tools it needs
ROLE_SCOPES: dict[str, list[str]] = {
    "reader": ["notes__list_notes", "notes__search_notes", "sql__*"],
    "editor": ["notes__*", "sql__get_schema", "sql__run_select"],
    "admin": ["*"],
}

SYSTEM = "You can use tools from several servers. Tool names are prefixed with the server name. Prefer the smallest set of calls."


@dataclass
class ServerSpec:
    name: str
    script: Path
    env: dict[str, str] = field(default_factory=dict)

    def connection(self) -> dict[str, Any]:
        spec: dict[str, Any] = {"command": sys.executable, "args": [str(self.script)], "transport": "stdio"}
        if self.env:
            spec["env"] = self.env
        return spec


def prefix_tool(tool: BaseTool, server: str) -> BaseTool:
    # two servers can both expose "search", so qualify the name the model sees
    return tool.model_copy(update={"name": f"{server}__{tool.name}"})


def in_scope(name: str, patterns: list[str]) -> bool:
    return any(fnmatch.fnmatch(name, p) for p in patterns)


class MultiServerAgent:
    def __init__(self, llm: BaseChatModel, specs: list[ServerSpec]):
        self.llm = llm
        self.specs = specs
        self.client = MultiServerMCPClient({s.name: s.connection() for s in specs})

    async def tools_for(self, role: str) -> list[BaseTool]:
        if role not in ROLE_SCOPES:
            raise PermissionError(f"unknown role: {role}")
        allowed = ROLE_SCOPES[role]
        tools: list[BaseTool] = []
        for spec in self.specs:
            for tool in await self.client.get_tools(server_name=spec.name):
                prefixed = prefix_tool(tool, spec.name)
                if in_scope(prefixed.name, allowed):
                    tools.append(prefixed)
        return tools

    async def ask(self, question: str, role: str = "reader") -> str:
        tools = await self.tools_for(role)
        graph = build_react_graph(self.llm, tools, SYSTEM)
        result = await graph.ainvoke({"messages": [HumanMessage(content=question)]}, {"recursion_limit": 14})
        return str(result["messages"][-1].content)
