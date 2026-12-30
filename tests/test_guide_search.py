"""Exercise the search validator without building the guide or contacting the website."""

import pytest

from docs.reader.check_site import Page, check_search

WORKFLOW = "/ai-agents-document-tools-tutorial/workflow/"


@pytest.fixture
def guide(tmp_path):
    page = tmp_path / "index.html"
    page.write_text(
        """<nav><h2>Contents</h2></nav>
        <article aria-label="Workflow">
          <h1 id="workflow--answers">Answers &amp; sources</h1>
          <p>Check the <strong>evidence</strong>.</p>
          <h2 id="workflow--checks">Checks</h2>
          <h3 id="workflow--code">Code</h3>
          <img class="plate plate-w450" alt="Follow a source.">
          <pre><code><span>source_id</span><span>:</span> int</code></pre>
          <footer>Next chapter</footer>
        </article>""",
        encoding="utf-8",
    )
    entries = [
        (WORKFLOW, "Answers & sources", "Check the evidence."),
        (WORKFLOW + "#workflow--checks", "Checks", ""),
        (WORKFLOW + "#workflow--code", "Code", "Follow a source. source_id: int"),
    ]
    return {WORKFLOW: Page(page)}, [
        {"title": "Workflow", "url": url, "heading": heading, "text": text}
        for url, heading, text in entries
    ]


def test_accepts_empty_parent_heading_and_highlighted_code(guide):
    pages, entries = guide
    check_search(pages, entries)


@pytest.mark.parametrize("html", ['<td style="text-align:right">42</td>', "<style>td{}</style>"])
def test_rejects_inline_styles_in_web_pages(tmp_path, html):
    page = tmp_path / "index.html"
    page.write_text(html, encoding="utf-8")
    with pytest.raises(SystemExit, match="Inline style"):
        Page(page)


def test_rejects_chapter_only_index(guide):
    pages, entries = guide
    with pytest.raises(SystemExit, match="Missing search targets"):
        check_search(pages, entries[:1])


def test_rejects_empty_index_bodies(guide):
    pages, entries = guide
    with pytest.raises(SystemExit, match="Search text"):
        check_search(pages, [dict(entry, text="") for entry in entries])


@pytest.mark.parametrize(
    ("field", "value", "error"),
    [
        ("url", WORKFLOW + "#workflow--checks", "duplicate search target"),
        ("url", WORKFLOW + "#workflow--missing", "Unknown"),
        ("title", "", "Search title"),
        ("heading", "Outdated", "Search heading"),
        ("text", "Follow a source.", "Search text"),
    ],
)
def test_rejects_corrupt_section_entry(guide, field, value, error):
    pages, entries = guide
    entries[-1][field] = value
    with pytest.raises(SystemExit, match=error):
        check_search(pages, entries)
