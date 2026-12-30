"""Save the published offline guide without replacing a good copy on failure."""

import stat
import sys
import zlib
from http.client import HTTPException
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.request import Request, urlopen
from zipfile import ZIP_DEFLATED, ZIP_STORED, BadZipFile, ZipFile

URL = "https://learn.douglasriches.com/ai-agents-document-tools-tutorial/field-guide.zip"
OUTPUT = Path("reports/field-guide.html")
MAX_ARCHIVE = 16 * 1024 * 1024
MAX_HTML = 32 * 1024 * 1024


def download() -> bytes:
    request = Request(
        URL,
        headers={
            "User-Agent": "NASA-Demo-Guide/1.0 (https://github.com/driches/ai-hackathon-demo)"
        },
    )
    with urlopen(request, timeout=30) as response:
        if response.status != 200 or response.geturl() != URL:
            raise ValueError("Unexpected guide download response")
        data = response.read(MAX_ARCHIVE + 1)
    if len(data) > MAX_ARCHIVE:
        raise ValueError("Guide archive exceeds the download limit")

    with ZipFile(BytesIO(data)) as archive:
        if archive.namelist() != [OUTPUT.name]:
            raise ValueError(f"Expected only {OUTPUT.name} in the archive")
        info = archive.getinfo(OUTPUT.name)
        if (
            info.orig_filename != OUTPUT.name
            or stat.S_IFMT(info.external_attr >> 16) not in (0, stat.S_IFREG)
            or info.compress_type not in (ZIP_STORED, ZIP_DEFLATED)
            or not 0 < info.file_size <= MAX_HTML
        ):
            raise ValueError("Invalid guide file type or size")
        # Read one bounded regular file. Never extract paths or permissions from the ZIP.
        html = archive.read(info)
    if (
        len(html) != info.file_size
        or not html.startswith(b"<!doctype html>")
        or b'id="welcome"' not in html
        or not html.rstrip().endswith(b"</html>")
    ):
        raise ValueError("Incomplete offline guide")
    return html


def main() -> int:
    try:
        if OUTPUT.parent.is_symlink() or OUTPUT.is_symlink():
            raise ValueError(f"Refusing a symbolic link at {OUTPUT.parent} or {OUTPUT}")
        html = download()
        OUTPUT.parent.mkdir(exist_ok=True)
        with TemporaryDirectory(dir=OUTPUT.parent) as staging:
            temp = Path(staging) / OUTPUT.name
            temp.write_bytes(html)
            temp.replace(OUTPUT)
    except (
        OSError,
        HTTPException,
        BadZipFile,
        ValueError,
        RuntimeError,
        EOFError,
        zlib.error,
    ) as exc:
        print(f"Guide download failed. {exc}", file=sys.stderr)
        return 1
    print(f"Open {OUTPUT} in your browser.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
