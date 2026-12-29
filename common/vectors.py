"""A session-sized vector store for the reviewed NASA notes."""

import math
import re
from dataclasses import replace

import httpx

from common.config import AppConfig
from common.nasa_search import IDENTIFIER, Evidence, Note, terms

MODEL = "all-minilm"
MIN_SCORE = 0.20
Vector = list[float]


def chunks(notes: list[Note]) -> list[Evidence]:
    """Keep pairs of sentences together, preserving each note's citation."""
    passages = []
    for note in notes:
        sentences = re.split(r"(?<=[.!?]) +", note.source.text)
        for start in range(0, len(sentences), 2):
            text = " ".join(sentences[start : start + 2])
            passages.append(replace(note.source, text=text))
    return passages


def normalize(row: Vector) -> Vector:
    if not isinstance(row, list) or any(type(x) not in (int, float) for x in row):
        raise ValueError("Expected numeric coordinates")
    length = math.hypot(*row)
    if not math.isfinite(length) or length == 0:
        raise ValueError("Invalid vector length")
    return [x / length for x in row]


def embed(url: str, texts: list[str]) -> list[Vector]:
    """Send only text to a local embedding model. Reject partial batches."""
    try:
        response = httpx.post(
            url + "/api/embed",
            json={"model": MODEL, "input": texts, "truncate": False},
            trust_env=False,
            follow_redirects=False,
            timeout=60,
        )
        response.raise_for_status()
        rows = response.json()["embeddings"]
        if not isinstance(rows, list) or len(rows) != len(texts):
            raise ValueError("Incomplete batch")
        return [normalize(row) for row in rows]
    except (httpx.HTTPError, KeyError, ValueError, TypeError, OverflowError):
        raise RuntimeError(
            "Ollama embedding failed. Check OLLAMA_BASE_URL, start Ollama and run "
            "'ollama pull all-minilm'."
        ) from None


def embedding_url():
    config = AppConfig.load(provider="ollama", model=MODEL)
    config.validate_ai()
    return config.ollama_base_url


class VectorStore:
    def __init__(self, notes: list[Note]):
        self.url = embedding_url()
        self.notes = notes
        self.rows: list[tuple[Evidence, Vector]] = []

    def rank(self, question: str) -> list[tuple[float, Evidence]]:
        if not question.strip() or len(question) > 2000:
            raise ValueError("Ask a question of 1 to 2,000 characters.")
        query = embed(self.url, [question])[0]
        if not self.rows:
            passages = chunks(self.notes)
            vectors = embed(self.url, [p.title + " " + p.text for p in passages])
            if any(len(v) != len(query) for v in vectors):
                raise RuntimeError("Inconsistent embedding dimensions.")
            self.rows = list(zip(passages, vectors, strict=True))

        return rank_rows(question, query, self.rows)


def rank_rows(question, query, rows):
    identifiers = {word for word in terms(question) if IDENTIFIER.fullmatch(word)}
    hits = []
    for passage, vector in rows:
        if len(query) != len(vector):
            raise RuntimeError("Embedding dimensions changed. Restart the session.")
        if identifiers and not identifiers.issubset(terms(passage.title + " " + passage.text)):
            continue
        # Both vectors have length one, so their dot product is cosine similarity.
        score = math.sumprod(query, vector)
        if score >= MIN_SCORE:
            hits.append((score, passage))
    return sorted(hits, key=lambda hit: hit[0], reverse=True)[:4]
