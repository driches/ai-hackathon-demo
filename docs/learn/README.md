# How AI Agents Use Tools and Find Answers

An agent searches for a file and finds two matches. Should it open the
first one or ask you to choose? You'll write that decision in Python,
then see how a language model uses evidence to answer a question.

## Project setup

You can read along without installing anything. To try the code, open the
[GitHub repository](https://github.com/driches/ai-hackathon-demo) and
follow the instructions for **[macOS or Linux](../../README.md#setup)**
or **[Windows](windows.md)**. The first search needs no AI account or API key.

## What you'll learn

- **[Give an agent tools](lab.md#2-let-a-small-agent-choose-its-next-action).**
  Write a rule that tells it when to open a note and when to ask for a
  more specific filename.
- **[Find evidence](../tutorial.md).** Search NASA mission notes and PDFs.
  See why changing one word can move the best passage down the list.
- **[Check an AI answer](citations.md).** Learn how a language model uses
  selected passages and why a real quote can accompany a false claim.
- **[Build and test your own app](../tutorial-build.md).** Search a library
  handbook and use a test to get the right lending rule to appear first.

![An open book becomes the lunar surface beneath an orbiting CubeSat.](../art/orbit.jpg)

## Try a question on paper

NASA's Artemis I press kit describes small satellites called CubeSats.
**How many did NASA plan to deploy?** You have two pieces of evidence.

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

- **I want to try agents and RAG.** [Run the Python lab](lab.md) to call
  tools, compare search methods and generate a cited answer.
- **I've never run code.** [Open a terminal and ask your first question](terminal.md).
  Learn which commands to type and what a successful run looks like.
- **I want to understand AI first.** [See what a language model receives](models.md).
  Follow a short example with no downloads.
- **I'm ready to experiment.** [Search the mission documents](../tutorial.md), then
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

Search the [web edition](https://learn.douglasriches.com/ai-agents-document-tools-tutorial/) for a phrase,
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
