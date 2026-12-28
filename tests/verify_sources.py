"""After fetch and ingest, run pytest tests/verify_sources.py to check real citations."""

import sqlite3
from contextlib import closing
from pathlib import Path

from pypdf import PdfReader

from common.nasa_search import BUNDLE, LINK, load_bundle
from common.pdf_index import INDEX
from fetch_nasa_data import SHA256, verify_source

DATA = Path(__file__).resolve().parents[1] / "data"

# Each reviewed physical page has a distinctive term or figure. A changed edition or
# a moved reference calls for review, even if the new page still contains text.
ANCHORS = {
    "systems-engineering.md": {11: "guidance", 15: "17", 16: "integration"},
    "technical-risk.md": {149: "likelihood", 152: "RIDM", 153: "threshold"},
    "stakeholders.md": {56: "stakeholders", 57: "interviews", 58: "feedback"},
    "verification-validation.md": {21: "simulated"},
    "safety-environment.md": {34: "debris", 191: "environmental", 266: "assurance"},
    "artemis-i.md": {3: "uncrewed", 10: "25,000", 11: "splashdown"},
    "artemis-cost.md": {8: "costs", 20: "CubeSats"},
    "clps.md": {4: "delivery", 7: "$2.6 billion", 9: "higher-risk"},
    "im-1.md": {5: "12 payloads", 6: "Malapert A"},
    "im-1-payloads.md": {10: "LN-1", 11: "SCALPSS", 12: "RFMG"},
}


def _compact(text: str) -> str:
    # Ingestion removes line-end hyphens and collapses PDF whitespace.
    return "".join(text.split()).replace("-", "")


def test_real_pdf_citations_and_index():
    index = (DATA / INDEX).as_uri() + "?mode=ro"
    listing = (BUNDLE / "index.md").read_text(encoding="utf-8")
    names = [name for _, name in LINK.findall(listing) if name != "log.md"]
    assert sorted(names) == sorted(ANCHORS)
    with closing(sqlite3.connect(index, uri=True)) as db:
        manifest = dict(db.execute("SELECT name, digest FROM sources"))
        readers = {}
        for pdf, digest in SHA256.items():
            verify_source(DATA / pdf)
            assert manifest.get(pdf) == digest, f"Rebuild index for {pdf}"
            readers[pdf] = PdfReader(DATA / pdf)

        for name, note in zip(names, load_bundle(), strict=True):
            source = note.source
            assert source.pages == tuple(ANCHORS[name]), name
            for page, anchor in ANCHORS[name].items():
                ref = (source.pdf, page)
                original = readers[source.pdf].pages[page - 1].extract_text()
                rows = db.execute(
                    "SELECT body FROM pages WHERE filename = ? AND number = ?", ref
                ).fetchall()
                assert len(rows) == 1, ref
                indexed = rows[0][0]
                assert anchor.casefold() in indexed.casefold(), (ref, anchor)
                assert _compact(original) == _compact(indexed), ref


def test_search_includes_original_pages_for_reviewed_and_missing_details():
    from common.nasa_search import search

    notes = load_bundle()
    scenarios = [
        ("How many CubeSats?", "artemis_i_press_kit.pdf", 11, "10 CubeSats"),
        ("How much do CubeSats weigh?", "artemis_i_press_kit.pdf", 20, "25 pounds"),
        ("CubeSat weight", "artemis_i_press_kit.pdf", 20, "25 pounds"),
        ("What is the IM-2 landing site?", "clps_press_kit.pdf", 7, "Shackleton Connecting Ridge"),
        ("What is Phase B?", "nasa_se_handbook.pdf", 36, "PRELIMINARY DESIGN"),
        ("Which payloads are commercial?", "clps_press_kit.pdf", 12, "six payloads"),
    ]
    for question, pdf, page, quote in scenarios:
        results = search(question, notes, DATA)
        assert any(
            hit.pdf == pdf and hit.pages == (page,) and quote in hit.text for hit in results
        ), question
