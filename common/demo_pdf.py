"""Read the shared CubeSat evidence directly from the pinned Artemis I press kit."""

from pathlib import Path

import httpx2
from pypdf import PdfReader
from pypdf.errors import PdfReadError

from common.nasa_search import Evidence
from fetch_nasa_data import ensure_source

ARTEMIS = "artemis_i_press_kit.pdf"
EXCERPTS = (
    ("How much do CubeSats weigh?", 20, "weigh about 25 pounds (11 kilograms) each"),
    ("How many CubeSats?", 11, "deploying the 10 CubeSats riding inside the Orion stage adapter"),
)


def cubesat_evidence(directory: Path) -> list[Evidence]:
    """Require both excerpts on their exact physical pages before the live demo."""
    path = directory / ARTEMIS
    results = []
    try:
        ensure_source(path)
        with path.open("rb") as source:
            reader = PdfReader(source)
            for question, page, excerpt in EXCERPTS:
                text = " ".join(reader.pages[page - 1].extract_text().split())
                if excerpt not in text:
                    raise ValueError(f"Missing CubeSat evidence on {ARTEMIS} page {page}.")
                results.append(Evidence(question, excerpt, ARTEMIS, (page,)))
    except (httpx2.HTTPError, PdfReadError, IndexError) as exc:
        raise ValueError(f"Cannot load {ARTEMIS}. Check the PDF with 'make fetch-data'.") from exc
    return results
