"""Opt-in real all-minilm benchmark on the same ten reviewed notes."""

from pathlib import Path

from common.nasa_search import load_bundle, search
from common.vectors import VectorStore

CASES = [
    ("Which device checks remaining fuel?", "RFMG would gauge propellant"),
    ("Which sensor tracks leftover fuel?", "RFMG would gauge propellant"),
    ("Which camera captures flying soil?", "SCALPSS would photograph dust"),
    ("IM-1 landing site", "Malapert A"),
    ("Artemis I objectives", "heat shield"),
]


def position(sources, answer):
    return next((i for i, s in enumerate(sources, 1) if answer in s.text), None)


def test_semantic_retrieval():
    notes = load_bundle()
    store = VectorStore(notes)
    for question, answer in CASES:
        baseline = search(question, notes, Path("data"), notes_only=True)
        semantic = [source for _, source in store.rank(question)]
        before = position(baseline, answer)
        after = position(semantic, answer)
        print(question, "word rank", before, "vector rank", after)
        assert after is not None
        if "fuel" in question:
            assert before is None and after == 1
    assert not store.rank("IM-2 landing site")
