"""Disposable full-text index for questions outside the reviewed notes."""

import hashlib
import re
import sqlite3
from contextlib import closing, contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory

from pypdf import PdfReader

from fetch_nasa_data import SHA256

INDEX = ".nasa-pages.sqlite3"


def _sources(directory: Path) -> dict[str, str]:
    manifest = {}
    for path in sorted(directory.glob("*")):
        if path.suffix.lower() != ".pdf" or path.name.startswith("."):
            continue
        if path.is_symlink() or not path.is_file():
            raise ValueError(f"Expected a regular PDF at {path}")
        with path.open("rb") as file:
            digest = hashlib.file_digest(file, "sha256").hexdigest()
        if path.name in SHA256 and SHA256[path.name] != digest:
            raise ValueError(f"Unexpected edition of {path.name}. Check the NASA source.")
        manifest[path.name] = digest
    return manifest


def _extract(db: sqlite3.Connection, path: Path) -> tuple[int, int]:
    with path.open("rb") as file:
        document = PdfReader(file)
        if document.is_encrypted:
            raise ValueError("Encrypted PDFs are unsupported")
        count = 0
        for number, page in enumerate(document.pages, start=1):
            text = re.sub(r"(?<=\w)-\s*\n(?=\w)", "", page.extract_text())
            text = " ".join(text.split())
            if text:
                db.execute("INSERT INTO pages VALUES (?, ?, ?)", (path.name, number, text))
                count += 1
        if not count:
            raise ValueError("No selectable text found. Apply OCR to a copy first.")
        return count, len(document.pages)


def build_index(directory: Path, *, vectors: bool = False) -> tuple[int, int]:
    """Publish one complete snapshot, preserving the previous index on any failure."""
    sources = _sources(directory)
    if not sources:
        raise ValueError(f"No PDFs in {directory}. Run 'make fetch-data' or add a PDF.")
    indexed = total = 0
    with TemporaryDirectory(dir=directory) as staging:
        target = Path(staging) / INDEX
        with closing(sqlite3.connect(target)) as db, db:
            db.execute("CREATE TABLE sources (name TEXT PRIMARY KEY, digest TEXT)")
            db.executemany("INSERT INTO sources VALUES (?, ?)", sources.items())
            db.execute(
                "CREATE VIRTUAL TABLE pages USING fts5("
                "filename UNINDEXED, number UNINDEXED, body, tokenize='porter unicode61')"
            )
            for name in sources:
                try:
                    count, pages = _extract(db, directory / name)
                except Exception as exc:
                    # Malformed PDFs may raise parser-specific or built-in exceptions.
                    raise ValueError(f"Could not index {name}. {exc}") from exc
                indexed += count
                total += pages
            if vectors:
                from common.pdf_vectors import build_vectors

                build_vectors(db)
        if sources != _sources(directory):
            raise ValueError("PDFs changed during ingestion. Run 'make ingest' again.")
        target.replace(directory / INDEX)
    return indexed, total


def search_pages(directory: Path, terms: list[str], limit: int) -> list[tuple[str, int, str]]:
    """Read existing pages only. Always quote terms so questions cannot become FTS syntax."""
    path = directory / INDEX
    if not terms or not path.exists():
        return []
    expression = " OR ".join('"' + term.replace('"', '""') + '"' for term in terms)
    with open_index(directory) as db:
        results = db.execute(
            "SELECT filename, number, body, snippet(pages, 2, '', '', '', 60) FROM pages "
            "WHERE pages MATCH ? ORDER BY rank, filename, number LIMIT ?",
            (expression, limit),
        ).fetchall()
    return [(file, n, _excerpt(text, hit)) for file, n, text, hit in results]


def _excerpt(text: str, hit: str) -> str:
    # FTS often ends at the matched heading. Include the answer that follows it.
    before, _, after = text.partition(hit)
    left = before.rsplit(maxsplit=12)
    right = after.split(maxsplit=32)
    start = len(left[0]) if len(left) > 12 else 0
    end = len(text) - len(right[-1]) if len(right) > 32 else len(text)
    end = min(end, start + 2400)
    return ("… " if start else "") + text[start:end].strip() + (" …" if end < len(text) else "")


@contextmanager
def open_index(directory: Path):
    path = directory / INDEX
    if path.is_symlink() or not path.is_file():
        raise ValueError(
            "Missing or invalid PDF index. Run ingest.py first (include --embed ollama for vectors)."
        )
    with closing(sqlite3.connect(f"{path.resolve().as_uri()}?mode=ro", uri=True)) as db:
        if dict(db.execute("SELECT name, digest FROM sources")) != _sources(directory):
            raise ValueError(
                "PDFs changed since indexing. Rebuild with ingest.py (include --embed ollama for vectors)."
            )
        yield db
