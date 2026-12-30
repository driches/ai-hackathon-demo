# Find evidence and check an answer

[Learning guide](learn/README.md) · **Part 1** · [Part 2 · Read the code and build your own](tutorial-build.md)

In Part 1 you'll learn to search NASA documents with Python and check an
answer against the original PDF. Try two questions about the small
satellites in the Artemis I mission plan.

- How many CubeSats did NASA plan to deploy?
- How much did each weigh?

The same note matches both questions but answers only one. You'll make the
PDFs searchable to find the missing fact, see how wording changes the order
of results and discover why a misleading claim can pass a citation check.
Then you'll try the search on a collection of your own.

**Retrieval-augmented generation (RAG)** means finding relevant material
*before* asking a language model to write an answer. This project lets you
stop after retrieval and inspect the passages the model would use. You can do
the main exercises without an API key or model. The local vector experiment
and [live briefing](#5-try-a-live-briefing-optional) are optional.

[Set up](#1-set-up-the-project) · [Search notes](#2-ask-two-questions) ·
[Index PDFs](#3-find-the-missing-fact) · [Test citations](#4-test-a-citation-yourself) ·
[Try a model](#5-try-a-live-briefing-optional) · [Use your own files](#6-build-a-small-collection)

## 1. Set up the project

**[Windows setup](learn/windows.md)** takes you straight to step 2.

> **First time typing a command?** [Start with the terminal](learn/terminal.md).
> It shows you where to type, what you should see and how to get back.

Use a terminal on macOS or Linux with Git, Make and
[uv](https://docs.astral.sh/uv/getting-started/installation/). uv manages
Python and the project's packages. It can install Python 3.12 or newer for
you. See [installation help](../README.md#setup) if a command is missing.

If you already have the code, open the folder containing `main.py` and
`Makefile`. Otherwise, get a copy.

```sh
git clone https://github.com/driches/ai-hackathon-demo.git
cd ai-hackathon-demo
```

Run the remaining commands from that folder. Paste each block into the same
terminal, including any lines that say `PY`. You'll need internet access
for the initial install and later for any missing NASA PDFs.

```sh
make setup
make check
```

`make setup` creates a project-specific Python environment in `.venv/` using
the versions recorded in `uv.lock`. The examples call its Python directly,
so you can leave your shell as it is. `make check` runs formatting, dependency
and offline tests. Look for a passing test summary. The tests simulate model
responses. No account, Docker service or GPU is required.

## 2. Ask two questions

**Starting here?** Finish [project setup](../README.md#setup) and open
the folder containing `main.py`. You can leave the NASA PDFs for step 3.

The command-line interface (CLI) takes a question in quotes and prints its
matches. Start with the ten [reviewed notes](README.md#browse-the-ten-reviewed-notes).
The first command makes an empty folder and remembers its path as
`NOTES_ONLY`. This keeps previously downloaded PDFs out of the search.
The final command removes that empty folder.

```sh
NOTES_ONLY="$(mktemp -d)"
.venv/bin/python main.py --data-dir "$NOTES_ONLY" "How many CubeSats?"
.venv/bin/python main.py --data-dir "$NOTES_ONLY" "How much do CubeSats weigh?"
rmdir "$NOTES_ONLY"
```

**Read both results.** Each should show *Artemis I mission objectives*.
The note says NASA planned to deploy **10 CubeSats**. Can you find a weight
in the second result?

Open [the note](../knowledge/artemis-i.md) beside the terminal. Its header
contains search tags, a PDF filename and pages `[3, 10, 11]`. Its body supplies
the text you just read. The link in the terminal opens the first page in the
list. The planned count appears on [Artemis I PDF page 11](https://www.nasa.gov/wp-content/uploads/static/artemis-i-press-kit/img/Artemis%20I_Press%20Kit.pdf#page=11).
Count physical pages from 1, including covers and blanks.

The note mentions CubeSats, so it matches both questions. It gives no weight.
If you asked a model to answer from this note alone, the best response to the
second question would be to say the evidence is insufficient.

## 3. Find the missing fact

After [setup](../README.md#setup), try the same weight question with the
NASA PDFs available. If you can't download them, you can still
[try the citation checker](#4-test-a-citation-yourself).

```sh
make verify-sources
.venv/bin/python main.py "How much do CubeSats weigh?"
.venv/bin/python main.py --pdf "How much do CubeSats weigh?"
```

`make verify-sources` downloads any missing NASA PDFs, checks that they match
the expected editions, builds a search index and runs two source tests.
With just the three supplied editions, expect `Indexed 353 of 354 PDF pages`.
The CLPS press kit has a blank second page.

| Search | What to look for |
| --- | --- |
| Empty PDF folder in step 2 | The objectives note gives a count. |
| Default search after indexing | A PDF excerpt gives a weight alongside the reviewed note. |
| `--pdf` | Only the original page excerpt remains. |

Open `data/artemis_i_press_kit.pdf` at
[page 20](https://www.nasa.gov/wp-content/uploads/static/artemis-i-press-kit/img/Artemis%20I_Press%20Kit.pdf#page=20).
Read the sentence under **CubeSats**. A careful answer is “The Artemis I
press kit describes these CubeSats as weighing about 25 pounds (11 kilograms)
each.” Keep *about*, *each* and the mission name. Dropping any of them
changes what the answer claims.

### What changed inside the program?

```mermaid
flowchart TD
    accTitle: How the local search gains a second source of evidence
    accDescr: Search can read reviewed notes right away. Ingestion adds a searchable index of PDF pages. PDF-only mode skips the notes.
    P["NASA PDFs"] -->|Ingest| I["SQLite index"]
    I -->|Page excerpts| S["Local search"]
    N["Reviewed notes"] -->|Unless using --pdf| S
    S --> R["Up to four results"]
```

- **Ingestion** prepares the collection. [The indexer](learn/documents.md)
  extracts selectable text and stores each nonempty page with its filename
  and physical page number. A page is the unit of retrieval, often called a
  *chunk*. Keeping that boundary makes citations easy. A sentence that spans
  two pages may require opening the next page yourself.
- **Retrieval** selects up to four pieces of evidence per question.
  [The search code](learn/retrieval.md) gives extra weight to note
  titles and tags. SQLite's full-text search (FTS5) finds matching words
  in PDF pages. The app returns short excerpts around those words.
- **Generation** is optional. [The CLI](../main.py) either prints those
  pieces or passes them to the [briefing workflow](learn/workflow.md).
  The selected evidence is the model's context for this question.

### See the ranking change

Follow the words that survive the search filter. Predict which source
will come first for each question.

```mermaid
flowchart LR
    accTitle: Which words will the program search for?
    accDescr: The count question keeps only cubesats. The weight question keeps both cubesats and weigh.
    A["How many CubeSats?"] --> B["cubesats"]
    C["How much do CubeSats weigh?"] --> D["cubesats, weigh"]
```

New to Python? [Learn to read a loop](learn/python.md#watch-the-program-score-each-line)
or follow the [word-matching example](learn/retrieval.md) without running code.

If you jumped here, [index the NASA PDFs](#3-find-the-missing-fact) first.
Paste this whole block into the terminal. It calls the same search function
as the CLI and prints just the search terms and ranked sources.

```sh
.venv/bin/python - <<'PY'
from pathlib import Path
from common.nasa_search import load_bundle, search, terms

notes = load_bundle()
for question in ("How many CubeSats?", "How much do CubeSats weigh?"):
    print(question, terms(question))
    for rank, hit in enumerate(search(question, notes, Path("data")), 1):
        print(rank, hit.title, hit.pdf, hit.pages)
PY
```

The first query keeps only `cubesats`. The second also keeps `weigh`.
Look for the objectives note at the top of the first list and page 20
at the top of the second. Try replacing `How much do CubeSats weigh?` with
`How heavy were the CubeSats?`. Does page 20 still appear? Is it first?

With the three NASA PDFs, page 20 moves to second place. The page says
*weigh*, so the new wording loses a matching term. If you kept only the top
result, the answer would disappear. This is why it helps to test several
phrasings of the same question.

The default search uses words and identifiers. There’s a second way to
look for evidence. Imagine a walker asks how to avoid *freezing*. A manual
might only say that *blankets keep hikers warm*. A model can learn that
these ideas are related. We can use that relationship to rank passages
even when the important words differ.

**Optional experiment.** Start [Ollama](https://ollama.com/download).
The first command downloads a small embedding model (about 45 MB).
The next creates a fictional two-page PDF. Skip that command if you
already made the manual. The last two commands build and query its index.
They run locally without a key or a chat model.

```sh
ollama pull all-minilm
uv run --locked python examples/make_lab_pdf.py
uv run --locked python ingest.py --data-dir data/practice --embed ollama
uv run --locked python main.py --pdf --data-dir data/practice --embed ollama --rankings "How can trekkers avoid freezing?"
```

```mermaid
flowchart LR
    accTitle: The same question and manual searched two ways
    accDescr: For the freezing question the word search missed. The local vector search retrieved the sentence about blankets on page 2 of the same manual.
    A["Avoid freezing?"] --> B["Match words"]
    A --> C["Compare vectors"]
    B --> D["No match"]
    C --> E["Blankets · page 2"]
    classDef focus fill:#d6ebe5,color:#10293c,stroke:#12646b
    class E focus
```

Open `data/practice/manual.pdf` and find the sentence yourself. Both
methods searched the same file. **Only the search method changed.**
Try `XR-7` in place of the question to see where a precise code helps.

Here’s how to follow the data in [the Python lab](learn/lab.md#6-build-a-persistent-pdf-index).

1. **Read a page.** Extract selectable text while keeping the filename
   and page number. Counting blank pages keeps the number aligned with
   the PDF viewer.
2. **Cut a long page into passages.** A small passage can focus on one
   topic. Neighbours share a little text so a cut is less likely to
   separate a device from what it does. Each short practice page fits
   in one passage.
3. **Save the work.** An *embedding* is a list of numbers produced by
   a trained model. SQLite saves each list beside its text and page.
   Close Python and the file remains. Adding documents changes the
   collection without retraining the model.
4. **Compare directions.** The same model embeds the question. Cosine
   similarity scores how closely its list points in the same direction
   as each stored list. Higher scores move passages up the list. A
   similar passage can still answer the wrong question.
5. **Decide whether to write.** The comparison stops at retrieval.
   [Add a chat model](learn/lab.md#8-retrieve-a-nasa-page-then-generate)
   to send the selected passages with the question. The writer returns
   a draft, source numbers and quotes. Python checks the references and
   builds citations from the saved page information. You decide whether
   the quotes actually justify the claims.

To explore interactively, run `make run`. Enter a complete question at
`Ask >` and type `quit` to finish. Each question starts fresh, so include the
subject again. Try `What is the IM-2 landing site?` and find the IM-2 entry
on [CLPS PDF page 7](https://www.nasa.gov/wp-content/uploads/2024/01/np-2023-12-016-jsc-clps-im-press-kit-web-508.pdf#page=7).
Several missions share that page. Check that you're reading the planned
site for IM-2, one row below IM-1 in the extracted text.

## 4. Test a citation yourself

> **Reading option** · [Audit a claim in four passes](learn/citations.md)
> if you'd prefer to do this exercise without Python.

Imagine a briefing that says “NASA successfully deployed ten CubeSats.”
The press kit describes a plan. Could a program still attach a valid
citation to that sentence?

Run the real citation checker with three hand-written examples.
[Project setup](../README.md#setup) is enough for this exercise. The
checker uses the included note, so you can skip the PDFs and model.
Predict which examples the checker will accept before you run it.

```sh
.venv/bin/python - <<'PY'
from common.answers import Answer, Point, render
from common.nasa_search import load_bundle

source = next(
    note.source for note in load_bundle()
    if note.source.title == "Artemis I mission objectives"
)
examples = [
    ("NASA planned to deploy ten CubeSats.", "deploy 10 CubeSats"),
    ("NASA planned to deploy ten CubeSats.", "deploy 99 CubeSats"),
    ("NASA successfully deployed ten CubeSats.", "deploy 10 CubeSats"),
]
for statement, quote in examples:
    point = Point(statement=statement, source_id=1, quote=quote)
    try:
        print(render(Answer(points=[point]), [source]))
    except ValueError as error:
        print("Rejected", error)
PY
```

| Example | Checker | Your review |
| --- | --- | --- |
| Plan with the real quote | Accepts | The note supports the plan. |
| Same plan with an invented quote | Rejects | The quoted words are missing. |
| Successful deployment with the real quote | Accepts | The claim goes beyond the evidence. Look for a flight report. |

The app asks for a valid source number and at least three consecutive
words copied from that source. Its text check counts space-separated pieces
and looks for a matching substring. Partial words can slip through.
The application supplies the page references.
A quote can come from a reviewed summary. **Read the cited page and ask
whether it supports the whole sentence**, especially its verbs, numbers and
units.

## 5. Try a live briefing (optional)

Skip to [your own collection](#6-build-a-small-collection) to stay model-free.
Read [what a language model sees](learn/models.md) before choosing where
to send the question. To try generation, follow the [configuration steps](README.md#configure-a-provider)
to create a private `.env` file and choose one provider.

- **Local Ollama.** [Start Ollama and choose an installed model](README.md#ollama)
  that supports structured output. Run `ollama list` and set `OLLAMA_MODEL`
  to the exact tag in your private `.env`. Use the command below as written.
- **OpenAI.** [Configure a private API key](README.md#openai). Substituting
  `--provider openai` below sends the question and selected text to OpenAI
  and can incur charges. Only share material you're authorized to send.

Run the same question twice, first as a search and then as a briefing. The
empty folder keeps both runs limited to the public notes.

```sh
NOTES_ONLY="$(mktemp -d)"
.venv/bin/python main.py --data-dir "$NOTES_ONLY" "How many CubeSats?"
.venv/bin/python main.py --data-dir "$NOTES_ONLY" --provider ollama "How many CubeSats?"
rmdir "$NOTES_ONLY"
```

Look for a short statement with a numbered reference. Does it preserve
*planned* and point back to the Artemis I kit? Wording can vary.

In [the briefing workflow](../common/answers.py), LangChain connects to
the selected provider and LangGraph controls the steps. An empty search
skips the model. Otherwise the model receives the question and numbered
evidence alongside instructions to treat the excerpts as data. It returns
a list of claims, source numbers and quotes in the format you tested in
step 4. An empty list means insufficient evidence. A failed citation check
rejects the entire briefing.

**Try a question the note cannot answer.** Repeat the block with both
questions changed to `What was the exact, measured peak temperature on the
actual Artemis I flight?` This is another billable call if you chose OpenAI.
The search finds a related note. The model should decline to give a measured
peak. [Page 10](https://www.nasa.gov/wp-content/uploads/static/artemis-i-press-kit/img/Artemis%20I_Press%20Kit.pdf#page=10)
describes expected temperatures up to 5,000 °F. Treat any claim that this
was the measured peak as unsupported.

## 6. Build a small collection

After [project setup](../README.md#setup), run this in the folder containing
`main.py`. The first command downloads any missing NASA PDFs and checks
existing copies. You can skip the earlier indexing exercise. The next two
commands put a copy of the Artemis I press kit in a temporary folder under
a new name. The last command prints the folder's location.

```sh
make fetch-data
PDF_DIR="$(mktemp -d)"
cp data/artemis_i_press_kit.pdf "$PDF_DIR/mission.pdf"
.venv/bin/python ingest.py --data-dir "$PDF_DIR"
.venv/bin/python main.py --pdf --data-dir "$PDF_DIR" "How much do CubeSats weigh?"
.venv/bin/python main.py --pdf --data-dir "$PDF_DIR" "IM-1 landing site"
echo "$PDF_DIR"
```

Expect `mission.pdf · PDF page 20` without a NASA link, then
`No matching evidence`. Now remove just `--pdf` from the last search and
repeat it. The IM-1 note appears because `--data-dir` selects the PDF index while
`--pdf` excludes the shared notes. You can discard the temporary folder
after the experiment.

For your own project, put trusted, unencrypted PDFs with selectable text
in a separate folder. Set `PDF_DIR` to its full path and repeat the ingestion
and search commands with your questions. Keep the original NASA files
unchanged. Protect the hidden `.nasa-pages.sqlite3` file like the PDFs because
it contains their text. Rebuild the index after changing files.
See [custom PDF guidance](README.md#search-your-own-pdfs) for scans and
reserved names.

## How to tell whether your changes help

Before changing a prompt, model or search rule, write down a few questions
and the evidence you'd accept. Run each question without a provider first.

| Test case | Retrieval check | Answer check |
| --- | --- | --- |
| Planned CubeSat count | Does the note or page 11 supply the number? | Says 10 planned and avoids asserting success. |
| CubeSat weight | Does page 20 appear for both phrasings? | Retains the approximate value, unit and scope. |
| Actual peak temperature | Can you find a measurement in the returned text? | Declines to invent a flight result. |
| IM-1 in the single-PDF collection | Does `--pdf` return zero matches? | Leaves the question unanswered. |

If a source is missing, check the collection, extracted text and search
terms. If the right passage is visible but the briefing misreads it, examine
the generation instructions and the claim. Change one thing and rerun the
same questions.

### Turn a question into a regression test

A regression test catches a future change that breaks something that
already worked. [Try scoring three searches](learn/testing.md) first.

For a first coding exercise, open [the retrieval tests](../tests/test_search.py).
Find the list above `test_answer_from_notes_without_downloads`. Add
`("How many CubeSats?", 3, "10 CubeSats"),` on its own line beside the
longer CubeSat question, matching its indentation.

Run `make test-retrieval`. The new case should pass. Why **3** when the
number appears on **11**? This test checks the first page in the note's
citation and a phrase in its body. The [source tests](../tests/verify_sources.py)
separately check that search returns the excerpt from page 11. Keeping both
checks helps you tell a note-ranking problem from a PDF search problem.

## Next up

In [Part 2, read the code and build your own Q&A app](tutorial-build.md),
you'll find the exact decision that moved page 20 down the list. Then
you'll write a Python program that answers questions about a library's
equipment loans, checks citations and handles questions the handbook leaves
open.

For more on this app, see [Docker and read-only MCP tools](integrations.md),
[troubleshooting](troubleshooting.md) or the [presenter walkthrough](demo.md)
for the optional, billable model comparison.
