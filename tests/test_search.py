"""Acceptance questions and real PDF extraction, independent of the NASA downloads."""

from pathlib import Path

import pytest
from pypdf import PdfWriter
from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject

import ingest
from common.nasa_search import Evidence, Note, load_bundle, search
from common.pdf_index import INDEX, build_index, search_pages


@pytest.mark.parametrize(
    ("question", "page", "fact"),
    [
        ("How does NASA manage technical risk?", 149, "RIDM"),
        ("Artemis I mission objectives and success metrics", 3, "heat shield"),
        ("How many CubeSats on Artemis I?", 3, "10 CubeSats"),
        ("What was budgeted for Artemis I?", 8, "no itemized mission budget"),
        ("What does NASA buy under CLPS?", 4, "lunar delivery service"),
        ("Where was IM-1 intended to land?", 5, "Malapert A"),
        ("What did RFMG measure?", 10, "propellant"),
        ("What are the primary systems engineering processes?", 11, "17 processes"),
        ("What is the difference between verification and validation?", 21, "requirements"),
        ("How do teams agree on stakeholder expectations?", 56, "Interview"),
        ("What are the environmental and safety considerations?", 34, "orbital debris"),
    ],
)
def test_answer_from_notes_without_downloads(tmp_path, question, page, fact):
    top = search(question, load_bundle(), tmp_path)[0]
    assert top.pages[0] == page and fact in top.text
    assert top.citation().endswith(f"#page={page}")
    assert not list(tmp_path.iterdir())


@pytest.mark.parametrize(
    "question",
    ["Artemis II objectives", "IM-2 landing site", "Phase B", "quasizygomatic", "what is the"],
)
def test_no_wrong_mission_or_unrelated_match(question, tmp_path):
    assert not search(question, load_bundle(), tmp_path)


def make_pdf(path: Path, words: str) -> None:
    writer = PdfWriter()
    writer.add_blank_page(width=600, height=800)
    page = writer.add_blank_page(width=600, height=800)
    font = DictionaryObject(
        {
            NameObject("/Type"): NameObject("/Font"),
            NameObject("/Subtype"): NameObject("/Type1"),
            NameObject("/BaseFont"): NameObject("/Helvetica"),
        }
    )
    page[NameObject("/Resources")][NameObject("/Font")] = DictionaryObject(
        {NameObject("/F1"): font}
    )
    content = DecodedStreamObject()
    content.set_data(f"BT /F1 12 Tf 40 700 Td ({words}) Tj ET".encode("ascii"))
    page[NameObject("/Contents")] = content
    writer.write(path)


def test_note_keywords_do_not_hide_indexed_facts(tmp_path):
    note = Note(Evidence("Costs", "No itemized budget.", "costs.pdf", (1,)), "CubeSats")
    for name, text in [
        ("a.pdf", "CubeSats are small."),
        ("b.pdf", "CubeSats are light."),
        ("c.pdf", "10 CubeSats planned."),
        ("d.pdf", "CubeSats have radios."),
    ]:
        make_pdf(tmp_path / name, text)
    build_index(tmp_path)

    results = search("How many CubeSats?", [note], tmp_path)
    assert results[0] == note.source
    assert len(results) <= 4
    assert any(hit.pdf == "c.pdf" and "10 CubeSats" in hit.text for hit in results)


def test_ingestion_and_query_are_repeatable(tmp_path):
    directory = tmp_path / "Test documents #1"
    directory.mkdir()
    source = directory / "Sample.PDF"
    make_pdf(source, "Phase B begins at sunrise. IM-2 landing site is Shackleton.")
    original = source.read_bytes()
    assert build_index(directory) == (1, 2)
    assert ingest.main(["--data-dir", str(directory)]) == 0
    assert source.read_bytes() == original
    for query in ["What is Phase B?", "Where is the IM-2 landing site?", 'Sunrise "(*:*']:
        (result,) = search(query, load_bundle(), directory)
        assert result.pages == (2,) and "Shackleton" in result.text
        assert result.citation() == "Sample.PDF · PDF page 2"
    assert search_pages(directory, ['NEAR("quoted")'], 1) == []
    assert search("sunrise", [], directory, pdf_only=True)[0].pdf == source.name


def test_empty_invalid_or_changed_sources_never_replace_good_index(tmp_path, capsys):
    assert ingest.main(["--data-dir", str(tmp_path)]) == 1
    assert "No PDFs" in capsys.readouterr().err
    source = tmp_path / "sample.pdf"
    make_pdf(source, "A lunar eclipse.")
    build_index(tmp_path)
    original = (tmp_path / INDEX).read_bytes()
    broken = tmp_path / "corrupt.pdf"
    broken.write_bytes(b"broken")
    assert ingest.main(["--data-dir", str(tmp_path)]) == 1
    assert "corrupt.pdf" in capsys.readouterr().err
    assert (tmp_path / INDEX).read_bytes() == original
    with pytest.raises(ValueError, match="changed"):
        search_pages(tmp_path, ["lunar"], 1)
    broken.unlink()
    make_pdf(source, "A solar eclipse.")
    with pytest.raises(ValueError, match="changed"):
        search_pages(tmp_path, ["lunar"], 1)
    build_index(tmp_path)
    assert search_pages(tmp_path, ["lunar"], 1) == []
    assert len(search_pages(tmp_path, ["solar"], 1)) == 1
    source.unlink()
    with pytest.raises(ValueError, match="changed"):
        search_pages(tmp_path, ["solar"], 1)


def test_reject_fake_nasa_documents_and_links(tmp_path):
    path = tmp_path / "clps_press_kit.pdf"
    make_pdf(path, "Not the real press kit")
    with pytest.raises(ValueError, match="edition"):
        build_index(tmp_path)
    (tmp_path / "alias.pdf").symlink_to(path)
    with pytest.raises(ValueError, match="regular"):
        build_index(tmp_path)


def test_blank_pdf_fails_instead_of_reporting_success(tmp_path):
    writer = PdfWriter()
    writer.add_blank_page(width=100, height=100)
    writer.write(tmp_path / "scan.pdf")
    with pytest.raises(ValueError, match="OCR"):
        build_index(tmp_path)
    assert not (tmp_path / INDEX).exists()
