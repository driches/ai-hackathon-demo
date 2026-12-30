"""Exercise the browser's propagation window offline, without publishing a Worker."""

import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import guide_revision as guide
import pytest

OLD, NEW = "a" * 40, "b" * 40


def link(sha):
    return f'<a href="https://github.com/driches/ai-hackathon-demo/blob/{sha}/note.md">Note</a>'


@pytest.fixture
def visits(monkeypatch):
    contexts = []
    sleep = AsyncMock()
    clock = Mock(return_value=0)
    monkeypatch.setattr(guide, "time", SimpleNamespace(monotonic=clock))
    monkeypatch.setattr(guide, "asyncio", SimpleNamespace(sleep=sleep))

    async def new_context():
        if contexts:
            contexts[-1].__aexit__.assert_awaited_once()
        context = AsyncMock()
        context.__aenter__.return_value = context
        contexts.append(context)
        return context

    def run(*responses, expected=NEW, previous=OLD):
        pages = iter(responses)

        async def check(page, target, outgoing):
            assert page is contexts[-1].new_page.return_value
            assert (target, outgoing) == (expected, previous)
            response = next(pages)
            if isinstance(response, Exception):
                raise response
            guide.require_revision(response, target, outgoing)

        browser = SimpleNamespace(new_context=new_context)
        asyncio.run(guide.verify_after_propagation(browser, check, expected, previous))

    yield run, contexts, sleep, clock
    for context in contexts:
        context.__aexit__.assert_awaited_once()


@pytest.mark.parametrize(("target", "outgoing"), [(NEW, OLD), (OLD, NEW)])
def test_wait_for_publish_and_restore_in_fresh_contexts(visits, target, outgoing):
    run, contexts, sleep, _ = visits
    run(link(outgoing), link(target) * 2, expected=target, previous=outgoing)
    assert len(contexts) == 2
    sleep.assert_awaited_once_with(5)


def test_same_commit_rerun_passes_immediately(visits):
    run, contexts, sleep, _ = visits
    run(link(NEW), previous=NEW)
    assert len(contexts) == 1
    sleep.assert_not_awaited()


def test_stale_revision_never_passes_or_sleeps_after_last_attempt(visits):
    run, contexts, sleep, _ = visits
    with pytest.raises(AssertionError, match="after 12 visits"):
        run(*([link(OLD)] * 12))
    assert len(contexts) == 12
    assert sleep.await_count == 11


def test_slow_visits_spend_the_same_time_budget(visits):
    run, contexts, sleep, clock = visits
    clock.side_effect = [0, 56]
    with pytest.raises(AssertionError, match="after 1 visit"):
        run(link(OLD))
    assert len(contexts) == 1
    sleep.assert_not_awaited()


@pytest.mark.parametrize(
    "page",
    [
        "",
        link("c" * 40),
        link(OLD[:10]),
        link(OLD) + link(NEW),
        link(OLD).replace("driches", "other"),
    ],
)
def test_missing_mixed_or_unknown_revision_fails_immediately(visits, page):
    run, contexts, sleep, _ = visits
    with pytest.raises(AssertionError, match="unexpected guide revision"):
        run(page, link(NEW))
    assert len(contexts) == 1
    sleep.assert_not_awaited()


def test_no_previous_revision_means_no_retry(visits):
    run, _, sleep, _ = visits
    with pytest.raises(AssertionError, match="unexpected guide revision"):
        run(link(OLD), previous=None)
    sleep.assert_not_awaited()


@pytest.mark.parametrize(("expected", "previous"), [(None, OLD), (NEW[:8], OLD), (NEW, "")])
def test_invalid_revision_configuration_stops_before_visiting(visits, expected, previous):
    run, contexts, _, _ = visits
    with pytest.raises(ValueError):
        run(expected=expected, previous=previous)
    assert not contexts


@pytest.mark.parametrize("error", [AssertionError("unexpected CSP"), TimeoutError("missing POST")])
def test_a_live_check_failure_after_propagation_is_final(visits, error):
    run, contexts, sleep, _ = visits
    with pytest.raises(type(error), match=str(error)):
        run(link(OLD), error, link(NEW))
    assert len(contexts) == 2
    sleep.assert_awaited_once()
