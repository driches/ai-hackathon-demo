"""Exercise the Part 2 tutorial with the sample file and an in-memory Ollama reply."""

import json
import re
from pathlib import Path

import httpx
import pytest

from examples import loan_desk

ROOT = Path(__file__).resolve().parents[1]
BOOK = ROOT / "examples" / "loans.txt"
QUESTION = "What is the telescope loan period?"
ANSWER = {"source_id": 1, "statement": "Two weeks.", "quote": "period is fourteen days"}


def test_tutorial_blocks_build_the_reference_program():
    guide = (ROOT / "docs" / "tutorial-build.md").read_text(encoding="utf-8")
    blocks = re.findall(r"^### [A-E] · .*?^```python\n(.*?)^```", guide, re.MULTILINE | re.DOTALL)
    assert len(blocks) == 5
    assert "\n\n".join(blocks) == (ROOT / "examples" / "loan_desk.py").read_text(encoding="utf-8")


def mock_ollama(monkeypatch, answer):
    requests = []

    def respond(self, request):
        assert request.url == "http://127.0.0.1:11434/api/chat"
        body = json.loads(request.read())
        system, user = body["messages"]
        assert system["role"] == "system" and user["role"] == "user"
        requests.append(json.loads(user["content"]))
        message = {"role": "assistant", "content": json.dumps({"answer": answer})}
        return httpx.Response(200, json={"done": True, "done_reason": "stop", "message": message})

    monkeypatch.setattr(httpx.HTTPTransport, "handle_request", respond)
    return requests


def test_search_keeps_physical_lines_and_skips_generation(monkeypatch):
    requests = mock_ollama(monkeypatch, None)
    assert loan_desk.ask(BOOK, QUESTION).splitlines() == [
        "The telescope loan period is fourteen days. [loans.txt:4]",
        "The camera loan period is seven days. [loans.txt:2]",
    ]
    assert loan_desk.ask(BOOK, "Kayaks?", model="local") == "No matching passages."
    assert requests == []


def test_source_one_maps_back_to_line_four(monkeypatch):
    requests = mock_ollama(monkeypatch, ANSWER)
    assert loan_desk.ask(BOOK, QUESTION, model="local") == "Two weeks. [loans.txt:4]"
    assert requests == [
        {
            "question": QUESTION,
            "evidence": [
                {"source_id": 1, "text": "The telescope loan period is fourteen days."},
                {"source_id": 2, "text": "The camera loan period is seven days."},
            ],
        }
    ]


def test_related_passages_can_leave_a_question_unanswered(monkeypatch):
    requests = mock_ollama(monkeypatch, None)
    result = loan_desk.ask(BOOK, "What is the telescope deposit?", model="local")
    assert result == "Insufficient evidence."
    assert len(requests) == 1


@pytest.mark.parametrize(
    "change",
    [
        {"source_id": 0, "quote": "period is seven days"},
        {"source_id": 3},
        {"source_id": 2},
        {"quote": "period is twenty days"},
        {"quote": "d is f"},
        {"quote": "riod is fourteen days"},
        {"quote": "period is fourteen da"},
        {"quote": "fourteen days."},
    ],
)
def test_rejects_bad_references_and_quotes(monkeypatch, change):
    mock_ollama(monkeypatch, ANSWER | change)
    with pytest.raises(ValueError):
        loan_desk.ask(BOOK, QUESTION, model="local")
