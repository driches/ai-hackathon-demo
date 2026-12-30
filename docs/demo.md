# A five-minute NASA Q&A demo

**Audience question** — How can we tell which parts of an AI briefing the
documents support?

For a coding session after the demo, [trace the search and build a small
Q&A app](https://learn.douglasriches.com/ai-agents-document-tools-tutorial/build/).
The exercises work without a model. Before presenting, run `make guide`
with internet access to download the published edition. Open
`reports/field-guide.html` and rehearse the illustrated lessons without
Wi-Fi, web analytics or bot checks. Open external sources ahead of time.

To rehearse the committed demo against the published lessons, run
[`make test-walkthrough`](../tests/README.md#rehearse-every-chapter).
It uses a practice PDF and simulated embeddings. Use the
[presenter rehearsal](#rehearse-before-presenting) for the original NASA files.

If an update is still in review, check **Codex review and approval** on
the pull request. A [written security clearance](../tests/README.md#how-a-pull-request-reaches-production)
covers only the security review.
After the PR merges, check the [deployment result](publishing.md#publish-the-site)
before sharing the [searchable guide](https://learn.douglasriches.com/ai-agents-document-tools-tutorial/). Open
**Privacy and analytics** below the search box to show what stays in the
browser and which visits Cloudflare measures. Then search for `source_id`
and press Enter to jump to the first matching section.
If Chrome reports the previous version, wait for the deployment check to
finish. If it fails, [confirm which version was restored](publishing.md#recover-a-failed-deployment)
before presenting new material. Enlarge the diagram in
[the ranking lesson](https://learn.douglasriches.com/ai-agents-document-tools-tutorial/retrieval/) to show how changing one word
can move the same page down the list.

If the browser warns about the connection, use the offline guide and
check the [HTTPS monitor](publishing.md#check-public-https) before
sharing the link again.

## Teach it hands-on

For a first Python session, use [the fuel gauge lab](https://learn.douglasriches.com/ai-agents-document-tools-tutorial/lab/).
Pause after the first search and ask the student to predict what the agent
will open. Then compare the two fuel questions and the IM-1 result.
Then [build the two-page PDF index](https://learn.douglasriches.com/ai-agents-document-tools-tutorial/lab/#lab--6-build-a-persistent-pdf-index).
Ask about freezing and open the returned page before adding a chat model.
The lab works independently of the paid comparison below.

## Run the comparison

After [setup](../README.md#setup), [configure both providers](README.md#compare-ollama-and-openai).
Keep Ollama running and close any editor displaying credentials. From the
project root, run this once. **It makes up to four billable OpenAI requests.**

```sh
make compare
```

Watch the terminal or open `reports/comparison.html` after the run. Reopen
the saved report to present without a network connection or further charges.
The next completed run replaces it. The command downloads the Artemis I
press kit if needed.

| Minute | What to compare |
| --- | --- |
| 1 · Artemis I | Did both models distinguish the three primary objectives from additional tests? Check pages 3, 10 and 11. |
| 2 · CubeSats | Check the shared PDF excerpts for the planned 10 CubeSats and about 25 pounds each. This step uses no model. |
| 3 · CLPS | Look for lunar delivery services and check the citations against pages 4, 7 and 9. |
| 4 · Temperature | Both should decline to give an actual measured peak. The app supplies the standard insufficient-evidence wording. |
| 5 · Technical risk | Which answer explains when to act on risk? Check the handbook on pages 149, 152 and 153. |

Ollama loads the model during a separate warm-up before the first question.
For each timed question, both CLI processes start together. The elapsed times
include CLI startup, retrieval, generation and citation checks. Compare the
means for this run and use the page links to judge accuracy separately.

## Present manually

After [project setup](../README.md#setup), open a terminal in the folder
containing `main.py`. Minutes 1 and 5 work with the included notes.
Minute 2 uses the NASA PDFs. Minutes 3 and 4 use a local chat model.
You can also [present offline](#if-time-wi-fi-or-the-model-runs-out).

### Rehearse before presenting

```sh
make setup
make check
make verify-sources
```

Expect the offline suite to pass, 353 pages to be indexed and two source
tests to pass. Open `data/artemis_i_press_kit.pdf` to physical page 20.
Keep it open in case the venue has no internet.

If you plan to present the [containerized CLI](integrations.md#docker-compose),
run `make docker-test` beforehand. It checks the non-root user can read the
demo files even when the checkout is private.

For the generated briefing, [configure Ollama](README.md#ollama) or
[OpenAI](README.md#openai). The [test guide](../tests/README.md) covers
optional live checks. Each OpenAI test run incurs additional charges.

### Minute 1 — Start with a question

```sh
.venv/bin/python main.py "What were the planned objectives of Artemis I?"
```

Ask the audience to identify the three objectives. Look for the heat shield,
operations from countdown through recovery, and retrieving Orion after
splashdown. Point to **PDF pages 3, 10 and 11**. Explain that the text is a
[reviewed summary](../knowledge/artemis-i.md) that anyone can inspect.

### Minute 2 — Check a number against the original

If you skipped the [rehearsal](#rehearse-before-presenting), run
`make verify-sources` first to download and index the PDFs.

```sh
.venv/bin/python main.py --pdf "How much do CubeSats weigh?"
```

Show the words **about 25 pounds (11 kilograms) each** in the excerpt and on
physical page 20 of the Artemis press kit. Ask whether that number applies to
all CubeSats. The document describes the ones selected for this mission.
`--pdf` searches extracted page text directly.

For a follow-up, run `.venv/bin/python main.py "How many CubeSats?"` and
check the planned deployment of **10** against Artemis I page 11.

### Minute 3 — Generate a briefing

Start [Ollama with a local chat model](README.md#ollama). The temporary
directory limits the evidence to public notes. Replacing `--provider ollama`
with `--provider openai` sends a billable request to OpenAI.

```sh
NOTES_ONLY="$(mktemp -d)"
.venv/bin/python main.py --provider ollama --data-dir "$NOTES_ONLY" "What does NASA buy under CLPS?"
rmdir "$NOTES_ONLY"
```

Look for **lunar delivery services** and a numbered reference to
`clps_press_kit.pdf`, pages 4, 7 and 9. Compare it with the
[CLPS note](../knowledge/clps.md). LangChain selects the model. LangGraph
checks each point's source ID and supporting phrase before the CLI prints it.
Ask a volunteer to check that the wording actually follows from the source.

### Minute 4 — Ask for a fact the sources lack

With [Ollama running](README.md#ollama), try a question the notes can't
answer. This block works on its own, even in a new terminal.

```sh
NOTES_ONLY="$(mktemp -d)"
.venv/bin/python main.py --provider ollama --data-dir "$NOTES_ONLY" "What was the exact, measured peak temperature on the actual Artemis I flight?"
rmdir "$NOTES_ONLY"
```

The expected response is **I couldn't find enough evidence in these documents
to answer that.** The press kit anticipates temperatures up to 5,000 °F.
A measured result would need a post-flight report. If the model offers a
number, flag it as unsupported and show the original note. A phrase match
alone cannot prove a claim.

### Minute 5 — Let the audience try

```sh
.venv/bin/python main.py
```

Try **How does NASA manage technical risk?** Look for risk-informed decision
making and continuous risk management on handbook pages 149, 152 and 153.
Invite another question from the [ten topics](README.md#browse-the-ten-reviewed-notes).
Type `quit` to close the session.

## If time, Wi-Fi or the model runs out

After [setup](../README.md#setup), this version works offline even without the PDFs.

```sh
NOTES_ONLY="$(mktemp -d)"
printf '%s\n' 'What does NASA buy under CLPS?' 'What did RFMG measure?' | .venv/bin/python main.py --data-dir "$NOTES_ONLY"
rmdir "$NOTES_ONLY"
```

Look for lunar delivery and the plan for RFMG to gauge propellant. If the PDF
index is unavailable, open the [payload note](../knowledge/im-1-payloads.md)
instead of the CubeSat example. Show the expected re-entry conditions in the
Artemis note and ask what evidence would establish the actual temperature.
The local search displays evidence directly, so the audience makes that
judgment. See [troubleshooting](troubleshooting.md) after the session.
