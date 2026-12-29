"""The presentation should keep model text inert and leave the evidence readable."""

from datetime import UTC, datetime

from common.demo import QUESTIONS, Result
from common.demo_report import print_pair, render_report, summary
from common.nasa_search import Evidence

SOURCE = Evidence("Mission plan", "10 CubeSats", "artemis_i_press_kit.pdf", (11,))


def test_response_times_and_citations_in_both_layouts(monkeypatch, capsys):
    pair = [
        Result("ollama", "local", 3.25, f"Deploy ten. [1]\n\n[1] {SOURCE.citation()}"),
        Result("openai", "remote", 1.50, f"Deploy 10. [1]\n\n[1] {SOURCE.citation()}"),
    ]
    for width in (42, 120):
        monkeypatch.setenv("COLUMNS", str(width))
        print_pair(pair)
        output = capsys.readouterr().out
        assert ("│" in output) == (width == 120)
        assert "3.25 s" in output and "1.50 s" in output
        assert "Deploy ten." in output and "Deploy 10." in output
        assert output.count(SOURCE.citation()) == 1


def test_html_escapes_transcripts_and_only_links_to_catalog_pages():
    pair = [
        Result("ollama", "local", 1, f"<script>example</script> [1]\n\n[1] {SOURCE.citation()}"),
        Result("openai", "<img>", 2, "Example\n\n[1] bad  javascript:alert(1)#page=1"),
    ]
    page = render_report(datetime.now(UTC), [(QUESTIONS[0], pair)], [SOURCE], warmup_seconds=21.4)
    assert "Ollama warm-up · 21.40 s · Excluded from averages" in page
    assert "Ollama 1.00 s (1/1)" in page and "OpenAI 2.00 s (1/1)" in page
    assert "<script>" not in page and "<img>" not in page
    assert "&lt;script&gt;" in page and "&lt;img&gt;" in page
    assert 'href="javascript:' not in page
    assert page.count('#page=11"') == 2


def test_mean_counts_completed_responses_only():
    error = Result("openai", "remote", 180, "", "Timeout")
    rows = [
        (QUESTIONS[0], [Result("ollama", "local", 1, "Answer"), error]),
        (QUESTIONS[1], [Result("ollama", "local", 2, "Answer"), error]),
    ]
    assert "Ollama 1.50 s (2/2)" in summary(rows)
    assert "OpenAI unavailable (0/2)" in summary(rows)
