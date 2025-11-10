import argparse
import sys
from pathlib import Path

from agentforge import __version__
from agentforge.config import get_settings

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


def cmd_info(_: argparse.Namespace) -> int:
    s = get_settings()
    print(f"agentforge {__version__}")
    print(f"provider:    {s.provider}")
    print(f"chat model:  {s.active_chat_model}")
    print(f"environment: {s.environment}")
    return 0


def cmd_ask(args: argparse.Namespace) -> int:
    from agentforge.llm.factory import get_chat_model

    print(get_chat_model().invoke(args.prompt).content)
    return 0


def cmd_projects(args: argparse.Namespace) -> int:
    root = Path(args.root)
    for category in CATEGORIES:
        folder = root / category
        if not folder.is_dir():
            continue
        print(category)
        for project in sorted(p for p in folder.iterdir() if p.is_dir() and p.name[:2].isdigit()):
            print(f"  {project.name}")
    return 0


def cmd_tools(_: argparse.Namespace) -> int:
    from agentforge.tools.catalog import describe

    rows = describe()
    width = max(len(r["name"]) for r in rows)
    group = ""
    for r in rows:
        if r["group"] != group:
            group = r["group"]
            print(f"\n{group}")
        print(f"  {r['name']:<{width}}  {r['status']:<40} {r['description']}")
    return 0


def cmd_serve(args: argparse.Namespace) -> int:
    import uvicorn

    target = Path(args.project).resolve()
    sys.path.insert(0, str(target))
    uvicorn.run(args.app, host=args.host, port=args.port, app_dir=str(target))
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="agentforge")
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("info", help="show active configuration").set_defaults(func=cmd_info)

    ask = sub.add_parser("ask", help="send one prompt to the configured model")
    ask.add_argument("prompt")
    ask.set_defaults(func=cmd_ask)

    projects = sub.add_parser("projects", help="list the projects in this repo")
    projects.add_argument("--root", default=".")
    projects.set_defaults(func=cmd_projects)

    sub.add_parser("tools", help="list ready made agent tools and what each one needs").set_defaults(func=cmd_tools)

    serve = sub.add_parser("serve", help="run a project api, e.g. serve rag_tutorials/01_basic_rag basic_rag_api:app")
    serve.add_argument("project")
    serve.add_argument("app")
    serve.add_argument("--host", default="127.0.0.1")
    serve.add_argument("--port", type=int, default=8000)
    serve.set_defaults(func=cmd_serve)

    args = parser.parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main())
