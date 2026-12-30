"""Exercise the offline edition download without contacting the public website."""

import stat
from io import BytesIO
from pathlib import Path
from unittest.mock import Mock
from zipfile import ZIP_DEFLATED, ZIP_STORED, ZipFile, ZipInfo

import pytest

from scripts import download_guide as guide

HTML = b'<!doctype html><html><article id="welcome">Guide</article></html>'
FILE = "field-guide.html"


def archive(name=FILE, body=HTML, *, extra=False, compression=ZIP_DEFLATED):
    buf = BytesIO()
    with ZipFile(buf, "w", compression) as bundle:
        bundle.writestr(name, body)
        if extra:
            bundle.writestr("../extra.txt", b"Unexpected")
    return buf.getvalue()


@pytest.fixture
def response(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)

    def serve(data, *, status=200, url=guide.URL):
        stream = BytesIO(data)
        stream.status = status
        stream.geturl = lambda: url
        monkeypatch.setattr(guide, "urlopen", Mock(return_value=stream))

    return serve


@pytest.fixture
def previous(response):
    guide.OUTPUT.parent.mkdir()
    guide.OUTPUT.write_bytes(b"Previous")
    yield
    assert guide.OUTPUT.read_bytes() == b"Previous"
    assert list(guide.OUTPUT.parent.iterdir()) == [guide.OUTPUT]


def test_install_and_refresh_published_guide(response):
    for html in (HTML, HTML.replace(b"Guide", b"Updated")):
        response(archive(body=html))
        assert guide.main() == 0
        guide.urlopen.assert_called_once()
        request = guide.urlopen.call_args.args[0]
        assert request.full_url == guide.URL
        assert request.get_header("User-agent").startswith("NASA-Demo-Guide/")
        assert guide.urlopen.call_args.kwargs == {"timeout": 30}
        assert Path("reports/field-guide.html").read_bytes() == html
        assert list(guide.OUTPUT.parent.iterdir()) == [guide.OUTPUT]


@pytest.mark.parametrize(
    "data",
    [
        b"Invalid ZIP",
        archive("../field-guide.html"),
        archive(extra=True),
        archive(body=b""),
        archive(body=b"<!doctype html><html>Site error</html>"),
        archive(compression=ZIP_STORED).replace(b"Guide", b"Other"),
    ],
)
def test_rejects_wrong_contents_or_corruption(response, previous, data, capsys):
    response(data)
    assert guide.main() == 1
    assert "Guide download failed" in capsys.readouterr().err
    assert not Path("extra.txt").exists()
    assert not Path(FILE).exists()


def test_rejects_link_in_archive(response, previous):
    link = ZipInfo(FILE)
    link.external_attr = (stat.S_IFLNK | 0o777) << 16
    response(archive(link))
    assert guide.main() == 1


@pytest.mark.parametrize("limit", ["MAX_ARCHIVE", "MAX_HTML"])
def test_bounds_both_archive_and_html(response, previous, limit, monkeypatch):
    monkeypatch.setattr(guide, limit, 32)
    response(archive())
    assert guide.main() == 1


def test_rejects_other_origins_or_incomplete_responses(response, previous):
    response(archive(), url="https://other.example/guide.zip")
    assert guide.main() == 1
    response(archive(), status=206)
    assert guide.main() == 1


def test_network_failure_preserves_previous_copy(previous, monkeypatch):
    monkeypatch.setattr(guide, "urlopen", Mock(side_effect=TimeoutError("Timed out")))
    assert guide.main() == 1


def test_publish_failure_removes_staged_file(response, previous, monkeypatch):
    response(archive())
    monkeypatch.setattr(Path, "replace", Mock(side_effect=PermissionError("Read-only")))
    assert guide.main() == 1


def test_refuses_symlinked_output_directory(response, tmp_path):
    response(archive())
    guide.OUTPUT.parent.symlink_to(tmp_path, target_is_directory=True)
    assert guide.main() == 1
    guide.urlopen.assert_not_called()
    assert not Path(FILE).exists()
