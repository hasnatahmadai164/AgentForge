import sys
from pathlib import Path
from typing import Any

from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import HumanMessage
from langchain_mcp_adapters.client import MultiServerMCPClient

from agentforge.graph import build_react_graph

NOTES_SERVER = Path(__file__).resolve().parents[1] / "01_first_mcp_server" / "notes_server.py"

SYSTEM = (
    "You manage the user's notes through tools. Save, search and delete notes when asked. "
    "Never claim you saved something unless a tool confirmed it."
)


def stdio_server(script: Path, env: dict[str, str] | None = None) -> dict[str, Any]:
    spec: dict[str, Any] = {"command": sys.executable, "args": [str(script)], "transport": "stdio"}
    if env:
        spec["env"] = env
    return spec


class McpAgent:
    """an agent whose tools are whatever the connected mcp servers expose"""

    def __init__(self, llm: BaseChatModel, servers: dict[str, dict[str, Any]], system: str = SYSTEM):
        self.llm = llm
        self.system = system
        self.client = MultiServerMCPClient(servers)

    async def tool_names(self) -> list[str]:
        return [t.name for t in await self.client.get_tools()]

    async def ask(self, question: str) -> str:
        tools = await self.client.get_tools()
        graph = build_react_graph(self.llm, tools, self.system)
        result = await graph.ainvoke({"messages": [HumanMessage(content=question)]}, {"recursion_limit": 12})
        return str(result["messages"][-1].content)
