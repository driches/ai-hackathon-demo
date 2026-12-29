# /// script
# requires-python = ">=3.12"
# dependencies = ["markdown-it-py==4.0.0", "pygments==2.19.2"]
# ///
"""Build an offline reader from the same Markdown pages used on GitHub."""

import base64
import re
from html import escape
from pathlib import Path
from urllib.parse import unquote, urlsplit

from markdown_it import MarkdownIt
from pygments import highlight
from pygments.formatters import HtmlFormatter
from pygments.lexers import BashLexer, JsonLexer, PythonLexer

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
OUTPUT = ROOT / "reports" / "field-guide.html"

# The order here also sets the previous/next links.
CONTENTS = {
    "Start here": [
        ("welcome", "Field guide", "docs/learn/README.md"),
        ("terminal", "Your first command", "docs/learn/terminal.md"),
        ("python", "Reading Python", "docs/learn/python.md"),
    ],
    "From documents to answers": [
        ("documents", "Documents & SQLite", "docs/learn/documents.md"),
        ("retrieval", "Retrieval & ranking", "docs/learn/retrieval.md"),
        ("models", "Language models", "docs/learn/models.md"),
        ("workflow", "The AI workflow", "docs/learn/workflow.md"),
        ("citations", "Checking citations", "docs/learn/citations.md"),
    ],
    "Testing and sharing": [
        ("testing", "Testing answers", "docs/learn/testing.md"),
        ("docker", "Docker", "docs/learn/docker.md"),
        ("mcp", "MCP tools", "docs/learn/mcp.md"),
    ],
    "Hands-on tutorials": [
        ("use", "Use the NASA app", "docs/tutorial.md"),
        ("build", "Build a library app", "docs/tutorial-build.md"),
    ],
    "Reference": [
        ("setup", "Project README", "README.md"),
        ("commands", "Commands & settings", "docs/README.md"),
        ("demo", "Presenter walkthrough", "docs/demo.md"),
        ("integrations", "Docker & MCP", "docs/integrations.md"),
        ("errors", "Troubleshooting", "docs/troubleshooting.md"),
        ("code", "Developer guide", "common/README.md"),
        ("tests", "Test guide", "tests/README.md"),
    ],
}
PAGES = [page for group in CONTENTS.values() for page in group]
ROUTES = {ROOT / path: key for key, _, path in PAGES}


def link(page: Path, href: str) -> str:
    target = urlsplit(href)
    if target.scheme or target.netloc:
        return href
    file = (page.parent / unquote(target.path)).resolve() if target.path else page
    if not file.is_file():
        raise ValueError(f"Missing link in {page.name}: {href}")
    if file in ROUTES:
        anchor = "--" + target.fragment if target.fragment else ""
        return "#" + ROUTES[file] + anchor
    # Links to the checkout's source files stay relative to reports/.
    return "../" + file.relative_to(ROOT).as_posix()


def picture(page: Path, src: str) -> str:
    path = (page.parent / src).resolve()
    path.relative_to(ROOT / "docs/art")
    mime = {".jpg": "jpeg", ".svg": "svg+xml"}[path.suffix]
    return f"data:image/{mime};base64," + base64.b64encode(path.read_bytes()).decode()


def colour(code, language, _attrs):
    lexer = {"sh": BashLexer, "python": PythonLexer, "json": JsonLexer}.get(language)
    return highlight(code, lexer(), HtmlFormatter(nowrap=True)) if lexer else escape(code)


def chapter(index: int) -> str:
    key, label, name = PAGES[index]
    page = ROOT / name
    text = page.read_text(encoding="utf-8")
    # The reader has its own continuous chapter navigation.
    text = re.sub(r"^\[Learning guide\].*\n", "", text, flags=re.MULTILINE)
    text = re.sub(r"\n(?:\*\*Next\*\* · |\[Next · )[^\n]+\s*$", "", text)
    md = MarkdownIt("commonmark", {"html": False, "highlight": colour}).enable("table")
    tokens = md.parse(text)
    for i, token in enumerate(tokens):
        if token.type == "heading_open":
            title = tokens[i + 1].content.lower()
            slug = re.sub(r"[^\w -]", "", title).replace(" ", "-")
            token.attrSet("id", f"{key}--{slug}")
        for child in token.children or []:
            if child.type == "link_open":
                child.attrSet("href", link(page, child.attrGet("href")))
            if child.type == "image":
                src = child.attrGet("src")
                child.attrSet("class", "plate" if src.endswith(".svg") else "art")
                child.attrSet("src", picture(page, src))

    body = md.renderer.render(tokens, md.options, {})
    pager = []
    for step, prefix in ((-1, "← Previous"), (1, "Next →")):
        if 0 <= index + step < len(PAGES):
            dest, title, _ = PAGES[index + step]
            pager.append(f'<a href="#{dest}"><small>{prefix}</small>{escape(title)}</a>')
    return (
        f'<article id="{key}" tabindex="-1" aria-label="{escape(label)}">'
        f'<div class="folio">NASA document Q&amp;A <span>/</span> {index + 1:02}</div>'
        f"{body}<footer>{''.join(pager)}</footer></article>"
    )


def build():
    menu = []
    for group, pages in CONTENTS.items():
        links = "".join(f'<a href="#{key}">{escape(label)}</a>' for key, label, _ in pages)
        menu.append(f"<section><h2>{group}</h2>{links}</section>")
    chapters = "".join(chapter(i) for i in range(len(PAGES)))
    html = (HERE / "reader.html").read_text(encoding="utf-8")
    html = html.replace("/*styles*/", (HERE / "reader.css").read_text(encoding="utf-8"))
    html = html.replace("/*script*/", (HERE / "reader.js").read_text(encoding="utf-8"))
    html = html.replace("<!--menu-->", "".join(menu)).replace("<!--chapters-->", chapters)
    ids = set(re.findall(r' id="([^"]+)"', html))
    missing = set(re.findall(r' href="#([^"]+)"', html)) - ids
    if missing:
        raise ValueError(f"Unknown chapter anchors: {sorted(missing)}")
    OUTPUT.parent.mkdir(exist_ok=True)
    OUTPUT.write_text(html, encoding="utf-8")
    print(f"Built {len(PAGES)} pages. Open {OUTPUT}")


if __name__ == "__main__":
    build()
