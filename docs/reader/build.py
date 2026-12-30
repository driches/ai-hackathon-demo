# /// script
# requires-python = ">=3.12"
# dependencies = ["markdown-it-py==4.0.0", "mmdr==0.4.3", "pygments==2.19.2"]
# ///
"""Build the offline reader or a crawlable site from the same Markdown pages."""

import argparse
import base64
import json
import re
import subprocess
import textwrap
from html import escape
from pathlib import Path
from urllib.parse import unquote, urlsplit
from xml.etree import ElementTree

import mmdr
from markdown_it import MarkdownIt
from pygments import highlight
from pygments.formatters import HtmlFormatter
from pygments.lexers import BashLexer, JsonLexer, PythonLexer

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
OUTPUT = ROOT / "reports" / "field-guide.html"
SITE = ROOT / "reports" / "site"
ORIGIN = "https://learn.douglasriches.com"
REPO = "https://github.com/driches/ai-hackathon-demo"
GUIDE_ROOT = "/ai-agents-document-tools-tutorial/"
TABLE_ALIGNMENTS = {
    "text-align:left": "align-left",
    "text-align:center": "align-center",
    "text-align:right": "align-right",
}

# Apply the reader's palette locally. GitHub can use its own light or dark theme.
THEME = """---
config:
  theme: base
  themeVariables:
    fontFamily: Arial, sans-serif
    primaryColor: '#fffdf7'
    primaryTextColor: '#10293c'
    primaryBorderColor: '#12646b'
    lineColor: '#ad3c1e'
    edgeLabelBackground: '#f6f3eb'
    actorBkg: '#d6ebe5'
    actorBorder: '#12646b'
    actorTextColor: '#10293c'
    signalColor: '#ad3c1e'
    signalTextColor: '#10293c'
  sequence:
    mirrorActors: false
---
"""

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
        ("lab", "Agents, MCP & vector RAG", "docs/learn/lab.md"),
        ("use", "Find and check evidence", "docs/tutorial.md"),
        ("build", "Build a library app", "docs/tutorial-build.md"),
    ],
    "Reference": [
        ("setup", "Setup & project README", "README.md"),
        ("commands", "Commands & settings", "docs/README.md"),
        ("demo", "Presenter walkthrough", "docs/demo.md"),
        ("integrations", "Docker & MCP", "docs/integrations.md"),
        ("errors", "Troubleshooting", "docs/troubleshooting.md"),
        ("code", "Developer guide", "common/README.md"),
        ("tests", "Test guide", "tests/README.md"),
        ("windows", "Windows setup", "docs/learn/windows.md"),
    ],
}
PAGES = [page for group in CONTENTS.values() for page in group]
ROUTES = {ROOT / path: key for key, _, path in PAGES}


GUIDE_TITLE = (
    (ROOT / "docs/learn/README.md").read_text(encoding="utf-8").splitlines()[0].removeprefix("# ")
)
GUIDE_BRAND = "AI Agents in Python<small>Illustrated field guide</small>"
# Keep existing web and offline bookmarks when a chapter gets a new title.
PUBLISHED_SLUGS = {
    "welcome": "a-field-guide-to-document-qa",
    "setup": "nasa-document-qa",
    "lab": "find-the-fuel-gauge",
    "use": "find-an-answer-in-nasa-documents",
}
TUTORIALS = [
    (
        GUIDE_ROOT,
        GUIDE_TITLE,
        (
            "Build a Python agent that decides when to open a file and when to ask for help. "
            "Then search NASA mission documents and check an AI answer against the original page."
        ),
        "orbit.jpg",
    ),
]


def project_links(online: bool) -> str:
    setup = (route("setup") if online else "") + "#setup--setup"
    return (
        f'<a href="{setup}">Project setup</a>'
        f'<a href="{REPO}">GitHub repo <span aria-hidden="true">↗</span></a>'
    )


def search_privacy(online: bool) -> str:
    commands = route("commands") if online else ""
    return (
        '<p id="search-privacy">Search runs in your browser. '
        f'<a href="{commands}#commands--search-and-privacy">Privacy and analytics</a></p>'
    )


