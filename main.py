#!/usr/bin/env python3
"""Search NASA documents locally, or generate a briefing with Ollama or OpenAI."""

import argparse
import json
import sqlite3
import sys
from pathlib import Path

import yaml

from common.config import PROVIDERS, AppConfig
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
    parser.add_argument(
        "--ai", action="store_true", help="generate an answer using AI_PROVIDER (default openai)"
    )
    parser.add_argument(
        "--provider", choices=PROVIDERS, help="enable AI and choose the provider for this session"
    )
    parser.add_argument("--model", help="override the model for --ai or --provider")
    parser.add_argument(
        "--mcp", metavar="TOOL", help="run one local MCP tool with optional JSON arguments"
    )
    parser.add_argument("--agent", metavar="TOPIC", help="find one note via local MCP")
    parser.add_argument(
        "--embed", choices=["ollama"], help="rank note or PDF chunks with local all-minilm"
    )
    parser.add_argument(
        "--rankings", action="store_true", help="compare lexical and vector results"
    )
    parser.add_argument("--pdf", action="store_true", help="search indexed PDF pages directly")
    parser.add_argument("--data-dir", type=Path, default=Path("data"))
    args = parser.parse_args(argv)
    use_ai = args.ai or args.provider is not None
    if args.model is not None and not use_ai:
        parser.error("--model requires --ai or --provider")
    if args.mcp is not None and (args.pdf or use_ai):
        parser.error("--mcp cannot be combined with --pdf, --ai or --provider")
    if args.embed and args.ai and not args.provider:
        parser.error("choose --provider explicitly for vector RAG")
    if args.embed and args.mcp is not None:
        parser.error("--embed cannot be combined with --mcp")
    if args.rankings and (not args.embed or use_ai):
        parser.error("--rankings requires --embed ollama without generation")
    if args.agent is not None and (
        args.question is not None or args.mcp is not None or args.pdf or use_ai or args.embed
    ):
        parser.error("use --agent TOPIC on its own")
    try:
        if args.agent is not None:
            from common.agent import find_note

            display(find_note(AppConfig.load().mcp_url, args.agent))
            return 0
        if args.mcp is not None:
            from common.mcp_client import call_tool

            result = call_tool(
                AppConfig.load().mcp_url, args.mcp, json.loads(args.question or "{}")
            )
            print(json.dumps(result, indent=2))
            return 0

        generate = None
        mode_name = "Local search"
        if use_ai:
            config = AppConfig.load(provider=args.provider, model=args.model)
            config.validate_ai()
            from common.answers import build_session

            generate = build_session(config)
            provider_name = "Ollama" if config.provider == "ollama" else "OpenAI"
            mode_name = f"{provider_name} · {config.model}"
        notes = [] if args.pdf else load_bundle()

        rank = None
        if args.embed:
            if args.pdf:
                from functools import partial

                from common.pdf_vectors import rank_pdf

                rank = partial(rank_pdf, args.data_dir)
            else:
                from common.vectors import VectorStore

                rank = VectorStore(notes).rank
            mode_name += " · Ollama embeddings"

        def ask(question: str) -> None:
            if rank is None:
                sources = search(question, notes, args.data_dir, pdf_only=args.pdf)
            else:
                ranked = rank(question)
                sources = [source for _, source in ranked]
                if args.rankings:
                    baseline = search(
                        question, notes, args.data_dir, notes_only=not args.pdf, pdf_only=args.pdf
                    )
                    label = "PDF pages" if args.pdf else "whole notes"
                    display(f"{question}\nWord matches ({label})")
                    display(local_answer(baseline) if baseline else "No matching evidence.")
                    display("Vector matches (chunks)")
                    for score, source in ranked:
                        display(f"{score:.3f}  {local_answer([source])}")
                    if not ranked:
                        display("No matching evidence.")
                    return
            if generate is not None:
                display(generate(question, sources))
            else:
                display(local_answer(sources))

        if args.question is not None:
            ask(args.question)
            return 0
        interactive = sys.stdin.isatty()
        if interactive:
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
