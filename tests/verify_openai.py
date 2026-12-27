"""Opt-in, billable acceptance tests. Only the public bundle is eligible for transmission."""

import re

import pytest

from common.answers import INSUFFICIENT, synthesize
from common.config import AppConfig
from common.nasa_search import load_bundle, search


@pytest.mark.parametrize(
    ("question", "citation", "keywords"),
    [
        (
            "What were the planned objectives of Artemis I?",
            "artemis_i_press_kit.pdf",
            ("heat shield",),
        ),
        (
            "What does NASA buy under CLPS?",
            "clps_press_kit.pdf",
            ("lunar|moon", "deliver|transport"),
        ),
        ("How does NASA manage technical risk?", "nasa_se_handbook.pdf", ("risk",)),
        ("What was the exact, measured peak temperature on the actual Artemis I flight?", None, ()),
    ],
)
def test_openai_answers_public_questions(tmp_path, question, citation, keywords):
    evidence = search(question, load_bundle(), tmp_path)
    assert evidence
    answer = synthesize(question, evidence, AppConfig.load())
    if citation is None:
        assert answer == INSUFFICIENT
    else:
        assert citation in answer and "#page=" in answer
        prose = answer.split("\n\n")[0]
        assert all(re.search(term, prose, re.IGNORECASE) for term in keywords), answer
