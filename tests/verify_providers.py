"""Opt-in live CLI tests. Only the public notes are eligible for transmission."""

import os

import pytest

from common.config import AppConfig
from common.demo import QUESTIONS, run_question


@pytest.mark.parametrize("question", QUESTIONS, ids=lambda q: q.topic)
def test_provider_cli(tmp_path, question):
    provider = os.getenv("DEMO_TEST_PROVIDER")
    assert provider in {"openai", "ollama"}, "Use make test-ollama or make test-live."
    config = AppConfig.load(provider=provider)
    config.validate_ai()
    result = run_question(config, question, tmp_path)
    assert not result.issue, f"{result.issue}\n{result.output}"
