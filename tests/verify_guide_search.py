# /// script
# requires-python = ">=3.12"
# dependencies = ["playwright==1.66.1"]
# ///
"""Exercise the built guide in Chrome with a deliberately delayed search index."""

import asyncio
import re
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread

from playwright.async_api import Page, Route, async_playwright, expect

SITE = Path(__file__).resolve().parents[1] / "reports" / "site"


async def check_search(page: Page, home: str) -> None:
    search = page.get_by_role("searchbox")
    status = page.get_by_role("status")
    first = page.locator("#results a").first
    requests = asyncio.Queue[Route]()
    await page.route("**/search.json", requests.put_nowait)

    async def submit_before_load() -> Route:
        await page.goto(home)
        await search.fill("source_id")
        request = await asyncio.wait_for(requests.get(), timeout=5)
        await expect(status).to_have_text("Loading search…")
        await search.press("Enter")
        return request

    # Hold the real request until after the keypress, independent of machine speed.
    request = await submit_before_load()
    await request.continue_()
    await expect(page).to_have_url(re.compile(r"/workflow/#workflow--"))
    await expect(page.locator(":target")).to_be_visible()

    # An edit cancels the submission even if the original term is retyped.
    request = await submit_before_load()
    await search.fill("Orion")
    await search.fill("source_id")
    await request.continue_()
    await expect(status).to_have_text(re.compile(r"\d+ results?"))
    await expect(first).to_contain_text("source_id")
    await expect(page).to_have_url(home)
    await search.press("Enter")
    await expect(page).to_have_url(re.compile(r"/workflow/#workflow--"))

    request = await submit_before_load()
    await search.press("Escape")
    await expect(search).to_have_value("")
    await expect(page.get_by_role("navigation").get_by_text("Your first command")).to_be_visible()
    await search.fill("source_id")
    await request.continue_()
    await expect(first).to_be_visible()
    await expect(page).to_have_url(home)

    request = await submit_before_load()
    await search.press("Tab")
    await request.continue_()
    await expect(first).to_be_visible()
    await expect(page).to_have_url(home)

    request = await submit_before_load()
    await request.fulfill(status=503)
    await expect(status).to_contain_text("Search unavailable")
    await search.fill("Orion")
    retry = await asyncio.wait_for(requests.get(), timeout=5)
    await retry.continue_()
    await expect(first).to_be_visible()
    await expect(page).to_have_url(home)


async def check_routes(page: Page, home: str) -> None:
    title = "How AI Agents Use Tools and Find Answers"
    await page.goto(home)
    await expect(page.locator("aside, nav, input, script, dialog")).to_have_count(0)
    await expect(page.locator("#welcome")).to_be_hidden()
    card = page.locator('.course[href="/nasa/"]')
    await expect(card.locator("h2")).to_have_text(title)
    await card.click()
    await expect(page).to_have_url(home + "nasa/")
    await expect(page).to_have_title(title)
    await expect(page.locator("article h1")).to_have_text(title)
    await expect(page.locator("#welcome--what-youll-learn + ul a").first).to_have_attribute(
        "href", "/lab/#lab--2-let-a-small-agent-choose-its-next-action"
    )
    await expect(page.get_by_role("navigation")).to_be_visible()
    await page.locator("footer a").first.click()
    await expect(page).to_have_url(home + "terminal/")
    await page.locator("a.brand").click()
    await expect(page).to_have_url(home + "nasa/")
    await page.get_by_role("link", name="All tutorials", exact=True).click()
    await expect(page).to_have_url(home)
    for bookmark in (
        "setup/#setup--nasa-document-qa",
        "use/#use--find-an-answer-in-nasa-documents",
        "lab/#lab--find-the-fuel-gauge",
    ):
        await page.goto(home + bookmark)
        await expect(page.locator("h1:target")).to_be_in_viewport()
        if bookmark.startswith("setup/"):
            await expect(page.locator("h1")).to_have_text(title)
    for width in (390, 1280):
        await page.set_viewport_size({"width": width, "height": 800})
        await page.goto(home)
        await expect(page.locator('.course[href="/nasa/"]')).to_be_in_viewport()
        assert await page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        for fragment in (
            "welcome",
            "welcome--a-field-guide-to-document-qa",
            "welcome--what-youll-learn",
            "welcome--try-a-question-on-paper",
            "welcome--choose-a-starting-point",
            "welcome--explore-the-systems",
            "welcome--getting-started",
            "welcome--from-documents-to-answers",
            "welcome--testing-and-sharing",
            "welcome--keep-these-nearby",
        ):
            await page.goto(home + "#" + fragment)
            await expect(page.locator(":target")).to_be_in_viewport()
        await page.goto(home + "#tutorials")
        await expect(page.locator("#welcome")).to_be_hidden()
        await page.goto(home + "lab/#lab--6-build-a-persistent-pdf-index")
        await expect(page.locator(":target")).to_be_in_viewport()


async def main():
    handler = partial(SimpleHTTPRequestHandler, directory=str(SITE))
    with ThreadingHTTPServer(("127.0.0.1", 0), handler) as server:
        Thread(target=server.serve_forever, daemon=True).start()
        try:
            async with (
                async_playwright() as pw,
                await pw.chromium.launch(channel="chrome") as browser,
            ):
                home = f"http://127.0.0.1:{server.server_port}/"
                await check_routes(await browser.new_page(), home)
                await check_routes(await browser.new_page(java_script_enabled=False), home)
                await check_search(await browser.new_page(), home + "nasa/")
        finally:
            server.shutdown()
    print("Catalog, legacy fragments, responsive navigation and guide search passed.")


if __name__ == "__main__":
    asyncio.run(main())
