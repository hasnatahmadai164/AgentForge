import importlib.util
import os
import sys
from pathlib import Path

# tests never hit a real model, they run on the fake provider
os.environ["AGENTFORGE_PROVIDER"] = "fake"
os.environ["AGENTFORGE_ENVIRONMENT"] = "test"
os.environ.pop("AGENTFORGE_API_KEYS", None)

ROOT = Path(__file__).parent
CATEGORIES = [
    "starter_ai_agents",
    "rag_tutorials",
    "mcp_ai_agents",
    "agent_skills",
    "always_on_agents",
    "advanced_ai_agents",
    "advanced_llm_apps",
    "agent_apps",
]

# every project is a plain folder with uniquely named modules, so put them all on the path
for category in CATEGORIES:
    base = ROOT / category
    if base.is_dir():
        for project in sorted(base.iterdir()):
            if project.is_dir() and project.name[:2].isdigit():
                sys.path.insert(0, str(project))

# tests that need an optional package are left out when it is not installed, so a plain install stays green
OPTIONAL_TESTS = {
    "a2a": ["advanced_ai_agents/11_a2a_agent_network"],
    "opentelemetry": ["advanced_llm_apps/10_llm_observability/tests/test_otel_sink.py"],
    "fakeredis": ["tests/test_state.py", "advanced_llm_apps/12_scale_out_service"],
}
collect_ignore = [
    str(ROOT / path)
    for module, paths in OPTIONAL_TESTS.items()
    for path in paths
    if importlib.util.find_spec(module) is None
]
