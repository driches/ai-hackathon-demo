# Why the first result changes

[Learning guide](README.md) · [Part 1](../tutorial.md) · [Part 2](../tutorial-build.md)

Ask how much the CubeSats *weigh*. Now ask how *heavy* they are. You
expect the same answer. A search program sees two different sets of words.

**Retrieval** finds possible evidence. **Ranking** decides the order you'll
see it in. The distinction matters when a program passes only a few
passages to a model.

## Run the experiment

[Set up the project](../../README.md#setup) and
[build the PDF index](documents.md#see-the-records-for-yourself) once.
Run both questions from the folder containing `main.py`.

```sh
.venv/bin/python main.py "How much do CubeSats weigh?"
.venv/bin/python main.py "How heavy were the CubeSats?"
```

```mermaid
flowchart TB
    accTitle: Two wordings reverse the order of the same two results
    accDescr: With weigh, PDF page 20 comes first. With heavy, the objectives note comes first and page 20 comes second.
    A["CubeSats + weigh"] --> B["1 · PDF page 20"] --> C["2 · Objectives note"]
    D["CubeSats + heavy"] --> E["1 · Objectives note"] --> F["2 · PDF page 20"]
    classDef page fill:#d6ebe5,color:#10293c,stroke:#12646b
    class B,F page
```

Both lists contain the answer. Read the sentence on
[Artemis I page 20](https://www.nasa.gov/wp-content/uploads/static/artemis-i-press-kit/img/Artemis%20I_Press%20Kit.pdf#page=20).
The words *weigh about 25 pounds* explain the difference.

## Reconstruct the decision

First, [the search function](../../common/nasa_search.py) removes common
words like *how*, ignores capitalisation and drops duplicate terms. It
preserves identifiers like `IM-2` because a mission number matters.

| Evidence | Terms shared with the first question | Terms shared with the second |
| --- | --- | --- |
| [Objectives note](../../knowledge/artemis-i.md) | CubeSats | CubeSats |
| Press kit, page 20 | CubeSats, weigh | CubeSats |

The program gives extra weight to title and keyword matches when ranking
notes. Separately, SQLite's search engine, **FTS5**, looks up any of the
remaining terms. It can recognise some word endings, so a search for a
plural can find a singular. It can't generally infer that *heavy* and
*weigh* ask about the same property.

Here the note title contains neither search term. With *weigh*, the page
covers more terms than the note, so it goes first. With *heavy*, they tie
and the reviewed note stays first. [Trace this branch in Python](../tutorial-build.md#work-out-why-page-20-wins).

## How much context should you keep?

A **chunk** is a unit of text a program can retrieve. The NASA index
searches by page, then selects a shorter excerpt around the matching
words. The library example uses one line per chunk.

Keeping only one match would lose the weight for the second question.
Keeping too much can bring in similar but irrelevant numbers. The NASA
app returns up to four pieces of evidence. Those passages become the
model's **context**, the material available to help it answer this turn.

## Would searching by meaning help?

Another design uses a model to turn a passage into a list of numbers called
an **embedding**. A question can be converted the same way. A program can
then look for nearby lists of numbers, or *vectors*. A **vector index**
helps do that search efficiently. Nearby passages can express related ideas
with different words. They can also describe the wrong mission.

The default search uses word matching. [Try the vector lab](lab.md)
to compare both methods on the same reviewed notes. To evaluate a
change, write down the correct passages for several questions first. Check
whether an alternative finds evidence the current method misses, using the
same files and the same questions.

**Try scoring this example.** If success means the answer appears first,
the search succeeds once in two attempts. If success means page 20 appears
anywhere in the top four, it succeeds twice. What would you improve first
for someone who reads only the first result?

**Next** · [What a language model does with those passages](models.md)
