import io
import json
import os
import subprocess
import sys
from pathlib import Path
from unittest.mock import Mock

import pytest

import main
from common import mcp_client
from common.config import AppConfig
from common.pdf_index import INDEX


@pytest.fixture(autouse=True)
def provider_environment(monkeypatch):
    for key in (
        "AI_PROVIDER",
        "OPENAI_API_KEY",
        "OPENAI_MODEL",
        "OPENAI_REASONING_EFFORT",
        "OLLAMA_MODEL",
        "OLLAMA_BASE_URL",
    ):
        monkeypatch.delenv(key, raising=False)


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


def test_ollama_config_is_independent_of_openai(tmp_path, monkeypatch):
    path = tmp_path / ".env"
    path.write_text("AI_PROVIDER=ollama\nOPENAI_API_KEY=unrelated\nOPENAI_MODEL=unrelated\n")
    monkeypatch.setenv("OPENAI_REASONING_EFFORT", "not-valid-for-openai")
    cfg = AppConfig.load(path)
    cfg.validate_ai()
    assert cfg.provider == "ollama" and cfg.model == "qwen3.8:27b-mlx"
    assert cfg.ollama_base_url == "http://127.0.0.1:11434" and cfg.api_key == ""


@pytest.mark.parametrize("host", ["localhost", "127.0.0.1", "[::1]", "host.docker.internal"])
def test_local_ollama_endpoints(host, tmp_path, monkeypatch):
    monkeypatch.setenv("OLLAMA_BASE_URL", f"http://{host}:8080/")
    cfg = AppConfig.load(tmp_path / ".env", provider="ollama")
    cfg.validate_ai()
    assert cfg.ollama_base_url == f"http://{host}:8080"


@pytest.mark.parametrize(
    ("variable", "value", "message"),
    [
        ("AI_PROVIDER", "typo", "AI_PROVIDER"),
        ("OLLAMA_MODEL", "model:cloud", "Cloud tags"),
        ("OLLAMA_MODEL", "model:120b-cloud", "Cloud tags"),
        ("OLLAMA_MODEL", "model-cloud:latest", "Cloud tags"),
        ("OLLAMA_MODEL", "   ", "OLLAMA_MODEL"),
        ("OLLAMA_BASE_URL", "https://ollama.com:443", "OLLAMA_BASE_URL"),
        ("OLLAMA_BASE_URL", "http://localhost@evil.invalid:11434", "OLLAMA_BASE_URL"),
        ("OLLAMA_BASE_URL", "http://127.0.0.1:65536", "OLLAMA_BASE_URL"),
    ],
)
def test_bad_provider_settings_fail_before_generation(
    variable, value, message, tmp_path, monkeypatch, capsys
):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("AI_PROVIDER", "ollama")
    monkeypatch.setenv(variable, value)
    assert main.main(["--ai", "Artemis I"]) == 1
    assert message in capsys.readouterr().err


@pytest.mark.parametrize(
    "args",
    [
        ["--model", "other"],
        ["--provider", "unknown"],
        ["--mcp", "list_directory", "--provider", "ollama"],
        ["--mcp", "list_directory", "--ai"],
    ],
)
def test_incompatible_cli_options_fail(args):
    with pytest.raises(SystemExit, match="2"):
        main.main(args)


def test_one_graph_per_session_and_explicit_activation(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("AI_PROVIDER", "ollama")
    monkeypatch.setenv("OLLAMA_MODEL", "local-model")
    build = Mock()
    build.return_value.return_value = "Verified answer"
    monkeypatch.setitem(sys.modules, "common.answers", Mock(build_session=build))

    assert main.main(["Artemis I"]) == 0
    build.assert_not_called()
    assert "heat shield" in capsys.readouterr().out

    monkeypatch.setattr(sys, "stdin", io.StringIO("Artemis I\nCLPS\nq\n"))
    assert main.main(["--ai"]) == 0
    build.assert_called_once()
    cfg = build.call_args.args[0]
    assert cfg.provider == "ollama" and cfg.model == "local-model"
    calls = [call.args for call in build.return_value.call_args_list]
    assert [question for question, _ in calls] == ["Artemis I", "CLPS"]
    assert all(sources for _, sources in calls)
    assert capsys.readouterr().out.count("Verified answer") == 2


def test_provider_and_model_flags_override_environment(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("AI_PROVIDER", "openai")
    monkeypatch.setenv("OLLAMA_MODEL", "from-env")
    build = Mock()
    build.return_value.return_value = "Briefing"
    monkeypatch.setitem(sys.modules, "common.answers", Mock(build_session=build))
    assert main.main(["--provider", "ollama", "--model", "from-cli", "CLPS"]) == 0
    cfg = build.call_args.args[0]
    assert cfg.provider == "ollama" and cfg.model == "from-cli"

    monkeypatch.setenv("AI_PROVIDER", "ollama")
    monkeypatch.setenv("OPENAI_API_KEY", "test-key")
    assert main.main(["--ai", "--provider", "openai", "CLPS"]) == 0
    cfg = build.call_args.args[0]
    assert cfg.provider == "openai" and cfg.model == "gpt-6-luna"
