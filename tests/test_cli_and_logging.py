import json
import logging

from agentforge.cli import main
from agentforge.config import Settings
from agentforge.log import JsonFormatter, configure_logging


def test_cli_info_prints_provider(capsys):
    assert main(["info"]) == 0
    assert "provider" in capsys.readouterr().out


def test_cli_ask_uses_fake_model(capsys):
    assert main(["ask", "hello"]) == 0
    assert "fake reply" in capsys.readouterr().out


def test_cli_lists_projects(tmp_path, capsys):
    (tmp_path / "rag_tutorials" / "01_demo").mkdir(parents=True)
    main(["projects", "--root", str(tmp_path)])
    out = capsys.readouterr().out
    assert "rag_tutorials" in out and "01_demo" in out


def test_json_formatter_shape():
    record = logging.LogRecord("n", logging.INFO, __file__, 1, "hello %s", ("x",), None)
    record.request_id = "r1"
    data = json.loads(JsonFormatter().format(record))
    assert data["msg"] == "hello x" and data["request_id"] == "r1"


def test_configure_logging_sets_level():
    configure_logging(Settings(_env_file=None, log_level="WARNING"))
    assert logging.getLogger().level == logging.WARNING


def test_cli_lists_tools(capsys):
    assert main(["tools"]) == 0
    out = capsys.readouterr().out
    assert "wikipedia" in out and "needs TAVILY_API_KEY" in out
