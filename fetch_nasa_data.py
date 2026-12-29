"""Fetch the exact NASA PDF editions used by the knowledge bundle."""

import argparse
import hashlib
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

import httpx2
from pypdf import PdfReader
from pypdf.errors import PdfReadError

URLS: dict[str, str] = {
    "nasa_se_handbook.pdf": (
        "https://www.nasa.gov/wp-content/uploads/2018/09/nasa_systems_engineering_handbook_0.pdf"
    ),
    "artemis_i_press_kit.pdf": (
        "https://www.nasa.gov/wp-content/uploads/static/artemis-i-press-kit/"
        "img/Artemis%20I_Press%20Kit.pdf"
    ),
    "clps_press_kit.pdf": (
        "https://www.nasa.gov/wp-content/uploads/2024/01/"
        "np-2023-12-016-jsc-clps-im-press-kit-web-508.pdf"
    ),
}

# Changing an edition also requires reviewing the bundle's page references.
SHA256 = {
    "nasa_se_handbook.pdf": "8eeb4887a4dc57a23049da7dd2ed556833cf98e214b240468d987873164ff688",
    "artemis_i_press_kit.pdf": "551f510e493f3ef9bc834afe740d659b1f9772f3dc39845aba0bd7a8433b40c7",
    "clps_press_kit.pdf": "4ec91714178a9c5f33d35d0b9433875219b72750a8801784113fd215bf3ff88d",
}
MAX_BYTES = 16 * 1024 * 1024


def verify_source(path: Path) -> int:
    """Check a pinned file before parsing it and return its PDF page count."""
    if path.is_symlink() or not path.is_file():
        raise ValueError(f"Expected a regular file at {path}")
    if path.stat().st_size > MAX_BYTES:
        raise ValueError(f"{path.name} exceeds the {MAX_BYTES} byte limit")
    with path.open("rb") as source:
        if hashlib.file_digest(source, "sha256").hexdigest() != SHA256[path.name]:
            raise ValueError(
                f"SHA-256 mismatch for {path.name}. Check the edition before retrying."
            )
        source.seek(0)
        pages = len(PdfReader(source).pages)
    if not pages:
        raise ValueError(f"{path.name} has no pages")
    return pages


def _download(client: httpx2.Client, url: str, destination: Path) -> int:
    with TemporaryDirectory(dir=destination.parent) as staging:
        temp = Path(staging) / destination.name
        with client.stream("GET", url) as response:
            response.raise_for_status()
            with temp.open("wb") as out:
                for block in response.iter_bytes(chunk_size=65536):
                    if out.tell() + len(block) > MAX_BYTES:
                        raise ValueError(f"{destination.name} exceeds the {MAX_BYTES} byte limit")
                    out.write(block)
        pages = verify_source(temp)
        # A hard link publishes the validated file atomically and cannot replace
        # a file created by another process during the download.
        destination.hardlink_to(temp)
        return pages


def ensure_source(path: Path) -> int:
    """Verify one catalog entry, downloading it only if absent."""
    url = URLS[path.name]
    if path.exists() or path.is_symlink():
        return verify_source(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with httpx2.Client(timeout=httpx2.Timeout(60, connect=10)) as client:
        return _download(client, url, path)


def download_nasa_documents(data_dir: Path = Path("data")) -> None:
    """Download missing documents, checking existing files without changing them."""
    for name in URLS:
        path = data_dir / name
        pages = ensure_source(path)
        print(f"Verified {path} ({pages} pages)")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-dir", type=Path, default=Path("data"))
    args = parser.parse_args(argv)
    try:
        download_nasa_documents(args.data_dir)
    except (OSError, ValueError, httpx2.HTTPError, PdfReadError) as exc:
        print(f"NASA download failed. {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
