# Read the Python behind a search

[Learning guide](README.md) · [Part 1](../tutorial.md) · [Part 2](../tutorial-build.md)

Why does **What is the telescope loan period?** bring back a rule about
cameras? You'll read a few lines of [the library program](../../examples/loan_desk.py)
and watch the values change as it searches a [five-line handbook](../../examples/loans.txt).

Start in the project root after [setting up Python](../../README.md#setup). Paste
each whole command block into the terminal. The first line tells the shell
to send the following lines to Python. The final `PY` on its own line tells
the shell where to stop. Each block starts fresh and leaves your files alone.

![A camera and telescope from the fictional library handbook.](../art/library.jpg)

## Give values names

```sh
.venv/bin/python - <<'PY'
from pathlib import Path
from examples.loan_desk import read_passages

book = read_passages(Path("examples/loans.txt"))
print(len(book))
print(book[0].text)
print(book[2].citation())
PY
```

You should see these three lines.

```text
4
Every telescope comes with a star chart.
[loans.txt:4]
```

A **function** is a named piece of code you can run with inputs. Writing
parentheses after its name *calls* it. Read the `book =` line from the
inside out.

1. The `import` lines make existing code available here. `Path` comes with
   Python. `read_passages` comes from this project.
2. `"examples/loans.txt"` is a **string**, a value made of text.
   `Path(...)` turns that string into a file location Python can work with.
3. `read_passages(...)` reads the file and returns a **list**, an ordered
   collection. The `=` gives that list the name `book`.
4. `len(book)` counts the items. `print(...)` displays the result.

## Why does item 2 cite line 4?

Python counts positions in a list from zero. `book[2]` selects the third
passage. The handbook's third line is blank, so the third passage came
from physical line four.

```mermaid
flowchart LR
    accTitle: From the handbook to the Python list
    accDescr: The program skips blank line 3. Lines 1, 2, 4 and 5 occupy list positions 0, 1, 2 and 3.
    A["Line 1 · Star chart"] --> B["book[0]"]
    C["Line 2 · Camera loan"] --> D["book[1]"]
    E["Line 3 · Blank"] -.-> F["Skip"]
    G["Line 4 · Telescope loan"] --> H["book[2]"]
    I["Line 5 · Returns"] --> J["book[3]"]
    classDef selected fill:#d6ebe5,color:#10293c,stroke:#12646b
    class G,H selected
```

Each passage keeps three named values together. Find `class Passage` in
[the code](../../examples/loan_desk.py). A **class** describes a kind of
object. Here, `@dataclass(frozen=True)` lets Python build these records for
us and prevents us from accidentally reassigning their fields.

`file: str` and `line: int` are **type hints**. They tell a reader to
expect a filename made of text and a line number that's a whole number.
A dot accesses something belonging to the passage. `book[0].text` reads
a field. `book[2].citation()` calls a function on the passage to format its
source label.

## Watch the program score each line

```sh
.venv/bin/python - <<'PY'
from pathlib import Path
from examples.loan_desk import read_passages, retrieve, terms

book = read_passages(Path("examples/loans.txt"))
question = "What is the telescope loan period?"
wanted = terms(question)
for passage in book:
    shared = wanted & terms(passage.text)
    print(passage.line, sorted(shared))

hits = retrieve(question, book)
print([p.line for p in hits])
PY
```

`terms` converts text into a **set** of distinct words and drops common
ones like *the*. The `for` loop visits each passage in order. Indentation
groups the two lines that repeat. The `&` keeps words shared by both sets.
`sorted` puts those words in a predictable order for display.

```text
1 ['telescope']
2 ['loan', 'period']
4 ['loan', 'period', 'telescope']
5 []
[4, 2]
```

`retrieve` keeps up to two matches with the most shared words.
`[p.line for p in hits]` is a **list comprehension**. Read it as “collect
the line number of each hit”. The telescope rule scores three. The camera
rule scores two because it also mentions a loan period.

**Try it.** Replace *telescope* with *camera* in the question and run the
second block again. Predict the final list before looking. You should see
`[2, 4]`. The scores changed while the original line numbers stayed fixed.

**Next** · [How documents become searchable evidence](documents.md)
