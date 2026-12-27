# NASA document Q&A

Ask about engineering decisions, Artemis I, and commercial lunar deliveries. The demo
starts with ten [reviewed notes](knowledge/index.md) that cite specific NASA PDF
pages. It can also search full PDFs locally and write a cited briefing with a
local Ollama model or OpenAI.

The handbook is guidance. The press kits describe **plans**. A target temperature
in a press kit cannot establish what happened in flight.

## Run a five-minute demo

Use macOS or Linux, [uv](https://docs.astral.sh/uv/getting-started/installation/),
Python 3.12 or newer and Make. Run these commands from the checkout. uv can install
a compatible Python if needed.

```sh
make setup
make run
```

No API key, PDF download, model server or database is needed for the first question.
After setup, `.venv/bin/python main.py` runs directly without a network connection.
The prompt accepts one question at a time. Use `quit`, `exit`, `q` or end of input to stop.

| Ask | Check the answer against |
| --- | --- |
| What were the planned objectives of Artemis I? | Orion’s heat shield, operations and recovery, press kit pages 3, 10 and 11 |
| How does NASA manage technical risk? | Decision making, continuous monitoring and thresholds, handbook pages 149, 152 and 153 |
| What does NASA buy under CLPS? | A lunar delivery service, IM-1 press kit pages 4, 7 and 9 |
| What was budgeted for Artemis I? | The kit gives cost considerations without an itemized budget |

Search-only mode returns matching notes or excerpts. Links point to the first cited
**physical PDF page**, counting the cover as page 1. The printed page number may
differ. Use a quoted argument for a single question, or pipe one question per line.

```sh
uv run --locked python main.py "Where was IM-1 intended to land?"
printf 'What did RFMG measure?\nHow does validation differ from verification?\n' | make run
```

## Search the original PDFs

```sh
make verify-sources
uv run --locked python main.py "How much do CubeSats weigh?"
uv run --locked python main.py --pdf "What is the IM-2 landing site?"
```

`make verify-sources` runs the download, ingestion and evidence checks in order.

1. `make fetch-data` downloads the [Systems Engineering Handbook](https://www.nasa.gov/wp-content/uploads/2018/09/nasa_systems_engineering_handbook_0.pdf), [Artemis I press kit](https://www.nasa.gov/wp-content/uploads/static/artemis-i-press-kit/img/Artemis%20I_Press%20Kit.pdf)
   and [CLPS IM-1 press kit](https://www.nasa.gov/wp-content/uploads/2024/01/np-2023-12-016-jsc-clps-im-press-kit-web-508.pdf)
   to `data/`. The downloader checks the pinned SHA-256 digests, reuses matching
   files and leaves existing files untouched. Review a changed edition before
   updating its digest and page references.
2. `make ingest` extracts selectable text with pypdf. It replaces the local
   SQLite FTS5 page index only after the entire rebuild succeeds. Repeating the
   command cannot append duplicate pages. The original PDFs stay unchanged.
3. The source checks compare the notes, page text and expected terms, then run
   questions that require details outside the notes.

Search ranks titles, tags and note text. When a note misses query terms, the CLI
can also search the page index. `--pdf` searches only that index. The matching
uses words and phrases, so try the document’s own terminology for difficult
queries. Missing results do not establish that something never happened.

For your own trusted, text-based PDFs, use a separate directory. The index
contains document text. Keep it as private as the PDFs. Rebuild after changing,
adding or removing files. Scans need OCR on a copy before ingestion.

```sh
uv run --locked python ingest.py --data-dir "/path/to/pdfs"
uv run --locked python main.py --pdf --data-dir "/path/to/pdfs" "your question"
```

## Generate a cited briefing

| Command | Behavior |
| --- | --- |
| `make run` | Search only, even with a provider configured |
| `make run-ollama` | Use a local model through Ollama |
| `make run-ai` | Use `AI_PROVIDER`, which defaults to `openai` |

### Ollama

Start the Ollama desktop app or run `ollama serve` in a separate terminal.
Use `ollama list` to check the installed model names. The demo Mac uses
`qwen3.8:27b-mlx`. Choose a local model that supports structured JSON output.

```sh
ollama list
export OLLAMA_MODEL=qwen3.8:27b-mlx
make run-ollama
uv run --locked python main.py --provider ollama --model "$OLLAMA_MODEL" "What does NASA buy under CLPS?"
```

Ollama needs no OpenAI key. The client uses `http://127.0.0.1:11434` by default.
Set `OLLAMA_BASE_URL` for another local port. Use a loopback address or
`host.docker.internal` with an explicit port. The demo rejects cloud model
tags and never switches providers on failure.

### OpenAI

Set `OPENAI_API_KEY` in the shell or an untracked `.env`. **OpenAI requests
can incur charges and send your question and matching text to OpenAI.** This
can include custom PDF excerpts. Only send material you are authorized to share.

```sh
uv run --locked python main.py --provider openai "Explain the difference between RIDM and CRM."
```

The OpenAI integration uses the Responses API with
[GPT-6 Luna](https://developers.openai.com/api/docs/models/gpt-6-luna) and low
reasoning effort by default. Set `OPENAI_MODEL` and `OPENAI_REASONING_EFFORT`
for another compatible model.

### Switching providers

Copy [.env.example](.env.example) to `.env` for persistent settings. Shell
values take precedence. Set `AI_PROVIDER=ollama` to make `--ai` use Ollama.
`--provider ollama` or `--provider openai` enables generation and overrides
that setting for one run. Use `--model` with either `--ai` or `--provider`.

Both providers use the same LangChain and LangGraph workflow. Search selects
up to four notes or excerpts locally. With no evidence, the workflow skips
the model. Otherwise, it requests a structured answer and checks each source
ID and supporting phrase before adding citations locally. Each question is
independent. Check the cited pages before relying on a generated interpretation.

## Optional read-only MCP tools

`make mcp-start` serves the [knowledge bundle](knowledge/index.md) over stdio.
For a local Streamable HTTP demonstration, run `make mcp-http` in one terminal
and use another terminal for the client.

```sh
uv run --locked python main.py --mcp list_directory
uv run --locked python main.py --mcp search_files '{"directory":".","pattern":"artemis"}'
uv run --locked python main.py --mcp read_file '{"file_path":"artemis-i.md"}'
uv run --locked python main.py --mcp get_file_info '{"file_path":"index.md"}'
```

The server takes a snapshot of visible, regular Markdown files at startup.
Restart it after edits. Reads are limited to 100 lines and 16,384 characters.
Lists stop at 50 entries. Links to other files are excluded. The model cannot
call the tools or see the results. HTTP binds to `127.0.0.1:8000` and has no
authentication. Use it only with public notes on a trusted machine. Stop the
foreground server with Ctrl+C. To change ports, use `FASTMCP_PORT` on the server
and `MCP_SERVER_URL=http://127.0.0.1:8001/mcp` on the client for port 8001.

## Docker

Docker Compose v2 can run the demo without installing Python or uv on the host.
The image contains the notes and locked runtime dependencies. It runs as UID
10001. Compose uses a read-only filesystem and publishes no ports.

```sh
make docker-test
make docker-interactive
# With an index built on the host
docker compose run --rm -T -v "$PWD/data:/app/data:ro" demo --pdf "How much do CubeSats weigh?"
# With Ollama running on the Docker Desktop host
docker compose run --rm -T -e OLLAMA_BASE_URL=http://host.docker.internal:11434 \
  -e OLLAMA_MODEL=qwen3.8:27b-mlx demo --provider ollama "What does NASA buy under CLPS?"
# With a shell-exported key, for a billable request
docker compose run --rm -T -e OPENAI_API_KEY demo --provider openai "What does NASA buy under CLPS?"
```

## Verification and migration

Run `make verify-all` for the offline suite, NASA download and citation checks,
Docker smoke test, then four live questions per provider. This requires Docker,
a running Ollama server with the chosen model and an OpenAI key. **The OpenAI
part is billable.** The live checks use an empty temporary data directory so
they only send examples from the public notes.

GitHub Actions runs the offline suite on Python 3.12–3.15 for pull requests
to `main` and pushes to `main`. The 3.15 job also builds and checks Docker.
Manual dispatch adds NASA source verification. CI uses in-memory HTTP responses
to exercise both model integrations without keys or model downloads.

| Command | Coverage | Network after setup |
| --- | --- | --- |
| `make check` | Lock, lint, formatting, dependency compatibility, CLI, PDF processing, SDK errors, both MCP transports | Loopback only |
| `make verify-sources` | NASA file integrity, page anchors, full-text results | NASA on first download |
| `make test-ollama` | Live questions using the configured local model | Local Ollama server |
| `make test-live` | Live OpenAI questions, including missing evidence | OpenAI, billable |
| `make docker-test` | Build and run the container with a cited question | Build dependencies only |

The [December review](REVIEW.md) records the changes from the previous demo.
Existing `chroma_db/` folders are ignored. Keep the PDFs and run `make ingest`
to rebuild the index. Replace `MCP_SERVER_URLS` with one loopback `MCP_SERVER_URL`.
The old embedding, temperature and recursion settings no longer apply.
Use `make help` for supported commands and [the maintenance guide](CLAUDE.md)
for updating the notes.

[MIT license](LICENSE)
