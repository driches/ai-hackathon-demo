# NASA demo review · 27 December 2026

Reviewed the CLI, Python modules, data sources, environment, build, container,
MCP tools, documentation and tests from
[driches/ai-hackathon-demo at 2f9af46](https://github.com/driches/ai-hackathon-demo/commit/2f9af46cf5f1e9fd8df60e480739c2f283a18396).
The target is a reproducible hackathon demonstration using three small historical
documents. The review did not assess a production deployment.

## Findings and fixes

| Priority | Finding in the February version | Change and evidence |
| --- | --- | --- |
| High | Docker copied the working directory including `.env`, persisted the key via `ARG` and `ENV`, and used it to build embeddings. | Allowlist build inputs, install from the lockfile and run unprivileged. Docker starts without a key. The runtime test checked for an absent key, absent env file, UID 10001 and a read-only filesystem. |
| High | The model could use filesystem tools whose paths were unrestricted. The stop command could kill unrelated processes. | The model has no tools. Explicit local MCP commands use a bounded Markdown snapshot. Tests cover traversal, symbolic and hard links, hidden files, origin rejection and both transports. The server runs in the foreground. |
| High | The answering tool dropped provenance and asked a second model to summarize snippets, even with no matches. A press kit could be mistaken for a flight report. | Reviewed summaries preserve physical page numbers. Optional synthesis checks references and supporting text before displaying any answer. A live test asks for a measured temperature that the plan cannot establish. |
| Medium | Ingestion ran on import, reused a persistent collection without deterministic replacement, and ignored configured database and embedding choices. | A local SQLite FTS5 index is rebuilt atomically. Source fingerprints detect drift. Tests check re-ingestion, changed or deleted PDFs, malformed files and preservation of the previous index on failure. |
| Medium | Dependencies mixed LangChain 0.3, unbounded packages and old interfaces. The MCP test imported an undeclared package. Some tests printed results or swallowed errors. | One locked environment, the official OpenAI and MCP SDKs, and assertion-based tests. The ordinary suite runs without an API key or NASA downloads. |
| Medium | Setup recommended nonexistent commands, debug targets used a missing graph, and EOF could enter an endless error loop. | The [runbook](README.md) uses verified commands. CLI checks cover piped input, clean exit, invalid arguments, missing credentials, model failures and corrupt indexes. |

**Earlier images need separate attention.** If an image was built with a real key,
treat that key as potentially exposed to anyone with access to the image or build
cache. Rotate it and retire affected images. The new build cannot remove old
layers. This review found a potential exposure path and did not establish an
actual leak. See [Docker’s build secrets guidance](https://docs.docker.com/build/building/secrets/).

## Why this design fits the demo

A short, cross-linked [knowledge bundle](knowledge/index.md) can cover the main
questions in the room. It keeps the evidence reviewable and lets the demo run
without network access after setup. Local full-text search provides additional
detail and accepts custom PDFs. It trades the old vector search’s ability to
find paraphrases for exact terminology, repeatability and a simpler installation.

[LangChain’s migration guide](https://docs.langchain.com/oss/python/migrate/langchain-v1)
moves the agent API used in the baseline. With no need for an autonomous tool
loop, this version uses one optional
[Responses API call with Structured Outputs](https://developers.openai.com/api/docs/guides/structured-outputs).
[GPT-6 Luna](https://developers.openai.com/api/docs/models/gpt-6-luna) is the
configurable default for the short synthesis task. Model output never supplies the
PDF URL or page numbers. Source checks verify the presence of supporting text.
They cannot guarantee that every inference follows from it.

MCP remains a separate demonstration of read-only tools. The HTTP server follows
the [Streamable HTTP transport guidance](https://modelcontextprotocol.io/specification/2026-07-28/basic/transports/streamable-http)
on origin validation and loopback binding. It has no authentication. Use stdio
for a private local client and keep the HTTP example limited to public material.

## Verification record

| Check | Result |
| --- | --- |
| Offline suite | 60 tests passed on macOS arm64 with Python 3.12, 3.13, 3.14 and 3.15. Includes real stdio and loopback MCP sessions. |
| Source files | 297 handbook pages, 41 Artemis pages and 16 CLPS pages. All three editions matched their SHA-256 digests. |
| Extraction | 353 searchable pages out of 354. CLPS physical page 2 is blank, with no page content or images. |
| Evidence | Checked all 26 page references across ten notes against PDF and SQLite text. Additional questions exercise CubeSat mass, IM-2, Phase B and commercial payloads. |
| Provider | Four live questions exercised all three sources and an unsupported question. A separate direct PDF query found the CubeSat mass on Artemis page 20. |
| Docker | Built with Python 3.15, checked local Q&A, a read-only host index and a runtime-only OpenAI request. |
| Dependency audit | uv 0.14.0 reported no known vulnerabilities or adverse project statuses in 43 packages on the review date. |

Reproduce the checks with `make check`, `make verify-sources`, `make test-live`,
`make docker-test` and `uvx --from uv==0.14.0 uv audit --locked`. The live tests
incur API charges. These are local checks. No external CI run or deployment is
implied. Windows, OCR, untrusted PDF sandboxing and multi-user hosting are outside
the tested scope.
