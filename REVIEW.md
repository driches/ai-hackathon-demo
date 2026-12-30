# NASA demo review · 27 December 2026

Reviewed the CLI, Python modules, data sources, environment, build, container,
MCP tools, documentation and tests from
[driches/ai-hackathon-demo at 2f9af46](https://github.com/driches/ai-hackathon-demo/commit/2f9af46cf5f1e9fd8df60e480739c2f283a18396).
The target is a reproducible hackathon demonstration using three historical
documents. The review did not assess a production deployment. For practical
steps see the [upgrade guide](docs/troubleshooting.md#upgrade-from-the-february-demo)
and [five-minute demonstration](docs/demo.md).

## Findings and fixes

| Priority | Finding in the February version | Change and evidence |
| --- | --- | --- |
| High | Docker copied the working directory including `.env`, persisted the key via `ARG` and `ENV`, and used it to build embeddings. | Allowlist build inputs, install from the lockfile and run unprivileged. Docker starts without a key. The runtime test checked for an absent key, absent env file, UID 10001 and a read-only filesystem. |
| High | The model could use filesystem tools whose paths were unrestricted. The stop command could kill unrelated processes. | The model has no tools. Explicit local MCP commands use a bounded Markdown snapshot. Tests cover traversal, symbolic and hard links, hidden files, origin rejection and both transports. The server runs in the foreground. |
| High | The answering tool dropped provenance and asked a second model to summarize snippets, even with no matches. A press kit could be mistaken for a flight report. | Reviewed summaries preserve physical page numbers. Optional synthesis checks references and supporting text before displaying any answer. A live test asks for a measured temperature that the plan cannot establish. |
| Medium | Ingestion ran on import, reused a persistent collection without deterministic replacement, and ignored configured database and embedding choices. | A local SQLite FTS5 index is rebuilt atomically. Source fingerprints detect drift. Tests check re-ingestion, changed or deleted PDFs, malformed files and preservation of the previous index on failure. |
| Medium | Dependencies mixed LangChain 0.3, unbounded packages and old interfaces. The MCP test imported an undeclared package. Some tests printed results or swallowed errors. | The locked environment includes LangChain 1.x, LangGraph, the OpenAI and Ollama integrations, and the MCP SDK. The ordinary test suite needs no API key, running model or NASA download. |
| Medium | Setup recommended nonexistent commands, debug targets used a missing graph, and EOF could enter an endless error loop. | The [runbook](README.md) uses verified commands. CLI checks cover piped input, clean exit, invalid arguments, missing credentials, model failures and corrupt indexes. |

**Earlier images need separate attention.** If an image was built with a real key,
treat that key as potentially exposed to anyone with access to the image or build
cache. Rotate it and retire affected images. The new build cannot remove old
layers. This review found a potential exposure path and did not establish an
actual leak. See [Docker’s build secrets guidance](https://docs.docker.com/build/building/secrets/).

## Why this design fits the demo

> This section records the earlier word-search design. The subsequent
> [PDF lab](https://learn.douglasriches.com/ai-agents-document-tools-tutorial/lab/#lab--6-build-a-persistent-pdf-index) keeps that
> baseline and adds optional local embeddings and persistent SQLite vectors.

A short, cross-linked [knowledge bundle](knowledge/index.md) can cover the main
questions in the room. It keeps the evidence reviewable and lets the demo run
without network access after setup. Local full-text search provides additional
detail and accepts custom PDFs. It trades the old vector search’s ability to
find paraphrases for exact terminology, repeatability and a simpler installation.

[LangChain 1.x](https://docs.langchain.com/oss/python/migrate/langchain-v1)
provides a shared model interface. Its `init_chat_model` selects
`langchain_ollama` for a local Ollama server or `langchain_openai` for the
[Responses API](https://developers.openai.com/api/docs/guides/structured-outputs).
Provider choice is explicit. An unavailable local model cannot trigger a
billable OpenAI request.

LangGraph coordinates generation and citation checks. Empty search results
skip generation. Both models return the same structured fields, including
source IDs and supporting phrases. The application checks those fields and
supplies the PDF URLs and page numbers itself. These checks cannot guarantee
that every inference follows from the cited material.

MCP remains a separate demonstration of read-only tools. The HTTP server follows
the [Streamable HTTP transport guidance](https://modelcontextprotocol.io/specification/2026-07-28/basic/transports/streamable-http)
on origin validation and loopback binding. It has no authentication. Use stdio
for a private local client and keep the HTTP example limited to public material.

## Verification record

| Check | Result |
| --- | --- |
| Offline suite | The original 85 tests passed on macOS with Python 3.12 through 3.15, including real stdio and loopback MCP sessions. The expanded suite passed 87 tests locally after adding two CubeSat retrieval cases. |
| Source files | 297 handbook pages, 41 Artemis pages and 16 CLPS pages. All three editions matched their SHA-256 digests. |
| Extraction | 353 searchable pages out of 354. CLPS physical page 2 is blank, with no page content or images. |
| Evidence | Checked all 26 page references across ten notes against PDF and SQLite text. Additional questions exercise CubeSat mass, IM-2, Phase B and commercial payloads. |
| Providers | Four live CLI checks passed on each of local Ollama (`qwen3.8:27b-mlx`) and OpenAI (`gpt-6-luna`). Both declined a request for a measured temperature missing from the press kit. |
| Docker | Verified search without keys and a read-only PDF mount. The Python 3.15 container also answered the CLPS question using both the host Ollama server and OpenAI. |
| Dependency audit | uv 0.14.0 reported no known vulnerabilities in 73 packages on the review date. The lockfile selects LangChain 1.7.1 and LangGraph 1.3.6. |

The [GitHub Actions run for the provider changes](https://github.com/driches/ai-hackathon-demo/actions/runs/52181563962)
passed on Ubuntu with Python 3.12–3.15 and Docker on 3.15. The live model and
PDF evidence results above come from local runs.

See [Testing and CI](tests/README.md) for prerequisites and individual checks.
`make verify-all` combines the offline suite, source verification, Docker smoke
test and live provider checks. It needs a running Ollama model and makes four
billable OpenAI requests. Run `uvx --from uv==0.14.0 uv audit --locked` for
the separate dependency audit. Follow [Docker and MCP](docs/integrations.md)
to exercise the container with mounted PDFs and live providers.

Windows, OCR, untrusted PDF sandboxing and multi-user hosting are outside
the tested scope.
