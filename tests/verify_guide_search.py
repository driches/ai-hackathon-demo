# /// script
# requires-python = ">=3.12"
# dependencies = ["playwright==1.66.1"]
# ///
"""Exercise the built guide in Chrome or opt in to live Cloudflare checks."""

import argparse
import asyncio
import base64
import hashlib
import os
import re
import secrets
from contextlib import nullcontext
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread
from urllib.parse import unquote_to_bytes, urljoin

from guide_revision import require_revision, verify_after_propagation
from playwright.async_api import Page, Route, async_playwright, expect

SITE = Path(__file__).resolve().parents[1] / "reports" / "site"
GUIDE = "ai-agents-document-tools-tutorial/"


def policy() -> str:
    headers = (SITE / "_headers").read_text(encoding="utf-8")
    (value,) = re.findall(r"^  Content-Security-Policy: (.+)$", headers, re.MULTILINE)
    return value


class GuideHandler(SimpleHTTPRequestHandler):
    def end_headers(self):
        self.send_header("Content-Security-Policy", policy())
        super().end_headers()


def beacon_pins(csp: str) -> tuple[str, str]:
    (digest,) = re.findall(r"'(sha512-[A-Za-z0-9+/]{86}==)'", csp)
    (url,) = re.findall(r"https://static\.cloudflareinsights\.com/beacon\.min\.js/v[0-9a-f]+", csp)
    return url, digest


def with_nonce(csp: str, nonce: str) -> str:
    return re.sub(r"\bscript-src(?:-elem)? 'self'", lambda m: f"{m[0]} 'nonce-{nonce}'", csp)


async def check_policy(page: Page, home: str) -> None:
    # Replace only the digest with a harmless fixture. Pre-deployment checks stay local.
    csp = policy()
    url, pin = beacon_pins(csp)
    script = (
        b"fetch('https://example.invalid/report').then("
        b"() => document.title += 'sent', () => document.title += 'blocked');"
    )
    digest = "sha512-" + base64.b64encode(hashlib.sha512(script).digest()).decode()
    nonce = base64.b64encode(secrets.token_bytes(18)).decode()
    fixture = with_nonce(csp.replace(pin, digest), nonce)
    allowed = f'<script src="{url}" integrity="{digest}" crossorigin="anonymous"></script>'
    html = f"""<!doctype html><title></title>
        {allowed}
        <script src="{url}"></script>
        {allowed.replace(url, url + "0")}
        {allowed.replace("static.cloudflareinsights.com", "example.invalid")}
        <script>{script.decode()}</script>
        <script nonce="wrong">document.title += 'wrong'</script>
        <script nonce="{nonce}">document.documentElement.id = 'allowed'</script>"""
    requests = []

    async def serve(route: Route) -> None:
        if route.request.url == home:
            await route.fulfill(
                content_type="text/html", body=html, headers={"Content-Security-Policy": fixture}
            )
        else:
            requests.append(route.request.url)
            await route.fulfill(
                content_type="text/javascript",
                body=script,
                headers={"Access-Control-Allow-Origin": "*"},
            )

    await page.route("**/*", serve)
    await page.goto(home)
    await expect(page.locator("html")).to_have_id("allowed")
    await expect(page).to_have_title("blocked")
    assert requests == [url], requests


def check_live_policy(headers: dict[str, str]) -> str:
    observed = headers["content-security-policy"]
    match = re.search(r"script-src 'self' 'nonce-([A-Za-z0-9+/]{24})'", observed)
    assert match and observed == with_nonce(policy(), match[1]), "Unexpected live script policy"
    assert "no-store" in headers["cache-control"]
    return match[1]


