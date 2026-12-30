"""Opt-in rehearsal. Each chapter starts at the checked-out commit, even on a PR merge."""

import hashlib
import json
import os
import re
import shlex
import signal
import socket
import subprocess
import sys
import time
from contextlib import contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory

import pytest
from sample_pdf import write_pages
from walkthrough_ollama import embedding_server

ROOT = Path(__file__).resolve().parents[1]
EXERCISES = "https://learn.douglasriches.com/ai-agents-document-tools-tutorial/exercises.json"
PY = ".venv/bin/python"
UV = "uv run --locked python"
COUNT = '"How many CubeSats?"'
WEIGHT = '"How much do CubeSats weigh?"'
HEAVY = '"How heavy were the CubeSats?"'
OBJECTIVES = '"What were the planned objectives of Artemis I?"'
CLONE = "git clone https://github.com/driches/ai-hackathon-demo.git\ncd ai-hackathon-demo"


def run(cwd, env, command, *, stdin="", status=0, timeout=120):
    # Only test-owned command lines. Never pass a Markdown block to a shell.
    result = subprocess.run(
        shlex.split(command),
        cwd=cwd,
        check=False,
        env=env,
        text=True,
        input=stdin,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        timeout=timeout,
    )
    assert result.returncode == status, f"{command} in {cwd}\n{result.stdout[-3000:]}"
    return result.stdout.strip()


def fresh_clone(source, folder):
    """Fetch local HEAD, not the default branch or the developer's working tree."""
    repo = folder / "ai-hackathon-demo"
    head = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=source)
    subprocess.run(
        ["git", "clone", "--quiet", "--no-local", "--depth=1", "--no-tags", source, repo],
        check=True,
        timeout=60,
    )
    assert subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=repo) == head
    for item in (".env", ".venv", "data", "reports"):
        assert not (repo / item).exists(), f"Unexpected {item} in a fresh checkout"
    return repo


class Lesson:
    def __init__(self, folder, source, exercises):
        self.root = fresh_clone(ROOT, folder)
        self.exercises = exercises
        self.text = (
            exercises[source]
            if source in exercises
            else (self.root / source).read_text(encoding="utf-8")
        )
        # Share the package cache and interpreter, never an existing environment,
        # model settings, shell variables, generated files or credentials.
        path = os.environ["PATH"].split(os.pathsep)
        self.env = {
            "HOME": str(folder),
            "TMPDIR": str(folder),
            "PATH": os.pathsep.join(p for p in path if Path(p) != Path(sys.executable).parent),
            "UV_CACHE_DIR": subprocess.check_output(["uv", "cache", "dir"], text=True).strip(),
            "UV_PYTHON": str(Path(sys.executable).resolve()),
            "UV_NO_PROGRESS": "1",
            "LANG": "en_US.UTF-8",
        }

    def run(self, command, **kwargs):
        return run(self.root, self.env, command, **kwargs)

    def printed(self, command, **kwargs):
        assert any(command in b.splitlines() for b in self.blocks("sh")), command
        return self.run(command, **kwargs)

    def blocks(self, language):
        return re.findall(rf"^```{language}\n(.*?)\n```$", self.text, re.MULTILINE | re.DOTALL)

    def example(self, marker, *, prefix=PY):
        # Run the actual Python exercise, including imports, in the new environment.
        (block,) = (b for b in self.blocks("sh") if marker in b)
        before, sep, body = block.partition(f"{prefix} - <<'PY'\n")
        assert sep and before in ("", "make verify-sources\n") and body.endswith("\nPY")
        return body.removesuffix("PY")


def welcome(r):
    r.run("make guide")
    guide = (r.root / "reports/field-guide.html").read_text(encoding="utf-8")
    chapters = re.findall(r'<article id="([^"]+)"', guide)
    assert sorted(chapters) == sorted(CHAPTERS), "Every chapter needs one exercise"


def setup(r):
    assert CLONE in r.blocks("sh")
    r.printed("uv sync --locked")
    reply = r.printed(f"{UV} main.py {OBJECTIVES}")
    assert "heat shield" in reply and "PDF pages 3, 10, 11" in reply


def terminal(r):
    assert CLONE in r.blocks("sh")
    r.printed("ls Makefile main.py knowledge/index.md")
    assert "Ready." in r.printed("make setup")
    session = r.printed("make run", stdin="How many CubeSats?\nquit\n")
    one = r.printed(f"{PY} main.py {COUNT}")
    assert "10 CubeSats" in one and one in session


def python_lesson(r):
    first, second = r.blocks("text")
    assert r.run(PY + " -", stdin=r.example("print(len(book))")) == first
    score = r.example("wanted = terms")
    assert r.run(PY + " -", stdin=score) == second
    assert r.run(PY + " -", stdin=score.replace("telescope", "camera")).endswith("[2, 4]")


