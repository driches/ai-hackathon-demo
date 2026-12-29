"""Verify the published field guide without a server or network access."""

import base64
import json
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urlsplit
from xml.etree import ElementTree

SITE = Path(__file__).resolve().parents[2] / "reports" / "site"
ORIGIN = "https://learn.douglasriches.com"


class Page(HTMLParser):
    def __init__(self, path):
        super().__init__()
        self.ids = set()
        self.links = []
        self.canonicals = []
        self.feed(path.read_text(encoding="utf-8"))
        self.close()

    def handle_starttag(self, tag, attrs):
        values = dict(attrs)
        if "id" in values:
            self.ids.add(values["id"])
        if tag == "link" and values.get("rel") == "canonical":
            self.canonicals.append(values.get("href"))
        for key in ("href", "src"):
            if key in values:
                self.links.append(values[key] or "")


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


def main():
    pages = {}
    for path in SITE.rglob("*.html"):
        name = path.relative_to(SITE).as_posix()
        route = "/" + name.removesuffix("index.html")
        page = pages[route] = Page(path)
        if name == "404.html":
            continue
        if path.name != "index.html" or name.count("/") > 1 or page.canonicals != [ORIGIN + route]:
            raise SystemExit(f"Invalid page path or canonical URL in {name}")
    chapters = set(pages) - {"/404.html"}
    if len(chapters) != 22 or not {"/", "/lab/", "/windows/"} <= chapters:
        raise SystemExit("Expected 22 chapters including home, the lab and Windows setup")
    for route, page in pages.items():
        for link in page.links:
            check_target(route, link, pages)

    sitemap = ElementTree.parse(SITE / "sitemap.xml")
    locations = [loc.text for loc in sitemap.findall("./{*}url/{*}loc")]
    if len(locations) != len(chapters) or set(locations) != {ORIGIN + path for path in chapters}:
        raise SystemExit("Sitemap does not match the published chapters")

    results = json.loads((SITE / "search.json").read_text(encoding="utf-8"))
    if not isinstance(results, list):
        raise SystemExit("Expected an array in search.json")
    indexed = set()
    fields = ("title", "heading", "url", "text")
    for i, item in enumerate(results):
        if not isinstance(item, dict) or not all(isinstance(item.get(k), str) for k in fields):
            raise SystemExit(f"Invalid search entry {i}")
        link = item["url"]
        check_target("search.json", link, pages)
        indexed.add(link.split("#", 1)[0])
    if indexed != chapters:
        raise SystemExit(f"Search coverage differs from chapters: {indexed ^ chapters}")
    print(f"Checked {len(chapters)} chapters, links, sitemap and {len(results)} search entries.")


if __name__ == "__main__":
    main()
