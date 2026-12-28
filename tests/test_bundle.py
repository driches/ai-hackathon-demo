"""Check the published notes without downloading PDFs or contacting a model."""

import re

from common.nasa_search import BUNDLE, LINK, load_bundle
from fetch_nasa_data import SHA256, URLS


def test_metadata_matches_source_catalog():
    notes = load_bundle()  # Validates the metadata schema and each PDF/URL pair.
    assert {note.source.pdf for note in notes} == URLS.keys() == SHA256.keys()
    assert len({note.source.title for note in notes}) == len(notes)
    for note in notes:
        source = note.source
        assert source.title.strip() and source.text.strip() and note.keywords.strip()
        assert source.pages == tuple(sorted(set(source.pages)))
        assert source.citation().endswith(f"{URLS[source.pdf]}#page={source.pages[0]}")


def test_index_and_cross_links_cover_every_concept():
    files = {p.name: p.read_text(encoding="utf-8") for p in BUNDLE.glob("*.md")}
    concepts = files.keys() - {"index.md", "log.md"}
    for reserved in ("index.md", "log.md"):
        assert not files[reserved].startswith("---")

    listed = [name for _, name in LINK.findall(files["index.md"]) if name != "log.md"]
    assert sorted(listed) == sorted(concepts)  # Each concept exactly once.

    inbound = set()
    valid_targets = {f"/{file}" for file in files}
    for name, text in files.items():
        # Check every Markdown target, including malformed links the loader would ignore.
        for target in re.findall(r"\]\(([^)]*)\)", text):
            assert target in valid_targets, (name, target)
            if name in concepts and target != f"/{name}":
                inbound.add(target[1:])
    assert concepts <= inbound, f"Unreferenced concepts: {concepts - inbound}"
