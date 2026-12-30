# Using NASA document Q&A

Start with the [illustrated field guide](https://learn.douglasriches.com/ai-agents-document-tools-tutorial/) if you're new
to coding or AI. For hands-on practice, [use the app](https://learn.douglasriches.com/ai-agents-document-tools-tutorial/use/) or
[build your own](https://learn.douglasriches.com/ai-agents-document-tools-tutorial/build/).

[Ask a question](#ask-a-question) · [Choose a model](#configure-a-provider) ·
[Compare models](#compare-ollama-and-openai) · [NASA PDFs](#search-the-nasa-pdfs) ·
[Your PDFs](#search-your-own-pdfs) · [Topics](#browse-the-ten-reviewed-notes)

## Search and privacy

The [web edition](https://learn.douglasriches.com/ai-agents-document-tools-tutorial/) searches all chapters,
including the code examples. Press Enter once to open the first result,
even while the index loads. Edit the query or press Escape to cancel.
The first search downloads the guide’s search index. Your browser matches
the words locally. Search terms stay out of the page address and analytics.
The hosted guide uses [Cloudflare Web
Analytics](https://developers.cloudflare.com/web-analytics/) to measure
page visits and performance. Cloudflare also runs a browser check for
automated traffic and can set a `cf_clearance` cookie. The offline copy
uses neither service. Each deployment [checks both services](../tests/README.md#check-live-analytics)
with visits to the tutorial and a chapter. If Chrome still sees the previous
version, it waits briefly for the update. A failed live check triggers an
[automatic rollback](publishing.md#recover-a-failed-deployment).
An independent [daily HTTPS check](publishing.md#check-public-https)
monitors the public connection between releases.

For a local copy, run `make guide` while online. The command downloads
the published edition and extracts `reports/field-guide.html`. Open it in
your browser to filter the contents by chapter title, enlarge diagrams or
use **Copy** above a code example. Lessons and diagrams work offline.
Links to GitHub and other websites need an internet connection. Run
`make guide` again to pick up a new edition.

Every pull request runs a [fresh-clone walkthrough](../tests/README.md#rehearse-every-chapter).
To try it locally after committing your changes, run `make test-walkthrough`
with internet access and Docker running. You can follow the lessons without running
this check yourself.

Start with [project setup](../README.md#setup) or the separate
[Windows instructions](https://learn.douglasriches.com/ai-agents-document-tools-tutorial/windows/). Run the commands from the folder
containing `main.py`. Use the same terminal for commands that share variables.
For a [Docker-only install](integrations.md#docker-compose), you can keep
owner-only checkout permissions and skip the host Python setup.

## Agent and vector lab

[Follow the local lab](https://learn.douglasriches.com/ai-agents-document-tools-tutorial/lab/) after setup. Use `--agent payloads`
with `make mcp-http` running to search and open one note by filename.
Use `--embed ollama` to search reviewed notes with all-minilm. Add
`--rankings` to see the word baseline or `--provider ollama` to generate
from the chunks. For [PDF vectors](https://learn.douglasriches.com/ai-agents-document-tools-tutorial/lab/#lab--6-build-a-persistent-pdf-index),
run `uv run --locked python ingest.py --embed ollama` first, then combine
`--pdf --embed ollama` in main.py. Vector generation requires an explicit
provider. Rebuilding without `--embed ollama` removes stored vectors.

## Ask a question

```sh
make help
uv run --locked python main.py --help
uv run --locked python main.py "Where was IM-1 intended to land?"
```

Look for **Malapert A** and `clps_press_kit.pdf`, PDF pages 5 and 6. Follow
the link to the first cited page, then check the rest in the PDF viewer.
A page number always counts from the cover. The sources describe plans and
engineering guidance. To check flight results, seek a post-flight source.

For an interactive session, use `make run` (`make run-no-mcp` is an alias).
At the prompt, ask complete questions. The session keeps no conversation
history. Exit with `quit`, `q`, `exit` or Ctrl+D. For a batch, pipe one question
per line and leave out the positional argument.

```sh
printf '%s\n' 'What did RFMG measure?' 'How does NASA manage technical risk?' | uv run --locked python main.py
```

Use specific terms such as `IM-1`, `IM-2` or `Phase B`. Search considers the first
32 distinct meaningful terms in a question of up to 2,000 characters. It ranks
reviewed notes first and can add indexed excerpts even when all the terms
appear in a note's tags. You get at most four results. Local search displays
the matching text directly.

| CLI option | Effect |
| --- | --- |
| `--agent TOPIC` | Ask the local MCP server to find a filename and read it if unique. Use alone. |
| `--embed ollama` | Search chunks of reviewed notes or, with `--pdf`, indexed PDFs with local all-minilm. For generation, select `--provider` explicitly. |
| `--rankings` | Compare word and vector retrieval on the same collection. Requires `--embed ollama` without generation. |
| `--pdf` | Search the page index only. Requires ingestion. |
| `--data-dir PATH` | Choose the PDF and index folder (default `data/`). Reviewed notes remain eligible unless you also pass `--pdf`. |
| `--ai` | Generate a briefing with the configured provider. The default is OpenAI and may incur charges. |
| `--provider ollama` or `--provider openai` | Enable generation and select a provider for this session, overriding `AI_PROVIDER`. |
| `--model NAME` | Override the model. Requires `--ai` or `--provider`. |
| `--mcp TOOL` | Run one [local tool](integrations.md#model-context-protocol) with an optional JSON object. Use separately from generation and `--pdf`. |

For scripts, exit status 0 includes a completed search with no matches or a
briefing with insufficient evidence. Check the output as well as the status.
One-shot and piped runs return 1 on operational errors and 2 for invalid CLI
options. Ctrl+C in `main.py` returns 130. The interactive prompt can
recover from a failed question.

## Configure a provider

> **Before you connect** · [What does the model see?](https://learn.douglasriches.com/ai-agents-document-tools-tutorial/models/)
> explains which information leaves the app and when a call can cost money.

Search works with no configuration. For generated briefings, choose either
provider below. To save settings, copy the [example](../.env.example) once
and edit `.env` privately. This command preserves an existing file.

```sh
(umask 077 && cp -n .env.example .env)
git check-ignore .env
```

Expect `.env` in the second command's output. Keep secrets out of Git, shell
history, screenshots and build arguments. The CLI reads literal values from
`.env` at startup. Use actual values in the file, since variable references
such as `${HOME}` do not expand. CLI overrides win over exported shell variables,
then `.env`, then the defaults. Restart a running session after edits.

### Ollama

1. [Install Ollama](https://ollama.com/download). Start the app or run
   `ollama serve` in a separate terminal if a server is not already running.
2. Run `ollama list`. Pick a model that fits the computer and supports
   [structured outputs](https://docs.ollama.com/capabilities/structured-outputs).
   To install a model, select its local tag from the
   [library](https://ollama.com/library) and run `ollama pull` followed by
   that tag. For example, `ollama pull qwen3:4b` downloads a
   [smaller model](https://ollama.com/library/qwen3:4b). This is an alternative
   to try with `make test-ollama`. The verification record covers the larger
   model below. Downloads can be several gigabytes. The demo never pulls weights.
3. In `.env`, set `AI_PROVIDER=ollama` and `OLLAMA_MODEL` to the exact name
   from the list. The example below uses the model tested on Apple silicon.
   Other machines may need a different tag. For Ollama alone, leave the
   OpenAI key blank.

```dotenv
AI_PROVIDER=ollama
OLLAMA_MODEL=qwen3.8:27b-mlx
OLLAMA_BASE_URL=http://127.0.0.1:11434
```

```sh
uv run --locked python main.py --provider ollama "What does NASA buy under CLPS?"
make test-ollama
```

Expect a lunar delivery service and a CLPS press kit citation. `make run-ollama`
always selects Ollama. With the settings above, `make run-ai` also selects it
unless the shell overrides the file. To try a different installed model once,
pass its tag to `--model`.

Use a local HTTP address with an explicit port and no API path. Allowed hosts
are `127.0.0.1`, `localhost`, `[::1]` and `host.docker.internal`. The adapter
rejects cloud tags, strips authorization headers and disables environment
proxies and redirects. If Ollama fails, the CLI reports the failure and stops
that request. There is no switch to a paid provider.

### OpenAI

Use an [API key](https://platform.openai.com/api-keys) for an API project
with billing and access to the selected model. Set `OPENAI_API_KEY` via your
shell's secret manager or paste it after `OPENAI_API_KEY=` in the private
`.env` file. A blank exported variable will override a key in that file.

The defaults are [GPT-6 Luna](https://developers.openai.com/api/docs/models/gpt-6-luna)
(`OPENAI_MODEL=gpt-6-luna`) and
`OPENAI_REASONING_EFFORT=low`. When overriding them, choose a model that
supports the Responses API, structured outputs and the selected effort.
Set `AI_PROVIDER=openai` if you want `make run-ai` to use it by default.

**Each generated answer can incur API charges.** The provider receives your
question and selected evidence, including any matching custom PDF excerpts.
For a public-notes-only trial, point the search at an empty directory.

```sh
NOTES_ONLY="$(mktemp -d)"
uv run --locked python main.py --provider openai --data-dir "$NOTES_ONLY" "How does NASA manage technical risk?"
rmdir "$NOTES_ONLY"
```

Expect a reference to the systems engineering handbook. The adapter uses
`store=False` and disables automatic retries. Only send material you are
authorized to share.

### Check an answer

LangChain selects the adapter. LangGraph sends up to four pieces of evidence
through the same generation and verification steps for both providers.
An empty search skips the model call. Each point must reference an available
source. The prompt asks for at least three consecutive words. The text check
can accept partial words at the ends of the quote. The application
adds the page labels and links. The phrase can come from a reviewed summary,
so compare important claims with the PDF itself. See the
[developer guide](../common/README.md) for the exact checks.

## Compare Ollama and OpenAI

Start [Ollama](#ollama), set `OLLAMA_MODEL` to a tag from `ollama list` and
set [your OpenAI key](#openai) in the shell or private `.env`. The comparison
uses both providers regardless of `AI_PROVIDER`. It honours `OLLAMA_BASE_URL`,
`OPENAI_MODEL` and `OPENAI_REASONING_EFFORT`. **Allow for up to four billable
OpenAI requests per run.**

```sh
make compare
```

Without Make, use `uv run --locked python compare.py`. The runner checks the
configuration and local model before starting the paired questions. It downloads
the Artemis I press kit if missing and verifies its checksum for the CubeSat
step. No indexing or other PDF downloads are required.

After these checks, the runner warms up Ollama with one local chat request.
It uses a neutral prompt unrelated to the demo and limits the reply to one
token. The terminal and HTML report show the warm-up time separately. It
doesn’t count toward the four questions or either provider’s average.
OpenAI receives only the timed questions.

Each round launches both providers together with the same question and
reviewed notes. Each CLI process uses an empty PDF directory, keeping custom
PDFs out of the model requests. Only the shared CubeSat step reads the
original PDF locally. It makes no model requests.

Read the answers and citations in the terminal or open `reports/comparison.html`
in a browser. Narrow terminals stack the two answers. The report is self-contained
and requires no server. Copy it before another run if you want to keep it.
If a provider fails or a response misses the expected citation, key terms
or abstention, the command flags the result for review and exits nonzero.
The averages exclude failed calls with no response.
See the [presenter's guide](demo.md#run-the-comparison) for timing and
interpretation.

## Search the NASA PDFs

See [how pages become searchable](https://learn.douglasriches.com/ai-agents-document-tools-tutorial/documents/) and
[how the app ranks results](https://learn.douglasriches.com/ai-agents-document-tools-tutorial/retrieval/).

```sh
make verify-sources
uv run --locked python main.py --pdf "How much do CubeSats weigh?"
```

This fetches any missing editions, checks SHA-256 digests, indexes the page
text and tests the citations. Expect **353 searchable pages out of 354** and
two passing tests. The CubeSat example should locate **25 pounds (11 kilograms)**
on Artemis I PDF page 20. These are the CubeSats described in this press kit.

| Original document | Local name | PDF pages |
| --- | --- | ---: |
| [Systems Engineering Handbook, Rev 2](https://www.nasa.gov/wp-content/uploads/2018/09/nasa_systems_engineering_handbook_0.pdf) | `nasa_se_handbook.pdf` | 297 |
| [Artemis I press kit](https://www.nasa.gov/wp-content/uploads/static/artemis-i-press-kit/img/Artemis%20I_Press%20Kit.pdf) | `artemis_i_press_kit.pdf` | 41 |
| [CLPS IM-1 press kit](https://www.nasa.gov/wp-content/uploads/2024/01/np-2023-12-016-jsc-clps-im-press-kit-web-508.pdf) | `clps_press_kit.pdf` | 16 |

For separate steps, use `make fetch-data` then `make ingest`. The downloader
checks existing files without replacing them and limits each NASA download
to 16 MiB. The index lives at `data/.nasa-pages.sqlite3`. CLPS page 2 is blank.
Keep the PDFs next to the index. Changes to the file set or contents require
another `make ingest`. Rebuilding replaces the index only after success.

## Search your own PDFs

After [setup](../README.md#setup), try the example below with public data.
`make fetch-data` downloads any missing NASA PDFs and checks existing copies.
You don't need an index yet.

```sh
make fetch-data
PDF_DIR="$(mktemp -d)"
cp data/artemis_i_press_kit.pdf "$PDF_DIR/"
```

For your own collection, skip the block above. Instead, set `PDF_DIR` to
the full path of a separate folder containing trusted, unencrypted PDFs
with selectable text. For example, use `PDF_DIR="$HOME/Documents/My PDFs"`
if that's your folder. In the same terminal, build the index and search it.
Replace the question if you're using your own files.

```sh
uv run --locked python ingest.py --data-dir "$PDF_DIR"
uv run --locked python main.py --pdf --data-dir "$PDF_DIR" "How much do CubeSats weigh?"
```

Ingestion reads visible regular PDFs at the top level only. It rejects PDF
symlinks. Scanned documents need OCR on a copy first. The parser runs locally
without a sandbox. Protect the generated SQLite file like the documents since
it contains extracted text. The example's temporary directory contains a copy
and its index and can be discarded after the exercise.

Use `--pdf` with `--data-dir` to keep the NASA notes out of the results.
For a local briefing, add `--provider ollama`. Custom filenames receive page
numbers without an invented web link. The three NASA filenames above are
reserved for the pinned editions.

## Browse the ten reviewed notes

The [knowledge index](../knowledge/index.md) uses paths rooted in the note
bundle. These links open the individual files on GitHub.

| Engineering decisions | Lunar missions |
| --- | --- |
| [Systems engineering processes](../knowledge/systems-engineering.md) | [Artemis I objectives and CubeSats](../knowledge/artemis-i.md) |
| [Technical risk](../knowledge/technical-risk.md) | [Artemis costs](../knowledge/artemis-cost.md) |
| [Stakeholders](../knowledge/stakeholders.md) | [Commercial lunar delivery](../knowledge/clps.md) |
| [Verification and validation](../knowledge/verification-validation.md) | [IM-1 landing site](../knowledge/im-1.md) |
| [Safety and environmental planning](../knowledge/safety-environment.md) | [IM-1 payloads](../knowledge/im-1-payloads.md) |

See the [change log](../knowledge/log.md) and
[maintenance instructions](../CLAUDE.md) to revise a note.


## More help

[Installation](../README.md#setup) · [Presenter walkthrough](demo.md) ·
[Docker and MCP](integrations.md) · [Tests](../tests/README.md) ·
[Troubleshooting](troubleshooting.md)

To follow a project documentation update, check **Codex review and approval** on the
pull request. The [review guide](../tests/README.md#how-a-pull-request-reaches-production)
explains when a written security clearance counts. After merge, check
[which revision the tutorial uses](publishing.md#publish-the-site).
