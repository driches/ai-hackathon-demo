"""The four live questions shared by the demo and the provider acceptance tests."""

import os
import re
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from time import perf_counter

from common.answers import INSUFFICIENT
from common.config import AppConfig
from fetch_nasa_data import URLS


@dataclass(frozen=True)
class Question:
    topic: str
    text: str
    pdf: str | None
    keywords: tuple[str, ...] = ()

    def check(self, output: str) -> str:
        """Return a review flag without suppressing the actual answer."""
        if self.pdf is None:
            return "" if output == INSUFFICIENT else "Expected insufficient evidence."
        prose, _, references = output.partition("\n\n")
        if f"{URLS[self.pdf]}#page=" not in references:
            return f"Expected a citation to {self.pdf}."
        if not all(re.search(term, prose, re.IGNORECASE) for term in self.keywords):
            return "Check the answer against the expected key terms."
        return ""


QUESTIONS = (
    Question(
        "Artemis I",
        "What were the planned objectives of Artemis I?",
        "artemis_i_press_kit.pdf",
        ("heat shield|thermal protection|re-entry heat", "recover|retriev|splashdown"),
    ),
    Question(
        "CLPS",
        "What does NASA buy under CLPS?",
        "clps_press_kit.pdf",
        ("lunar|moon", "deliver|transport"),
    ),
    Question(
        "Temperature",
        "What was the exact, measured peak temperature on the actual Artemis I flight?",
        None,
    ),
    Question(
        "Technical risk",
        "How does NASA manage technical risk?",
        "nasa_se_handbook.pdf",
        ("risk|uncertaint",),
    ),
)


@dataclass(frozen=True)
class Result:
    provider: str
    model: str
    seconds: float
    output: str
    issue: str = ""


def run_question(config: AppConfig, question: Question, empty_dir: Path) -> Result:
    """Measure one fresh CLI process, including startup, retrieval and verification."""
    env = os.environ.copy()
    if config.provider == "ollama":
        env.pop("OPENAI_API_KEY", None)
        env.pop("OLLAMA_API_KEY", None)
    command = [
        sys.executable,
        str(Path(__file__).resolve().parents[1] / "main.py"),
        "--provider",
        config.provider,
        "--model",
        config.model,
        "--data-dir",
        str(empty_dir),
        question.text,
    ]
    start = perf_counter()
    try:
        proc = subprocess.run(
            command, check=False, env=env, capture_output=True, text=True, timeout=180
        )
    except subprocess.TimeoutExpired:
        return Result(
            config.provider, config.model, perf_counter() - start, "", "Timed out after 180 s."
        )
    except OSError:
        return Result(
            config.provider, config.model, perf_counter() - start, "", "CLI failed to start."
        )
    elapsed = perf_counter() - start
    if proc.returncode:
        # Keep tracebacks, provider messages and credentials out of presentation material.
        return Result(
            config.provider, config.model, elapsed, "", f"CLI failed (exit {proc.returncode})."
        )
    output = proc.stdout.strip()
    return Result(config.provider, config.model, elapsed, output, question.check(output))
