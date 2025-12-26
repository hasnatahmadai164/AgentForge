import re
from dataclasses import dataclass

import networkx as nx
from langchain_core.documents import Document
from langchain_core.language_models.chat_models import BaseChatModel

from agentforge.rag.answer import RagAnswer, generate_answer
from agentforge.rag.splitters import split_documents
from agentforge.utils.json_utils import extract_json

EXTRACT = """Extract factual relations from the text as subject, relation, object triples.
Use short entity names and lowercase relations. Reply with json only: {{"triples": [["a", "relation", "b"]]}}

Text:
{text}"""


@dataclass
class Fact:
    subject: str
    relation: str
    obj: str
    chunk_id: str

    def line(self) -> str:
        return f"{self.subject} -[{self.relation}]-> {self.obj}"


def norm(name: str) -> str:
    return re.sub(r"\s+", " ", name.strip().lower())


class GraphRAG:
    """index entities and relations into a graph, then answer from the neighbourhood of the entities in the question"""

    def __init__(self, llm: BaseChatModel, hops: int = 1, max_chunks: int = 4):
        self.llm = llm
        self.hops = hops
        self.max_chunks = max_chunks
        self.graph = nx.MultiGraph()
        self.chunks: dict[str, Document] = {}

    def ingest(self, docs: list[Document]) -> int:
        added = 0
        for chunk in split_documents(docs, 700, 80):
            cid = chunk.metadata["chunk_id"]
            self.chunks[cid] = chunk
            raw = str(self.llm.invoke(EXTRACT.format(text=chunk.page_content)).content)
            try:
                triples = extract_json(raw)["triples"]
            except (ValueError, KeyError, TypeError):
                continue  # bad extraction for one chunk is not worth failing the whole load
            for triple in triples:
                if not isinstance(triple, list) or len(triple) != 3:
                    continue
                s, r, o = (norm(str(x)) for x in triple)
                if s and o and s != o:
                    self.graph.add_edge(s, o, relation=r, chunk_id=cid)
                    added += 1
        return added

    def find_entities(self, question: str) -> list[str]:
        q = norm(question)
        # longest names first so "new york city" wins over "new york"
        names = sorted(self.graph.nodes, key=len, reverse=True)
        return [n for n in names if re.search(rf"\b{re.escape(n)}\b", q)]

    def neighbourhood(self, entities: list[str]) -> tuple[list[Fact], list[str]]:
        nodes: set[str] = set()
        for e in entities:
            nodes |= set(nx.ego_graph(self.graph, e, radius=self.hops).nodes)
        facts, seen_chunks = [], []
        for u, v, data in self.graph.subgraph(nodes).edges(data=True):
            facts.append(Fact(u, data["relation"], v, data["chunk_id"]))
            if data["chunk_id"] not in seen_chunks:
                seen_chunks.append(data["chunk_id"])
        return facts, seen_chunks

    def ask(self, question: str) -> tuple[RagAnswer, list[Fact]]:
        entities = self.find_entities(question)
        if not entities:
            return generate_answer(self.llm, question, []), []
        facts, chunk_ids = self.neighbourhood(entities)
        graph_doc = Document(page_content="\n".join(f.line() for f in facts), metadata={"source": "knowledge graph"})
        evidence = [self.chunks[c] for c in chunk_ids[: self.max_chunks]]
        return generate_answer(self.llm, question, [graph_doc, *evidence]), facts
