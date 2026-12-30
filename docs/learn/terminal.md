# Ask your first question in a terminal

[Learning guide](README.md) · [Part 1](../tutorial.md) · [Part 2](../tutorial-build.md)

Let's find out how many small satellites called CubeSats NASA planned to
deploy on Artemis I. You can do this with the notes in this project. You
won't need an AI account, a model or the original PDFs.

## Where do I type?

[On Windows, use the separate setup page](windows.md).

Open the **Terminal** app on macOS or Linux. Inside that window, a program
called the **shell** waits for instructions. The little bit of text next to
the cursor is a **prompt**. It tells you who's listening.

```mermaid
sequenceDiagram
    accTitle: Who receives what you type?
    accDescr: The shell starts the app. Ask a question at the app prompt, then type quit to return to the shell.
    participant You
    participant T as Terminal
    T-->>You: Shell prompt
    You->>T: make run
    T-->>You: App prompt · Ask >
    You->>T: How many CubeSats?
    T-->>You: Matches, then Ask >
    You->>T: quit
    T-->>You: Shell prompt
```

| Where you are | What belongs there |
| --- | --- |
| Shell prompt, often ending in `%` or `$` | A command like `make run`. Copy the command alone. |
| `Ask >` in the same window | A question for the NASA app. Type `quit` to return to the shell. |
| A text editor showing a file like `desk.py` | Code you want to save and run later. You'll use this in Part 2. |

At the shell prompt, type each command below and press Return. You can also
paste a whole block of commands. The text the computer prints is **output**.

## Get the project onto your computer

First check for the three tools you'll use.

```sh
git --version
make --version
uv --version
```

Each should print a version number. If you see `command not found`, install
the missing tool using [Git downloads](https://git-scm.com/downloads) or the
[Make and uv setup instructions](../../README.md#setup), then reopen
the terminal.

A **repository** is the project's files and their history. If you already
have a copy, skip the download and open a terminal in that folder.
Otherwise, use Git to download a copy into a new folder. The second
command, `cd`, changes the folder your shell is working in.

```sh
git clone https://github.com/driches/ai-hackathon-demo.git
cd ai-hackathon-demo
```

## Check your location

```sh
pwd
ls Makefile main.py knowledge/index.md
```

`pwd` prints your current folder's full address, called its **path**.
`ls` checks for three files. If all three names appear, you're at the
**project root**. Start the tutorial commands here.

If you see `No such file or directory`, run `ls` alone to see what's nearby.
Use `cd` followed by a folder name to enter it, or `cd ..` to go up one level.
Use quotes around a name with spaces, as in `cd "Hackathon Demo"`. Repeat
the check before continuing.

## Set up once, then start the app

If you jumped here, [get the project](#get-the-project-onto-your-computer)
and [check your folder](#check-your-location) before running Make.

```sh
make setup
```

Make looks up `setup` in the project's [Makefile](../../Makefile). It runs
[a short script](../../setup.sh) that asks uv to install the packages this
project uses. This first step needs internet access. The packages live in
`.venv`, a **virtual environment** with its own Python interpreter, the
program that runs Python code. Look for `Ready.` before moving on.

```sh
make run
```

When you see `Ask >`, type **How many CubeSats?** and press Return. Look
for [Artemis I mission objectives](../../knowledge/artemis-i.md) and the
plan to deploy **10 CubeSats**. Type `quit` and press Return.

## Try the same question in one command

Run this in the project folder after [setup](../../README.md#setup).
If you see `Ask >`, type `quit` first.

```sh
.venv/bin/python main.py "How many CubeSats?"
```

Read it from left to right. Start the project's Python, run
[main.py](../../main.py) and pass the quoted question as one input. This
time you should get the same note and land back at the shell prompt.
If you're stuck, [match your error to a fix](../troubleshooting.md#setup).

**Next** · [Read the Python behind a search](python.md)