def catalog(head: str) -> str:
    cards = []
    for path, title, description, image in TUTORIALS:
        resources = project_links(online=True) if path == GUIDE_ROOT else ""
        cards.append(
            '<div class="course-card">'
            f'<img src="{escape(path)}art/{escape(image)}" alt="">'
            f'<div class="course-copy"><h2>{escape(title)}</h2><p>{escape(description)}</p>'
            f'<div class="course-links"><a class="course" href="{escape(path)}">'
            f"Open tutorial →</a>{resources}</div></div></div>"
        )
    return read("catalog.html").format(
        head=head,
        icon=read("planet.svg"),
        cards="".join(cards),
        privacy=search_privacy(online=True),
    )


def route(key: str) -> str:
    return GUIDE_ROOT if key == "welcome" else f"{GUIDE_ROOT}{key}/"


def link(page: Path, href: str, revision: str) -> str:
    target = urlsplit(href)
    if target.scheme or target.netloc:
        return href
    file = (page.parent / unquote(target.path)).resolve() if target.path else page
    if not file.is_file():
        raise ValueError(f"Missing link in {page.name}: {href}")
    if file in ROUTES:
        key = ROUTES[file]
        if target.fragment:
            return (route(key) if revision else "") + f"#{key}--{target.fragment}"
        return route(key) if revision else "#" + key
    prefix = f"{REPO}/blob/{revision}/" if revision else "../"
    path = prefix + file.relative_to(ROOT).as_posix()
    if target.query:
        path += "?" + target.query
    if target.fragment:
        path += "#" + target.fragment
    return path


def picture(page: Path, src: str, revision: str) -> str:
    path = (page.parent / src).resolve()
    path.relative_to(ROOT / "docs/art")
    if path.suffix != ".jpg":
        raise ValueError(f"Use a Mermaid block for diagrams in {page.name}")
    if revision:
        return f"{GUIDE_ROOT}art/{path.name}"
    return "data:image/jpeg;base64," + base64.b64encode(path.read_bytes()).decode()


def diagram(source: str, styles: set[str]) -> str:
    # Keep each diagram isolated as an image, with its own SVG IDs and styles.
    svg = mmdr.render(THEME + source).svg()
    root = ElementTree.fromstring(svg)
    alt = root.findtext("{*}desc")
    if not root.findtext("{*}title") or not alt:
        raise ValueError(f"Mermaid diagram needs an accTitle and accDescr: {source}")
    # Keep the exact width limit without allowing inline styles on the public site.
    width = f"{float(root.attrib['viewBox'].split()[2]) * 1.25:g}"
    size = "plate-w" + width.replace(".", "-")
    styles.add(f".{size} {{max-width: {width}px}}")
    data = base64.b64encode(svg.encode()).decode()
    return f'<img class="plate {size}" alt="{escape(alt)}" src="data:image/svg+xml;base64,{data}">'


def colour(code, language, _attrs):
    lexer = {"sh": BashLexer, "python": PythonLexer, "json": JsonLexer}.get(language)
    return highlight(code, lexer(), HtmlFormatter(nowrap=True)) if lexer else escape(code)


