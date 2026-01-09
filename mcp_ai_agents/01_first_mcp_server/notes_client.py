import asyncio
import os
import sys
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

SERVER = Path(__file__).with_name("notes_server.py")


async def demo(notes_file: str = "demo_notes.json") -> None:
    params = StdioServerParameters(
        command=sys.executable,
        args=[str(SERVER)],
        env={**os.environ, "NOTES_FILE": notes_file},
    )
    async with stdio_client(params) as (read, write), ClientSession(read, write) as session:
        await session.initialize()
        tools = await session.list_tools()
        print("tools:", [t.name for t in tools.tools])
        saved = await session.call_tool("add_note", {"title": "mcp", "body": "servers expose tools over a protocol"})
        print("saved:", saved.content[0].text)
        found = await session.call_tool("search_notes", {"query": "protocol"})
        print("found:", found.content[0].text)


if __name__ == "__main__":
    asyncio.run(demo())
