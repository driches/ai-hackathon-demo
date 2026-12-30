# Docker and the missing PDFs

[Learning guide](README.md) · [Part 1](../tutorial.md) · [Part 2](../tutorial-build.md)

**Why can the app find the Artemis I note when it can't find my PDFs?**
You downloaded the documents and built the search index. Then you ran the
app in Docker. The note appeared, but a search with `--pdf` reported
`No PDF index`. Both results make sense once you know where Python is running.

Docker is optional. If `make run` already works, you can explore this page
without installing anything. Docker is useful when you want to give several
people the same Python environment.

## Build once, run many times

Your computer is the **host**. A Docker **image** packages files and the
software needed to run them. A **container** is an instance of that image
with its own view of the filesystem. Two files named `data/report.pdf` on
the host and in the container could have entirely different contents.

The [Dockerfile](../../Dockerfile) tells Docker how to build this image.
It installs Python packages using the versions in `uv.lock`, copies the
scripts and reviewed notes into `/app`, and sets the starting command to
`python main.py`. The [build rules](../../.dockerignore) exclude your
private `.env` file and the contents of `data/`.

```mermaid
flowchart TD
    accTitle: Two ways files reach the container
    accDescr: Docker copies the Markdown notes into the image during the build. The optional read-only mount exposes the data folder at run time.
    N["knowledge/*.md"] -->|Copy at build time| I["/app/knowledge"]
    D["data/"] -.->|Mount read-only| M["/app/data"]
```

[Docker Compose](../../docker-compose.yaml) gives this configuration a name,
`demo`. To start here, [get the code](../../README.md#get-the-code) and
[start Docker with Compose](../integrations.md#docker-compose). In the folder
containing `docker-compose.yaml`, run these commands. Docker installs Python
inside the image, so you can skip the local Python setup.

```sh
docker compose build demo
docker compose run --rm -T demo "How many CubeSats?"
```

The first command builds the image. The second starts a container and
passes your question to Python. Look for *Artemis I mission objectives* and
a reference to `artemis_i_press_kit.pdf`. The filename comes from the
[note's header](../../knowledge/artemis-i.md). The PDF itself can be absent.

`--rm` removes the container when Python exits. The image remains available
for another run. `-T` suits a single question that needs no interactive prompt.

## Make one folder visible

A **mount** lets the container see a folder from your host. If you only
ran the note search above, [download and index the NASA PDFs](../integrations.md#add-pdfs)
first. You can do this entirely in Docker. Once you see `Indexed 353`,
run this search from the same project folder.

```sh
docker compose run --rm -T -v "$PWD/data:/app/data:ro" demo --pdf "How much do CubeSats weigh?"
```

Read the three parts after `-v` from left to right.

| Part | Meaning |
| --- | --- |
| `$PWD/data` | The folder under your current terminal location |
| `/app/data` | Where Python can see that folder inside the container |
| `ro` | Read-only access for this search |

Expect the excerpt from Artemis I page 20. Share the whole folder because
the app checks the index against the PDFs before returning a passage.
If you get a permission error, add `--user "$(id -u):$(id -g)"` before
`demo` to run the search as your host user.

## Where is the model running?

The same distinction matters for [local Ollama](../integrations.md#connect-a-provider).
Inside the container, the address `127.0.0.1` points back to the container
itself. On Docker Desktop, `host.docker.internal` points to your host.
The searches above need no model connection.

## Predict what changes

Suppose you revise a note and rebuild the PDF index on your host. Which
change will the next mounted search see?

**The new index.** Docker reads the mounted files directly. The notes were
copied during the build, so repeat `docker compose build demo` to include
the revised note. Use ordinary search to include notes in the results.

[Next · How two programs share notes with MCP](mcp.md)
