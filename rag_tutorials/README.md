# RAG Tutorials

Retrieval augmented generation from the first working version to evaluation. The projects move from a plain vector search to hybrid search, reranking, conversational memory, agentic and self correcting retrieval, graph based retrieval, and measuring quality.

Do 01 to 04 first. After that the order is flexible, but 10 (evaluation) pairs well with whichever variant you build next.

| Folder | Project | Focus |
| --- | --- | --- |
| [01_basic_rag](01_basic_rag/) | Basic RAG | End to end retrieval pipeline with cited answers |
| [02_hybrid_search_rag](02_hybrid_search_rag/) | Hybrid Search RAG | Bm25 and vector retrieval fused with rrf |
| [03_reranked_rag](03_reranked_rag/) | Reranked RAG | Wide retrieval followed by reranking |
| [04_conversational_rag](04_conversational_rag/) | Conversational RAG | History aware question rewriting |
| [05_agentic_rag](05_agentic_rag/) | Agentic RAG | Langgraph agent with routing, grading and query rewrites |
| [06_corrective_rag](06_corrective_rag/) | Corrective RAG | Document grading with a fallback search path |
| [07_self_rag](07_self_rag/) | Self RAG | Answer reflection with bounded retry loops |
| [08_graph_rag](08_graph_rag/) | Graph RAG | Knowledge graph retrieval with multi hop expansion |
| [09_parent_document_rag](09_parent_document_rag/) | Parent Document RAG | Small to big chunk retrieval |
| [10_rag_evaluation](10_rag_evaluation/) | RAG Evaluation | Retrieval and answer metrics with a chunk size sweep |
| [11_local_ollama_rag](11_local_ollama_rag/) | Local RAG With Ollama | Ollama only rag with model health checks |

## Working in this folder

Every project has the same layout:

```
NN_project_name/
  README.md        what it teaches and how to run it
  requirements.txt install line for that project
  <module>.py      the code
  <module>_api.py  a FastAPI app (where it makes sense)
  tests/           offline tests
```

Install the shared package once from the repository root, then run any project:

```bash
pip install -e ".[dev]"
export OPENAI_API_KEY=sk-...        # or: export AGENTFORGE_PROVIDER=ollama
cd rag_tutorials/01_basic_rag
```

Run the tests for the whole category without any key:

```bash
pytest rag_tutorials
```