async def check_live_cloudflare(page: Page, revision: str | None, previous: str | None) -> None:
    host = "https://learn.douglasriches.com"
    guide = f"{host}/{GUIDE}"
    url, pin = beacon_pins(policy())
    violations = asyncio.Event()

    def check_console(message):
        if "Content Security Policy" in message.text:
            violations.set()

    page.on("console", check_console)

    def is_report(response):
        return (
            response.request.method == "POST"
            and response.url.partition("?")[0] == host + "/cdn-cgi/rum"
        )

    def is_detection(response):
        return response.request.method == "POST" and response.url.startswith(
            host + "/cdn-cgi/challenge-platform/"
        )

    assert not await page.context.cookies(host)
    async with (
        page.expect_response(is_report) as report,
        page.expect_response(url) as beacon,
        page.expect_response(is_detection) as detection,
    ):
        document = await page.goto(guide)
        assert document and document.ok and document.url == guide, "Guide did not load directly"
        if revision:
            require_revision(await document.text(), revision, previous)
        nonce = check_live_policy(document.headers)
        inline = page.locator("script:not([src])")
        await expect(inline).to_have_count(1)
        assert await inline.evaluate("s => s.textContent.includes('/cdn-cgi/challenge-platform/')")
        assert await inline.evaluate("script => script.nonce") == nonce
        tag = page.locator("script[data-cf-beacon]")
        await expect(tag).to_have_count(1)
        await expect(tag).to_have_attribute("src", url)
        await expect(tag).to_have_attribute("integrity", pin)
        assert not await tag.evaluate("script => script.nonce"), "Beacon must require both pins"
    assert (await beacon.value).status == 200, "Pinned analytics script did not load"
    analytics = await report.value
    assert analytics.status == 204, f"Analytics POST returned HTTP {analytics.status}"
    if site_token := os.getenv("WEB_ANALYTICS_SITE_TOKEN"):
        assert analytics.request.post_data_json.get("siteToken") == site_token, (
            "Analytics report used the wrong site token"
        )
    print("Verified the pinned beacon and a same-origin POST to /cdn-cgi/rum (204).")
    result = await detection.value
    await result.finished()
    assert result.ok, f"JavaScript Detections POST returned HTTP {result.status}"
    assert any(c["name"] == "cf_clearance" for c in await page.context.cookies(host)), (
        "Cloudflare did not issue cf_clearance"
    )
    await check_search_privacy(page, guide, live=True)
    assert not violations.is_set(), "Chrome reported a Content Security Policy violation"
    again = await page.request.get(guide)
    assert again.ok and again.url == guide, "Guide did not load directly on the nonce check"
    if revision:
        require_revision(await again.text(), revision, previous)
    assert check_live_policy(again.headers) != nonce, "CSP nonce did not rotate"
    print(f"Verified fresh nonces, JavaScript Detections POST ({result.status}) and cf_clearance.")


async def check_search_privacy(page: Page, guide: str, *, live: bool = False) -> None:
    # Exercise a unique miss and a real hit without ever using a reader's search.
    marker = secrets.token_hex(16)
    term = "source_id"
    terms = (marker.encode(), term.encode())
    leaked = False

    def observe(request):
        nonlocal leaked
        url = unquote_to_bytes(request.url).lower()
        body = unquote_to_bytes(request.post_data_buffer or b"").lower()
        leaked |= any(value in url or value in body for value in terms)

    # Context events include requests made as the first document is unloaded.
    page.context.on("request", observe)
    search = page.get_by_role("searchbox")
    async with page.expect_response(guide + "search.json") as index:
        await search.fill(marker)
    assert (await index.value).ok, "Search index unavailable"
    await expect(page.get_by_role("status")).to_contain_text("No results")
    await expect(page).to_have_url(guide)
    await search.fill(term)
    await expect(page.locator("#results a").first).to_contain_text(term)
    await expect(page).to_have_url(guide)

    def analytics(request):
        return request.method == "POST" and request.url.partition("?")[0] == urljoin(
            guide, "/cdn-cgi/rum"
        )

    # A real navigation also sends analytics. Local previews send none.
    async with page.expect_request(analytics) if live else nullcontext():
        await search.press("Enter")
        await expect(page).to_have_url(
            guide + "workflow/#workflow--who-checks-the-shape-of-the-reply"
        )
        await expect(page.locator(":target")).to_be_visible()
    assert not leaked, "A search term appeared in a request URL or body"
    print("Search stayed local through index loading and chapter navigation.")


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
    await expect(page).to_have_url(
        re.compile(r"/ai-agents-document-tools-tutorial/workflow/#workflow--")
    )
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
    await expect(page).to_have_url(
        re.compile(r"/ai-agents-document-tools-tutorial/workflow/#workflow--")
    )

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

    await search.fill("setup")
    await search.press("Enter")
    await expect(page).to_have_url(home + "setup/#setup--setup")


