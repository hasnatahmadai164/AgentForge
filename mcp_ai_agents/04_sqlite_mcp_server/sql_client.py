import asyncio
import os
import sys
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

SERVER = Path(__file__).with_name("sql_server.py")


async def demo() -> None:
    params = StdioServerParameters(command=sys.executable, args=[str(SERVER)], env={**os.environ, "SQL_DB": "demo.db"})
    async with stdio_client(params) as (read, write), ClientSession(read, write) as session:
        await session.initialize()
        result = await session.call_tool(
            "run_select", {"sql": "select country, count(*) as n from customers group by country order by n desc"}
        )
        print(result.content[0].text)
        blocked = await session.call_tool("run_select", {"sql": "drop table customers"})
        print("blocked:", blocked.isError, blocked.content[0].text)


if __name__ == "__main__":
    asyncio.run(demo())
