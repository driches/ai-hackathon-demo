"""Verify the published field guide without a server or network access."""

import base64
import json
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urlsplit
from xml.etree import ElementTree

SITE = Path(__file__).resolve().parents[2] / "reports" / "site"
ORIGIN = "https://learn.douglasriches.com"
GUIDE_ROOT = "/ai-agents-document-tools-tutorial/"
HEADINGS = {"h1", "h2", "h3", "h4", "h5", "h6"}


class Page(HTMLParser):
    def __init__(self, path):
        super().__init__()
        self.path = path
        self.ids = set()
        self.links = []
        self.cards = []
        self.current = []
        self.canonicals = []
        self.sections = {}
        self._title = None
        self._section = None
        self.feed(path.read_text(encoding="utf-8"))
        self.close()

    def handle_starttag(self, tag, attrs):
        values = dict(attrs)
        if tag == "style" or "style" in values:
            raise SystemExit(f"Inline style on <{tag}> in {self.path} at line {self.getpos()[0]}")
        if "id" in values:
            self.ids.add(values["id"])
        if tag == "a" and values.get("class") == "course":
            self.cards.append(values.get("href"))
        if values.get("aria-current") == "page":
            self.current.append(values.get("href"))
        if tag == "link" and values.get("rel") == "canonical":
            self.canonicals.append(values.get("href"))
        for key in ("href", "src"):
            if key in values:
                self.links.append(values[key] or "")

        # Reconstruct the expected index from the rendered article, excluding navigation.
        if tag == "article":
            self._title = values.get("aria-label")
        elif tag == "footer":
            self._title = self._section = None
        elif self._title and tag in HEADINGS:
            if not values.get("id"):
                raise SystemExit(f"Missing heading ID in {self._title}")
            fragment = "" if tag == "h1" else "#" + values["id"]
            if fragment in self.sections:
                raise SystemExit(f"Duplicate heading in {self._title}: {values['id']}")
            self._section = {"title": self._title, "heading": "", "text": ""}
            self.sections[fragment] = self._section
            self._field = "heading"
        elif tag == "img" and "plate" in values.get("class", "").split():
            self.handle_data(f" {values['alt']} ")

    def handle_endtag(self, tag):
        if tag in HEADINGS:
            self._field = "text"
        elif tag == "article":
            self._title = self._section = None

    def handle_data(self, data):
        if self._section is not None:
            # Syntax highlighting splits tokens across spans. Preserve adjacent characters.
            self._section[self._field] += data


def check_search(pages, results):
    if not isinstance(results, list):
        raise SystemExit("Expected an array in search.json")
    expected = {}
    for route, page in pages.items():
        if route in {"/", "/404.html"}:
            continue
        if "" not in page.sections:
            raise SystemExit(f"Missing chapter heading on {route}")
        for fragment, fields in page.sections.items():
            expected[route + fragment] = fields

    for i, item in enumerate(results):
        if not isinstance(item, dict) or not isinstance(item.get("url"), str):
            raise SystemExit(f"Invalid search entry {i}")
        url = item["url"]
        if url not in expected:
            raise SystemExit(f"Unknown or duplicate search target: {url}")
        for field, content in expected.pop(url).items():
            if item.get(field) != " ".join(content.split()):
                raise SystemExit(f"Search {field} differs from rendered section: {url}")
    if expected:
        raise SystemExit(f"Missing search targets: {sorted(expected)}")


def check_target(source, link, pages):
    error = f"{source}: invalid target {link[:120]!r}"
    if link.startswith("data:image/svg+xml;base64,"):
        svg = ElementTree.fromstring(base64.b64decode(link.split(",", 1)[1], validate=True))
        if svg.tag != "{http://www.w3.org/2000/svg}svg":
            raise SystemExit(error)
        return
    url = urlsplit(link)
    if url.scheme in ("https", "http") and url.netloc:
        if url.hostname != urlsplit(ORIGIN).hostname:
            return
    elif not link.startswith(("/", "#")) or link.startswith("//"):
        raise SystemExit(error)
    route = unquote(url.path) or source
    if ".." in route.split("/") or "\\" in route or route.startswith("//"):
        raise SystemExit(error)
    if route in pages:
        if url.fragment and unquote(url.fragment) not in pages[route].ids:
            raise SystemExit(error)
    elif route.endswith(".html") or not (SITE / route.lstrip("/")).is_file():
        raise SystemExit(error)


def check_routes(pages):
    # These are public bookmarks. Keep the contract independent of the generator.
    keys = (
        "terminal python documents retrieval models workflow citations testing "
        "docker mcp lab use build setup commands demo integrations errors code tests windows"
    )
    required = {f"{GUIDE_ROOT}{key}/" for key in keys.split()} | {GUIDE_ROOT}
    missing = (required | {"/"}) - pages.keys()
    if missing:
        raise SystemExit(f"Missing published routes: {sorted(missing)}")
    legacy = {f"/{key}/" for key in keys.split()} & pages.keys()
    if legacy:
        raise SystemExit(f"Old chapter URLs still contain pages: {sorted(legacy)}")
    home = pages["/"]
    if GUIDE_ROOT not in home.cards or len(set(home.cards)) != len(home.cards):
        raise SystemExit(f"Expected a guide at {GUIDE_ROOT} and distinct tutorial destinations")
    if any(path == "/" or path not in pages for path in home.cards):
        raise SystemExit("Each tutorial card must point to a local tutorial page")
    resources = {f"{GUIDE_ROOT}setup/#setup--setup", "https://github.com/driches/ai-hackathon-demo"}
    for path in required | {"/"}:
        if not resources <= set(pages[path].links):
            raise SystemExit(f"Missing setup or repository link on {path}")
    for path in required:
        page = pages[path]
        if page.current != [path] or not (required | {"/"}) <= set(page.links):
            raise SystemExit(f"Incomplete guide navigation on {path}")
    if any(id_ == "welcome" or id_.startswith("welcome--") for id_ in home.ids):
        raise SystemExit("The catalog must not contain the tutorial's introductory article")


def main():
    pages = {}
    for path in SITE.rglob("*.html"):
        name = path.relative_to(SITE).as_posix()
        route = "/" + name.removesuffix("index.html")
        page = pages[route] = Page(path)
        if name == "404.html":
            continue
        if path.name != "index.html" or name.count("/") > 2 or page.canonicals != [ORIGIN + route]:
            raise SystemExit(f"Invalid page path or canonical URL in {name}")
    chapters = set(pages) - {"/404.html"}
    check_routes(pages)
    for route, page in pages.items():
        for link in page.links:
            check_target(route, link, pages)

    sitemap = ElementTree.parse(SITE / "sitemap.xml")
    locations = [loc.text for loc in sitemap.findall("./{*}url/{*}loc")]
    if len(locations) != len(chapters) or set(locations) != {ORIGIN + path for path in chapters}:
        raise SystemExit("Sitemap does not match the published chapters")

    results = json.loads(
        (SITE / GUIDE_ROOT.lstrip("/") / "search.json").read_text(encoding="utf-8")
    )
    check_search(pages, results)
    print(f"Checked {len(chapters)} pages, links, sitemap and {len(results)} search entries.")


if __name__ == "__main__":
    main()