async def check_routes(page: Page, home: str) -> None:
    title = "How AI Agents Use Tools and Find Answers"
    setup_url = home + GUIDE + "setup/#setup--setup"
    setup = page.get_by_role("link", name="Project setup", exact=True)
    repo = page.get_by_role("link", name="GitHub repo", exact=True)
    await page.goto(home)
    await expect(page.locator("aside, nav, input, script, dialog")).to_have_count(0)
    await expect(page.locator("#welcome")).to_have_count(0)
    card = page.locator('.course[href="/ai-agents-document-tools-tutorial/"]')
    await expect(page.locator(".course-card").filter(has=card).locator("h2")).to_have_text(title)
    await expect(repo).to_be_visible()
    privacy = page.get_by_role("link", name="Privacy and analytics")
    for start in (home, home + GUIDE):
        await page.goto(start)
        await expect(page.locator("#search-privacy")).to_contain_text(
            "Search runs in your browser."
        )
        await privacy.click()
        await expect(page).to_have_url(home + GUIDE + "commands/#commands--search-and-privacy")
        await expect(page.locator("h2:target")).to_be_in_viewport()
    await page.goto(home)
    await setup.click()
    await expect(page).to_have_url(setup_url)
    await page.go_back()
    await card.click()
    await expect(page).to_have_url(home + "ai-agents-document-tools-tutorial/")
    await expect(page).to_have_title(title)
    await expect(page.locator("article h1")).to_have_text(title)
    await expect(page.locator("#welcome--what-youll-learn + ul a").first).to_have_attribute(
        "href", f"/{GUIDE}lab/#lab--2-let-a-small-agent-choose-its-next-action"
    )
    await expect(page.get_by_role("navigation")).to_be_visible()
    await page.locator("footer a").first.click()
    await expect(page).to_have_url(home + GUIDE + "terminal/")
    await page.locator("a.brand").click()
    await expect(page).to_have_url(home + "ai-agents-document-tools-tutorial/")
    await page.get_by_role("link", name="All tutorials", exact=True).click()
    await expect(page).to_have_url(home)
    for bookmark in (
        "setup/#setup--nasa-document-qa",
        "use/#use--find-an-answer-in-nasa-documents",
        "lab/#lab--find-the-fuel-gauge",
    ):
        await page.goto(home + GUIDE + bookmark)
        await expect(page.locator("h1:target")).to_be_in_viewport()
        if bookmark.startswith("setup/"):
            await expect(page.locator("h1")).to_have_text(title)
            await expect(page).to_have_title(f"Setup & project README · {title}")
            await expect(page.locator('meta[property="og:title"]')).to_have_attribute(
                "content", f"Setup & project README · {title}"
            )
    for width in (390, 1280):
        await page.set_viewport_size({"width": width, "height": 800})
        await page.goto(home)
        await expect(
            page.locator('.course[href="/ai-agents-document-tools-tutorial/"]')
        ).to_be_in_viewport()
        assert await page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        for fragment in (
            "welcome",
            "welcome--a-field-guide-to-document-qa",
            "welcome--project-setup",
            "welcome--what-youll-learn",
            "welcome--try-a-question-on-paper",
            "welcome--choose-a-starting-point",
            "welcome--explore-the-systems",
            "welcome--getting-started",
            "welcome--from-documents-to-answers",
            "welcome--testing-and-sharing",
            "welcome--keep-these-nearby",
        ):
            await page.goto(home + GUIDE + "#" + fragment)
            await expect(page.locator(":target")).to_be_in_viewport()
        await page.goto(home + "#tutorials")
        await expect(page.locator("#welcome")).to_have_count(0)
        lesson = home + GUIDE + "lab/#lab--6-build-a-persistent-pdf-index"
        await page.goto(lesson)
        await expect(page.locator(":target")).to_be_in_viewport()
        await expect(setup).to_be_in_viewport()
        await expect(repo).to_be_in_viewport()
        await expect(repo).to_have_attribute("href", "https://github.com/driches/ai-hackathon-demo")
        if width == 390:
            target = await page.locator(":target").bounding_box()
            bar = await page.locator(".project-links").bounding_box()
            assert target and bar and target["y"] >= bar["y"] + bar["height"]
        await setup.click()
        await expect(page).to_have_url(setup_url)
        await expect(page.locator("h2:target")).to_have_text("Setup")
        await expect(page.locator("h2:target")).to_be_in_viewport()
        await expect(page.locator("#setup--get-the-code")).to_be_visible()
        await expect(page.locator("#setup--first-run")).to_be_visible()
        await page.go_back()
        await expect(page).to_have_url(lesson)
        await expect(page.locator(":target")).to_be_in_viewport()

    await page.goto(home + GUIDE)
    await page.get_by_role("link", name="Retrieval & ranking").click()
    await expect(page).to_have_url(home + GUIDE + "retrieval/")
    await expect(page.locator('link[rel="canonical"]')).to_have_attribute(
        "href", "https://learn.douglasriches.com/" + GUIDE + "retrieval/"
    )


