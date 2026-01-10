import os
from pathlib import Path

from mcp.server.fastmcp import FastMCP

DEFAULT_DIR = Path(__file__).resolve().parents[2] / "data" / "sample_docs"


class DocLibrary:
    def __init__(self, root: str | Path):
        self.root = Path(root).resolve()

    def names(self) -> list[str]:
        return sorted(p.stem for p in self.root.glob("*.md"))

    def read(self, name: str) -> str:
        # names come from the client, so never let them walk out of the folder
        path = (self.root / f"{name}.md").resolve()
        if self.root not in path.parents or not path.is_file():
            raise FileNotFoundError(f"unknown doc: {name}")
        return path.read_text(encoding="utf-8")

    def search(self, query: str, limit: int = 5) -> list[dict[str, str]]:
        q = query.lower()
        hits = []
        for name in self.names():
            for line in self.read(name).splitlines():
                if q in line.lower():
                    hits.append({"doc": name, "line": line.strip()})
                    if len(hits) >= limit:
                        return hits
        return hits


def build_server(library: DocLibrary) -> FastMCP:
    mcp = FastMCP("docs")

    # resources are read only data the client can load into context
    @mcp.resource("docs://index")
    def index() -> str:
        return "\n".join(library.names())

    @mcp.resource("docs://{name}")
    def doc(name: str) -> str:
        return library.read(name)

    # prompts are reusable templates the user picks from a menu
    @mcp.prompt()
    def summarize_doc(name: str, style: str = "bullet points") -> str:
        return f"Summarize the document '{name}' as {style}. Quote the exact lines you rely on.\n\n{library.read(name)}"

    @mcp.prompt()
    def compare_docs(first: str, second: str) -> str:
        return f"Compare these two documents and list differences.\n\n# {first}\n{library.read(first)}\n\n# {second}\n{library.read(second)}"

    @mcp.tool()
    def search_docs(query: str, limit: int = 5) -> list[dict[str, str]]:
        """Search every document for a line containing the query."""
        return library.search(query, limit)

    return mcp


def main() -> None:
    build_server(DocLibrary(os.environ.get("DOCS_DIR", DEFAULT_DIR))).run()


if __name__ == "__main__":
    main()
