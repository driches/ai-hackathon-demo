# How the app directs a model

[Learning guide](README.md) · [Part 1](../tutorial.md) · [Part 2](../tutorial-build.md)

When you ask one question, several small programs cooperate. The easiest
way to understand their jobs is to follow the information they pass along.
Start with the [language model primer](models.md) if the words *model* or
*prompt* are new.

```mermaid
flowchart TD
    accTitle: What happens after the local search?
    accDescr: Local mode prints results. In AI mode, empty results skip the model. Otherwise generate requests a draft and verify checks it.
    S["Search locally"] -->|Local mode| L["Show results or no matches"]
    S -->|AI mode| Q{"Any sources?"}
    Q -->|No| N["no_evidence"]
    Q -->|Yes| G["generate"]
    G -->|Parsed draft| V["verify"]
```

## Who decides what runs next?

In [main.py](../../main.py), the program reads your command and finds
evidence. You decide whether to request a generated briefing. If you do,
the program runs a **workflow**, a set of steps with rules about their order.

[LangGraph](../../common/answers.py) represents these steps as a graph.
A **node** does one job. An **edge** says which job follows. A **conditional
edge** chooses a path based on a value, like a yes-or-no question.

Open `build_session()` in that file and look for `add_node`. The names you
see there correspond to three jobs.

1. **no_evidence** runs when search returned an empty list. The workflow
   can stop here without requesting any text from a model.
2. **generate** runs when search returned at least one passage. It sends
   a request and adds a draft to the shared record.
3. **verify** checks a successful draft and builds the text you see.

That shared record is called **state**. Here it is a Python dictionary,
which pairs names with values. It starts with `question` and `sources`.
The longer path adds `draft`, then `answer`. Each new question starts
with a fresh record. “What did it weigh?” fails to identify the subject
even if your last question mentioned CubeSats.

## Who talks to the provider?

**LangChain** supplies an *adapter*, code that translates the app's
request into the format a particular provider accepts. The app passes
separate instructions and a message containing the question and numbered
passages. It treats document text as evidence, even if a passage contains
what looks like a command.

The [library example](../../examples/loan_desk.py) has a single provider.
Look inside `generate()` for `httpx.post`. It sends the request directly.
Compare it with `_model()` in the NASA app, where both provider adapters
are asked to produce the same kind of response.

## Who checks the shape of the reply?

**JSON** represents data as text. Curly braces group named values and
square brackets hold a list. Here is a sample draft in the NASA app's format.

```json
{
  "points": [
    {
      "statement": "NASA planned to deploy ten CubeSats.",
      "source_id": 1,
      "quote": "deploy 10 CubeSats"
    }
  ]
}
```

A **schema** describes the fields and types a program expects.
**Pydantic** checks the reply against the `Answer` and `Point` schemas
in [answers.py](../../common/answers.py). Then `render()` checks the
content against the current list of sources.

## Make one thing go wrong

After [setup](../../README.md#setup), run this from the folder with `main.py`.
No model is involved.

```sh
.venv/bin/python - <<'PY'
from pydantic import ValidationError
from common.answers import Point

for value in ("1", 1, 9):
    try:
        point = Point(statement="Ten planned.", source_id=value, quote="deploy 10 CubeSats")
        print(repr(value), "passed the type check")
    except ValidationError:
        print(repr(value), "failed the type check")
PY
```

The quoted `"1"` is text, so it fails. Both integers pass. If there were
only two sources, 9 would fail at the next step. Type, source location
and factual support are three separate questions.

**Next** · [Check a claim and follow its citation](citations.md)
