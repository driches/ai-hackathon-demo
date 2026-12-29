"""Offline PDF vector lifecycle using real PDFs and tiny stand-in embeddings."""

import pytest
from pypdf import PdfWriter

import ingest
import main
from common import pdf_vectors
from common.pdf_index import INDEX, build_index, open_index
from examples.make_lab_pdf import write_manual


@pytest.fixture
def manual(tmp_path, monkeypatch):
    write_manual(tmp_path / "manual.pdf")
    monkeypatch.setattr(pdf_vectors, "model_digest", lambda url: "v1")
    calls = []

    def embed(url, texts):
        calls.append(texts)
        return [[1, 0] if "blankets" in t or "freezing" in t else [0, 1] for t in texts]

    monkeypatch.setattr(pdf_vectors, "embed", embed)
    return calls


def test_reopen_and_rebuild(manual, tmp_path, capsys):
    args = ["--data-dir", str(tmp_path), "--embed", "ollama"]
    for _ in range(2):
        assert ingest.main(args) == 0
        with open_index(tmp_path) as db:
            assert db.execute("SELECT page FROM chunks ORDER BY page").fetchall() == [(1,), (2,)]
        assert main.main([*args, "--pdf", "--rankings", "How can trekkers avoid freezing?"]) == 0
        baseline, vectors = capsys.readouterr().out.split("Vector matches")
        assert "No matching evidence" in baseline
        assert "blankets" in vectors and "manual.pdf · PDF page 2" in vectors
    assert [len(batch) for batch in manual] == [2, 1, 2, 1]


def test_fail_closed(manual, tmp_path, monkeypatch):
    build_index(tmp_path)
    with pytest.raises(ValueError, match="No PDF vectors"):
        pdf_vectors.rank_pdf(tmp_path, "XR-7")
    build_index(tmp_path, vectors=True)
    original = (tmp_path / INDEX).read_bytes()

    def fail(*args):
        raise RuntimeError("offline")

    monkeypatch.setattr(pdf_vectors, "embed", fail)
    with pytest.raises(RuntimeError, match="offline"):
        build_index(tmp_path, vectors=True)
    assert (tmp_path / INDEX).read_bytes() == original
    monkeypatch.setattr(pdf_vectors, "model_digest", lambda url: "v2")
    with pytest.raises(ValueError, match="model changed"):
        pdf_vectors.rank_pdf(tmp_path, "XR-7")
    (tmp_path / "manual.pdf").write_bytes(b"changed")
    with pytest.raises(ValueError, match="PDFs changed"):
        pdf_vectors.rank_pdf(tmp_path, "XR-7")


def test_scanned_document(manual, tmp_path):
    writer = PdfWriter()
    writer.add_blank_page(width=100, height=100)
    writer.write(tmp_path / "scan.pdf")
    with pytest.raises(ValueError, match="OCR"):
        build_index(tmp_path, vectors=True)
    assert not manual and not (tmp_path / INDEX).exists()


def test_overlapping_chunks_preserve_physical_pages():
    import sqlite3
    from contextlib import closing

    with closing(sqlite3.connect(":memory:")) as db:
        db.execute("CREATE TABLE pages(filename, number, body)")
        db.execute("INSERT INTO pages VALUES ('file.pdf', 2, ?)", ("A" * 200 + "B" * 200,))
        db.execute("INSERT INTO pages VALUES ('file.pdf', 4, 'Final page')")
        first, second, last = list(pdf_vectors.passages(db))
    assert first == ("file.pdf", 2, "A" * 200 + "B" * 20)
    assert second == ("file.pdf", 2, "A" * 20 + "B" * 200)
    assert last == ("file.pdf", 4, "Final page")
