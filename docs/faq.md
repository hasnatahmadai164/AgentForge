# FAQ

**Do I need an OpenAI key?**
No. Use Ollama for local models, or the fake provider to explore without any model. Tests never need a key.

**Why LangChain and LangGraph, and not only the raw API?**
They give you the pieces most teams end up using anyway: message types, tools, retrievers, callbacks and a graph runtime with checkpoints and interrupts. The repo keeps the glue thin so you can see what is going on.

**Why is there no UI?**
The goal is the backend skills: agents, retrieval, protocols and services. Every project exposes an API with generated docs at `/docs`, which is enough to explore it.

**Can I use a different provider?**
Yes. Add a branch in `agentforge/llm/factory.py` that returns any LangChain chat model and embeddings class.

**A project answers badly with a local model. Is the code wrong?**
Probably not. Try a larger model, lower the amount of context, and run the evaluation project to see whether the quality problem is in retrieval or in generation.

**Why do projects take the model as an argument?**
It makes them testable and lets you swap models per call. It also keeps settings out of your logic.

**Is the code interpreter safe?**
It reduces accidents and blocks obvious misuse. It is not a security boundary. Use a container or microvm for anything exposed to untrusted users.

**Can I use this for my own course or workshop?**
Yes, the license is MIT. Keep the license file with the code.
