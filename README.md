# How AI Agents Use Tools and Find Answers

This beginner’s tutorial includes a Python app that searches documents
and shows you the passages it finds. You’ll learn how an agent chooses
which tool to use and how to check an AI answer against its sources.

**[Open the tutorial](https://learn.douglasriches.com/ai-agents-document-tools-tutorial/)** · [Setup](#setup) · [First run](#first-run) · [GitHub repository](https://github.com/driches/ai-hackathon-demo)

## Setup

**On Windows?** Follow the [Windows setup guide](https://learn.douglasriches.com/ai-agents-document-tools-tutorial/windows/)
to use a browser or Ubuntu, then join the same exercises.

On macOS or Linux, open [Terminal](https://learn.douglasriches.com/ai-agents-document-tools-tutorial/terminal/#terminal--where-do-i-type).
Type each command and press Return. You’ll need internet access for the
first installation, but no AI account, model or API key.

- **Git** downloads the project. **Make** runs shortcuts in later lessons.
  Check both with `git --version` and `make --version`. If either is missing,
  install [Apple’s command line tools](https://developer.apple.com/documentation/xcode/installing-the-command-line-tools/)
  with `xcode-select --install` on macOS. On Ubuntu or Debian, run
  `sudo apt update && sudo apt install git make`.
- **uv** installs Python 3.12 or newer and the packages the app uses.
  If `uv --version` fails, follow the [uv installation instructions](https://docs.astral.sh/uv/getting-started/installation/)
  and reopen Terminal.

### Get the code

Already have a copy? Skip the download and
[open the folder containing `main.py`](https://learn.douglasriches.com/ai-agents-document-tools-tutorial/terminal/#terminal--check-your-location).
Otherwise, `git clone` copies the repository to your computer and `cd`
opens the new folder.

```sh
git clone https://github.com/driches/ai-hackathon-demo.git
cd ai-hackathon-demo
```

### First run

In that same terminal, install the packages and ask one question. If you
already ran `make setup`, you can skip `uv sync --locked`.

```sh
uv sync --locked
uv run --locked python main.py "What were the planned objectives of Artemis I?"
```

Look for **Artemis I mission objectives**, Orion’s heat shield and PDF
pages 3, 10 and 11. The app found a passage in the included notes.
[Try the next two questions](https://learn.douglasriches.com/ai-agents-document-tools-tutorial/use/#use--2-ask-two-questions)
or run `make run` for an interactive session. Type `quit` to stop.

Coming from a lesson? Use your browser’s **Back** button to return to
the exercise. Keep the terminal open in the folder containing `main.py`.

### Coming back later

Open a terminal in the [project folder](https://learn.douglasriches.com/ai-agents-document-tools-tutorial/terminal/#terminal--check-your-location).
Run `ls main.py .venv/bin/python`. If you see both names, you can start
the lesson. If only Python is missing, repeat [First run](#first-run).
You don't need to download the project again. If an exercise asks for
two terminals, check the folder in both.

![An open book becomes the lunar surface beneath an orbiting CubeSat.](https://learn.douglasriches.com/ai-agents-document-tools-tutorial/art/orbit.jpg)

## Start here

**Should the agent open a file or ask for a better hint?** In the
[Python lab](https://learn.douglasriches.com/ai-agents-document-tools-tutorial/lab/#lab--2-let-a-small-agent-choose-its-next-action),
you’ll write a rule that decides based on how many filenames match.
You can run it without a model or API key.

For the search exercises, try a question about NASA’s mission plans.
**How many CubeSats did NASA plan to deploy on Artemis I?** The app finds
the [mission objectives note](knowledge/artemis-i.md), which says **10**.
You can check that number on
[page 11 of the Artemis I press kit](https://www.nasa.gov/wp-content/uploads/static/artemis-i-press-kit/img/Artemis%20I_Press%20Kit.pdf#page=11).

| I want to… | Start with |
| --- | --- |
| Learn before installing anything | [The illustrated field guide](https://learn.douglasriches.com/ai-agents-document-tools-tutorial/) |
| Build an agent that uses two tools | [The Python agent lab](https://learn.douglasriches.com/ai-agents-document-tools-tutorial/lab/#lab--2-let-a-small-agent-choose-its-next-action) |
| Run my first Python search | [Part 1 · Find and check an answer](https://learn.douglasriches.com/ai-agents-document-tools-tutorial/use/) |
| Build a smaller app | [Part 2 · Write a library assistant](https://learn.douglasriches.com/ai-agents-document-tools-tutorial/build/) |
| Compare two ways to search a PDF | [The two-page experiment](#one-pdf-two-searches) |

To read offline, run `make guide` after setup while you're online.
It downloads the [published offline edition](https://learn.douglasriches.com/ai-agents-document-tools-tutorial/field-guide.zip)
and saves it as `reports/field-guide.html`.
Open that file in your browser. Lessons, illustrations and diagrams work
offline. Links to GitHub and external sources need an internet connection.

[Code](common/README.md) · [All tutorials](https://learn.douglasriches.com/)

## How the app is designed

The default search starts with ten reviewed Markdown notes and can add
matching PDF excerpts. Use `--pdf` to search just the originals. Every
retrieval path keeps the source attached to the text.

```mermaid
flowchart LR
    accTitle: Three routes from a question to evidence
    accDescr: Default search uses notes and optional indexed pages. PDF search uses pages only. Vector search uses note or PDF chunks. Each route returns evidence that can be inspected or sent for generation.
    A["Default search"] --> D["Notes + optional pages"]
    B["PDF word search"] --> E["SQLite FTS5 pages"]
    C["Vector search"] --> F["Note or PDF chunks"]
    D --> G["Evidence + sources"]
    E --> G
    F --> G
    G --> H["Read passages"]
    G --> I["Optional chat model"]
    classDef focus fill:#d6ebe5,color:#10293c,stroke:#12646b
    class G focus
```

**Tools are a separate exercise.** With `--mcp`, you name one tool.
With `--agent`, Python searches filenames and reads a note only when the
match is unique. The [decision rule](common/agent.py) makes at most two
calls. The chat model has no tool permissions. A model-driven agent would
let a model choose an action after observing a result.

## One PDF, two searches

Start [Ollama](https://ollama.com/download) locally. Download all-minilm
once (about 45 MB). The example creates a fictional manual on your computer.
Skip the second command if you already have `data/practice/manual.pdf`.

```sh
ollama pull all-minilm
uv run --locked python examples/make_lab_pdf.py
uv run --locked python ingest.py --data-dir data/practice --embed ollama
uv run --locked python main.py --pdf --data-dir data/practice --embed ollama --rankings "How can trekkers avoid freezing?"
```

| Same question, same manual | What came back in our run |
| --- | --- |
| Word search | No matching evidence |
| Vector search | “The emergency shelter contains blankets to keep hikers warm.” · **manual.pdf, page 2** |

Try `XR-7` instead. Both searches should point to page 1. The comparison
prints evidence without calling a chat model. [Inspect the stored numbers](https://learn.douglasriches.com/ai-agents-document-tools-tutorial/lab/#lab--6-build-a-persistent-pdf-index).

## From PDF to cited answer

```mermaid
flowchart TD
    accTitle: Local PDF retrieval and optional answer generation
    accDescr: Ingestion embeds overlapping passages and saves their page numbers. Cosine ranking compares a question vector with stored vectors. The selected text feeds a draft whose quotes and source numbers are checked before citations are added.
    P["PDF pages"] --> S["Split with overlap"]
    S --> V["Embed passages"]
    V --> DB["SQLite · text, page, file, vector"]
    Q["Question"] --> T["Embed question"]
    DB --> R["Rank by cosine similarity"]
    T --> R
    R --> K["Up to four passages"]
    K -->|Optional| W["Draft from question + text"]
    W --> C["Check quotes and cite pages"]
    classDef focus fill:#d6ebe5,color:#10293c,stroke:#12646b
    class DB,K focus
```

This is **retrieval-augmented generation (RAG)** when the writer uses
the retrieved text to answer. The embedding model finds similar passages.
A separate chat model writes the draft. The app checks source numbers and
copied quotes. **You check the claim.**

**Which instrument measures fuel in a spacecraft tank?**
[Run the NASA example](https://learn.douglasriches.com/ai-agents-document-tools-tutorial/lab/#lab--8-retrieve-a-nasa-page-then-generate)
and check the model’s explanation of the Radio Frequency Mass Gauge against
[page 12 of NASA’s CLPS press kit](https://www.nasa.gov/wp-content/uploads/2024/01/np-2023-12-016-jsc-clps-im-press-kit-web-508.pdf#page=12).
The first run downloads three PDFs. A chat model may need several GB. Rebuild with
`ingest.py --embed ollama` after any word-only rebuild, including
`make verify-sources`. [Trace the implementation](common/README.md) or
[inspect the design review](REVIEW.md#why-this-design-fits-the-demo).

## Choose a model

Local generation requires an installed Ollama chat model with structured
output support. [Choose a model and configure it](docs/README.md#ollama).
OpenAI generation sends the question and selected text to a paid service.
`make run-ai` defaults to OpenAI. The local lessons require no cloud key.

## Run the side-by-side demo

[The presenter walkthrough](docs/demo.md) compares Ollama and OpenAI.
**`make compare` can make four billable OpenAI requests.** Use
`--rankings` for the local retrieval comparison above.

## Verify the installation

```sh
make check
```

This runs the offline tests, including both provider adapters with simulated
responses and real loopback MCP sessions. [GitHub Actions](.github/workflows/ci.yml)
runs these checks on pull requests to `main` and pushes to `main`. Every
pull request also [rehearses each chapter from a fresh clone](tests/README.md#rehearse-every-chapter).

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
| Understand the systems one at a time | [Illustrated field guide](https://learn.douglasriches.com/ai-agents-document-tools-tutorial/) |
| Learn how retrieval and generation work, then write your own program | [Part 1 · Use the app](https://learn.douglasriches.com/ai-agents-document-tools-tutorial/use/) · [Part 2 · Build one](https://learn.douglasriches.com/ai-agents-document-tools-tutorial/build/) |
| Present the demo, including a question the evidence cannot answer | [Presenter walkthrough](docs/demo.md) |
| Configure providers, use the CLI, search the original PDFs or index your own | [User guide](docs/README.md) |
| Build a container or connect the four read-only MCP tools | [Docker and MCP](docs/integrations.md) |
| Upgrade from the previous demo or diagnose an error | [Migration and troubleshooting](docs/troubleshooting.md) |
| Reproduce tests or run the workflow manually | [Testing and CI](tests/README.md) |
| Trace the code or add another provider | [Developer guide](common/README.md) |
| Update the reviewed notes and citations | [Maintenance instructions](CLAUDE.md) |
| See how project documentation reaches the tutorial | [Publishing the reference chapters](docs/publishing.md) |
| Understand the December 2026 changes and their limits | [Review and verification record](REVIEW.md) |

The NASA handbook provides guidance. The historical press kits describe plans.
Use the cited originals to check an answer, especially before treating a planned
milestone as a measured result.

[MIT license](LICENSE)
