import io
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

import main
from common import mcp_client
from common.config import AppConfig
from common.pdf_index import INDEX


def test_piped_session_ends_at_eof_without_api_key(tmp_path):
    result = subprocess.run(
        [sys.executable, str(Path(main.__file__).resolve())],
        cwd=tmp_path,
        env={k: v for k, v in os.environ.items() if not k.startswith("OPENAI_")},
        input="\nArtemis I mission objectives\nTechnical risk mitigation\n",
        text=True,
        capture_output=True,
        check=True,
        timeout=15,
    )
    assert "heat shield" in result.stdout and "RIDM" in result.stdout
    assert "Ask >" not in result.stdout and not result.stderr


def test_local_mode_quit_and_terminal_controls(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(sys, "stdin", io.StringIO("CLPS\n Exit  \nRFMG\n"))
    assert main.main([]) == 0
    main.display("\x1b[2J\rHello\x00")
    out = capsys.readouterr().out
    assert "delivery service" in out and "RFMG" not in out
    assert "Hello" in out and "\x1b" not in out and "\x00" not in out


def test_config_precedence_and_no_secret_in_repr(monkeypatch, tmp_path):
    dotenv = tmp_path / ".env"
    dotenv.write_text("OPENAI_API_KEY=from-file\nOPENAI_MODEL=from-file\n")
    monkeypatch.setenv("OPENAI_API_KEY", "from-env")
    monkeypatch.delenv("OPENAI_MODEL", raising=False)
    cfg = AppConfig.load(dotenv)
    assert cfg.api_key == "from-env" and cfg.model == "from-file"
    assert "from-env" not in repr(cfg) and "OPENAI_MODEL" not in os.environ


@pytest.mark.parametrize("key", ["", "your_key_here", "YOUR_OPENAI_API_KEY_HERE"])
def test_explicit_ai_requires_configured_key(key, tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("OPENAI_API_KEY", key)
    assert main.main(["--ai", "Artemis I"]) == 1
    assert "OPENAI_API_KEY" in capsys.readouterr().err


def test_bad_inputs_return_failure(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    assert main.main(["--pdf", "Artemis I"]) == 1
    assert "make ingest" in capsys.readouterr().err
    (tmp_path / INDEX).write_bytes(b"broken")
    assert main.main(["--pdf", "--data-dir", str(tmp_path), "Artemis I"]) == 1
    assert "rebuild" in capsys.readouterr().err
    assert main.main(["  "]) == 1
    assert main.main(["x" * 2001]) == 1
    monkeypatch.setenv("OPENAI_REASONING_EFFORT", "bad")
    monkeypatch.setenv("OPENAI_API_KEY", "test")
    assert main.main(["--ai", "question"]) == 1
    assert "OPENAI_REASONING_EFFORT" in capsys.readouterr().err


def test_cli_explicit_mcp_command(monkeypatch, capsys):
    def call(url, name, arguments):
        assert url == "http://localhost:8888/mcp"
        assert name == "read_file" and arguments == {"file_path": "index.md"}
        return {"content": "Hello"}

    monkeypatch.setenv("MCP_SERVER_URL", "http://localhost:8888/mcp")
    monkeypatch.setattr(mcp_client, "call_tool", call)
    assert main.main(["--mcp", "read_file", '{"file_path":"index.md"}']) == 0
    assert json.loads(capsys.readouterr().out) == {"content": "Hello"}
    assert main.main(["--mcp", "read_file", "{"]) == 1