async def check_lesson_starts(page: Page, home: str) -> None:
    # A search result can drop a reader into a lesson without any prior steps.
    for lesson, prerequisite in (
        (
            "lab/#lab--7-ask-a-question-the-index-has-never-seen",
            "lab/#lab--6-build-a-persistent-pdf-index",
        ),
        ("build/#build--7-test-and-improve-the-ranking", "build/#build--2-start-a-new-program"),
        ("mcp/#mcp--ask-for-three-lines", "mcp/#mcp--start-the-server"),
    ):
        await page.goto(home + GUIDE + lesson)
        await page.locator(f':target + p a[href="/{GUIDE}{prerequisite}"]').click()
        await expect(page).to_have_url(home + GUIDE + prerequisite)
        await expect(page.locator(":target")).to_be_in_viewport()
        await page.go_back()
        await expect(page).to_have_url(home + GUIDE + lesson)

    # Neither a fresh checkout nor project setup includes the Artemis PDF.
    for lesson in (
        "use/#use--6-build-a-small-collection",
        "commands/#commands--search-your-own-pdfs",
    ):
        await page.goto(home + GUIDE + lesson)
        block = page.locator(":target ~ .snippet code.language-sh").first
        commands = (await block.text_content()).splitlines()
        assert commands[0] == "make fetch-data", f"Missing PDF download in {lesson}"
        assert any(line.startswith("cp data/artemis_i_press_kit.pdf ") for line in commands)


async def check_source_links(page: Page, home: str) -> None:
    await page.goto(home + GUIDE + "tests/")
    article = page.locator("article")
    source = (
        r"https://github\.com/driches/ai-hackathon-demo/blob/[0-9a-f]{40}/docs/reader/README\.md"
    )
    for label, fragment in (
        ("site deployment", "publish-the-site"),
        ("JavaScript Detections", "cloudflare-javascript-detections"),
        ("restore the last verified version", "recover-a-failed-deployment"),
        ("beacon update instructions", "check-cloudflare-web-analytics"),
        ("separate investigation", "publish-the-site"),
    ):
        await expect(article.get_by_role("link", name=label, exact=True)).to_have_attribute(
            "href", re.compile(source + "#" + fragment + "$")
        )
    await expect(article.get_by_role("link", name="GitHub code review limits")).to_have_attribute(
        "href",
        "https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/"
        "managing-repository-settings/managing-pull-request-reviews-in-your-repository",
    )
    await page.goto(home + GUIDE + "demo/")
    await expect(page.get_by_role("link", name="deployment result")).to_have_attribute(
        "href", re.compile(source + "#publish-the-site$")
    )
    await page.goto(home + GUIDE + "setup/")
    await expect(page.get_by_role("link", name="inspect the design review")).to_have_attribute(
        "href", re.compile(r"/REVIEW\.md#why-this-design-fits-the-demo$")
    )


async def main():
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument(
        "--walkthrough",
        action="store_true",
        help="visit every chapter and search target in the web and offline guides",
    )
    modes.add_argument(
        "--live-analytics",
        action="store_true",
        help="check analytics and bot detection on a real page view",
    )
    parser.add_argument("--expected-revision", help="require this Git commit on the live guide")
    parser.add_argument("--previous-revision", help="wait only for this outgoing commit to clear")
    args = parser.parse_args()
    if args.previous_revision is not None and not args.expected_revision:
        parser.error("--previous-revision requires --expected-revision")
    if args.expected_revision is not None and not args.live_analytics:
        parser.error("--expected-revision requires --live-analytics")
    if args.live_analytics:
        async with async_playwright() as pw, await pw.chromium.launch(channel="chrome") as browser:
            await verify_after_propagation(
                browser, check_live_cloudflare, args.expected_revision, args.previous_revision
            )
        return

    handler = partial(GuideHandler, directory=str(SITE))
    with ThreadingHTTPServer(("127.0.0.1", 0), handler) as server:
        Thread(target=server.serve_forever, daemon=True).start()
        try:
            async with (
                async_playwright() as pw,
                await pw.chromium.launch(channel="chrome") as browser,
            ):
                home = f"http://127.0.0.1:{server.server_port}/"
                if args.walkthrough:
                    # The production analytics probe ships without the local walkthrough.
                    from walkthrough_browser import check_walkthrough

                    await check_walkthrough(browser, home, SITE, GUIDE)
                    return
                await check_policy(await browser.new_page(), home)
                await check_routes(await browser.new_page(), home)
                await check_routes(await browser.new_page(java_script_enabled=False), home)
                await check_lesson_starts(await browser.new_page(), home)
                await check_source_links(await browser.new_page(), home)
                privacy_page = await browser.new_page()
                await privacy_page.goto(home + GUIDE)
                await check_search_privacy(privacy_page, home + GUIDE)
                await check_search(
                    await browser.new_page(), home + "ai-agents-document-tools-tutorial/"
                )
        finally:
            server.shutdown()
    print("Catalog, tutorial fragments, responsive navigation and guide search passed.")


if __name__ == "__main__":
    asyncio.run(main())
