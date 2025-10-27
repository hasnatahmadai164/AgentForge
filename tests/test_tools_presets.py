import pytest

from agentforge.errors import ToolExecutionError
from agentforge.tools.hosted import openai_code_interpreter, openai_web_search
from agentforge.tools.mcp_presets import MCP_PRESETS, mcp_connection, missing_env


def test_connection_shape_and_env_passthrough():
    conn = mcp_connection("firecrawl", {"FIRECRAWL_API_KEY": "fk", "PATH": "/bin", "HOME": "/h", "OTHER": "no"})
    assert conn["command"] == "npx" and conn["args"] == ["-y", "firecrawl-mcp"]
    assert conn["env"] == {"PATH": "/bin", "HOME": "/h", "FIRECRAWL_API_KEY": "fk"}


def test_missing_keys_are_named():
    assert missing_env("travel_planner", {}) == ["GOOGLE_MAPS_API_KEY"]
    with pytest.raises(ToolExecutionError, match="GITHUB_PERSONAL_ACCESS_TOKEN"):
        mcp_connection("github", {})


def test_keyless_preset_with_extra_args():
    assert mcp_connection("airbnb", {})["args"] == ["-y", "@openbnb/mcp-server-airbnb", "--ignore-robots-txt"]


def test_unknown_preset():
    with pytest.raises(ToolExecutionError, match="unknown mcp preset"):
        mcp_connection("nope", {})


def test_all_presets_have_a_description():
    assert len(MCP_PRESETS) >= 7 and all(p.description and p.package for p in MCP_PRESETS.values())


def test_hosted_tools():
    assert openai_web_search("high") == {"type": "web_search_preview", "search_context_size": "high"}
    assert openai_code_interpreter()["type"] == "code_interpreter"
    with pytest.raises(ValueError):
        openai_web_search("huge")
