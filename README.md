# NASA document Q&A

![A CubeSat in orbit above the Moon and the pages of an open book.](docs/art/orbit.jpg)

**How many CubeSats did NASA plan to deploy on Artemis I?** Ask a question
and read the passage that answers it. Check the original page, then decide
whether a model would help you summarise it.

## Start here

**Python lab** · [Find the fuel gauge](docs/learn/lab.md). Run a small
agent, call real MCP tools and compare word search with local vector RAG.
Start without a model, then use Ollama for the embedding and writing steps.
[Build a PDF vector index](docs/learn/lab.md#6-build-a-persistent-pdf-index)
and trace the answer back to a single NASA page.

- **New to coding or AI?** Start with the [illustrated field guide](docs/learn/README.md)
  or [search the web edition](https://learn.douglasriches.com/).
  Try a question on paper, then learn how to run your first command.
- **Ready to use the app?** [Part 1](docs/tutorial.md) shows how to find a
  missing fact and check a citation.
- **Want to build one?** [Part 2](docs/tutorial-build.md) follows the code
  and builds a library Q&A program in five steps.

The core lessons need no model or API key. For an offline copy, run
`make guide` with uv and Make installed, then open `reports/field-guide.html`.

## Get the code

[Using Windows? Follow the Windows setup page.](docs/learn/windows.md)

Use a terminal with Git on macOS or Linux. If you already have this revision, start at
[First run](#first-run). Otherwise, clone the project and run the remaining
commands from the repository root.

```sh
git clone https://github.com/driches/ai-hackathon-demo.git
cd ai-hackathon-demo
```

## First run

Install [uv](https://docs.astral.sh/uv/getting-started/installation/) and Make.
The project uses Python 3.12 or newer. CI covers 3.12 through 3.15. uv can
[install a compatible Python](https://docs.astral.sh/uv/guides/install-python/)
during setup. On a Mac with Homebrew, `brew install uv` installs uv.
If Make is missing, use the Xcode Command Line Tools on macOS or your
distribution's `make` package on Linux. You can also replace `make setup`
with `uv sync --locked` and run the Python commands directly.

```sh
make setup
uv run --locked python main.py "What were the planned objectives of Artemis I?"
```

Expect a note titled **Artemis I mission objectives**. It covers Orion’s heat
shield, operations through recovery and retrieval after splashdown. The citation
should include [Artemis I press kit, PDF pages 3, 10 and 11](https://www.nasa.gov/wp-content/uploads/static/artemis-i-press-kit/img/Artemis%20I_Press%20Kit.pdf#page=3).
Count from the cover, even when the printed page number differs.

Setup creates `.venv/` from `uv.lock`. The first question works without a key,
model, PDF download or server. To work offline after setup, run
`.venv/bin/python main.py` directly.

```sh
make run
```

At `Ask >`, try **How does NASA manage technical risk?** Each question stands
alone. Type `q`, `quit` or `exit` to finish. A question on the command line
runs once. Piped input runs one question per line.

```sh
printf 'What did RFMG measure?\nHow does validation differ from verification?\n' | make run
```

## Choose what to try

| What you want | Run after setup | What you need |
| --- | --- | --- |
| Find a reviewed answer | `make run` | Just the checkout |
| Search all three NASA PDFs | `make verify-sources` once, then `uv run --locked python main.py --pdf` | Internet for the initial download |
| Generate a local briefing | `make run-ollama` | A running Ollama server and an installed local model |
| Generate an OpenAI briefing | `AI_PROVIDER=openai make run-ai` | An API key and billable API access |
| Compare both models side by side | `make compare` | Both providers configured, up to four billable OpenAI requests |

**Presenting the demo?** Follow the [five-minute walkthrough](docs/demo.md).
For a container-only install, use [Docker Compose](docs/integrations.md#docker-compose).

## Choose a model

**Ollama.** Start [Ollama](https://ollama.com/download) and run `ollama list`.
Choose an installed local model with structured JSON support. The tested Mac
uses `qwen3.8:27b-mlx`. Substitute your exact model name if it differs.

```sh
OLLAMA_MODEL=qwen3.8:27b-mlx make run-ollama
```

**OpenAI.** Set `OPENAI_API_KEY` in your environment or a private `.env`
using the [configuration guide](docs/README.md#openai). This sends your
question and selected evidence to OpenAI and can incur charges.

```sh
uv run --locked python main.py --provider openai "What does NASA buy under CLPS?"
```

`make run-ai` uses `AI_PROVIDER`, which defaults to `openai`. Set
`AI_PROVIDER=ollama` to make Ollama your preferred generator. Plain `make run`
always searches locally. An Ollama failure never triggers an OpenAI request.

## Run the side-by-side demo

After [configuring both providers](docs/README.md#compare-ollama-and-openai),
run the following command from the project root. **Each run can make four
billable OpenAI requests**, even with `AI_PROVIDER=ollama`.

```sh
make compare
```

The demo warms up Ollama automatically before timing the first question.
Compare answers, citations and response times in the terminal.
Open `reports/comparison.html` in a browser to present the same run without
calling either model again. The [walkthrough](docs/demo.md) includes a
shared CubeSat PDF check and a question the sources cannot answer.

## Verify the installation

```sh
make check
```

This runs the offline tests, including both provider adapters with simulated
responses and real loopback MCP sessions. [GitHub Actions](.github/workflows/ci.yml)
runs these checks on pull requests to `main` and pushes to `main`.

With Docker running and [Compose v2 installed](docs/integrations.md#docker-compose),
you can check the container separately without API keys or a local model.

```sh
make docker-test
```

This also tests a checkout with owner-only files (`umask 077`). The build
sets permissions inside the image so the non-root user can read the scripts
and notes. Keep your checkout and `.env` private.

For a complete rehearsal, `make verify-all` also checks the NASA sources,
Docker and both live providers. **It makes four billable OpenAI requests**
and needs an installed Ollama model. See the [test guide](tests/README.md)
for individual checks.

## Guides

| Task | Guide |
| --- | --- |
| Understand the systems one at a time | [Illustrated field guide](docs/learn/README.md) |
| Learn how retrieval and generation work, then write your own program | [Part 1 · Use the app](docs/tutorial.md) · [Part 2 · Build one](docs/tutorial-build.md) |
| Present the demo, including a question the evidence cannot answer | [Presenter walkthrough](docs/demo.md) |
| Configure providers, use the CLI, search the original PDFs or index your own | [User guide](docs/README.md) |
| Build a container or connect the four read-only MCP tools | [Docker and MCP](docs/integrations.md) |
| Upgrade from the previous demo or diagnose an error | [Migration and troubleshooting](docs/troubleshooting.md) |
| Reproduce tests or run the workflow manually | [Testing and CI](tests/README.md) |
| Trace the code or add another provider | [Developer guide](common/README.md) |
| Update the reviewed notes and citations | [Maintenance instructions](CLAUDE.md) |
| Understand the December 2026 changes and their limits | [Review and verification record](REVIEW.md) |

The NASA handbook provides guidance. The historical press kits describe plans.
Use the cited originals to check an answer, especially before treating a planned
milestone as a measured result.

[MIT license](LICENSE)
