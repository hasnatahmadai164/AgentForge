"""Turn any retriever into a tool, so an agent can decide when to look things up."""

from langchain_core.retrievers import BaseRetriever
from langchain_core.tools import BaseTool, tool

from agentforge.rag.citations import format_context


def retriever_tool(retriever: BaseRetriever, name: str, description: str, k: int = 4) -> BaseTool:
    @tool(name, description=description)
    def search(query: str) -> str:
        docs = retriever.invoke(query)[:k]
        return format_context(docs) if docs else "nothing relevant found in the knowledge base"

    return search
