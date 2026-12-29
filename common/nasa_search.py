"""Find reviewed notes first, then look for missing details in PDF pages."""

import re
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

import yaml
from pydantic import BaseModel, Field, PositiveInt

from common.pdf_index import INDEX, search_pages
from fetch_nasa_data import URLS

BUNDLE = Path(__file__).resolve().parents[1] / "knowledge"
LINK = re.compile(r"\[([^\]]+)\]\(/([\w-]+\.md)\)")
IDENTIFIER = re.compile(r"\b(?:artemis (?:[ivx]+|\d+)|phase [a-f]|trl \d+|[a-z]+-\d+)\b")
TOKEN = re.compile(IDENTIFIER.pattern + r"|[^\W_]+")
STOP_WORDS = frozenset(
    """a about an and are as at be by can could did do does for from give had has have how
    i in is it its key list many me mentioned much nasa of on or please primary recommend recommended
    summarize tell that the their these they this to under was were what when where which
    who why will with would describe document documents documentation""".split()  # noqa: SIM905
)


class Metadata(BaseModel):
    type: str
    title: str
    description: str
    tags: list[str]
    timestamp: datetime
    resource: str
    pdf: str
    pages: list[PositiveInt] = Field(min_length=1)


@dataclass(frozen=True)
class Evidence:
    title: str
    text: str
    pdf: str
    pages: tuple[int, ...]

    def citation(self) -> str:
        pages = ", ".join(map(str, self.pages))
        url = URLS.get(self.pdf)
        link = f"  {url}#page={self.pages[0]}" if url else ""
        return f"{self.pdf} · PDF {'page' if len(self.pages) == 1 else 'pages'} {pages}{link}"


@dataclass(frozen=True)
class Note:
    source: Evidence
    keywords: str


def load_bundle(root: Path = BUNDLE) -> list[Note]:
    index = (root / "index.md").read_text(encoding="utf-8")
    names = [name for _, name in LINK.findall(index) if name != "log.md"]
    notes = []
    for name in names:
        path = root / name
        if path.is_symlink():
            raise ValueError(f"Unexpected symlink in knowledge bundle. Check {name}.")
        header, sep, body = path.read_text(encoding="utf-8").partition("\n---\n")
        if not sep or not header.startswith("---\n") or not body.strip():
            raise ValueError(f"Missing frontmatter or note body in {name}")
        meta = Metadata.model_validate(yaml.safe_load(header))
        if URLS.get(meta.pdf) != meta.resource:
            raise ValueError(f"Unknown source or wrong edition in {name}")
        text = LINK.sub(r"\1", body)
        source = Evidence(meta.title, " ".join(text.split()), meta.pdf, tuple(meta.pages))
        notes.append(Note(source, " ".join([*meta.tags, meta.description])))
    if not notes:
        raise ValueError("The knowledge index contains no notes.")
    return notes


def terms(text: str) -> list[str]:
    words = TOKEN.findall(" ".join(text.casefold().split()))
    return list(dict.fromkeys(w for w in words if w not in STOP_WORDS and len(w) > 1))


def _matches(wanted: set[str], text: str, *, pdf: bool = False) -> set[str]:
    # A broad "Artemis" query can match "Artemis I", but never the reverse.
    words = set(terms(text))
    words |= {word.split()[0] for word in words if " " in word}
    if pdf:
        # SQLite also finds inflections. Keep plural hits when reranking.
        words |= {word.removesuffix("s") for word in words} | {word + "s" for word in words}
    return wanted & words


def search(
    question: str,
    notes: list[Note],
    directory: Path,
    *,
    pdf_only: bool = False,
    notes_only: bool = False,
) -> list[Evidence]:
    """Return at most four pieces of evidence, ordered by relevance."""
    if not question.strip() or len(question) > 2000:
        raise ValueError("Ask a question of 1 to 2,000 characters.")
    if pdf_only and not (directory / INDEX).is_file():
        raise ValueError("No PDF index. Run 'make fetch-data' and 'make ingest' first.")
    query = terms(question)[:32]
    wanted = set(query)
    identifiers = {word for word in wanted if IDENTIFIER.fullmatch(word)}
    ranked = []
    for note in [] if pdf_only else notes:
        title = _matches(wanted, note.source.title)
        keywords = _matches(wanted, note.keywords)
        matched = title | keywords | _matches(wanted, note.source.text)
        if matched and (not identifiers or identifiers & matched):
            score = 4 * len(title) + 2 * len(keywords) + len(matched)
            ranked.append((score, matched, note.source))
    ranked.sort(key=lambda row: row[0], reverse=True)
    matches = [source for score, _, source in ranked if score >= ranked[0][0] * 0.65][:3]
    if query and not notes_only:
        # A heading such as "IM-1" must not satisfy a question about "IM-2".
        pages = []
        for file, number, text in search_pages(directory, query, 8):
            hits = _matches(wanted, text, pdf=True)
            if identifiers and not identifiers.intersection(hits):
                continue
            # Keep the note's subject in view. Matching only a missing word
            # such as "weight" can bring back unrelated engineering sections.
            if ranked and not ranked[0][1].intersection(hits):
                continue
            pages.append((len(hits), Evidence("PDF excerpt", text.strip(), file, (number,))))
        pages.sort(key=lambda row: row[0], reverse=True)
        if pages:
            best = pages[0][0]
            if not identifiers and best * 3 < len(wanted):
                return matches
            excerpts = [page for score, page in pages if score == best]
            if not ranked:
                return excerpts[:4]
            if ranked[0][1] == wanted:
                # A tag can match the whole query without supplying the fact.
                # Fill remaining slots only with pages matching every term.
                return (matches + excerpts)[:4] if best == len(wanted) else matches
            if best > len(ranked[0][1]):
                # Preserve the strongest reviewed topic and make room for
                # pages covering more of the question than any single note.
                if _matches(wanted, matches[0].title):
                    return [matches[0], *excerpts[:3]]
                return [*excerpts[:3], matches[0]]
            matches += excerpts[:1]
    return matches[:4]
