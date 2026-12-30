# Upgrading and troubleshooting

[Quick start](../README.md) · [Provider and PDF settings](README.md) ·
[Docker and MCP](integrations.md) · [Test guide](../tests/README.md)

New here? [Check which prompt is listening](https://learn.douglasriches.com/ai-agents-document-tools-tutorial/terminal/#terminal--where-do-i-type) or jump to [a small diagnostic](#start-with-a-small-check).

## Upgrade from the February demo

1. Preserve your original PDFs, any local code changes and your private
   settings. If you need the former environment for comparison, use a fresh
   [checkout](../README.md#get-the-code) for this version. `make setup`
   synchronizes `.venv` with the lockfile and can remove extra packages.
2. Install uv and run `make setup` followed by `make check`. The new project
   uses `pyproject.toml` and `uv.lock`. Retire scripts that install
   `requirements.txt` or invoke `start.sh`.
3. Compare your settings with [the example](../.env.example). Select a
   [provider](README.md#configure-a-provider) only if you want generation.
   Search and ingestion no longer need an OpenAI key or embeddings. The old
   embedding, temperature and recursion settings have no effect.
4. Run `make verify-sources` to verify the NASA PDFs and build the new index.
   The Chroma database is unused. There is no database conversion. Keep old
   files until you have verified the results. Use a
   [separate directory](README.md#search-your-own-pdfs) for custom documents.
5. Rebuild the [Docker image](integrations.md#docker-compose) if you use it.
   If an earlier image was built with a real API key, rotate the key and
   retire affected images and caches. The [review](../REVIEW.md) explains
   how the old build could retain secrets. Rebuilding cannot remove old layers.

| Earlier workflow | Current equivalent |
| --- | --- |
| Chat with a model on startup | `make run` searches locally. Use `make run-ollama` or `make run-ai` for generation. |
| Semantic search in Chroma | Reviewed topics and SQLite full-text search. Try a specific mission ID or a phrase from the source. |
| `MCP_SERVER_URLS` and automatic filesystem tools | Set one `MCP_SERVER_URL` for explicit `--mcp` commands. Models have no filesystem tools. |
| Start and stop background MCP processes | Run `make mcp-http` in a dedicated terminal and press Ctrl+C there when done. |
| Embedding and vector database diagnostics | `make check`, `make test-retrieval` and `make verify-sources`. |
| Remove generated data | `make clean` clears Python, Ruff and pytest caches. It leaves the virtual environment, PDFs, index and settings intact. |

## Start with a small check

First [get the code](../README.md#get-the-code) if you haven't already.
Run from the directory containing `main.py`. These commands do not
print your API key or send questions to a model.

```sh
uv --version
make setup
uv run --locked python --version
uv run --locked python main.py "What were the planned objectives of Artemis I?"
```

If the last command shows the Artemis note and pages 3, 10 and 11, basic
search works. Diagnose the failing component below.

### Setup

- **Missing Make or uv** — Install Make and
  [uv](https://docs.astral.sh/uv/getting-started/installation/) and reopen the
  terminal. Without Make, use `uv sync --locked`, then run the CLI with
  `uv run --locked python main.py`.
- **Missing Python, FTS5 or incompatible interpreter** — Try
  `uv python install 3.12` then `uv sync --locked --python 3.12` in a clean
  checkout. The project requires Python 3.12 or newer. The MCP server uses
  POSIX filesystem operations. Use macOS or Linux for the complete suite.
- **Import or lockfile error** — Check that the project and lockfile are from
  the same revision. Exit an unrelated virtual environment and rerun
  `make setup` online. Activation is optional. In Bash or Zsh, you can run
  `source ./activate.sh` after setup and `deactivate` when done.

### Search and citations

- **No matching evidence** — Shorten the question and keep a distinctive
  term such as `RFMG`. Check the [note list](README.md#browse-the-ten-reviewed-notes).
  Use `--pdf` for detail beyond a note.
- **No PDF index** — Run `make verify-sources` for the NASA collection.
  For a custom folder, use the same `--data-dir` for ingestion and search.
- **Changed PDFs or unreadable index** — Finish copying the files, verify
  their editions and run `make ingest`. Rebuild custom indexes with
  `uv run --locked python ingest.py --data-dir "$PDF_DIR"` after setting
  `PDF_DIR` to your collection. Ensure the directory is writable during ingestion.
- **SHA-256 mismatch or unexpected edition** — Preserve the file and compare
  it with the [source catalog](../fetch_nasa_data.py). To check a fresh
  download without disturbing local files, run the commands below. If a new
  download also fails, the source may have changed. Review that edition and
  its page references before changing any checksum.

  ```sh
  CHECK_DIR="$(mktemp -d)"
  uv run --locked python fetch_nasa_data.py --data-dir "$CHECK_DIR"
  ```

- **No selectable text or encrypted PDF** — Use a readable, unencrypted copy
  that you are allowed to process. Apply OCR separately for scans. A single
  blank page in an otherwise readable PDF is fine.
- **Cannot connect to NASA** — The reviewed notes still work. To bypass
  an unavailable or stale index, point `--data-dir` at an empty directory
  and omit `--pdf`. Keep the original files intact.

### Generated answers

| Symptom | What to check |
| --- | --- |
| The wrong provider runs | `make run` always searches. `--provider` selects a provider explicitly. Check shell overrides of `AI_PROVIDER` and restart the session. |
| Cannot reach Ollama | Run `ollama list`. Start the Ollama app or `ollama serve`. Use a local HTTP URL with a port and no `/api` suffix. |
| Ollama reports a missing model or times out | Match the exact tag from `ollama list`. Allow time to load the model or try a smaller local model that supports JSON schemas. The client timeout is 120 seconds. |
| Missing OpenAI key | Edit the private `.env` in the project root. A shell export, even an empty one, wins. Check the selected provider before retrying. |
| OpenAI rejects a request | Check credentials, project access, billing, quota, selected model and reasoning effort. The client timeout is 35 seconds with automatic retries disabled. Retrying can incur charges. |
| Insufficient evidence | Inspect the same question without `--ai` or `--provider`. The source may lack the requested fact. |
| Invalid, incomplete or unverifiable answer | Check the source text directly. The model may have returned an invalid structure, a bad reference or a phrase missing from the evidence. Try a shorter question or a model that supports structured output. |

### Side-by-side demo

- **No comparison starts** — Both providers must be configured. Run
  `ollama list`, check the exact local model name and verify the OpenAI key
  is available. The runner also checks the Artemis I PDF and needs a
  writable `reports/` directory.
- **Ollama warm-up is slow or fails** — A large model can take time to load.
  Check `ollama ps` or try a smaller installed model. If preflight or warm-up
  fails, the runner stops before calling OpenAI and leaves the previous
  report in place. Check its timestamp.
- **A result says “Review”** — Inspect the question and citation in
  `reports/comparison.html`. For a failed CLI call, run that question
  separately with the affected provider using the [notes-only example](README.md#openai)
  to see the CLI diagnostic. Retrying OpenAI can incur charges.

### Docker and MCP

- **Permission denied on `/app/main.py`** — Rebuild an older image with
  `docker compose build demo`, then run `make docker-test`. The current
  image supports owner-only checkouts. Leave your host permissions intact.
- **Docker cannot see the PDFs** — Check that the PDFs and hidden
  `.nasa-pages.sqlite3` file are together in the [bind mount](integrations.md#add-pdfs).
  Run `ls -la data` on the host. Keep the mount writable for ingestion and
  read-only for queries.
- **Ollama works on the host only** — Use the
  [Docker Desktop example](integrations.md#connect-a-provider) or run the
  native CLI alongside Ollama. Compose requires explicit provider settings.
- **MCP connection refused** — Start `make mcp-http`. Ensure the client and
  server [use the same port](integrations.md#use-a-different-port).
  `make mcp-start` uses stdio and opens no HTTP port.
- **MCP tool failed** — List `.` and use a returned filename. Restart the
  server to pick up edits. Send a JSON object with the documented parameter
  names. Ctrl+C stops the HTTP server. After `MCP server stopped.`,
  Make may still report an interrupted command.
- **Guide download failed** — Check your connection to the
  [published tutorial](https://learn.douglasriches.com/ai-agents-document-tools-tutorial/).
  Run `make guide` from the project root with a writable `reports/` directory.
  You can keep reading the previous `reports/field-guide.html` while offline.
  If the download still fails, check the [latest publication](publishing.md#publish-the-site).
- **A check still fails** — Use the [test guide](../tests/README.md) to
  isolate the failure. When reporting it, include the revision, OS, Python
  version, command and redacted error. Remove credentials and private text.
