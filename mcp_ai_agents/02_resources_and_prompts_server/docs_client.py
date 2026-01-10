import asyncio
import sys
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

SERVER = Path(__file__).with_name("docs_server.py")


async def demo() -> None:
    params = StdioServerParameters(command=sys.executable, args=[str(SERVER)])
    async with stdio_client(params) as (read, write), ClientSession(read, write) as session:
        await session.initialize()
        templates = await session.list_resource_templates()
        print("resource templates:", [t.uriTemplate for t in templates.templates])
        index = await session.read_resource("docs://index")
        print("docs:", index.contents[0].text.split())
        prompts = await session.list_prompts()
        print("prompts:", [p.name for p in prompts.prompts])
        prompt = await session.get_prompt("summarize_doc", {"name": "python_notes"})
        print(prompt.messages[0].content.text[:120])


if __name__ == "__main__":
    asyncio.run(demo())
