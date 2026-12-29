# How a PDF becomes searchable

[Learning guide](README.md) · [Part 1](../tutorial.md) · [Part 2](../tutorial-build.md)

A PDF viewer shows you the shape of a page. A search program needs words it
can compare and a way to tell you where those words came from. This project
keeps both, so a reader can always go back to the original.

## Two ways in

**A reviewed note** is a short explanation written by a person. Open the
[Artemis I note](../../knowledge/artemis-i.md). The part between the two
`---` lines is a header written in **YAML**, a format for naming values.
Information about a document is called *metadata*.

- `tags` gives the search extra ways to find this note.
- `pdf` names the source file. `pages` lists the places to check.
- `resource` points to the edition the reviewer used.

Below the header is the text that readers and models can use as evidence.
The app follows the [list of reviewed notes](../../knowledge/index.md)
whenever it starts an ordinary search. That's why a fresh copy works
before you download a single PDF.

**A page excerpt** comes from the text of an original document. It can
supply a detail a note left out. To make excerpts available, the program
first needs to prepare the files. This step is called **ingestion**.

The default index lets SQLite match words. [The PDF lab](lab.md#6-build-a-persistent-pdf-index)
adds a second table with vectors for short passages. Both start with the
same page records, so you can compare searches without switching documents.

## Follow three pages through ingestion

Imagine a three-page PDF. The first page says *Moon*, the second is
blank and the third says *Mars*. Which page will a search for *Mars* cite?

```mermaid
flowchart LR
    accTitle: Indexing a three-page example
    accDescr: Pages 1 and 3 keep their numbers in the index. Blank page 2 produces no record.
    A["Page 1 · Moon"] --> B["Index Moon on page 1"]
    C["Page 2 · Blank"] -.-> D["Skip empty text"]
    E["Page 3 · Mars"] --> F["Index Mars on page 3"]
```

The answer is **page 3**, even though the index has just two records.

A **database** stores records that programs can look up. Here, SQLite
keeps the database in one file, `data/.nasa-pages.sqlite3`. The initial dot
can hide it from a regular folder listing.

1. [The downloader](../../fetch_nasa_data.py) compares each NASA file with
   a recorded fingerprint called a checksum. This catches a changed edition
   whose page numbers may differ.
2. [The indexer](../../common/pdf_index.py) uses a Python package called
   `pypdf` to extract text. It counts every page from the cover, starting
   at 1. It joins words split by a line-ending hyphen and tidies whitespace.
3. Every nonempty page gets a record with a filename, page number and text.
   SQLite's **full-text index** helps it find pages containing a word.
   Think of the index at the back of a book, with a list of pages for
   each term.
4. The program publishes the new file after the build succeeds. It checks
   the PDFs again when searching so a stale index can't silently cite an
   older edition.

## See the records for yourself

After [setup](terminal.md#set-up-once-then-start-the-app), run this in the
project root. The first command downloads missing NASA editions. Keep your
own PDFs in a different folder.

```sh
make verify-sources
.venv/bin/python - <<'PY'
import sqlite3

db = sqlite3.connect("file:data/.nasa-pages.sqlite3?mode=ro", uri=True)
rows = db.execute("SELECT number FROM pages WHERE filename = ? ORDER BY number",
                  ("clps_press_kit.pdf",))
print([row[0] for row in rows][:5])
db.close()
PY
```

The quoted instruction is **SQL**, a language for asking a database
questions. It asks for page numbers from one file in numerical order.
`mode=ro` opens the index for reading. Python prints only the first five.

Expect `[1, 3, 4, 5, 6]`. Open the [CLPS press kit](https://www.nasa.gov/wp-content/uploads/2024/01/np-2023-12-016-jsc-clps-im-press-kit-web-508.pdf#page=2)
at physical page 2. The blank explains why 353 of the 354 NASA pages are
searchable.

## When the page looks right but the words are missing

Try selecting a line with your mouse. A scan may contain only an image.
Optical character recognition (OCR) can create a text layer on a copy.
Even selectable text can come out in the wrong order in a table. Check
the original layout before attributing a number to a particular row.

**Next** · [Watch search choose between the note and the PDF](retrieval.md)
