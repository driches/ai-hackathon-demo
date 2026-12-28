# A five-minute NASA Q&A demo

**Audience question** — How can we tell which parts of an AI briefing the
documents support?

Use one terminal in the [project root](../README.md) and a PDF viewer. The
walkthrough uses public material. The local search and Ollama steps need no
OpenAI account.

## Rehearse before presenting

```sh
make setup
make check
make verify-sources
```

Expect 87 offline tests, 353 indexed pages and two source tests to pass on
the December revision. Open `data/artemis_i_press_kit.pdf` to physical page 20.
Keep it open in case the venue has no internet.

For the generated briefing, [configure Ollama](README.md#ollama) and run
`make test-ollama` to load the model and check the Artemis objectives, CLPS,
technical risk and the unsupported temperature question.
If you choose [OpenAI](README.md#openai), `make test-live` runs the same four
questions and incurs API charges. The [test guide](../tests/README.md) covers
the combined rehearsal. Close any editor displaying your credentials.

## Minute 1 — Start with a question

```sh
.venv/bin/python main.py "What were the planned objectives of Artemis I?"
```

Ask the audience to identify the three objectives. Look for the heat shield,
operations from countdown through recovery, and retrieving Orion after
splashdown. Point to **PDF pages 3, 10 and 11**. Explain that the text is a
[reviewed summary](../knowledge/artemis-i.md) that anyone can inspect.

## Minute 2 — Check a number against the original

```sh
.venv/bin/python main.py --pdf "How much do CubeSats weigh?"
```

Show the words **about 25 pounds (11 kilograms) each** in the excerpt and on
physical page 20 of the Artemis press kit. Ask whether that number applies to
all CubeSats. The document describes the ones selected for this mission.
`--pdf` searches extracted page text directly.

For a follow-up, run `.venv/bin/python main.py "How many CubeSats?"` and
check the planned deployment of **10** against Artemis I page 11.

## Minute 3 — Generate a briefing

Use the same shell for the last three steps. The temporary directory keeps
the evidence limited to the public notes. Leave `PROVIDER=ollama` for a local
demo. Changing it to `openai` makes the next two requests billable.

```sh
NOTES_ONLY="$(mktemp -d)"
PROVIDER=ollama
.venv/bin/python main.py --provider "$PROVIDER" --data-dir "$NOTES_ONLY" "What does NASA buy under CLPS?"
```

Look for **lunar delivery services** and a numbered reference to
`clps_press_kit.pdf`, pages 4, 7 and 9. Compare it with the
[CLPS note](../knowledge/clps.md). LangChain selects the model. LangGraph
checks each point's source ID and supporting phrase before the CLI prints it.
Ask a volunteer to check that the wording actually follows from the source.

## Minute 4 — Ask for a fact the sources lack

```sh
.venv/bin/python main.py --provider "$PROVIDER" --data-dir "$NOTES_ONLY" "What was the exact, measured peak temperature on the actual Artemis I flight?"
```

The expected response is **I couldn't find enough evidence in these documents
to answer that.** The press kit anticipates temperatures up to 5,000 °F.
A measured result would need a post-flight report. If the model offers a
number, flag it as unsupported and show the original note. A phrase match
alone cannot prove a claim.

## Minute 5 — Let the audience try

```sh
rmdir "$NOTES_ONLY"
.venv/bin/python main.py
```

Try **How does NASA manage technical risk?** Look for risk-informed decision
making and continuous risk management on handbook pages 149, 152 and 153.
Invite another question from the [ten topics](README.md#browse-the-ten-reviewed-notes).
Type `quit` to close the session.

## If time, Wi-Fi or the model runs out

With setup complete, this version works offline even without the PDFs.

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
