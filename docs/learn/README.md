# A field guide to document Q&A

Learn how a search program and a language model work together to answer
questions about documents. You'll start on paper with NASA's Artemis I
press kit and finish with a working Python app.

## What you'll learn

- **[Find evidence](../tutorial.md).** Search notes about small satellites
  called CubeSats, then search the original PDF for a detail the notes omit.
- **[Check an answer](citations.md).** Follow a citation back to the page
  and decide whether the source supports the whole claim.
- **[Build and test your own app](../tutorial-build.md).** Write Python to
  search a library handbook and cite line numbers. Use a test to fix a
  search that puts the wrong rule first.

You can try the first exercise without installing anything or knowing Python.
The core lessons work without an AI account.
**[Using Windows? Start here.](windows.md)**

![An open book becomes the lunar surface beneath an orbiting CubeSat.](../art/orbit.jpg)

## Try a question on paper

Imagine someone asks, **“How many CubeSats did NASA plan to deploy?”**
You have two pieces of evidence.

> **Mission objectives** · An additional objective was to deploy 10 CubeSats
> from the Orion stage adapter.

> **What's on board** · These CubeSats are not much larger than a shoe box,
> weigh about 25 pounds (11 kilograms) each …

Which passage would you use? What if the question changed to **“Did all of
them deploy successfully?”**

The [first passage](../../knowledge/artemis-i.md) gives a planned count.
The [second passage](https://www.nasa.gov/wp-content/uploads/static/artemis-i-press-kit/img/Artemis%20I_Press%20Kit.pdf#page=20)
describes weight. Neither establishes a flight outcome. You've just practised
**retrieval** (finding relevant material) and **verification** (checking what
it supports). When a language model writes an answer from the selected
material, that extra step is **generation**. Combining search with that
writing step is called **retrieval-augmented generation**, or **RAG**.

## Choose a starting point

- **I want to try agents and RAG.** [Find the fuel gauge](lab.md) with
  Python, MCP and local embeddings.

- **I've never run code.** [Open a terminal and ask your first question](terminal.md).
  Learn which commands to type and what a successful run looks like.
- **I want to understand AI first.** [See what a language model receives](models.md).
  Follow a short example with no downloads.
- **I'm ready to experiment.** [Use the NASA app](../tutorial.md), then
  [build the library app](../tutorial-build.md).

## Explore the systems

Each chapter answers one question. Read in order or open a chapter when a
new term crops up in the tutorials.

### Getting started

1. [The terminal and project files](terminal.md) · Where do I type a command?
2. [Reading Python](python.md) · How do a few lines of code search a handbook?

### From documents to answers

3. [Documents and SQLite](documents.md) · How can a search skip a blank page and still cite the right one?
4. [Retrieval and ranking](retrieval.md) · Why does a tiny wording change move an answer?
5. [Language models and providers](models.md) · What does the AI see, and where does it run?
6. [LangChain, LangGraph and Pydantic](workflow.md) · What controls each step?
7. [Checking a citation](citations.md) · How can a genuine quote support a misleading answer?

### Testing and sharing

8. [Testing the system](testing.md) · How can we tell whether a change helps?
9. [Docker](docker.md) · Why can a container see the notes but miss my PDFs?
10. [Model Context Protocol](mcp.md) · How can another program read a note?

## Keep these nearby

[Command reference](../README.md) · [Troubleshooting](../troubleshooting.md) ·
[Five-minute demo](../demo.md) · [Code reference](../../common/README.md)

Search the [web edition](https://learn.douglasriches.com/nasa/) for a phrase,
command or function name. On a phone, open **Contents** to search.
The search runs in your browser.

For an offline copy, run `make guide` from the repository root with
[uv and Make installed](terminal.md#get-the-project-onto-your-computer).
The first build may download the formatting and diagram tools. Open
`reports/field-guide.html` in a browser. You can read the chapters offline.
Keep the file in place for links to the project's source code. Rebuild
after editing the Markdown. The diagrams are written in **Mermaid**, a
way to describe a drawing with text. For example, `A --> B` draws an
arrow from A to B. GitHub shows the drawing, and `make guide` renders
the same text locally for offline reading.
