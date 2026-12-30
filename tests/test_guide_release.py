"""Check release decisions offline with simulated GitHub and Wrangler responses."""

import json
from pathlib import Path
from subprocess import CalledProcessError
from unittest.mock import Mock
from uuid import UUID

import pytest
import yaml

from scripts import guide_release as release

DEPLOYED, NEWER, CANDIDATE, GOOD, OLDER = (str(UUID(int=i)) for i in range(1, 6))
SHA = "a" * 40
ATTEMPT = f"repos/{release.REPO}/actions/runs/123/attempts/2"
RUN = {
    "conclusion": "success",
    "path": ".github/workflows/ci.yml",
    "event": "push",
    "head_branch": "main",
    "head_sha": SHA,
}


def deployment(version=CANDIDATE, identifier=DEPLOYED, day=3):
    return {
        "id": identifier,
        "created_on": f"2026-12-{day:02}T01:00:00Z",
        "versions": [{"version_id": version, "percentage": 100}],
    }


def upload(version=GOOD, tag="ci-123-2"):
    return {"id": version, "annotations": {"workers/tag": tag, "workers/message": f"Guide {SHA}"}}


def jobs(urls="success", chrome="success"):
    steps = [
        {"name": "Verify the live tutorial, script policy and search index", "conclusion": urls},
        {
            "name": "Verify live Cloudflare Web Analytics and JavaScript Detections in Chrome",
            "conclusion": chrome,
        },
    ]
    job = {"name": "Publish learn.douglasriches.com", "conclusion": "success", "steps": steps}
    return {"jobs": [job]}


@pytest.fixture
def cli(monkeypatch):
    stub = Mock(spec=["check_output", "run"])
    monkeypatch.setattr(release, "subprocess", stub)

    def respond(*responses):
        stub.check_output.side_effect = [json.dumps(r).encode() for r in responses]

    stub.respond = respond
    return stub


@pytest.mark.parametrize("event", ["push", "repository_dispatch"])
def test_baseline_requires_the_exact_successful_upload_attempt(cli, event):
    cli.respond(deployment(GOOD), upload(), RUN | {"event": event}, jobs())
    assert release.baseline() == (DEPLOYED, GOOD, SHA, "")
    assert [c.args[0] for c in cli.check_output.call_args_list[-2:]] == [
        ("gh", "api", ATTEMPT),
        ("gh", "api", ATTEMPT + "/jobs"),
    ]


@pytest.mark.parametrize(
    "responses",
    [
        [upload(tag="manual")],
        [upload(version=OLDER)],
        [upload(), RUN | {"head_sha": "b" * 40}],
        [upload(), RUN | {"conclusion": "failure"}],
        [upload(), RUN | {"head_branch": "topic"}],
        [upload(), RUN | {"event": "pull_request"}],
        [upload(), RUN | {"path": ".github/workflows/other.yml"}],
        [upload(), RUN, jobs(urls="failure")],
        [upload(), RUN, jobs(chrome="skipped")],
        [upload(), RUN, {"jobs": []}],
    ],
)
def test_unverified_version_cannot_be_a_target(cli, responses):
    cli.respond(*responses)
    assert release.verified(GOOD) is None


def test_fallback_prefers_newest_verified_version_but_guards_active_deployment(cli):
    current = deployment()
    history = [
        deployment(OLDER, str(UUID(int=6)), day=1),
        current,
        deployment(GOOD, str(UUID(int=7)), day=2),
    ]
    cli.respond(current, upload(CANDIDATE, "unverified"), history, upload(), RUN, jobs())
    assert release.baseline() == (DEPLOYED, GOOD, SHA, "")


def test_no_verified_version_refuses_to_publish(cli):
    cli.respond(deployment(), upload(CANDIDATE, "manual"), [deployment()])
    with pytest.raises(RuntimeError, match="No verified"):
        release.baseline()


def test_staged_version_refuses_to_publish_even_at_zero_percent(cli):
    current = deployment()
    current["versions"].append({"version_id": GOOD, "percentage": 0})
    cli.respond(current)
    with pytest.raises(RuntimeError, match="100%"):
        release.baseline()


def test_upload_guard_rechecks_deployment_even_if_version_matches(published, monkeypatch, capsys):
    monkeypatch.setattr(release.sys, "argv", ["guide_release.py", "guard", DEPLOYED])
    published.respond(deployment(), deployment(identifier=NEWER))
    release.main()
    assert capsys.readouterr().out.strip() == CANDIDATE
    with pytest.raises(RuntimeError, match="changed during upload"):
        release.main()


