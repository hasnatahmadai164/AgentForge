# Using Ollama

Ollama runs open models on your own machine. It is free, private and works offline once the models are downloaded.

## Install and pull models

```bash
ollama pull llama3.1
ollama pull nomic-embed-text
```

`llama3.1` answers questions and `nomic-embed-text` makes embeddings for RAG.

## Point AgentForge at it

```bash
export AGENTFORGE_PROVIDER=ollama
export AGENTFORGE_OLLAMA_CHAT_MODEL=llama3.1
export AGENTFORGE_OLLAMA_EMBEDDING_MODEL=nomic-embed-text
agentforge ask "what is a vector database?"
```

If Ollama runs somewhere else, set `AGENTFORGE_OLLAMA_BASE_URL`.

## What to expect

- Speed depends on your hardware. A laptop without a gpu answers slowly, so lower expectations and keep prompts short.
- Small models are weaker at tool calling and strict json. If an agent project behaves oddly, try a bigger model before debugging your code.
- Context windows are smaller by default. Long documents may be truncated silently, so keep chunk sizes modest.
- Results differ from hosted models. Run the evaluation projects against your setup to see how much.

## Good model picks

| Job | Try |
| --- | --- |
| chat and tools | `llama3.1:8b`, `qwen2.5:7b` |
| stronger reasoning | `llama3.3`, `qwen2.5:32b` if you have the memory |
| embeddings | `nomic-embed-text`, `mxbai-embed-large` |

## Docker

`docker-compose.yml` starts an Ollama container. Pull models into it once:

```bash
docker compose exec ollama ollama pull llama3.1
docker compose exec ollama ollama pull nomic-embed-text
```

## The full local RAG example

`rag_tutorials/11_local_ollama_rag` is a RAG app that runs entirely on local models and checks at startup that the models you asked for are installed.
