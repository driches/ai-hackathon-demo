"""Allow a short overlap between two known guide revisions during a traffic change."""

import asyncio
import re
import time

SOURCE = re.compile(r'href="https://github\.com/driches/ai-hackathon-demo/blob/([^"/]*)/')
ATTEMPTS = 12
INTERVAL = 5


class PreviousRevision(Exception):
    """Only the known outgoing revision qualifies for another Chrome visit."""


def require_revision(html, expected, previous):
    revisions = set(SOURCE.findall(html))
    if revisions == {expected}:
        return
    if previous and revisions == {previous}:
        raise PreviousRevision(previous)
    raise AssertionError(f"Missing, mixed or unexpected guide revision. Expected {expected}.")


async def verify_after_propagation(browser, check, expected, previous):
    for revision in (expected, previous):
        if revision is not None and not re.fullmatch("[0-9a-f]{40}", revision):
            raise ValueError("Guide revisions must be full Git commit IDs")
    if previous and not expected:
        raise ValueError("A previous revision requires an expected revision")

    deadline = time.monotonic() + 60
    for attempt in range(1, ATTEMPTS + 1):
        try:
            # No cookies, response listeners or cached assets from a stale visit.
            async with await browser.new_context() as context:
                await check(await context.new_page(), expected, previous)
            return
        except PreviousRevision as stale:
            if attempt == ATTEMPTS or time.monotonic() + INTERVAL >= deadline:
                raise AssertionError(
                    f"Chrome still saw {previous} after {attempt} visits. Expected {expected}."
                ) from stale
            print(
                f"Chrome saw {previous} on visit {attempt}. Waiting {INTERVAL}s for {expected}.",
                flush=True,
            )
            await asyncio.sleep(INTERVAL)