@pytest.fixture
def published(cli, tmp_path, monkeypatch):
    log = tmp_path / "wrangler.jsonl"
    records = [
        {"type": "version-upload", "version_id": CANDIDATE},
        {"type": "version-deploy", "deployment_id": DEPLOYED},
    ]
    log.write_text("".join(json.dumps(r | {"worker_name": release.WORKER}) + "\n" for r in records))
    monkeypatch.setenv("WRANGLER_OUTPUT_FILE_PATH", str(log))
    monkeypatch.setenv("GITHUB_RUN_ID", "456")
    return cli


@pytest.mark.parametrize("other", [deployment(identifier=NEWER), deployment(OLDER)])
def test_rollback_refuses_a_changed_deployment_or_version(published, other):
    published.respond(other)
    with pytest.raises(RuntimeError, match="Deployment changed"):
        release.restore(GOOD)
    published.run.assert_not_called()


def test_rollback_refuses_ambiguous_receipts(published, tmp_path):
    log = tmp_path / "wrangler.jsonl"
    log.write_text(log.read_text() * 2)
    with pytest.raises(ValueError):
        release.restore(GOOD)
    published.run.assert_not_called()


def test_rollback_error_propagates(published):
    published.respond(deployment())
    published.run.side_effect = CalledProcessError(1, "wrangler")
    with pytest.raises(CalledProcessError):
        release.restore(GOOD)


@pytest.mark.parametrize("result", [deployment(GOOD), deployment(OLDER, NEWER)])
def test_rollback_requires_a_new_deployment_serving_the_requested_version(published, result):
    published.respond(deployment(), result)
    with pytest.raises(RuntimeError, match="did not confirm"):
        release.restore(GOOD)


def test_rollback_restores_the_saved_version_and_confirms_it(published):
    published.respond(deployment(), deployment(GOOD, NEWER))
    release.restore(GOOD)
    published.run.assert_called_once()
    command = published.run.call_args.args[0]
    assert command[:3] == ["wrangler", "rollback", GOOD]
    assert "--yes" in command
    assert published.run.call_args.kwargs["check"]
    assert published.check_output.call_count == 2


def test_version_carries_the_verified_index_digest(cli):
    info = upload()
    digest = "b" * 64
    info["annotations"]["workers/message"] += " " + digest
    cli.respond(deployment(GOOD), info, RUN, jobs())
    assert release.baseline() == (DEPLOYED, GOOD, SHA, digest)


def test_deployment_runs_both_live_checks_and_keeps_failures_visible():
    workflow = yaml.safe_load((Path(__file__).parents[1] / ".github/workflows/ci.yml").read_text())
    jobs = workflow["jobs"]
    files = jobs["check"]["steps"][-1]["with"]["path"].splitlines()
    assert {
        "scripts/guide_release.py",
        "tests/guide_revision.py",
        "scripts/verify_live_guide.sh",
        "scripts/guide-cli/package.json",
        "scripts/guide-cli/package-lock.json",
    } <= set(files)
    steps = {step["id"]: step for step in jobs["deploy"]["steps"] if "id" in step}
    assert list(steps) == ["tip", "baseline", "publish", "urls", "browser", "rollback", "recovered"]
    assert {steps[k]["name"] for k in ("urls", "browser")} == release.CHECKS
    for key in ("urls", "browser"):
        assert not steps[key].get("continue-on-error")
        assert "CLOUDFLARE_API_TOKEN" not in steps[key]["env"]
        assert "steps.publish.outcome == 'success'" in steps[key]["if"]
    assert "!cancelled()" in steps["browser"]["if"]
    assert (
        '--expected-revision "$GITHUB_SHA" --previous-revision "$BASE_SHA"'
        in steps["browser"]["run"]
    )
    recovery = jobs["deploy"]["steps"][-1]
    assert '--expected-revision "$BASE_SHA" --previous-revision "$GITHUB_SHA"' in recovery["run"]
    assert steps["rollback"]["if"] == (
        "!cancelled() && steps.publish.outcome == 'success' && "
        "(steps.urls.outcome == 'failure' || steps.browser.outcome == 'failure')"
    )
    assert "steps.rollback.outcome == 'success'" in steps["recovered"]["if"]
    assert "steps.recovered.outcome == 'success'" in recovery["if"]


def test_daily_https_check_stays_independent_of_deployment():
    path = Path(__file__).parents[1] / ".github/workflows/guide-https.yml"
    workflow = yaml.load(path.read_text(), Loader=yaml.BaseLoader)
    assert set(workflow["on"]) == {"schedule", "workflow_dispatch"}
    assert workflow["permissions"] == {"contents": "read"}
    assert "secrets." not in path.read_text()
    (job,) = workflow["jobs"].values()
    assert "environment" not in job and "permissions" not in job
    assert job["steps"][0]["with"]["persist-credentials"] == "false"
    assert not job.get("continue-on-error")
    assert not any(step.get("continue-on-error") for step in job["steps"])
    assert any(step.get("if") == "failure()" for step in job["steps"])
