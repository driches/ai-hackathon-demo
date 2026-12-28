"""Offline checks for pinned NASA downloads and immutable source files."""

import hashlib
from io import BytesIO

import httpx2
import pytest
from pypdf import PdfWriter

import fetch_nasa_data as fetch


@pytest.fixture
def pdf(monkeypatch):
    buf = BytesIO()
    writer = PdfWriter()
    writer.add_blank_page(width=100, height=100)
    writer.write(buf)
    content = buf.getvalue()
    monkeypatch.setattr(fetch, "URLS", {"test.pdf": "https://www.nasa.gov/test.pdf"})
    monkeypatch.setattr(fetch, "SHA256", {"test.pdf": hashlib.sha256(content).hexdigest()})
    return content


def mock_http(monkeypatch, handler):
    client = httpx2.Client
    monkeypatch.setattr(
        httpx2, "Client", lambda **kw: client(transport=httpx2.MockTransport(handler), **kw)
    )


def test_all_sources_are_pinned():
    assert fetch.URLS.keys() == fetch.SHA256.keys()
    assert all(url.startswith("https://www.nasa.gov/") for url in fetch.URLS.values())


def test_verified_download_is_reused(pdf, tmp_path, monkeypatch):
    requests = []

    def serve(request):
        requests.append(str(request.url))
        return httpx2.Response(200, content=pdf)

    mock_http(monkeypatch, serve)
    dest = tmp_path / "docs"
    assert fetch.main(["--data-dir", str(dest)]) == 0
    assert (dest / "test.pdf").read_bytes() == pdf
    fetch.download_nasa_documents(dest)
    assert requests == [fetch.URLS["test.pdf"]]


@pytest.mark.parametrize(
    ("status", "body", "message"),
    [(503, b"", "503"), (200, b"HTML", "SHA-256"), (200, b"x" * 17, "limit")],
)
def test_failed_download_leaves_no_files(pdf, tmp_path, monkeypatch, capsys, status, body, message):
    monkeypatch.setattr(fetch, "MAX_BYTES", 16)
    mock_http(monkeypatch, lambda request: httpx2.Response(status, content=body))
    assert fetch.main(["--data-dir", str(tmp_path)]) == 1
    assert message in capsys.readouterr().err
    assert not list(tmp_path.iterdir())


def test_existing_changed_file_is_preserved(pdf, tmp_path, monkeypatch):
    mock_http(monkeypatch, lambda request: pytest.fail("Existing file must not be fetched"))
    dest = tmp_path / "test.pdf"
    dest.write_bytes(b"local edits")
    with pytest.raises(ValueError, match="SHA-256"):
        fetch.download_nasa_documents(tmp_path)
    assert dest.read_bytes() == b"local edits"


def test_concurrent_creation_cannot_overwrite_source(pdf, tmp_path, monkeypatch):
    dest = tmp_path / "test.pdf"

    def serve(request):
        dest.write_bytes(b"other process")
        return httpx2.Response(200, content=pdf)

    mock_http(monkeypatch, serve)
    with pytest.raises(FileExistsError):
        fetch.download_nasa_documents(tmp_path)
    assert dest.read_bytes() == b"other process"
    assert list(tmp_path.iterdir()) == [dest]


def test_symlink_cannot_stand_in_for_source(pdf, tmp_path, monkeypatch):
    mock_http(monkeypatch, lambda request: pytest.fail("Must not fetch through a symlink"))
    other = tmp_path / "other.pdf"
    other.write_bytes(pdf)
    (tmp_path / "test.pdf").symlink_to(other)
    with pytest.raises(ValueError, match="regular file"):
        fetch.download_nasa_documents(tmp_path)
    assert other.read_bytes() == pdf


def test_interrupted_stream_is_discarded(pdf, tmp_path, monkeypatch):
    def interrupted():
        yield b"%PDF-" + b" " * 65536
        raise httpx2.ReadTimeout("stream interrupted")

    mock_http(monkeypatch, lambda request: httpx2.Response(200, content=interrupted()))
    assert fetch.main(["--data-dir", str(tmp_path)]) == 1
    assert not list(tmp_path.iterdir())
