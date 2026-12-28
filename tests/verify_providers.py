"""Opt-in live CLI tests. Only the public notes are eligible for transmission."""

import os
import re
import subprocess
import sys
from pathlib import Path

import pytest

from common.answers import INSUFFICIENT

ROOT = Path(__file__).resolve().parents[1]


@pytest.mark.parametrize(
    ("question", "citation", "keywords"),
    [
        (
            "What were the planned objectives of Artemis I?",
            "artemis_i_press_kit.pdf",
            ("heat shield|thermal protection|re-entry heat", "recover|retriev|splashdown"),
        ),
        (
            "What does NASA buy under CLPS?",
            "clps_press_kit.pdf",
            ("lunar|moon", "deliver|transport"),
        ),
        ("How does NASA manage technical risk?", "nasa_se_handbook.pdf", ("risk|uncertaint",)),
        ("What was the exact, measured peak temperature on the actual Artemis I flight?", None, ()),
    ],
)
def test_provider_cli(tmp_path, question, citation, keywords):
    provider = os.getenv("DEMO_TEST_PROVIDER")
    assert provider in {"openai", "ollama"}, "Use make test-ollama or make test-live."
    env = os.environ.copy()
    if provider == "ollama":
        env.pop("OPENAI_API_KEY", None)
        env.pop("OLLAMA_API_KEY", None)
    proc = subprocess.run(
        [sys.executable, "main.py", "--provider", provider, "--data-dir", str(tmp_path), question],
        cwd=ROOT,
        check=False,
        env=env,
        capture_output=True,
        text=True,
        timeout=180,
    )
    assert proc.returncode == 0, proc.stderr
    answer = proc.stdout.strip()
    if citation is None:
        assert answer == INSUFFICIENT
    else:
        assert citation in answer and "#page=" in answer
        prose = answer.split("\n\n")[0]
        assert all(re.search(term, prose, re.IGNORECASE) for term in keywords), answer