def workflow(r):
    reply = r.run(PY + " -", stdin=r.example("ValidationError"))
    assert reply.splitlines() == [
        "'1' failed the type check",
        "1 passed the type check",
        "9 passed the type check",
    ]


def models(r):
    reply = r.printed(
        f'{PY} examples/loan_desk.py examples/loans.txt "What is the telescope deposit?"'
    )
    assert "loans.txt:1" in reply and "loans.txt:4" in reply and "deposit" not in reply


def sample(r):
    # No reserved filenames or changed pins. Reproduce the page and wording
    # contrasts without depending on a remote PDF host for every pull request.
    data = r.root / "data"
    data.mkdir()
    lines = ["Practice text."] * 20
    lines[1] = ""
    lines[4] = "Small satellites are in orbit."
    lines[19] = "Small CubeSats weigh about 25 pounds each."
    write_pages(data / "sample.pdf", lines)
    assert "Indexed 19 of 20" in r.run("make ingest")


def documents(r):
    assert r.blocks("sh")[0].startswith("make verify-sources\n")
    sample(r)
    query = r.example("sqlite3.connect").replace("clps_press_kit.pdf", "sample.pdf")
    assert r.run(PY + " -", stdin=query) == "[1, 3, 4, 5, 6]"


def retrieval(r, prerequisite="documents.md#see-the-records-for-yourself"):
    assert prerequisite in r.text.partition(f"{PY} main.py {WEIGHT}")[0]
    sample(r)
    first = r.printed(f"{PY} main.py {WEIGHT}")
    second = r.printed(f"{PY} main.py {HEAVY}")
    note = "Artemis I mission objectives"
    assert first.index("25 pounds") < first.index(note)
    assert second.index(note) < second.index("25 pounds")
    assert "PDF page 20" in first and "PDF page 20" in second


def scoring(r):
    retrieval(r, "make verify-sources")
    assert "25 pounds" not in r.printed(f'{PY} main.py "How heavy were the small satellites?"')
    test = "tests/test_loan_desk.py::test_related_passages_can_leave_a_question_unanswered"
    assert "1 passed" in r.printed(f"{PY} -m pytest -q {test}")


def citations(r):
    assert "retrieval.md#run-the-experiment" in r.text
    sample(r)
    r.text = r.exercises["docs/tutorial-build.md"]
    output = r.run(PY + " -", stdin=r.example("for number in (1, 2)"))
    assert output.count("Could not verify supporting text.") == 2
    assert "1 The kit describes" in output and "2 The kit describes" in output


def use(r):
    assert f"make verify-sources\n{PY} main.py {WEIGHT}" in r.text
    output = r.run(PY + " -", stdin=r.example("deploy 99 CubeSats"))
    assert "Rejected Could not verify supporting text." in output
    assert "NASA successfully deployed ten CubeSats. [1]" in output
    sample(r)
    assert "25 pounds" in r.printed(f"{PY} main.py --pdf {WEIGHT}")
    assert "1 PDF excerpt sample.pdf (20,)" in r.run(PY + " -", stdin=r.example("terms(question)"))
    collection(r, PY, "mission.pdf")


def collection(r, python, rename=""):
    # Check the documented download and copy first, then use the small local PDF.
    setup = 'make fetch-data\nPDF_DIR="$(mktemp -d)"\ncp data/artemis_i_press_kit.pdf "$PDF_DIR/'
    ingest = f'{python} ingest.py --data-dir "$PDF_DIR"'
    search = f'{python} main.py --pdf --data-dir "$PDF_DIR"'
    assert setup + rename + '"' in r.text.partition(ingest)[0]
    assert f"{ingest}\n{search} {WEIGHT}" in r.text
    folder = r.root.parent / "my PDFs"
    folder.mkdir()
    pdf = folder / (rename or "sample.pdf")
    pdf.write_bytes((r.root / "data/sample.pdf").read_bytes())

    def run_here(command):
        return r.run(command.replace('"$PDF_DIR"', shlex.quote(str(folder))))

    run_here(ingest)
    assert f"{pdf.name} · PDF page 20" in run_here(f"{search} {WEIGHT}")
    if rename:
        missing = f'{search} "IM-1 landing site"'
        assert missing in r.text
        assert "No matching evidence." in run_here(missing)
        assert "Malapert A" in run_here(missing.replace(" --pdf", ""))


