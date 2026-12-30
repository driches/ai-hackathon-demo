# How do you know an answer got better?

[Learning guide](README.md) · [Part 1](../tutorial.md) · [Part 2](../tutorial-build.md)

A search result cites the right page. Can the model see the sentence it
needs? Try three versions of one question, then see how a test can catch a
different problem when an answer is missing.

## Score the evidence before judging the writing

Our reader wants the weight of one Artemis I CubeSat. Decide what counts
as a success before running the search. Here we'll look for the excerpt
from [press kit page 20](https://www.nasa.gov/wp-content/uploads/static/artemis-i-press-kit/img/Artemis%20I_Press%20Kit.pdf#page=20)
that includes **25 pounds**.

From the project root after [setup](../../README.md#setup), run `make verify-sources`
if you haven't already. It downloads missing PDFs, checks the editions,
builds the search index and runs [two source tests](../../tests/verify_sources.py).
They compare extracted text with the originals and check selected searches.
Read the page yourself to check the meaning of a claim.

```sh
.venv/bin/python main.py "How much do CubeSats weigh?"
.venv/bin/python main.py "How heavy were the CubeSats?"
.venv/bin/python main.py "How heavy were the small satellites?"
```

For each question, check the first result, then all returned passages.
With the three NASA PDFs, expect these results.

| Wording | First result contains the excerpt | Anywhere in the top four |
| --- | --- | --- |
| CubeSats weigh | Yes | Yes |
| Heavy CubeSats | No | Yes |
| Heavy small satellites | No | No |

That's **1 out of 3** for the first result and **2 out of 3** for the top
four. The last search can return the [cost note](../../knowledge/artemis-cost.md).
It cites page 20, but its text leaves out the weight. The model sees only
the selected passages.

```mermaid
flowchart TD
    accTitle: Score the three searches for the CubeSat weight
    accDescr: One question finds the weight first. Another finds it later in the top four. The third misses it, even though a note cites the page.
    A["3 questions"] -->|Weight in first result| B["1 hit"]
    A -->|Missing from first result| C["Check later results"]
    C -->|Weight found| D["1 more hit"]
    C -->|Weight absent| E["1 miss"]
```

The last question also leaves the satellite type unclear. Replace *small
satellites* with *small CubeSats*. Page 20 should move to first place.
For a fair comparison after changing the search code, rerun the original
questions on the same files. Three phrasings of one fact tell you little
about other topics.

## Test the decision to leave a question unanswered

**Abstention** means declining to answer when the evidence is insufficient.
The library handbook mentions telescopes but gives no deposit amount.
Run this offline test from the folder containing `main.py` after
[setup](../../README.md#setup). You can skip the NASA downloads.

```sh
.venv/bin/python -m pytest -q tests/test_loan_desk.py::test_related_passages_can_leave_a_question_unanswered
```

**pytest** runs Python tests. The name after `::` picks one test. Expect
`1 passed`. Open [the test](../../tests/test_loan_desk.py) and find
`assert result == "Insufficient evidence."`. An **assertion** is a condition
the test requires to be true. If it fails, compare the actual and expected
text in the output.

A **mock** supplies a simulated model reply here. Passing confirms how the
program handles that reply. To try the same deposit question with a real
model, see [Part 2's optional Ollama run](../tutorial-build.md#6-put-the-pieces-together).
The separate [NASA provider tests](../../tests/README.md#verify-live-answers)
use different questions. OpenAI runs incur charges.

## Check future changes

`make check` runs the offline suite. [GitHub Actions](../../.github/workflows/ci.yml)
repeats it when someone proposes changes to the main branch. This automatic
checking is called **continuous integration**, or CI.

**Next** · [Docker and the missing PDFs](docker.md)