def chapter(index: int, styles: set[str], revision: str = "") -> tuple[str, list[dict[str, str]]]:
    key, label, name = PAGES[index]
    page = ROOT / name
    text = page.read_text(encoding="utf-8")
    # The reader has its own continuous chapter navigation.
    text = re.sub(r"^\[Learning guide\].*\n", "", text, flags=re.MULTILINE)
    text = re.sub(r"\n(?:\*\*Next\*\* · |\[Next · )[^\n]+\s*$", "", text)
    md = MarkdownIt("commonmark", {"html": False, "highlight": colour}).enable("table")
    tokens = md.parse(text)
    sections = []
    for i, token in enumerate(tokens):
        if token.type == "fence" and token.info.strip() == "mermaid":
            if revision:
                sections[-1]["text"] += (
                    " " + token.content.split("accDescr:", 1)[-1].splitlines()[0]
                )
            token.type = "html_block"
            token.content = diagram(token.content, styles)
        elif token.type in {"th_open", "td_open"} and "style" in token.attrs:
            # Markdown tables express column alignment as a style attribute.
            token.attrSet("class", TABLE_ALIGNMENTS[token.attrs.pop("style")])
        if token.type == "heading_open":
            title = tokens[i + 1].content
            slug = re.sub(r"[^\w -]", "", title.lower()).replace(" ", "-")
            if token.tag == "h1":
                slug = PUBLISHED_SLUGS.get(key, slug)
            token.attrSet("id", f"{key}--{slug}")
            url = route(key) if token.tag == "h1" else route(key) + f"#{key}--{slug}"
            sections.append({"title": label, "heading": title, "url": url, "text": ""})
        elif revision and token.type == "inline" and tokens[i - 1].type != "heading_open":
            sections[-1]["text"] += " " + "".join(
                " " if t.type == "softbreak" else t.content
                for t in token.children
                if t.type in {"text", "softbreak", "code_inline"}
            )
        elif revision and token.type == "fence":
            sections[-1]["text"] += " " + token.content
        for child in token.children or []:
            if child.type == "link_open":
                child.attrSet("href", link(page, child.attrGet("href"), revision))
            if child.type == "image":
                src = child.attrGet("src")
                child.attrSet("class", "art")
                child.attrSet("src", picture(page, src, revision))

    body = md.renderer.render(tokens, md.options, {})
    pager = []
    for step, prefix in ((-1, "← Previous"), (1, "Next →")):
        if 0 <= index + step < len(PAGES):
            dest, title, _ = PAGES[index + step]
            url = route(dest) if revision else "#" + dest
            pager.append(f'<a href="{url}"><small>{prefix}</small>{escape(title)}</a>')
    content = (
        f'<article id="{key}" tabindex="-1" aria-label="{escape(label)}">'
        f'<div class="folio">{escape(label)} <span>/</span> {index + 1:02}</div>'
        f"{body}<footer>{''.join(pager)}</footer></article>"
    )
    return content, sections


def navigation(active: str = "") -> str:
    menu = []
    for group, pages in CONTENTS.items():
        links = []
        for key, label, _ in pages:
            url = route(key) if active else "#" + key
            current = ' aria-current="page"' if key == active else ""
            links.append(f'<a href="{url}"{current}>{escape(label)}</a>')
        menu.append(f"<section><h2>{group}</h2>{''.join(links)}</section>")
    return "".join(menu)


def read(name: str) -> str:
    return (HERE / name).read_text(encoding="utf-8")


def stylesheet(styles: set[str]) -> str:
    return "\n".join([read("reader.css"), *sorted(styles), ""])


def build():
    styles = set()
    chapters = "".join(chapter(i, styles)[0] for i in range(len(PAGES)))
    html = read("reader.html").format(
        head=f"<title>{escape(GUIDE_TITLE)}</title><style>{stylesheet(styles)}</style>",
        home="#welcome",
        brand=GUIDE_BRAND,
        icon=read("planet.svg"),
        search='<input type="search" aria-label="Filter chapter titles" '
        'aria-describedby="search-privacy" placeholder="Find a chapter">'
        + search_privacy(online=False),
        resources=project_links(online=False),
        menu=navigation(),
        credit="",
        chapters=chapters,
        scripts="<script>" + read("reader.js") + read("offline.js") + "</script>",
    )
    ids = set(re.findall(r' id="([^"]+)"', html))
    missing = set(re.findall(r' href="#([^"]+)"', html)) - ids
    if missing:
        raise ValueError(f"Unknown chapter anchors: {sorted(missing)}")
    OUTPUT.parent.mkdir(exist_ok=True)
    OUTPUT.write_text(html, encoding="utf-8")
    print(f"Built {len(PAGES)} pages. Open {OUTPUT}")


