"""Check the walkthrough's isolation without installing or running any chapters."""

import os
import subprocess
from pathlib import Path

import pytest
import yaml
from verify_walkthrough import fresh_clone


def git(repo, *args):
    subprocess.run(["git", *args], cwd=repo, check=True)


@pytest.fixture
def source(tmp_path, monkeypatch):
    for name in tuple(os.environ):
        if name.startswith("GIT_"):
            monkeypatch.delenv(name)
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", os.devnull)
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    repo = tmp_path / "source"
    repo.mkdir()
    git(repo, "init", "-q", "--initial-branch=main")
    git(repo, "config", "user.name", "Reader")
    git(repo, "config", "user.email", "reader@example.com")
    (repo / "lesson.md").write_text("default")
    git(repo, "add", "lesson.md")
    git(repo, "commit", "-qm", "Base lesson")
    return repo


def test_clone_uses_detached_commit_without_local_state(source, tmp_path):
    git(source, "checkout", "--detach")
    (source / "lesson.md").write_text("candidate")
    git(source, "commit", "-qam", "Updated lesson")
    (source / "lesson.md").write_text("unsaved edits")
    (source / ".env").write_text("DEMO=local")
    for folder in (".venv", "reports", "data"):
        (source / folder).mkdir()
        (source / folder / "leftover").touch()

    clone = fresh_clone(source, tmp_path)
    assert (clone / "lesson.md").read_text() == "candidate"
    assert {path.name for path in clone.iterdir()} == {".git", "lesson.md"}


def test_clone_rejects_committed_environment(source, tmp_path):
    (source / ".env").write_text("DEMO=tracked")
    git(source, "add", ".env")
    git(source, "commit", "-qm", "Accidentally include local settings")
    with pytest.raises(AssertionError, match=r"Unexpected \.env"):
        fresh_clone(source, tmp_path)


def test_walkthrough_covers_all_pr_bases_without_mixing_merge_evidence():
    workflows = Path(__file__).parents[1] / ".github/workflows"
    ci = yaml.safe_load((workflows / "ci.yml").read_text())
    other = yaml.safe_load((workflows / "walkthrough.yml").read_text())
    for workflow, job, branch_filter in [
        (ci, "check", "branches"),
        (other, "walkthrough", "branches-ignore"),
    ]:
        # PyYAML reads the unquoted YAML key 'on' as True.
        assert workflow[True]["pull_request"] == {
            branch_filter: ["main"],
            "types": ["opened", "synchronize", "reopened", "ready_for_review", "edited"],
        }
        assert workflow["permissions"] == {"contents": "read"}
        check = workflow["jobs"][job]
        assert "if" not in check and not check.get("continue-on-error")
        (step,) = (s for s in check["steps"] if s.get("run") == "make test-walkthrough")
        assert not step.get("continue-on-error")
        if job == "check":
            assert "3.15" in check["strategy"]["matrix"]["python"]
            assert step["if"] == "matrix.python == '3.15'"
            assert ci["jobs"]["deploy"]["needs"] == "check"
        else:
            assert "if" not in step
