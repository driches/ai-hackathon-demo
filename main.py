#!/usr/bin/env python3
"""Ask about NASA documents locally, or opt in to OpenAI synthesis with --ai."""

import argparse
import json
import sqlite3
import sys
from pathlib import Path

import yaml

from common.config import AppConfig
from common.nasa_search import Evidence, load_bundle, search


def local_answer(sources: list[Evidence]) -> str:
    if not sources:
        return "No matching evidence. Try different terms or index more PDFs."
    return "\n\n".join(f"{s.title}\n{s.text}\n{s.citation()}" for s in sources)


def display(text: str) -> None:
    # PDF text and generated answers can contain terminal control characters.
    print("".join(c for c in text if c.isprintable() or c == "\n"))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("question", nargs="?", help="a quoted question, or omit to start a session")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--ai", action="store_true", help="send the question and matches to OpenAI")
    mode.add_argument(
        "--mcp", metavar="TOOL", help="run one local MCP tool with optional JSON arguments"
    )
    parser.add_argument("--pdf", action="store_true", help="search indexed PDF pages directly")
    parser.add_argument("--data-dir", type=Path, default=Path("data"))
    args = parser.parse_args(argv)
    if args.mcp and args.pdf:
        parser.error("--mcp and --pdf cannot be combined")
    try:
        if args.mcp:
            from common.mcp_client import call_tool

            result = call_tool(
                AppConfig.load().mcp_url, args.mcp, json.loads(args.question or "{}")
            )
            print(json.dumps(result, indent=2))
            return 0

        config = AppConfig.load() if args.ai else None
        if config:
            config.validate_ai()
        notes = [] if args.pdf else load_bundle()

        def ask(question: str) -> None:
            sources = search(question, notes, args.data_dir, pdf_only=args.pdf)
            if config:
                from common.answers import synthesize

                display(synthesize(question, sources, config))
            else:
                display(local_answer(sources))

        if args.question is not None:
            ask(args.question)
            return 0
        interactive = sys.stdin.isatty()
        if interactive:
            mode_name = f"OpenAI · {config.model}" if config else "Local search"
            print(f"NASA document Q&A · {mode_name}\nAsk a question or type 'quit' to exit.")
        while True:
            if interactive:
                print("Ask > ", end="", flush=True)
            line = sys.stdin.readline()
            if not line or line.strip().lower() in {"q", "quit", "exit"}:
                return 0
            if line.strip():
                try:
                    ask(line.strip())
                except (ValueError, RuntimeError) as exc:
                    if not interactive:
                        raise
                    print(f"Error. {exc}", file=sys.stderr)
    except KeyboardInterrupt:
        return 130
    except sqlite3.Error:
        print("Cannot read the PDF index. Run 'make ingest' to rebuild it.", file=sys.stderr)
    except (ValueError, RuntimeError, OSError, yaml.YAMLError) as exc:
        print(f"Error. {exc}", file=sys.stderr)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
