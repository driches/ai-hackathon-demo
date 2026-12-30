# Build a Python agent that uses tools

You'll write a small agent that chooses what to do after a search. Then
you'll compare two ways to find evidence and ask a language model to
explain it. Your test question comes from a lunar mission plan.

**Which device checks remaining fuel?**

After [setup](../../README.md#setup), run the commands from the
[folder containing `main.py`](terminal.md#check-your-location).
Steps 1–2 need no model. Use macOS, Linux or WSL for the MCP server.
Steps 3–8 use [Ollama](https://ollama.com/) on your computer. Downloads
need internet access and disk space. No API key or hosted chat is needed.
You can also work through the results below on paper.

## 1. Catch a word search mistake

```sh
uv run --locked python main.py "Which device checks remaining fuel?"
```

Look for the name of a device. The **Verification and validation** note
contains “checks” but tells you about requirements. Even with all three PDFs
indexed, this search missed the answer in our run. The default search scores
matching words, giving extra weight to titles and tags, and can look up words
in PDF pages with SQLite FTS5.

Now try the instrument's abbreviation.

```sh
uv run --locked python main.py "RFMG"
```

Read [the payload note](../../knowledge/im-1-payloads.md).
Underline **RFMG would gauge propellant**. Why might a person connect
“fuel” with “propellant” even when the spelling is different?

## 2. Let a small agent choose its next action

A **tool** is a function another program can ask to run. **MCP** is the
shared language for making that request and reading the reply.
After [setup](../../README.md#setup), open two terminals in the
[project folder](terminal.md#check-your-location). Start the read-only
[server](../../mcp_filesystem.py) in terminal A.

```sh
make mcp-http
```

Leave it running. The terminal may go quiet while it waits for a request.
In terminal B, in the same folder, use the
[client](../../common/mcp_client.py) to request one tool by name.

```sh
uv run --locked python main.py --mcp search_files '{"directory":".","pattern":"im-1"}'
```

The text in braces gives the starting folder and a piece of a filename.
Find two names in the response, `im-1.md` and `im-1-payloads.md`. This is a
real request over HTTP to the server on your own computer. The server
searches a copy of the public Markdown files it took at startup.
If the port is busy, [change it in both terminals](../integrations.md#use-a-different-port).
For other connection errors, [check how the client finds the server](mcp.md).

An **agent** pursues a goal by observing a result and choosing an action.
Our goal is to open one unambiguous note. Read [find_note](../../common/agent.py).
Its policy (decision rule) is ordinary Python. Predict the number of tool
calls each command will make, then check the trace.

```sh
uv run --locked python main.py --agent im-1
uv run --locked python main.py --agent payloads
uv run --locked python main.py --agent zzz
```

- Two matches? Stop after searching and let the human narrow the topic.
- Exactly one? Pass the returned filename to `read_file`. Find RFMG in the reply.
- Zero? Stop after searching and suggest a shorter fragment.

### Write your own decision rule

Keep the [server from step 2](#2-let-a-small-agent-choose-its-next-action)
running in terminal A. Paste this block into terminal B. You'll use the
same two tools to build an agent that previews the first three lines of
one note. The `return` statements stop the search as soon as the agent
knows what to do.

```sh
uv run --locked python - <<'PY'
from common.config import AppConfig
from common.mcp_client import call_tool

server = AppConfig.load().mcp_url

def preview(topic):
    result = call_tool(server, "search_files", {"directory": ".", "pattern": topic})
    names = result["matches"]
    if result["truncated"] or len(names) > 1:
        return "Which file did you mean? " + ", ".join(names)
    if not names:
        return "Try a shorter name."
    page = call_tool(server, "read_file", {"file_path": names[0], "max_lines": 3})
    return page["content"]

for topic in ("im-1", "payloads", "zzz"):
    print(topic, preview(topic))
PY
```

For `im-1`, expect two filenames. Only `payloads` should show the start of
a note. For `zzz`, expect a suggestion. A truncated list means the server
has more results than it showed, so the agent can't assume a unique match.

**Try a change.** Replace `3` with `6` in `max_lines`. Predict which output
will change, then run the block again. Stop terminal A with Ctrl+C when
you're done. The remaining steps work with that server off.

**Who chooses the action?** In the direct MCP command, you do. In
`--agent`, Python’s `if` statements do. That makes this a **rule-based
agent** with a two-call limit. A **model-driven agent** would give a model
the available tools and the observation, then ask it which action to take
or whether to stop. This app keeps the model out of that decision. Its
optional chat model only writes from evidence the program has selected.

## 3. Turn text into numbers

After [project setup](../../README.md#setup), [install Ollama](https://ollama.com/download)
in the environment where you run Python. Open the app or run `ollama serve`
in another terminal. Leave it running. From the project folder, download
the small embedding model once, about 45 MB. Check that it appears in the list.

```sh
ollama pull all-minilm
ollama list
uv run --locked python main.py --embed ollama --rankings "Which device checks remaining fuel?"
```

Find the score next to **NASA payloads on IM-1**. Read the text below it.
The first list uses the original word search on the ten notes. The second
uses the same notes split into shorter passages. Both exclude PDFs from the
search so a previous download can't change the comparison. The citations
still point to the original PDF pages.

Follow [vectors.py](../../common/vectors.py) in this order.

1. **Chunk.** `chunks` pairs neighbouring sentences in each note. Each
   chunk keeps its title, PDF and page list. A final sentence can stand alone.
   Splitting at punctuation is simple and can split an abbreviation too.
2. **Embed.** `embed` sends the title and passage to Ollama. A trained model
   turns text into a list of numbers called a vector. It uses the same
   model for the question, so directions can be compared.
3. **Store.** `self.rows` pairs each passage with its vector. Python builds
   the list on the first question, after checking the whole batch. Keep
   the session open to reuse it. Quitting discards it.
4. **Rank.** `normalize` scales each vector to length one. Multiply matching
   coordinates and add them up. This gives cosine similarity. For example,
   comparing [1, 0] with [0.6, 0.8] gives 1 × 0.6 + 0 × 0.8 = 0.6.
   A higher score means more similar directions. It isn't a probability.
5. **Select.** Keep up to four chunks scoring at least 0.20. This experimental
   threshold can admit irrelevant text. Identifiers like IM-2 must occur
   exactly in the title or passage. A similar mission number can mislead
   the model. Failed embedding requests stop with an error.

**Inspect the store.** Run this in your terminal. Change `[:5]` to `[:2]`.
Does the stored vector get shorter, or just the part you printed?

```sh
uv run --locked python - <<'PY'
from common.nasa_search import load_bundle
from common.vectors import VectorStore

store = VectorStore(load_bundle())
print(len(store.rows))
hits = store.rank("Which device checks remaining fuel?")
print(len(store.rows))
passage, vector = store.rows[0]
print(passage.title, len(vector), vector[:5])
print(hits[0])
PY
```

## 4. Keep score

You'll need [Ollama and all-minilm from step 3](#3-turn-text-into-numbers).
Run this command without a question to start an interactive session.

```sh
uv run --locked python main.py --embed ollama --rankings
```

At `Ask >`, type the questions one at a time. Count the first passage
that actually contains the expected words. A matching title alone doesn't
count. Type `quit` when you're done experimenting.

| Question | Look for | Word rank | Vector rank |
| --- | --- | --- | --- |
| Which device checks remaining fuel? | RFMG would gauge propellant | Miss | 1 |
| Which sensor tracks leftover fuel? | RFMG would gauge propellant | Miss | 1 |
| Which camera captures flying soil? | SCALPSS would photograph dust | Miss | 3 |
| IM-1 landing site | Malapert A | 1 | 2 |
| Artemis I objectives | heat shield | 1 | 1 |

With all-minilm ID `1b226e2802db`, the returned lists contained the target
in 2 of 5 word searches and 5 of 5 vector searches. Word search returns
up to three notes, vector search up to four chunks. First place alone scored
2 of 5 and 3 of 5. These five examples illustrate trade-offs. The two fuel
questions even share an answer. Model versions may change the order.

**Try to break it.** Ask “IM-2 landing site”. Both note lists should be
empty. Then invent a sixth question, write down the answer passage before
running it and compare. [Run the same benchmark](../../tests/README.md#vector-lab).

## 5. Generate a cited answer

So far you have retrieved evidence. **Retrieval-augmented generation (RAG)**
adds the selected passages to the question and asks a chat model to write
an answer. Start with [Ollama and all-minilm from step 3](#3-turn-text-into-numbers).
Run `ollama list` and choose a **local chat model**. Skip cloud tags.
Replace `YOUR_CHAT_MODEL` with the full name from the list. If you only
have all-minilm, [skip to step 6](#6-build-a-persistent-pdf-index) or
[download a local chat model](../README.md#ollama). Chat models can take
several GB and small ones may struggle with the answer format.

```sh
uv run --locked python main.py --embed ollama --provider ollama --model YOUR_CHAT_MODEL "Which device checks remaining fuel?"
```

`--embed` chooses the reader of passages, fixed here to all-minilm.
`--provider` and `--model` choose the writer. Both local calls use
`OLLAMA_BASE_URL` (default `http://127.0.0.1:11434`). Keep this lab local.
OpenAI generation is billable. No generation happens with `--rankings`.

Check for RFMG, propellant and a citation to **clps_press_kit.pdf, PDF
pages 10, 11, 12**. The page list belongs to the whole note.
[Check the source](https://www.nasa.gov/wp-content/uploads/2024/01/np-2023-12-016-jsc-clps-im-press-kit-web-508.pdf#page=10).
The [answer workflow](workflow.md) checks a source number and a copied quote,
then builds the citation. You still need to check the claim. Does a plan
prove the device worked in flight? If the model cannot supply a valid
quote, inspect the retrieved text by running with just `--embed ollama`.

## 6. Build a persistent PDF index

Can we point to **one exact page** instead of the page list for a note?
Start with a fictional two-page manual, then use NASA's PDFs. You can
start here after [setup](../../README.md#setup) with Ollama running.
Open the [Ollama app](https://ollama.com/download) or run `ollama serve`
in another terminal. The first pull needs internet access for about 45 MB.
This part needs no API key, chat model, NASA download or MCP server.
If you already created `data/practice/manual.pdf`, skip the line with
`make_lab_pdf.py` to keep your copy.

```sh
ollama pull all-minilm
uv run --locked python examples/make_lab_pdf.py
uv run --locked python ingest.py --data-dir data/practice --embed ollama
```

Open `data/practice/manual.pdf`. Which page might help a cold walker?
The [example script](../../examples/make_lab_pdf.py) writes only the two
passages. The second Python command reads the PDF itself. Trace what
happens before anyone asks a question.

1. **Extract.** [The index builder](../../common/pdf_index.py) reads each
   page with pypdf. Start counting at 1 from the cover. Skip empty pages
   without shifting the page numbers. A document with no selectable text
   stops the build. Use optical character recognition (OCR) on a copy first.
2. **Split.** [passages](../../common/pdf_vectors.py) takes up to 220
   characters at a time and tries to cut between words. Reuse up to 40
   characters so a phrase near the cut can appear together. Never cross a
   page boundary. Short chunks help all-minilm handle dense punctuation.
3. **Embed and store.** Send batches of up to 32 passages to local Ollama.
   Save each vector as a list of numbers in JSON alongside its text,
   filename and physical page. SQLite holds both this `chunks` table and
   the FTS5 word index in `data/practice/.nasa-pages.sqlite3`. A successful
   build replaces the file in one step. A failed build leaves the old one intact.

**Why overlap?** Picture a cut just after “RFMG is a fuel” and before
“gauge used to measure”. The next chunk can repeat those last words,
giving the search model the complete phrase. Compare two actual
neighbouring passages on CLPS page 12 after step 8. In our run one ended
with “RFMG is a fuel gauge” and another included the same phrase plus the
explanation about propellant. Overlap costs extra space and can return
two hits for one fact.

**Why keep the numbers?** Each run of `ingest.py` computes the document
vectors once. When you later run `main.py`, the app checks the model’s
fingerprint because two models can use different meanings for the same
coordinates. Reusing the saved vectors makes a new question much cheaper
than embedding the entire manual again.

**See for yourself.** Run a fresh Python process. This reads the saved
vectors without running the model. Expect two rows of 384 numbers each.

```sh
uv run --locked python - <<'PY'
import json
from pathlib import Path
from common.pdf_index import open_index

with open_index(Path("data/practice")) as db:
    for name, page, text, vector in db.execute("SELECT * FROM chunks"):
        print(name, page, text, len(json.loads(vector)))
PY
```

## 7. Ask a question the index has never seen

Start by [building the practice index in step 6](#6-build-a-persistent-pdf-index).
This creates the two-page manual and its search index in `data/practice`.
If you've already built it, leave Ollama running and use the project folder.

```sh
uv run --locked python main.py --pdf --data-dir data/practice --embed ollama --rankings
```

Type each question at the prompt. Finish with `quit`. Compare your first
matching page with our local run.

| Question | FTS5 | Vector search |
| --- | --- | --- |
| How can trekkers avoid freezing? | Miss | Page 2, blankets |
| XR-7 | Page 1, solar panel | Page 1, solar panel |
| Where do penguins breed? | No result | No result |

The first question shares no important words with the answer. It was held
out of ingestion. [rank_pdf](../../common/pdf_vectors.py) checks the PDF
fingerprints and model identity, embeds only the new question and compares
it with every saved vector using the cosine calculation from step 3.
The code scales lists to length one, multiplies corresponding numbers and
adds the products. Compare [1, 0] with [1, 0] to get 1, or with [0, 1] to
get 0. Our manual run scored about 0.23 for the blankets sentence, just
above the 0.20 cutoff. The score measures direction, not certainty.
`--pdf` excludes notes. Omit `--rankings` for vectors alone, or omit both
`--rankings` and `--embed ollama` for word search alone. A missing vector
index gives an error. Try rebuilding and checking that there are still two rows.

## 8. Retrieve a NASA page, then generate

You'll need [Ollama and all-minilm from step 3](#3-turn-text-into-numbers).
You can skip the practice manual. Run these commands in order from the
project folder. The first downloads and checks the original
PDFs and builds a word index. The second adds vector search by rebuilding
both indexes. Allow time for several thousand chunks. The practice folder
is ignored because ingestion only reads PDFs at the top level.

```sh
make verify-sources
uv run --locked python ingest.py --embed ollama
uv run --locked python main.py --pdf --embed ollama --rankings "Which device checks remaining fuel?"
```

We got 5,104 chunks from 353 text-bearing pages out of 354. Word search
returned nothing. The first vector hit pointed to CLPS page 12. The third
contained “RFMG is a fuel gauge”. Check the text yourself on
[physical page 12](https://www.nasa.gov/wp-content/uploads/2024/01/np-2023-12-016-jsc-clps-im-press-kit-web-508.pdf#page=12).
Several chunks can come from one page. Try “RFMG” and “IM-999 landing site”.
Both methods found page 12 for the abbreviation and rejected the absent
mission. Now try “Where do penguins breed?” On the larger collection the
vectors found passages about the lunar South Pole. **Similarity alone
doesn't establish an answer.**

Ask a more specific question. Inspect the evidence first.

```sh
uv run --locked python main.py --pdf --embed ollama "Which instrument measures how much fuel is left in a spacecraft tank?"
```

**Optional.** To generate an answer, replace `YOUR_CHAT_MODEL` with the
[local chat model you chose in step 5](#5-generate-a-cited-answer).

```sh
uv run --locked python main.py --pdf --embed ollama --provider ollama --model YOUR_CHAT_MODEL "Which instrument measures how much fuel is left in a spacecraft tank?"
```

This command sends the question and selected PDF chunks to the writer.
The app checks the quote and builds the citation from the stored filename
and page. Look for **Radio Frequency Mass Gauge** and **clps_press_kit.pdf ·
PDF page 12**.

**Check the heading.** On [page 12](https://www.nasa.gov/wp-content/uploads/2024/01/np-2023-12-016-jsc-clps-im-press-kit-web-508.pdf#page=12),
which instrument has three telescopes? Read the caption just above the
RFMG heading. It describes the [Navigation Doppler Lidar (NDL)](https://www.nasa.gov/wp-content/uploads/2024/01/np-2023-12-016-jsc-clps-im-press-kit-web-508.pdf#page=11).
A single search result can span both instruments. Reject any claim
that assigns those telescopes to the fuel
gauge, even if the model cites the right page.

Keep the PDF originals and index together. Rebuild with `--embed ollama`
after changing the files or embedding model. Plain `make ingest` and
`make verify-sources` replace the index with a word-only version.
Treat the index as a readable copy of the documents. Use trusted PDFs
and a local Ollama server. [Repeat the checks](../../tests/README.md#vector-lab).
