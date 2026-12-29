"""Store page-local passages alongside FTS5 in the same atomic snapshot."""

import json
import sqlite3
from itertools import batched
from pathlib import Path

import httpx

from common.nasa_search import Evidence
from common.pdf_index import open_index
from common.vectors import MODEL, embed, embedding_url, normalize, rank_rows

REBUILD = "Run 'uv run --locked python ingest.py --embed ollama' with the same --data-dir."


def model_digest(url: str) -> str:
    """A local tag can change even when the model name stays the same."""
    try:
        response = httpx.get(url + "/api/tags", trust_env=False, follow_redirects=False, timeout=10)
        response.raise_for_status()
        for model in response.json()["models"]:
            if model["name"] == MODEL + ":latest" and model["digest"]:
                return model["digest"]
    except (httpx.HTTPError, TypeError, ValueError, KeyError):
        pass
    raise RuntimeError("Check local Ollama and run 'ollama pull all-minilm'.")


def passages(db: sqlite3.Connection):
    """Stay within one physical page, overlapping by up to 40 characters."""
    for filename, page, text in db.execute("SELECT filename, number, body FROM pages"):
        start = 0
        while start < len(text):
            end = min(start + 220, len(text))
            if end < len(text):
                boundary = text.rfind(" ", start + 160, end)
                if boundary != -1:
                    end = boundary
            yield filename, page, text[start:end].strip()
            if end == len(text):
                break
            boundary = text.find(" ", end - 40, end)
            start = boundary + 1 if boundary != -1 else end - 40


def build_vectors(db: sqlite3.Connection):
    url = embedding_url()
    digest = model_digest(url)
    db.execute("CREATE TABLE embedding_model (name TEXT, digest TEXT, dimensions INTEGER)")
    db.execute("CREATE TABLE chunks (filename TEXT, page INTEGER, passage TEXT, vector TEXT)")
    dimensions = None
    for batch in batched(passages(db), 32):
        vectors = embed(url, [text for _, _, text in batch])
        for row, vector in zip(batch, vectors, strict=True):
            dimensions = dimensions or len(vector)
            if len(vector) != dimensions:
                raise RuntimeError("Inconsistent embedding dimensions.")
            db.execute("INSERT INTO chunks VALUES (?, ?, ?, ?)", (*row, json.dumps(vector)))
    if model_digest(url) != digest:
        raise RuntimeError("Embedding model changed during ingestion.")
    db.execute("INSERT INTO embedding_model VALUES (?, ?, ?)", (MODEL, digest, dimensions))


def rank_pdf(directory: Path, question: str):
    if not question.strip() or len(question) > 2000:
        raise ValueError("Ask a question of 1 to 2,000 characters.")
    with open_index(directory) as db:
        if not db.execute("SELECT 1 FROM sqlite_master WHERE name='embedding_model'").fetchone():
            raise ValueError("No PDF vectors. " + REBUILD)
        url = embedding_url()
        metadata = db.execute("SELECT name, digest, dimensions FROM embedding_model").fetchone()
        if not metadata:
            raise ValueError("Missing embedding metadata. " + REBUILD)
        name, digest, dimensions = metadata
        if name != MODEL or model_digest(url) != digest:
            raise ValueError("Embedding model changed. " + REBUILD)
        query = embed(url, [question])[0]
        if len(query) != dimensions:
            raise ValueError("Embedding dimensions changed. " + REBUILD)
        rows = (
            (Evidence("PDF excerpt", text, filename, (page,)), normalize(json.loads(vector)))
            for filename, page, text, vector in db.execute(
                "SELECT filename, page, passage, vector FROM chunks ORDER BY rowid"
            )
        )
        return rank_rows(question, query, rows)
