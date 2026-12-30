"""Open every indexed lesson directly, including the single-file offline guide."""

import asyncio
import json
from pathlib import Path

from playwright.async_api import Browser, Page, expect

LAB_STEP = "lab--7-ask-a-question-the-index-has-never-seen"

# Wait for native fragment scrolling and the offline reader's hashchange handler.
# Intersection alone can pass when the mobile menu covers the start of a heading.
READABLE = """
([chapter, fragment, text, offline]) => {
    const article = document.getElementById(chapter);
    // Native fragment scrolling can appear to work even if the offline reader never started.
    if (offline && (document.querySelectorAll('article:not([hidden])').length !== 1 ||
        document.querySelector('nav a[aria-current="page"]')?.hash !== '#' + chapter)) return false;
    const heading = fragment ? document.querySelector(':target') : article?.querySelector('h1');
    if (!heading || !article?.contains(heading) || heading.textContent.trim() !== text) return false;
    function readable(element) {
        const box = element.getBoundingClientRect();
        const top = document.elementFromPoint(box.left + box.width / 2, box.top + 1);
        return box.top >= 0 && box.bottom <= innerHeight && element.contains(top);
    }
    const links = [...document.querySelectorAll('.project-links a')];
    return readable(heading) && links.length && links.every(readable)
        && document.documentElement.scrollWidth <= innerWidth;
}
"""


async def visit(page: Page, root: str, guide: str, entries: list[dict], offline: bool):
    links = page.locator(".project-links")
    setup = links.get_by_role("link", name="Project setup", exact=True)
    repo = links.get_by_role("link", name="GitHub repo", exact=True)
    setup_href = ("" if offline else f"/{guide}setup/") + "#setup--setup"
    opened_fragments = set()
    for entry in entries:
        path, _, fragment = entry["url"].partition("#")
        assert path.startswith("/" + guide), path
        chapter = path.removeprefix("/" + guide).strip("/") or "welcome"
        target = "#" + (fragment or chapter) if offline else entry["url"]
        heading = [chapter, fragment, entry["heading"], offline]
        try:
            # Force startup with the requested URL, even when the last page was
            # the same offline file. Exercise hash changes on subsequent links.
            if not fragment or path not in opened_fragments or fragment == LAB_STEP:
                await page.goto("about:blank")
            if fragment:
                opened_fragments.add(path)
            await page.goto(root + target)
            await page.wait_for_function(READABLE, arg=heading)
            if not fragment:
                await expect(setup).to_be_in_viewport()
                await expect(setup).to_have_attribute("href", setup_href)
                await expect(repo).to_be_in_viewport()
                await expect(repo).to_have_attribute(
                    "href", "https://github.com/driches/ai-hackathon-demo"
                )
            if fragment == LAB_STEP:
                await setup.click()
                await expect(page).to_have_url(root + setup_href)
                await expect(page.locator("h2:target")).to_be_in_viewport()
                await page.go_back()
                await expect(page).to_have_url(root + target)
                await page.wait_for_function(READABLE, arg=heading)
        except Exception as error:
            raise AssertionError(
                f"Cannot read {entry['heading']!r} or use setup at {root}{target}, {page.viewport_size}"
            ) from error


async def check_walkthrough(browser: Browser, home: str, site: Path, guide: str):
    entries = json.loads((site / guide / "search.json").read_text(encoding="utf-8"))
    chapters = {entry["url"] for entry in entries if "#" not in entry["url"]}
    pages = {
        "/" + p.parent.relative_to(site).as_posix() + "/"
        for p in (site / guide).rglob("index.html")
    }
    assert chapters and chapters == pages, "Missing chapter in search index"
    fragments = {entry["url"] for entry in entries if entry["url"].partition("#")[2]}
    missing = chapters - {url.partition("#")[0] for url in fragments}
    assert not missing, f"No indexed sections for {sorted(missing)}"
    assert f"/{guide}lab/#{LAB_STEP}" in fragments, "Missing setup and Back exercise in lab step 7"

    async def check_view(width: int, offline: bool):
        root = (site.parent / "field-guide.html").as_uri() if offline else home.rstrip("/")
        async with await browser.new_context(
            viewport={"width": width, "height": 800}, offline=offline
        ) as context:
            page = await context.new_page()
            page.set_default_timeout(5000)
            await visit(page, root, guide, entries, offline)
            edition = "offline" if offline else "web"
            print(
                f"{edition} at {width}px passed {len(entries)} sections in {len(chapters)} chapters."
            )

    async with asyncio.TaskGroup() as views:
        for width in (390, 1280):
            for offline in (False, True):
                views.create_task(check_view(width, offline))
