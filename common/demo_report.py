"""Present the same CLI transcripts in a terminal and a portable HTML report."""

import shutil
from datetime import datetime
from html import escape
from itertools import zip_longest
from pathlib import Path
from statistics import mean
from textwrap import wrap

from common.demo import Question, Result
from common.nasa_search import Evidence
from fetch_nasa_data import URLS
from main import display

NAMES = {"ollama": "Ollama", "openai": "OpenAI"}
type Round = tuple[Question, list[Result]]


def summary(rounds: list[Round]) -> str:
    stats = []
    for provider, name in NAMES.items():
        runs = [r for _, pair in rounds for r in pair if r.provider == provider]
        times = [r.seconds for r in runs if r.output]
        elapsed = f"{mean(times):.2f} s" if times else "unavailable"
        stats.append(f"{name} {elapsed} ({len(times)}/{len(runs)})")
    return "Mean CLI time · " + " · ".join(stats)


def print_pdf(pdf: list[Evidence]) -> None:
    print("\n2/5  CubeSats · Shared PDF check · No model calls")
    for item in pdf:
        display(f"{item.title}  “{item.text}”\n{item.citation()}")


def print_pair(pair: list[Result]) -> None:
    """Keep full page URLs on their own lines, even in narrow terminals."""
    width = min(shutil.get_terminal_size((110, 24)).columns, 160)
    columns = (width - 3) // 2 if width >= 84 else width
    blocks = []
    citations = {}
    for result in pair:
        name = NAMES[result.provider]
        text, _, refs = result.output.partition("\n\n")
        lines = [f"{name} · {result.model} · {result.seconds:.2f} s", *text.splitlines()]
        if result.issue:
            lines.append(f"Review · {result.issue}")
        blocks.append([part for line in lines for part in wrap(line, max(1, columns))])
        if refs:
            citations.setdefault(refs, []).append(name)
    if width >= 84:
        for left, right in zip_longest(*blocks, fillvalue=""):
            display(f"{left:<{columns}} │ {right}")
    else:
        display("\n\n".join("\n".join(block) for block in blocks))
    for refs, labels in citations.items():
        display(f"{' + '.join(labels)}\n{refs}")


def _citation(line: str) -> str:
    """Only turn locally assigned NASA page links into clickable references."""
    label, _, url = line.rpartition("  ")
    base, _, page = url.partition("#page=")
    if base in URLS.values() and page.isdecimal():
        return f'<a href="{escape(url)}" target="_blank" rel="noreferrer">{escape(label)} ↗</a>'
    return escape(line)


def _answer(result: Result) -> str:
    text, _, references = result.output.partition("\n\n")
    paragraphs = "".join(f"<p>{escape(line)}</p>" for line in text.splitlines())
    links = "<br>".join(_citation(line) for line in references.splitlines())
    flag = f'<p class="issue">{escape(result.issue)}</p>' if result.issue else ""
    return f"""<article class="{result.provider}">
        <h3>{NAMES[result.provider]} <span>{result.seconds:.2f} s</span></h3>
        <small>{escape(result.model)}</small>
        {paragraphs}{flag}<footer>{links}</footer>
    </article>"""


def render_report(
    started: datetime, rounds: list[Round], pdf: list[Evidence], warmup_seconds: float
) -> str:
    """Render a complete run without scripts, external styles or provider configuration."""
    sections = []
    for question, pair in rounds:
        body = "".join(_answer(result) for result in pair)
        if question.pdf is None:
            body += '<small class="note">The app supplies the wording for insufficient evidence.</small>'
        sections.append((question.topic, question.text, body))
    excerpts = "".join(
        f"<article><h3>{escape(src.title)}</h3><p>“{escape(src.text)}”</p>"
        f"<footer>{_citation(src.citation())}</footer></article>"
        for src in pdf
    )
    sections.insert(1, ("CubeSats", "CubeSats on Artemis I · Shared PDF check", excerpts))
    nav = ""
    content = ""
    for step, (topic, title, body) in enumerate(sections, 1):
        nav += f'<a href="#step-{step}">{step:02} {escape(topic)}</a>'
        content += f"""<section id="step-{step}">
            <h2><span>{step:02}</span> {escape(title)}</h2>
            <div class="pair">{body}</div>
        </section>"""
    issues = sum(bool(r.issue) for _, pair in rounds for r in pair)
    status = f'<p class="issue">Responses to review · {issues}</p>' if issues else ""
    css = Path(__file__).with_name("demo_report.css").read_text(encoding="utf-8")
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'">
<title>NASA Q&amp;A · Ollama and OpenAI</title><style>{css}</style></head>
<body><header id="top"><small>NASA document Q&amp;A &nbsp; / &nbsp; {started:%d %b %Y · %H:%M %z}</small>
<h1>Ollama and OpenAI</h1>
<p>{escape(summary(rounds))}</p>
<small>Ollama warm-up · {warmup_seconds:.2f} s · Excluded from averages</small>{status}</header>
<nav aria-label="Demo steps">{nav}</nav>
<main>{content}</main>
<footer>Paired requests use the same reviewed notes. Times include CLI startup and
citation checks. Means include completed responses only. The PDF check runs locally.
<a href="#top">Back to top ↑</a></footer>
</body></html>"""
