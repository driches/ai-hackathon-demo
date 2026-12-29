"""Opt-in local all-minilm tests. Prepare the NASA index with ingest.py --embed ollama."""

from pathlib import Path

from common.nasa_search import search
from common.pdf_index import build_index
from common.pdf_vectors import rank_pdf
from examples.make_lab_pdf import write_manual


def compare(directory, question):
    lexical = search(question, [], directory, pdf_only=True)
    semantic = [source for _, source in rank_pdf(directory, question)]
    print(question, [[(s.pdf, s.pages) for s in hits] for hits in [lexical, semantic]])
    return lexical, semantic


def test_manual(tmp_path):
    write_manual(tmp_path / "manual.pdf")
    for _ in range(2):
        build_index(tmp_path, vectors=True)
        words, vectors = compare(tmp_path, "How can trekkers avoid freezing?")
        assert not words and vectors[0].pages == (2,) and "blankets" in vectors[0].text
        for hits in compare(tmp_path, "XR-7"):
            assert hits[0].pages == (1,) and "solar panel" in hits[0].text
        assert compare(tmp_path, "Where do penguins breed?") == ([], [])


def test_nasa():
    directory = Path("data")
    words, vectors = compare(directory, "Which device checks remaining fuel?")
    assert not words
    assert any(
        s.pdf == "clps_press_kit.pdf" and s.pages == (12,) and "RFMG is a fuel gauge" in s.text
        for s in vectors
    )
    for hits in compare(directory, "RFMG"):
        assert hits[0].pdf == "clps_press_kit.pdf" and hits[0].pages == (12,)
    assert compare(directory, "IM-999 landing site") == ([], [])