def web_page(path, key, title, description, content):
    hub = path == "/"
    url = ORIGIN + path
    head = f"""<title>{title}</title>
    <meta name="description" content="{description}">
    <link rel="canonical" href="{url}">
    <link rel="icon" href="/planet.svg" type="image/svg+xml">
    <meta property="og:url" content="{url}">
    <meta property="og:type" content="{"website" if hub else "article"}">
    <meta property="og:title" content="{title}">
    <meta property="og:description" content="{description}">
    <meta property="og:image" content="{ORIGIN}{GUIDE_ROOT}art/orbit.jpg">
    <link rel="stylesheet" href="/reader.css">"""
    if hub:
        return catalog(head)
    return read("reader.html").format(
        head=head,
        home=route("welcome"),
        brand=GUIDE_BRAND,
        icon=read("planet.svg"),
        search='<input hidden type="search" aria-label="Search the guide" '
        f'data-index-url="{GUIDE_ROOT}search.json" '
        'aria-describedby="search-privacy" placeholder="Search the guide">'
        + search_privacy(online=True)
        + '<div id="results" hidden></div>',
        resources=project_links(online=True),
        menu=navigation(key),
        credit='<section><h2>Explore</h2><a href="/">All tutorials</a>'
        '<a href="https://douglasriches.com/">Douglas Riches ↗</a></section>',
        chapters=content,
        scripts=f'<script src="{GUIDE_ROOT}reader.js"></script>'
        f'<script src="{GUIDE_ROOT}search.js"></script>',
    )


def website():
    revision = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    search = []
    pages = {}
    styles = set()
    for i, (key, label, _) in enumerate(PAGES):
        content, sections = chapter(i, styles, revision)
        for section in sections:
            section["text"] = " ".join(section["text"].split())
        search.extend(sections)
        path = route(key)
        heading = sections[0]["heading"]
        if key != "welcome" and heading == GUIDE_TITLE:
            heading = label
        title = escape(heading if key == "welcome" else f"{heading} · {GUIDE_TITLE}")
        description = escape(textwrap.shorten(sections[0]["text"], 170, placeholder="…"))
        pages[path.lstrip("/") + "index.html"] = web_page(path, key, title, description, content)
        if key == "welcome":
            pages["index.html"] = web_page(
                "/",
                "catalog",
                "Tutorials · Douglas Riches",
                "Explore hands-on programming tutorials by Douglas Riches.",
                "",
            )

    pages[GUIDE_ROOT.lstrip("/") + "search.json"] = json.dumps(search, ensure_ascii=False)
    pages["reader.css"] = stylesheet(styles) + read("search.css")
    pages[GUIDE_ROOT.lstrip("/") + "reader.js"] = read("reader.js")
    pages[GUIDE_ROOT.lstrip("/") + "search.js"] = read("search.js")
    pages["robots.txt"] = f"User-agent: *\nAllow: /\nSitemap: {ORIGIN}/sitemap.xml\n"
    urls = f"<url><loc>{ORIGIN}/</loc></url>" + "".join(
        f"<url><loc>{ORIGIN}{route(key)}</loc></url>" for key, _, _ in PAGES
    )
    pages["sitemap.xml"] = (
        f'<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{urls}</urlset>'
    )
    pages["404.html"] = f"""<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Page not found · {escape(GUIDE_TITLE)}</title><link rel="stylesheet" href="/reader.css">
<article><h1>Page not found</h1><a href="{GUIDE_ROOT}">Return to the field guide</a></article></html>"""
    pages["_headers"] = read("_headers")
    pages["planet.svg"] = read("planet.svg")

    # A deploy must never include a local report, env file or an old, removed page.
    files = {name: body.encode() for name, body in pages.items()}
    for image in ("orbit.jpg", "library.jpg", "model.jpg"):
        files[GUIDE_ROOT.lstrip("/") + "art/" + image] = (ROOT / "docs/art" / image).read_bytes()
    if SITE.is_symlink():
        raise ValueError(f"Unexpected symlink: {SITE}")
    for path in SITE.rglob("*"):
        if path.is_symlink() or (path.is_file() and path.relative_to(SITE).as_posix() not in files):
            raise ValueError(f"Unexpected file in site output: {path}")
    for name, data in files.items():
        path = SITE / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
    print(
        f"Built the catalog, {len(PAGES)} chapters and {len(search)} searchable sections in {SITE}"
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--site", action="store_true", help="Build the public web edition")
    if parser.parse_args().site:
        website()
    else:
        build()
