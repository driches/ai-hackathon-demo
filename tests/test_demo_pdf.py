"""Exercise the shared PDF step offline with a tiny, pinned press kit."""

import hashlib
from io import BytesIO

import httpx2
import pytest
from pypdf import PdfWriter
from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject

import fetch_nasa_data as fetch
from common.demo_pdf import ARTEMIS, cubesat_evidence


def press_kit(monkeypatch, count=10):
    writer = PdfWriter()
    for _ in range(20):
        writer.add_blank_page(width=600, height=800)
    font = DictionaryObject(
        {
            NameObject("/Type"): NameObject("/Font"),
            NameObject("/Subtype"): NameObject("/Type1"),
            NameObject("/BaseFont"): NameObject("/Helvetica"),
        }
    )
    for page, text in [
        (11, f"deploying the {count} CubeSats riding inside the Orion stage adapter"),
        (20, "These CubeSats weigh about 25   pounds (11 kilograms) each, and contain science."),
    ]:
        sheet = writer.pages[page - 1]
        sheet[NameObject("/Resources")][NameObject("/Font")] = DictionaryObject(
            {NameObject("/F1"): font}
        )
        content = DecodedStreamObject()
        content.set_data(f"BT /F1 12 Tf ({text}) Tj ET".encode())
        sheet[NameObject("/Contents")] = content
    buf = BytesIO()
    writer.write(buf)
    data = buf.getvalue()
    monkeypatch.setitem(fetch.SHA256, ARTEMIS, hashlib.sha256(data).hexdigest())
    return data


def test_only_uses_pinned_artemis_pdf_and_reuses_it(tmp_path, monkeypatch):
    data = press_kit(monkeypatch)
    requests = []

    def respond(request):
        requests.append(str(request.url))
        return httpx2.Response(200, content=data)

    client = httpx2.Client
    monkeypatch.setattr(
        httpx2, "Client", lambda **kw: client(transport=httpx2.MockTransport(respond), **kw)
    )
    (tmp_path / "private.pdf").write_bytes(b"invalid")
    mass, count = cubesat_evidence(tmp_path)
    assert "25 pounds (11 kilograms)" in mass.text and mass.citation().endswith("#page=20")
    assert "10 CubeSats" in count.text and count.citation().endswith("#page=11")
    assert cubesat_evidence(tmp_path) == [mass, count]
    assert requests == [fetch.URLS[ARTEMIS]]
    assert (tmp_path / ARTEMIS).read_bytes() == data


def test_press_kit_must_actually_contain_the_count(tmp_path, monkeypatch):
    (tmp_path / ARTEMIS).write_bytes(press_kit(monkeypatch, count=9))
    with pytest.raises(ValueError, match="page 11"):
        cubesat_evidence(tmp_path)


def test_rejects_changed_press_kit_without_overwriting(tmp_path):
    path = tmp_path / ARTEMIS
    path.write_bytes(b"changed edition")
    with pytest.raises(ValueError, match="SHA-256"):
        cubesat_evidence(tmp_path)
    assert path.read_bytes() == b"changed edition"
