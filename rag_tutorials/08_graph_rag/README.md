# Graph RAG

Extract entities and relations into a graph, then answer questions from the neighbourhood of the entities mentioned in the question.

## What you will learn

- Turning text into subject, relation, object triples
- Multi hop retrieval with ego graphs
- Mixing graph facts with the original passages as evidence

## How it works

Each chunk is sent to the model for triples, which become edges in a networkx graph that remember their source chunk. A question is matched to known entities, the graph is expanded a few hops, and the facts plus their source passages go to the answer prompt.

## Run it

```bash
pip install -e "../..[graph]"
cd rag_tutorials/08_graph_rag
export OPENAI_API_KEY=sk-...        # or: export AGENTFORGE_PROVIDER=ollama
uvicorn graph_rag_api:app --reload
```

Using Ollama instead of OpenAI needs no key, just `ollama pull llama3.1` first.

## Try it

```bash
curl -s -X POST localhost:8000/graphrag/ingest -H 'content-type: application/json' -d '["Marie Curie discovered polonium, named after Poland."]'
curl -s -X POST localhost:8000/graphrag/ask -H 'content-type: application/json' -d '{"question": "what did marie curie discover?"}'
```

## Files

- `graph_rag.py`: graph building and neighbourhood retrieval
- `graph_rag_api.py`: routes including an entity list
- `tests/`: offline tests that run on the fake provider, no API key needed

## Tests

```bash
pytest rag_tutorials/08_graph_rag
```
