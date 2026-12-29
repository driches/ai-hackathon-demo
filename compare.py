#!/usr/bin/env python3
"""Run the paired NASA demo and save reports/comparison.html. OpenAI is billable."""

import argparse
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path
from tempfile import TemporaryDirectory

import httpx
import yaml

from common.config import AppConfig
from common.demo import QUESTIONS, run_question
from common.demo_pdf import cubesat_evidence
from common.demo_report import print_pair, print_pdf, render_report, summary
from common.nasa_search import load_bundle, search
from main import display

REPORT = Path("reports/comparison.html")


def check_ollama(config: AppConfig) -> None:
    """Check the exact local model without generating an answer or forwarding credentials."""
    try:
        response = httpx.post(
            f"{config.ollama_base_url}/api/show",
            json={"model": config.model},
            trust_env=False,
            follow_redirects=False,
            timeout=10,
        )
        response.raise_for_status()
    except httpx.HTTPError:
        raise ValueError(
            "Cannot find the local Ollama model. Check 'ollama list', OLLAMA_MODEL "
            "and OLLAMA_BASE_URL before running the comparison."
        ) from None


def compare() -> int:
    configs = [AppConfig.load(provider=name) for name in ("ollama", "openai")]
    for config in configs:
        config.validate_ai()
    check_ollama(configs[0])
    notes = load_bundle()
    pdf = cubesat_evidence(Path("data"))
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    started = datetime.now().astimezone()
    rounds = []
    # Stage the new report beside the destination so an interrupted run keeps the old one.
    with TemporaryDirectory(dir=REPORT.parent) as staging, TemporaryDirectory() as empty:
        target = Path(staging) / REPORT.name
        target.touch()
        if REPORT.is_dir():
            raise ValueError(f"Expected a report file at {REPORT}.")
        if not all(search(q.text, notes, Path(empty)) for q in QUESTIONS):
            raise ValueError("Missing demo evidence. Check the reviewed knowledge bundle.")
        with ThreadPoolExecutor(max_workers=2) as pool:
            for i, question in enumerate(QUESTIONS):
                if i == 1:
                    print_pdf(pdf)
                number = 1 if i == 0 else i + 2
                print(f"\n{number}/5  {question.text}", flush=True)
                jobs = [pool.submit(run_question, c, question, Path(empty)) for c in configs]
                pair = [job.result() for job in jobs]
                print_pair(pair)
                rounds.append((question, pair))
        target.write_text(render_report(started, rounds, pdf), encoding="utf-8")
        target.replace(REPORT)
    display("\n" + summary(rounds))
    print(f"Report  {REPORT.resolve().as_uri()}")
    return int(any(result.issue for _, pair in rounds for result in pair))


def main(argv: list[str] | None = None) -> int:
    argparse.ArgumentParser(description=__doc__).parse_args(argv)
    print("NASA Q&A · Ollama and OpenAI · Up to four billable OpenAI requests.", flush=True)
    try:
        return compare()
    except KeyboardInterrupt:
        return 130
    except (OSError, ValueError, yaml.YAMLError) as exc:
        print(f"Comparison failed. {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
