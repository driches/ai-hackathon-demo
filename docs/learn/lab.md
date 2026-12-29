# Find the fuel gauge

A spacecraft is descending towards the Moon. **Which device checks remaining
fuel?** Try to find the instrument in the mission plan, then check whether a
model can explain its job.

Start in the project folder after [setup](../../README.md#first-run).
Steps 1–2 need no model. Use macOS, Linux or WSL for the MCP server.
Steps 3–5 use [Ollama](https://ollama.com/) on your computer. Downloads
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

Now try “RFMG”. Read [the payload note](../../knowledge/im-1-payloads.md).
Underline **RFMG would gauge propellant**. Why might a person connect
“fuel” with “propellant” even when the spelling is different?

## 2. Let a small agent choose its next action

A **tool** is a function another program can ask to run. **MCP** is the
shared language for making that request and reading the reply. Start the
read-only [server](../../mcp_filesystem.py) in terminal A.

```sh
make mcp-http
```

Leave it running. In terminal B, in the same folder, use the
[client](../../common/mcp_client.py) to request one tool by name.

```sh
uv run --locked python main.py --mcp search_files '{"directory":".","pattern":"im-1"}'
```

The text in braces gives the starting folder and a piece of a filename.
Find two names in the response, `im-1.md` and `im-1-payloads.md`. This is a
real request over HTTP to the server on your own computer. The server
searches a copy of the public Markdown files it took at startup.
[See how the connection works](mcp.md) if you get a connection error.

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

**Edit and run.** Change the hint in the `if not names` branch to suggest
“payloads”. Run the third command again. Which other commands should change?
Restore the hint. Stop terminal A with Ctrl+C and repeat the second command
to see why the server matters. The remaining steps work with that server off.

This agent has a two-call budget. A language model could choose actions in
a more complex agent. Here you can inspect every choice, and the chat model
has no tool access.

## 3. Turn text into numbers

Start Ollama (open the app or run `ollama serve` in another terminal).
Download the small embedding model once, about 45 MB. Check that it appears
in the list.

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

Omit the question after `--rankings` to try these in one session. Type
`quit` to finish. Count the first passage that actually contains the
expected words. A matching title alone doesn't count.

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
an answer. Choose an installed local chat model from `ollama list`.
Replace `YOUR_CHAT_MODEL` with its full name. If you only have all-minilm,
you can stop here or download a chat model that fits your machine
(see [local setup](../README.md#configure-a-provider)). Chat models can
take several GB and small ones may struggle with the answer format.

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
