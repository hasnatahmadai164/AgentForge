import asyncio
import os

from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client


async def demo(url: str = "http://localhost:8000/mcp") -> None:
    headers = {"x-api-key": os.environ.get("MCP_API_KEY", "")}
    async with (
        streamablehttp_client(url, headers=headers) as (read, write, _),
        ClientSession(read, write) as session,
    ):
        await session.initialize()
        print([t.name for t in (await session.list_tools()).tools])
        result = await session.call_tool("slugify", {"text": "Hello MCP World"})
        print(result.content[0].text)


if __name__ == "__main__":
    asyncio.run(demo())
