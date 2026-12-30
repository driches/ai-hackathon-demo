# How NASA Q&A answers a question

Start with [project setup](../README.md#setup) and run the examples from the
folder containing `main.py`. See the [test guide](../tests/README.md) for verification.
For a guided exercise, [trace the CubeSat search and build a smaller Q&A app](https://learn.douglasriches.com/ai-agents-document-tools-tutorial/build/).

## Trace a search

For an introduction to the code, [read a Python search one line at a time](https://learn.douglasriches.com/ai-agents-document-tools-tutorial/python/).

Start at [main.py](../main.py). By default it loads the reviewed notes once per session,
searches locally for each question and prints the matches directly unless the
caller explicitly enables generation. The same search supplies both providers.

Inspect the evidence before debugging a generated answer. This example uses an
empty directory to isolate the reviewed notes from any local PDFs.

```sh
uv run --locked python - <<'PY'
from pathlib import Path
from tempfile import TemporaryDirectory
from common.nasa_search import load_bundle, search

with TemporaryDirectory() as folder:
    hits = search("How does NASA manage technical risk?", load_bundle(), Path(folder))
    print(hits[0].title)
    print(hits[0].citation())
    assert "RIDM" in hits[0].text
PY
```

The first result should cite handbook pages 149, 152 and 153. Page numbers
count from the PDF cover. A link opens the first page in the cited set.

| Module | Where to look |
| --- | --- |
| [nasa_search.py](nasa_search.py) | `load_bundle()` follows the [knowledge index](../knowledge/index.md), validates metadata and matches each PDF name to its official URL. `search()` ranks notes and returns up to four `Evidence` objects. |
| [pdf_index.py](pdf_index.py) | `build_index()` extracts page text into SQLite FTS5 and replaces the index atomically. `search_pages()` opens the index read-only and checks its source fingerprints. |
| [pdf_vectors.py](pdf_vectors.py) | `build_vectors()` adds overlapping page chunks and the local model fingerprint before the atomic replacement. `rank_pdf()` reads an existing index and embeds the question. |
| [vectors.py](vectors.py) | `VectorStore` keeps note chunks in memory. Both stores use `rank_rows()` for identifier checks and cosine similarity. |
| [agent.py](agent.py) | `find_note()` chooses whether to request a second MCP tool using the filename search result. |
| [config.py](config.py) | `AppConfig.load()` resolves provider and model overrides in order of precedence from CLI flags, shell variables, `.env` and defaults. `validate_ai()` checks the selected provider. |
| [answers.py](answers.py) | `build_session()` compiles the LangGraph workflow. `_model()` selects a LangChain integration. `render()` validates each point and constructs citations. |
| [mcp_client.py](mcp_client.py) | `call_tool()` runs one explicitly requested read-only tool over local Streamable HTTP. |

Search keeps the first 32 distinct nontrivial terms, preserving identifiers
such as `IM-2` and `Phase B`. Title matches carry more weight than tags,
descriptions or body text. Even if a note matches every term, indexed excerpts
matching all those terms can fill the remaining slots. A tag alone cannot
establish that a note contains the answer. Use `--pdf` to bypass notes entirely.
A changed PDF invalidates the index the next time it is searched.
Rerun [ingest.py](../ingest.py) with
the same `--data-dir` to rebuild it. The index contains the extracted text.

## Follow a generated answer

`--ai` uses `AI_PROVIDER` (default `openai`). `--provider ollama` or
`--provider openai` selects a provider directly. The session caches its model
client and starts each question with a fresh graph state.

1. **Route.** Empty evidence goes to `no_evidence` and ends without constructing
   a model. Otherwise the graph runs `generate`, then `verify`.
2. **Generate.** LangChain's `init_chat_model` selects the adapter. One call
   requests the Pydantic `Answer` schema. System instructions stay separate
   from the question and numbered evidence titles and text. The CLI can send
   custom PDF excerpts to the selected provider. Graph invocation disables
   LangSmith tracing.
3. **Verify.** The application rejects incomplete or unparseable responses.
   Each of at most four points needs a valid one-based source ID, a statement
   and a supporting quote. After normalising whitespace, the renderer checks
   that the quote has at least three whitespace-separated parts and occurs
   in the source text. It does not check word boundaries.
   A failed check rejects the entire answer. An empty points list reports
   insufficient evidence. The renderer assigns reference numbers and derives
   links and pages locally. Matching a phrase cannot establish that the
   conclusion follows from it. Check the original pages.

Ollama accepts a local endpoint, excludes cloud tags and strips authorization
headers. The client disables proxies from the environment and HTTP redirects.
OpenAI uses the Responses API with `store=False` and automatic retries disabled.
Provider errors stay with the selected provider. A failed local request cannot
trigger an OpenAI call.

## Reproduce the paired demo

[`make compare`](../docs/demo.md#run-the-comparison) launches
[compare.py](../compare.py). The four prompts, citation and keyword checks,
and timed CLI calls live in [demo.py](demo.py). The opt-in
[provider tests](../tests/verify_providers.py) use those same cases. Keep
changes to their prompts in sync with the walkthrough.

After preflight, the runner sends one neutral prompt to Ollama before
starting any timed process. Keep this warm-up outside the shared question
list so it never reaches OpenAI or contributes to either mean.

Each pair starts two fresh processes with explicit model names and the same
empty data directory. Only the public notes participate in generation.
[demo_pdf.py](demo_pdf.py) checks the two CubeSat excerpts separately.
[demo_report.py](demo_report.py) formats the resulting transcripts, escapes
model text and links only to known NASA PDF pages. The browser needs no API
key or server. Generated reports stay outside Git.

## Keep MCP separate

`--mcp` selects a separate CLI path that excludes AI and PDF search. The
[server](../mcp_filesystem.py) snapshots visible Markdown files from the
configured public directory at startup. Restart it after edits. The four
tools list directories, search file names, read pages and report file metadata.
The model receives neither tool permissions nor results. HTTP is unauthenticated
and bound to loopback. Keep private material outside the served directory.

## Extend the demo

- **Add a reviewed note.** Follow [the bundle conventions](../CLAUDE.md),
  link the note from the index and a related concept, and update the log.
  Add a distinctive term for every cited page to `ANCHORS` in
  [verify_sources.py](../tests/verify_sources.py). Register a new official
  edition in `URLS` and `SHA256` in [fetch_nasa_data.py](../fetch_nasa_data.py)
  after checking the original. Add a representative question to
  [test_search.py](../tests/test_search.py). Run `make check` and `make verify-sources`.
- **Add a model provider.** Add its LangChain integration with `uv add` and
  include both dependency files in the change. Update `PROVIDERS`, config
  loading, validation, CLI labels and [the environment example](../.env.example).
  Choose the adapter explicitly in `_model()` and map its completion and
  failure signals in `generate`. Keep the shared schema and verification
  rules. Cover configuration in [test_cli.py](../tests/test_cli.py) and use
  in-memory HTTP responses in [test_answers.py](../tests/test_answers.py).
  Keep [live provider checks](../tests/verify_providers.py) opt-in.
