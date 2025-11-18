# build the wheel in one stage, run from a slim image in another
FROM python:3.12-slim AS build
WORKDIR /build
COPY pyproject.toml README.md ./
COPY src ./src
RUN pip install --no-cache-dir build && python -m build --wheel

FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    AGENTFORGE_ENVIRONMENT=prod \
    AGENTFORGE_LOG_JSON=true

RUN useradd --create-home --uid 10001 app
WORKDIR /app

COPY --from=build /build/dist/*.whl /tmp/
RUN pip install --no-cache-dir "$(ls /tmp/agentforge-*.whl)[mcp,graph,sqlite-checkpoint]" \
    && rm -f /tmp/*.whl

# project folders are copied in whole, pick one with PROJECT and APP
COPY data ./data
COPY starter_ai_agents ./starter_ai_agents
COPY rag_tutorials ./rag_tutorials
COPY mcp_ai_agents ./mcp_ai_agents
COPY agent_skills ./agent_skills
COPY always_on_agents ./always_on_agents
COPY advanced_ai_agents ./advanced_ai_agents
COPY advanced_llm_apps ./advanced_llm_apps
COPY agent_apps ./agent_apps

ARG PROJECT=rag_tutorials/01_basic_rag
ARG APP=basic_rag_api:app
ENV PROJECT=${PROJECT} APP=${APP}

USER app
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=3s --start-period=10s \
    CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8000/healthz').status == 200 else 1)"

CMD ["sh", "-c", "agentforge serve \"$PROJECT\" \"$APP\" --host 0.0.0.0 --port 8000"]
