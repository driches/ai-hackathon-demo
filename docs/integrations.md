# Docker and MCP

[Quick start](../README.md) · [User guide](README.md) · [Testing](../tests/README.md) ·
[Troubleshooting](troubleshooting.md)

Use Docker to run the CLI in a container. Use MCP separately to inspect public
Markdown notes with explicit tool calls. Ordinary Q&A needs neither integration.

## Docker Compose

[See which files a container can read](https://learn.douglasriches.com/ai-agents-document-tools-tutorial/docker/) before building one.

[Install Docker with Compose v2](https://docs.docker.com/compose/install/),
start the engine, and [check out the code](../README.md#get-the-code). The
following commands run in a macOS or Linux shell from the project root.
The image includes Python and the runtime dependencies. A host Python
installation and uv are optional for this path.

```sh
docker version
docker compose version
docker compose build demo
docker compose run --rm -T demo "What were the planned objectives of Artemis I?"
docker compose run --rm demo
```

Expect an Artemis I citation in the first run. The last command opens an
interactive prompt. Type `quit` to exit. Use `-T` for scripts and piped input.
If Make is available, `make docker-test` builds and checks the container and
`make docker-interactive` opens the prompt.

The [Dockerfile](../Dockerfile) copies the locked runtime, scripts and reviewed
notes. Rebuild after editing them. The [Compose service](../docker-compose.yaml)
uses UID 10001 by default, a read-only root filesystem, no Linux capabilities
and no published ports. The image excludes `.env`, host PDFs and indexes.
Keep credentials out of builds.

Cloning with `umask 077` is supported. Inside the image, the build makes
the Python files and notes read-only (`0444`) and their directories
traversable (`0555`). This works for UID 10001 and for the user you specify
with `--user`. Host files and bind mounts retain their own permissions.

### Add PDFs

Starting here? [Build the Docker image](#docker-compose) first, then stay in
the folder containing `docker-compose.yaml`.

If `make verify-sources` already ran on the host, skip to the read-only search
below. For Docker-only setup, create a dedicated directory for the public
NASA files and give just these two setup commands write access to it.
Run them as your host user so the downloads and index belong to you.

```sh
mkdir -p data
docker compose run --rm -T --user "$(id -u):$(id -g)" \
  -v "$PWD/data:/app/data" --entrypoint python demo fetch_nasa_data.py
docker compose run --rm -T --user "$(id -u):$(id -g)" \
  -v "$PWD/data:/app/data" --entrypoint python demo ingest.py
```

Expect 353 indexed pages. Mount the whole directory read-only for search so
the application can check the files against the index.

```sh
docker compose run --rm -T -v "$PWD/data:/app/data:ro" \
  demo --pdf "How much do CubeSats weigh?"
```

Look for 25 pounds on Artemis I page 20. If your host restricts file access,
use the same `--user "$(id -u):$(id -g)"` option before `demo` on the search.
Repeat ingestion after changing the documents.

### Connect a provider

Run these optional commands from the [Docker Compose project folder](#docker-compose)
after building the image. You can skip the PDF download.

For [Ollama](README.md#ollama) on the Docker Desktop host, substitute your
installed local model and use
[Docker Desktop's host address](https://docs.docker.com/desktop/features/networking/networking-how-tos/).
Inside a container, `127.0.0.1` refers to the container itself.

```sh
docker compose run --rm -T \
  -e OLLAMA_BASE_URL=http://host.docker.internal:11434 \
  -e OLLAMA_MODEL=qwen3.8:27b-mlx \
  demo --provider ollama "What does NASA buy under CLPS?"
```

If the engine cannot reach a loopback-only Ollama service, use the native
`make run-ollama` route. Keep the model server private.

For [OpenAI](README.md#openai), provide the key via an exported
`OPENAI_API_KEY` in the calling shell. Compose does not automatically forward
the project's configuration file to this service. Only run this **billable**
example when you intend to send the question and selected evidence to OpenAI.

```sh
docker compose run --rm -T -e OPENAI_API_KEY \
  demo --provider openai "What does NASA buy under CLPS?"
```

Pass other overrides explicitly with `-e` before `demo`. A Docker administrator
can inspect a running container's environment. Use a trusted engine.

## Model Context Protocol

[Follow a request between two terminals](https://learn.douglasriches.com/ai-agents-document-tools-tutorial/mcp/) to learn how the tools work.

The [MCP server](../mcp_filesystem.py) exposes a read-only snapshot of
`knowledge/` made at startup. The CLI's `--mcp` mode prints JSON and exits.
It does not send tool output to a model. To run the examples on the host,
complete [Python setup](../README.md#setup) and check both transports
with `make mcp-test`.

### Try the four tools over HTTP

After [Python setup](../README.md#setup), open two terminals in the folder
containing `main.py`. In terminal A, start the server and leave it running.

```sh
make mcp-http
```

In terminal B, from the same directory, run the client commands. Use single
quotes around each JSON object so your shell preserves the double quotes.

```sh
uv run --locked python main.py --mcp list_directory
uv run --locked python main.py --mcp search_files '{"directory":".","pattern":"artemis"}'
uv run --locked python main.py --mcp read_file '{"file_path":"artemis-i.md","max_lines":10}'
uv run --locked python main.py --mcp get_file_info '{"file_path":"index.md"}'
```

| Tool | Expected result |
| --- | --- |
| `list_directory` | The default path `.` contains ten notes, the index and the log. Pass `path` for a subdirectory. |
| `search_files` | `artemis-cost.md` and `artemis-i.md`. The pattern matches filenames recursively by case-insensitive substring. Optional `file_type` filters by suffix. |
| `read_file` | The first ten lines of the note and `truncated: true`. Use the relative filename without a `knowledge/` prefix. |
| `get_file_info` | The size, modification time, directory flag and `.md` extension of the index. |

Press Ctrl+C in terminal A to stop your server. Restart it after changing
the notes.

### Use a different port

If port 8000 is busy, use matching settings in both terminals. The server
reads `FASTMCP_PORT` from its process environment. The client reads
`MCP_SERVER_URL` from the environment or `.env`.

In **terminal A**, start the server on port 8001.

```sh
FASTMCP_PORT=8001 make mcp-http
```

In **terminal B**, set the matching address and check the connection.
`export` keeps this setting for later commands in the same terminal.

```sh
export MCP_SERVER_URL=http://127.0.0.1:8001/mcp
uv run --locked python main.py --mcp list_directory
```

Once you see the list of files, continue the exercise in terminal B.
When you're done, press Ctrl+C in A and run `unset MCP_SERVER_URL` in B
to go back to the address in `.env` or the default.

Streamable HTTP binds to `127.0.0.1`. The server has no authentication.
Keep it on loopback and serve public material only.

### Connect a stdio client

After [Python setup](../README.md#setup), use `pwd` at the project root
to find its absolute path. You can leave the HTTP server stopped.
For clients that accept a JSON `mcpServers` object, replace both occurrences
of `/absolute/project` below. Preserve the separate arguments even if the
folder name contains spaces.

```json
{
  "mcpServers": {
    "nasa-notes": {
      "command": "/absolute/project/.venv/bin/python",
      "args": ["/absolute/project/mcp_filesystem.py", "--transport", "stdio"]
    }
  }
}
```

Let the client launch and stop the process. For a manual launch,
`make mcp-start` waits for protocol input. Use the Python command directly
in a client configuration so Make's command echo stays off the protocol
stream. The built-in `--mcp` client uses HTTP.

### Snapshot limits

The server accepts `--root` followed by a directory of public UTF-8 Markdown
files. It ignores hidden entries, symbolic links and multiply linked files.
Keep the snapshot within 1,000 entries including directories. Lists and
searches return at most 50 entries. Reads return at most 100 lines and 16,384
characters. Check `truncated` before assuming a result is complete. To use
another folder or port, run the server script directly.

```sh
uv run --locked python mcp_filesystem.py --root "$PWD/knowledge" --transport http --port 8001
```