def build(r):
    # Type the five code blocks into a new desk.py, then do the taught red/green edit.
    assert """REPO="$PWD"
PYTHON="$REPO/.venv/bin/python"
LAB="$(mktemp -d)"
cp examples/loans.txt "$LAB/"
cd "$LAB"
touch desk.py
pwd
cat -n loans.txt""" in r.blocks("sh")
    assert 'cp "$REPO/examples/loan_desk.py" desk.py' in r.text
    lab = r.root.parent / "practice folder"
    lab.mkdir()
    (lab / "loans.txt").write_bytes((r.root / "examples/loans.txt").read_bytes())
    blocks = re.findall(r"^### [A-E] · .*?^```python\n(.*?)^```", r.text, re.MULTILINE | re.DOTALL)
    assert len(blocks) == 5
    app = lab / "desk.py"
    app.write_text("\n\n".join(blocks))
    py = shlex.quote(str(r.root / PY))
    assert (
        run(lab, r.env, f'{py} desk.py loans.txt "What is the telescope loan period?"')
        == r.blocks("text")[0]
    )
    (test,) = (b for b in r.blocks("sh") if b.startswith("cat > test_desk.py"))
    (lab / "test_desk.py").write_text(test.split("<<'PY'\n")[1].split("\nPY\n")[0])
    check = f"{py} -m pytest -q test_desk.py"
    assert "assert 1 == 4" in run(lab, r.env, check, status=1)
    (fix,) = (b for b in r.blocks("python") if b.startswith("words = ["))
    code = app.read_text()
    match = r'    words = re.findall(r"\w+", text.casefold())'
    assert code.count(match) == 1
    app.write_text(code.replace(match, f"{match}\n    {fix}"))
    assert "1 passed" in run(lab, r.env, check)
    answer = run(lab, r.env, f'{py} desk.py loans.txt "How long can I borrow a telescope?"')
    assert "fourteen days" in answer.splitlines()[0]


def commands(r):
    assert "make setup" in r.printed("make help")
    assert "--provider" in r.printed(UV + " main.py --help")
    assert "Malapert A" in r.printed(f'{UV} main.py "Where was IM-1 intended to land?"')
    assert "1 passed" in r.run(
        f"{PY} -m pytest -q tests/test_fetch.py::test_verified_download_is_reused"
    )
    sample(r)
    collection(r, UV)


def demo(r):
    assert "heat shield" in r.printed(f"{PY} main.py {OBJECTIVES}")
    output = r.printed(
        PY + " main.py", stdin="What does NASA buy under CLPS?\nWhat did RFMG measure?\nquit\n"
    )
    assert "lunar delivery" in output and "gauge propellant" in output


def errors(r):
    r.printed("uv --version")
    r.printed("make setup")
    assert "PDF pages 3, 10, 11" in r.printed(f"{UV} main.py {OBJECTIVES}")


def code(r):
    result = r.run(UV + " -", stdin=r.example("RIDM", prefix=UV))
    assert "PDF pages 149, 152, 153" in result


def checks(r):
    r.printed("make setup")
    assert "UV_OFFLINE=1 make check" in r.blocks("sh")[0]
    r.env["UV_OFFLINE"] = "1"
    assert "passed" in r.run("make check", timeout=240)


def windows(r):
    assert CLONE in r.text
    assert "Ready." in r.printed("make setup")
    assert "passed" in r.printed("make check", timeout=240)
    assert "10 CubeSats" in r.printed(f"{PY} main.py {COUNT}")


def docker(r):
    # Compose builds in a unique project and sees neither host data nor a .venv.
    r.env["COMPOSE_PROJECT_NAME"] = "guide-" + os.urandom(6).hex()
    r.env["DOCKER_HOST"] = subprocess.check_output(
        ["docker", "context", "inspect", "--format", "{{.Endpoints.docker.Host}}"], text=True
    ).strip()
    try:
        r.printed("docker compose build demo", timeout=360)
        assert "10 CubeSats" in r.printed(f"docker compose run --rm -T demo {COUNT}")
    finally:
        r.run("docker compose down --rmi local")


@contextmanager
def server(r):
    assert "make mcp-http" in r.blocks("sh")
    with socket.socket() as reserved:
        reserved.bind(("127.0.0.1", 0))
        port = reserved.getsockname()[1]
    r.env.update(FASTMCP_PORT=str(port), MCP_SERVER_URL=f"http://127.0.0.1:{port}/mcp")
    with subprocess.Popen(
        ["make", "mcp-http"], cwd=r.root, env=r.env, start_new_session=True
    ) as proc:
        try:
            deadline = time.monotonic() + 30
            while time.monotonic() < deadline and proc.poll() is None:
                with socket.socket() as client:
                    if client.connect_ex(("127.0.0.1", port)) == 0:
                        break
                time.sleep(0.1)
            else:
                pytest.fail("The local MCP server did not start")
            yield
        finally:
            if proc.poll() is None:
                os.killpg(proc.pid, signal.SIGINT)
                try:
                    proc.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    os.killpg(proc.pid, signal.SIGKILL)
                    raise


