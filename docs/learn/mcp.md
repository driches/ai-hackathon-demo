# How two programs share notes with MCP

[Learning guide](README.md) · [Part 1](../tutorial.md) · [Part 2](../tutorial-build.md)

**How can another program read just the first three lines of the Artemis I
note?** The NASA app offers a tool called `read_file`. Give it a filename
and a line limit, and it returns the text plus a signal that more remains.

The **Model Context Protocol (MCP)** defines how programs discover tools,
request an operation and receive its result. A **client** makes the request.
A **server** provides the tools. You can run both programs in two terminal
windows on one computer.

Docker controls where the app runs. MCP controls how programs communicate.
Ordinary document search works independently of both.

## Start the server

After [Python setup](../../README.md#setup), open two terminal windows or
tabs on the same computer. In **both**, run `ls main.py Makefile` to
[check the project folder](terminal.md#check-your-location). You should
see both filenames. You can skip Docker, PDFs and model downloads.

In **terminal A**, run the following command.

```sh
make mcp-http
```

Leave it running. It's normal for the terminal to wait without showing a
new prompt. The [server](../../mcp_filesystem.py) takes a **snapshot**
of the public Markdown files in `knowledge/`. It keeps a copy in memory
and waits for requests. Restart it to pick up later edits.

```mermaid
sequenceDiagram
    accTitle: One local MCP tool call
    accDescr: The client in terminal B requests three lines. The server in terminal A reads its snapshot and returns the lines with a truncation flag.
    participant B as Client in B
    participant A as Server in A
    B->>A: read_file<br/>file_path = artemis-i.md<br/>max_lines = 3
    Note over A: Read the snapshot
    A-->>B: Three lines<br/>truncated = true
```

The default address is `http://127.0.0.1:8000/mcp`.

| Part | What it tells the client |
| --- | --- |
| `http` | How to exchange requests and replies |
| `127.0.0.1` | Stay on this computer |
| `8000` | Which numbered connection point, or **port**, to contact |
| `/mcp` | Where this server accepts tool requests |

There is no sign-in step. Keep the server local and serve only public files.
If the port is busy, [change it in both terminals](../integrations.md#use-a-different-port).

## Ask for three lines

With the [server running in terminal A](#start-the-server), run the client
in **terminal B**.

```sh
.venv/bin/python main.py --mcp read_file '{"file_path":"artemis-i.md","max_lines":3}'
```

The text in single quotes is **JSON**, a format that pairs names with values.
The outer quotes keep it together as one command-line argument.
`file_path` starts inside the shared folder. `max_lines` is a number.

Look for the title *Artemis I mission objectives* and `"truncated": true`.
The server stopped after three lines. Run the command again with
`'{"file_path":"artemis-i.md"}'` to read the full short note.

[The command-line program](../../main.py) sends `--mcp` requests directly to
[the client](../../common/mcp_client.py), prints the reply and exits. The
model never receives this result. The snapshot also keeps PDF files,
private settings and files outside the shared folder out of reach.

## Predict a search result

The Artemis note mentions CubeSats. Will this tool find it? Keep the
[server running](#start-the-server) and try this in **terminal B**.

```sh
.venv/bin/python main.py --mcp search_files '{"directory":".","pattern":"CubeSats"}'
```

**Expect an empty list.** This tool searches filenames. Change the pattern
to `artemis` to find two notes. To search the words inside them, use
`.venv/bin/python main.py "How many CubeSats?"` instead.

Press **Ctrl+C** in terminal A to stop the server. Look for
`MCP server stopped.` and the return of the shell prompt. The
[tool reference](../integrations.md#model-context-protocol) covers the other
two tools and a second way to communicate, called **stdio**, where a client
starts the server and exchanges messages through pipes without a network port.

[Next · Build your own document Q&A app](../tutorial-build.md)
