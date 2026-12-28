#!/usr/bin/env python3
"""Rebuild the local page index from text PDFs without using an API."""

import argparse
import sqlite3
import sys
from pathlib import Path

from common.pdf_index import build_index


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-dir", type=Path, default=Path("data"))
    args = parser.parse_args(argv)
    try:
        indexed, total = build_index(args.data_dir)
    except (OSError, ValueError, sqlite3.Error) as exc:
        print(f"Ingestion failed. {exc}", file=sys.stderr)
        return 1
    print(f"Indexed {indexed} of {total} PDF pages. Skipped {total - indexed} without text.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
