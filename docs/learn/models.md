# What does a language model see?

[Learning guide](README.md) · [Part 1](../tutorial.md) · [Part 2](../tutorial-build.md)

![A highlighted passage becomes short pieces of text on a computer screen.](../art/model.jpg)

Suppose the library handbook says **“The telescope loan period is fourteen
days.”** A search can hand you that line. A language model can turn it into
“You can borrow the telescope for two weeks.” Where did *two weeks* come from?

## From pieces of text to a sentence

A **large language model**, or **LLM**, is a program trained on examples of
language. During training it adjusts numbers inside the model, called
*weights*, to learn patterns. One useful pattern is that *fourteen days*
and *two weeks* can express the same duration.

To write a reply, the model breaks the input into **tokens**. A token can
represent a word, part of a word, punctuation or whitespace. The model
estimates which tokens could come next, chooses one, then repeats with
that token included. This use of a trained model is called **inference**.

Fluent writing can hide a mistake. If a nearby rule mentions a seven-day
camera loan, the model might write “one week” for the telescope. A confident
tone tells you little about which rule it used.

## Give the model a specific source

**Retrieval-augmented generation** (RAG) combines search with writing.
The app looks up passages for each new question and provides those passages
as part of the model's input, or **prompt**. In this project, updating an
index changes what the search can supply. The model's weights stay the same.

Here is a simplified version of the exchange in the
[library app](../../examples/loan_desk.py).

> **Instruction** · Use the numbered evidence. If it doesn't support an
> answer, say so.
>
> **Question** · What is the telescope loan period?
>
> **Source 1** · The telescope loan period is fourteen days.
>
> **Source 2** · The camera loan period is seven days.

When you enable the library app's Ollama option, the request has two
messages. The source numbers belong to this question. The app keeps the
original line numbers so it can print a citation later.

```mermaid
flowchart TD
    accTitle: What the library app sends to Ollama for this question
    accDescr: Instructions form one message. The question and two numbered passages form another. Ollama receives both messages.
    I["Instructions"] --> S["System message"]
    Q["Question"] --> U["User message"]
    E["Sources 1 and 2"] --> U
    S --> O["Local Ollama model"]
    U --> O
```

The app asks for a statement, the number of the source and a supporting
quote. It can use the number to find the original line even if the model
never saw the filename.

The **context window** is the amount of text, measured in tokens, that a
model can handle at once. Selecting a few relevant passages keeps the input
small. It also creates a failure mode. If the needed fact didn't make the
list, the model has no document evidence for it.

## Choose where a request goes

An **API** is a way for one program to ask another program to do work.
The service receiving a model request is called a **provider**.

| Your choice in the NASA app | Where the question goes |
| --- | --- |
| Plain `make run` | The program searches on your machine and prints the evidence. |
| [Ollama](../README.md#ollama) | The app sends matching text and the question to a local server running your chosen model. |
| [OpenAI](../README.md#openai) | The app sends the question and selected evidence to OpenAI. An API key identifies the account and requests may incur charges. |

The NASA app never switches from Ollama to OpenAI after a failure. In either
generation mode, the selected text could include your own PDF excerpts.
Check what you are authorised to share. Leave out `--provider` and `--ai`
to inspect the results first.

## Try a question that should go unanswered

After [setup](../../README.md#setup), open a terminal in the folder with
`main.py` and run this local search.

```sh
.venv/bin/python examples/loan_desk.py examples/loans.txt "What is the telescope deposit?"
```

You'll see passages about telescopes. Can you distinguish a zero-dollar
deposit from a deposit the handbook doesn't mention? Only the second
conclusion follows from reading the [whole handbook](../../examples/loans.txt).
The model sees only two passages. A careful reply is “The retrieved passages
don't specify a deposit.” Declining to give a figure here is called
**abstention**.

**Next** · [How the app requests and checks an answer](workflow.md)