def mcp(r):
    with server(r):
        result = r.printed(
            PY + """ main.py --mcp read_file '{"file_path":"artemis-i.md","max_lines":3}'"""
        )
        assert "Artemis I mission objectives" in result and '"truncated": true' in result
        result = r.printed(
            PY + """ main.py --mcp search_files '{"directory":".","pattern":"CubeSats"}'"""
        )
        assert '"matches": []' in result


def integrations(r):
    with server(r):
        assert "artemis-i.md" in r.printed(UV + " main.py --mcp list_directory")
        assert "artemis-cost.md" in r.printed(
            UV + """ main.py --mcp search_files '{"directory":".","pattern":"artemis"}'"""
        )
        assert '"is_directory": false' in r.printed(
            UV + """ main.py --mcp get_file_info '{"file_path":"index.md"}'"""
        )


def lab(r):
    with server(r):
        for topic, expected in (("im-1", "Narrow"), ("payloads", "RFMG"), ("zzz", "shorter")):
            assert expected in r.printed(f"{UV} main.py --agent {topic}")
        assert "NASA payloads on IM-1" in r.run(
            UV + " -", stdin=r.example("def preview(", prefix=UV)
        )
    with embedding_server() as url:
        r.env["OLLAMA_BASE_URL"] = url
        result = r.printed(
            UV + " main.py --embed ollama --rankings",
            stdin="Which device checks remaining fuel?\nquit\n",
        )
        assert "RFMG" in result.partition("Vector matches")[2]
        r.printed(UV + " examples/make_lab_pdf.py")
        r.printed(UV + " ingest.py --data-dir data/practice --embed ollama")
        assert r.run(UV + " -", stdin=r.example("open_index(", prefix=UV)).count("384") == 2
        result = r.printed(
            UV + " main.py --pdf --data-dir data/practice --embed ollama --rankings",
            stdin="How can trekkers avoid freezing?\nXR-7\nWhere do penguins breed?\nquit\n",
        )
        assert "blankets" in result and "manual.pdf · PDF page 2" in result
        assert "solar panel" in result and result.endswith("No matching evidence.")


CHAPTERS = {
    "welcome": ("docs/learn/README.md", welcome),
    "terminal": ("docs/learn/terminal.md", terminal),
    "python": ("docs/learn/python.md", python_lesson),
    "documents": ("docs/learn/documents.md", documents),
    "retrieval": ("docs/learn/retrieval.md", retrieval),
    "models": ("docs/learn/models.md", models),
    "workflow": ("docs/learn/workflow.md", workflow),
    "citations": ("docs/learn/citations.md", citations),
    "testing": ("docs/learn/testing.md", scoring),
    "docker": ("docs/learn/docker.md", docker),
    "mcp": ("docs/learn/mcp.md", mcp),
    "lab": ("docs/learn/lab.md", lab),
    "use": ("docs/tutorial.md", use),
    "build": ("docs/tutorial-build.md", build),
    "setup": ("README.md", setup),
    "commands": ("docs/README.md", commands),
    "demo": ("docs/demo.md", demo),
    "integrations": ("docs/integrations.md", integrations),
    "errors": ("docs/troubleshooting.md", errors),
    "code": ("common/README.md", code),
    "tests": ("tests/README.md", checks),
    "windows": ("docs/learn/windows.md", windows),
}


def fetch_exercises():
    # Some blocks become Python input. Only the exact bytes reviewed with the demo may run.
    expected = (ROOT / "tests/exercises.sha256").read_text(encoding="ascii").strip()
    data = subprocess.check_output(
        ["curl", "-q", "-fsS", "--max-time", "30", "--max-filesize", "1048576", EXERCISES],
        timeout=35,
    )
    if hashlib.sha256(data).hexdigest() != expected:
        raise ValueError(
            "Exercise SHA-256 mismatch. Review the published examples before repinning."
        )
    lessons = json.loads(data)
    moved = {
        path for path, _ in CHAPTERS.values() if path.startswith(("docs/learn/", "docs/tutorial"))
    }
    if (
        not isinstance(lessons, dict)
        or lessons.keys() != moved
        or not all(isinstance(text, str) for text in lessons.values())
    ):
        raise ValueError("Expected one exercise text per Learn lesson")
    return lessons


@pytest.fixture(scope="session")
def exercises():
    return fetch_exercises()


@pytest.mark.parametrize("chapter", CHAPTERS)
def test_chapter(chapter, exercises):
    source, exercise = CHAPTERS[chapter]
    with TemporaryDirectory(prefix="guide-") as folder:
        reader = Lesson(Path(folder), source, exercises)
        if chapter not in {"terminal", "setup", "windows", "tests", "errors", "docker"}:
            reader.run("uv sync --locked")
        exercise(reader)
