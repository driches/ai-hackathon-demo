"""Offline checks of the transport, ranking and CLI with miniature vectors."""

import httpx
import pytest

import main
from common import vectors
from common.nasa_search import load_bundle

QUESTION = "Which device checks remaining fuel?"


@pytest.fixture
def requests(monkeypatch):
    calls = []
    monkeypatch.setenv("OLLAMA_BASE_URL", "http://localhost:11434")
    monkeypatch.setenv("OLLAMA_API_KEY", "never-send")

    def post(url, *, json, trust_env, follow_redirects, timeout):
        assert url == "http://localhost:11434/api/embed"
        assert not trust_env and not follow_redirects and timeout
        assert json["model"] == "all-minilm" and not json["truncate"]
        calls.append(json["input"])
        rows = []
        for text in json["input"]:
            if text in (QUESTION, "IM-2 landing site"):
                rows.append([1, 0])
            elif "gauge propellant" in text:
                rows.append([3, 4])
            else:
                rows.append([0, 10])
        return httpx.Response(200, request=httpx.Request("POST", url), json={"embeddings": rows})

    monkeypatch.setattr(httpx, "post", post)
    return calls


def test_reuse_and_identifiers(requests):
    store = vectors.VectorStore(load_bundle())
    assert not requests
    with pytest.raises(ValueError):
        store.rank(" ")
    assert not requests
    [(score, passage)] = store.rank(QUESTION)
    assert score == pytest.approx(0.6)
    assert "RFMG" in passage.text and "SCALPSS" not in passage.text
    assert passage.pages == (10, 11, 12)
    assert store.rank("IM-2 landing site") == []
    assert [len(batch) for batch in requests] == [1, len(store.rows), 1]


def test_comparison_ignores_pdf_index(requests, tmp_path, capsys):
    from common.pdf_index import INDEX

    (tmp_path / INDEX).write_bytes(b"invalid")
    assert (
        main.main(["--data-dir", str(tmp_path), "--rankings", "--embed", "ollama", QUESTION]) == 0
    )
    lexical, semantic = capsys.readouterr().out.split("Vector matches")
    assert "Verification" in lexical and "RFMG" not in lexical
    assert "0.600" in semantic and "RFMG" in semantic and "clps_press_kit.pdf" in semantic


@pytest.mark.parametrize("rows", [[], [[0, 0]], [["x"]], [[1]], [[1, 0, 0]]])
def test_bad_batch_never_published(monkeypatch, rows):
    def post(url, **kwargs):
        count = len(kwargs["json"]["input"])
        result = rows * count if count > 1 else [[1, 0]]
        return httpx.Response(200, request=httpx.Request("POST", url), json={"embeddings": result})

    monkeypatch.setattr(httpx, "post", post)
    store = vectors.VectorStore(load_bundle())
    with pytest.raises(RuntimeError):
        store.rank(QUESTION)
    assert not store.rows


def test_no_keyword_fallback_or_implicit_generation(monkeypatch, capsys):
    def offline(*args, **kwargs):
        raise httpx.ConnectError("private details")

    monkeypatch.setattr(httpx, "post", offline)
    assert main.main(["--embed", "ollama", "Artemis I"]) == 1
    output = capsys.readouterr()
    assert not output.out and "ollama pull" in output.err and "private" not in output.err
    for flag in ["--ai", "--pdf", "--agent", "--mcp"]:
        with pytest.raises(SystemExit):
            main.main(["--embed", "ollama", flag, "Artemis"])
    monkeypatch.setenv("OLLAMA_BASE_URL", "https://example.com")
    with pytest.raises(ValueError, match="local URL"):
        vectors.VectorStore(load_bundle())
