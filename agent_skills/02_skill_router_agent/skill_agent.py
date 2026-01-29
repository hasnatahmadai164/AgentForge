import sys
from pathlib import Path

from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.tools import BaseTool, tool

from agentforge.errors import ToolExecutionError
from agentforge.graph import build_react_graph, run_react
from agentforge.tools.files import Sandbox

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "01_skill_loader"))
from skill_loader import SkillError, SkillRegistry

SYSTEM = """You are an assistant with a library of skills. Below is the catalog, name and description only.
When a task matches a skill, call load_skill first and follow its instructions exactly.
If a skill mentions reference files, read them with read_skill_file when you need them.
If no skill matches, just answer normally.

Available skills:
{catalog}"""


def make_skill_tools(registry: SkillRegistry) -> list[BaseTool]:
    @tool
    def load_skill(name: str) -> str:
        """Load the full instructions of a skill by name."""
        try:
            skill = registry.get(name)
        except SkillError as exc:
            return f"error: {exc}. Known skills: {', '.join(registry.names())}"
        extras = [f"scripts/{p.name}" for p in skill.scripts] + [f"references/{p.name}" for p in skill.references]
        listing = "\n\nFiles in this skill: " + ", ".join(extras) if extras else ""
        return skill.body + listing

    @tool
    def read_skill_file(name: str, path: str) -> str:
        """Read a reference or script file that belongs to a skill, for example references/checklist.md."""
        try:
            skill = registry.get(name)
            return Sandbox(skill.path).read(path)
        except (SkillError, ToolExecutionError) as exc:
            return f"error: {exc}"

    return [load_skill, read_skill_file]


class SkillAgent:
    def __init__(self, llm: BaseChatModel, registry: SkillRegistry, extra_tools: list[BaseTool] | None = None):
        self.registry = registry
        tools = make_skill_tools(registry) + (extra_tools or [])
        self.graph = build_react_graph(llm, tools, SYSTEM.format(catalog=registry.catalog()))

    def ask(self, question: str) -> str:
        return run_react(self.graph, question)
