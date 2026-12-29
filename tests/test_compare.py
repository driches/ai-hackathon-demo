"""Exercise the comparison command without a model, keys, downloads or network access."""

import subprocess
from pathlib import Path
from threading import Barrier
from unittest.mock import Mock

import httpx
import pytest

import compare
from common import demo
from common.answers import INSUFFICIENT
from common.config import AppConfig
from common.demo_pdf import ARTEMIS, EXCERPTS
from common.nasa_search import Evidence

MODELS = {"ollama": "local-model:latest", "openai": "cloud-model"}


@pytest.fixture(autouse=True)
def offline(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("COLUMNS", "120")
    monkeypatch.setenv("AI_PROVIDER", "ollama")
    monkeypatch.setenv("OPENAI_API_KEY", "test-secret")
    monkeypatch.setenv("OLLAMA_API_KEY", "local-secret")
    monkeypatch.setenv("OPENAI_REASONING_EFFORT", "low")
    monkeypatch.setenv("OLLAMA_BASE_URL", "http://localhost:11223")
    for name, model in MODELS.items():
        monkeypatch.setenv(f"{name.upper()}_MODEL", model)
    pdf = [Evidence(title, text, ARTEMIS, (page,)) for title, page, text in EXCERPTS]
    monkeypatch.setattr(compare, "cubesat_evidence", lambda directory: pdf)
    response = httpx.Response(200, request=httpx.Request("POST", "http://local"))
    preflight = Mock(return_value=response)
    monkeypatch.setattr(httpx, "post", preflight)
    monkeypatch.setattr(subprocess, "run", Mock(side_effect=AssertionError("Unexpected CLI call")))
    return preflight


def answer(command):
    question = next(q for q in demo.QUESTIONS if q.text == command[-1])
    if question.pdf is None:
        output = INSUFFICIENT
    else:
        statement, page = {
            "Artemis I": ("Test the heat shield and recover Orion.", 3),
            "CLPS": ("Buy a lunar delivery service.", 4),
            "Technical risk": ("Assess the risk.", 149),
        }[question.topic]
        source = Evidence(question.topic, statement, question.pdf, (page,))
        output = f"{statement} [1]\n\n[1] {source.citation()}"
    return subprocess.CompletedProcess(command, 0, stdout=output + "\n")


def test_full_demo_pairs_only_public_notes_and_reports_in_order(offline, monkeypatch, capsys):
    Path("data").mkdir()
    Path("data/private.pdf").write_bytes(b"Private material")
    calls = []
    rendezvous = Barrier(2, timeout=5)

    def run(command, *, env, timeout, **kwargs):
        provider = command[command.index("--provider") + 1]
        assert command[command.index("--model") + 1] == MODELS[provider]
        if provider == "ollama":
            assert "OPENAI_API_KEY" not in env and "OLLAMA_API_KEY" not in env
        directory = Path(command[command.index("--data-dir") + 1])
        assert not list(directory.iterdir())
        assert timeout == 180
        calls.append((provider, command[-1]))
        rendezvous.wait()  # Both providers must start before either one finishes.
        return answer(command)

    monkeypatch.setattr(subprocess, "run", run)
    assert compare.main([]) == 0
    offline.assert_called_once()
    args, kwargs = offline.call_args
    assert args == ("http://localhost:11223/api/show",)
    assert kwargs["json"] == {"model": MODELS["ollama"]}
    assert not kwargs["trust_env"] and not kwargs["follow_redirects"]
    assert "secret" not in str(kwargs)
    assert len(calls) == 8
    for i, q in enumerate(demo.QUESTIONS):
        assert set(calls[i * 2 : i * 2 + 2]) == {(p, q.text) for p in MODELS}
    report = compare.REPORT.read_text()
    for output in (capsys.readouterr().out, report):
        assert output.index(MODELS["ollama"]) < output.index(MODELS["openai"])
        assert "secret" not in output
        assert "heat shield" in output and "lunar delivery" in output
        assert "25 pounds" in output and "10 CubeSats" in output


@pytest.mark.parametrize(
    ("variable", "value"),
    [("OPENAI_API_KEY", ""), ("OLLAMA_BASE_URL", "https://example.org")],
)
def test_invalid_configuration_stops_before_provider_access(offline, monkeypatch, variable, value):
    monkeypatch.setenv(variable, value)
    assert compare.main([]) == 1
    offline.assert_not_called()
    subprocess.run.assert_not_called()


def test_unavailable_ollama_preserves_previous_run_and_costs_nothing(offline):
    compare.REPORT.parent.mkdir()
    compare.REPORT.write_text("previous run")
    offline.side_effect = httpx.ConnectError("unavailable")
    assert compare.main([]) == 1
    subprocess.run.assert_not_called()
    assert compare.REPORT.read_text() == "previous run"


def test_partial_failure_is_visible_and_does_not_discard_other_answers(monkeypatch, capsys):
    def run(command, **kwargs):
        if command[-1] == demo.QUESTIONS[0].text and "openai" in command:
            return subprocess.CompletedProcess(command, 1, stderr="test-secret")
        return answer(command)

    monkeypatch.setattr(subprocess, "run", run)
    assert compare.main([]) == 1
    for output in (capsys.readouterr().out, compare.REPORT.read_text()):
        assert "CLI failed" in output and "test-secret" not in output
        assert "heat shield" in output and "Assess the risk" in output


@pytest.mark.parametrize(
    ("failure", "message"),
    [(subprocess.TimeoutExpired("demo", 180), "Timed out"), (OSError(), "failed to start")],
)
def test_failure_records_elapsed_time_without_retry(monkeypatch, tmp_path, failure, message):
    monkeypatch.setattr(demo, "perf_counter", iter([10.5, 190.75]).__next__)
    subprocess.run.side_effect = failure
    result = demo.run_question(AppConfig(provider="ollama"), demo.QUESTIONS[0], tmp_path)
    assert result.seconds == 180.25 and message in result.issue
    subprocess.run.assert_called_once()


def test_review_flags_missing_citations_and_measured_temperature_claims():
    artemis, _, temperature, _ = demo.QUESTIONS
    assert artemis.check("Test the heat shield and recover Orion.")
    assert artemis.check(INSUFFICIENT)
    assert temperature.check("The actual peak was 5,000 °F.")
    assert not temperature.check(INSUFFICIENT)
