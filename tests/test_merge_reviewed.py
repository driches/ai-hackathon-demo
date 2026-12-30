"""Exercise the merge policy offline using GitHub's review and CI response shapes."""

import json
from unittest.mock import Mock

import pytest

from scripts import merge_reviewed as gate

HEAD, BASE, MERGED = "a" * 40, "b" * 40, "c" * 40
WRITER = {"__typename": "User", "login": "writer", "id": "user1"}
OWNER = {"__typename": "User", "login": "driches", "id": gate.OWNER_ID}
OUTSIDER = {"__typename": "User", "login": "visitor", "id": "user2"}
CLEAN = {
    "commit_sha": HEAD,
    "status": "completed",
    "has_any_findings": False,
    "has_unresolved_findings": False,
}


def summary(code=CLEAN, security=CLEAN):
    receipt = {"code_review": code, "security_review": security}
    return {
        "body": f"{gate.MARKER}\n<!-- codex-review-state:v1 {json.dumps(receipt)} -->",
        "author": {"id": gate.BOT},
        "editor": None,
        "createdAt": "t1",
        "updatedAt": "t1",
        "lastEditedAt": None,
        "isMinimized": False,
    }


@pytest.mark.parametrize(
    "changes",
    [
        {"author": {"id": "other"}},
        {"isMinimized": True},
        {"editor": {}, "lastEditedAt": "t2"},
        {"editor": {"id": "other"}},
        {"updatedAt": "t2"},
        {"body": "Looks good!"},
        {"body": gate.MARKER + "\n<!-- codex-review-state:v1 bad-json -->"},
    ],
)
def test_untrusted_summary(changes):
    assert not gate.reviewed(summary() | changes, HEAD)


@pytest.mark.parametrize(
    "changes",
    [
        {"commit_sha": BASE},
        {"status": "pending"},
        dict.fromkeys(CLEAN),
        {"has_any_findings": True, "has_unresolved_findings": True},
        {"has_unresolved_findings": 0},
        {"has_any_findings": None},
    ],
)
def test_both_requested_reviews_must_clear_the_current_commit(changes):
    assert not gate.reviewed(summary(code=CLEAN | changes), HEAD)
    assert not gate.reviewed(summary(security=CLEAN | changes), HEAD)


def test_bot_can_update_receipt_after_resolution():
    comment = summary(code=CLEAN | {"has_any_findings": True}, security=CLEAN)
    comment.update(editor={"id": gate.BOT}, lastEditedAt="t2", updatedAt="t2")
    assert gate.reviewed(comment, HEAD)


def page(*nodes):
    return {"nodes": list(nodes), "pageInfo": {"hasNextPage": False}}


def check(name, conclusion="SUCCESS", run=7):
    return {
        "__typename": "CheckRun",
        "name": name,
        "status": "COMPLETED",
        "conclusion": conclusion,
        "checkSuite": {
            "app": {"databaseId": 15368},
            "workflowRun": {"databaseId": run, "event": "pull_request"},
        },
    }


@pytest.fixture
def run():
    return {
        "path": ".github/workflows/ci.yml",
        "event": "pull_request",
        "head_sha": HEAD,
        "head_branch": "topic",
        "head_repository": {"full_name": gate.REPO},
        "status": "completed",
        "conclusion": "success",
        "pull_requests": [{"number": 5, "base": {"ref": "main", "sha": BASE}}],
    }


@pytest.fixture
def pr(monkeypatch, run):
    def read(path):
        if path == f"repos/{gate.REPO}/actions/runs/7":
            return run
        assert path.endswith("/permission")
        permissions = {"writer": "write", "driches": "admin", "maintainer": "maintain"}
        return {"permission": permissions.get(path.split("/")[-2], "read")}

    monkeypatch.setattr(gate, "api", read)
    checks = [check(f"Python 3.{minor}") for minor in range(12, 16)]
    checks.append(check("Publish learn.douglasriches.com", "SKIPPED"))
    commit = {"oid": HEAD, "statusCheckRollup": {"state": "SUCCESS", "contexts": page(*checks)}}
    return {
        "number": 5,
        "state": "OPEN",
        "isDraft": False,
        "baseRefName": "main",
        "baseRefOid": BASE,
        "headRefName": "topic",
        "headRefOid": HEAD,
        "headRepository": {"nameWithOwner": gate.REPO},
        "author": WRITER,
        "mergeable": "MERGEABLE",
        "mergeStateStatus": "CLEAN",
        "reviewDecision": None,
        "reactions": page(),
        "comments": page(summary()),
        "reviewThreads": page({"isResolved": True}),
        "latestOpinionatedReviews": page(),
        "commits": page({"commit": commit}),
    }


@pytest.mark.parametrize(
    "changes",
    [
        {"state": "CLOSED"},
        {"isDraft": True},
        {"baseRefName": "other"},
        {"mergeStateStatus": "BLOCKED"},
        {"mergeable": "UNKNOWN"},
        {"reviewDecision": "REVIEW_REQUIRED"},
        {"comments": page()},
        {"comments": page(summary(), summary())},
        {"reviewThreads": page({"isResolved": False})},
        {"latestOpinionatedReviews": page({"state": "CHANGES_REQUESTED"})},
        {"comments": page(summary()) | {"pageInfo": {"hasPreviousPage": True}}},
    ],
)
def test_blocked_pr(pr, changes):
    assert gate.eligible(pr | changes)


@pytest.mark.parametrize(
    "extra",
    [
        check("Lint", "FAILURE"),
        check("Lint", "SKIPPED"),
        check(gate.PUBLISH, "SKIPPED", run=8),
        check("Python 3.12", run=8),
        check("Lint") | {"status": "IN_PROGRESS"},
        {"__typename": "StatusContext", "state": "PENDING"},
    ],
)
def test_other_checks_must_pass(pr, extra):
    commit = pr["commits"]["nodes"][0]["commit"]
    commit["statusCheckRollup"]["contexts"]["nodes"].append(extra)
    assert gate.eligible(pr)


def test_matrix_requires_every_job_from_one_actions_run(pr):
    commit = pr["commits"]["nodes"][0]["commit"]
    contexts = commit["statusCheckRollup"]["contexts"]
    job = contexts["nodes"].pop(0)
    assert gate.eligible(pr)
    contexts["nodes"].append(check(job["name"], run=8))
    assert gate.eligible(pr)
    contexts["nodes"][-1] = job
    job["checkSuite"]["app"]["databaseId"] = 1
    assert gate.eligible(pr)


@pytest.mark.parametrize(
    "changes",
    [
        {"head_sha": BASE},
        {"path": "other.yml"},
        {"event": "push"},
        {"conclusion": "failure"},
        {"head_repository": {"full_name": "visitor/fork"}},
        {"pull_requests": [{"number": 5, "base": {"ref": "main", "sha": MERGED}}]},
        {"pull_requests": [{"number": 6, "base": {"ref": "main", "sha": BASE}}]},
        {"pull_requests": [{"number": 5, "base": {"ref": "other", "sha": BASE}}]},
    ],
)
def test_reject_unrelated_or_stale_run(pr, run, changes):
    run.update(changes)
    assert gate.eligible(pr)


def test_clean_collaborator_needs_no_second_approval(pr, run):
    assert gate.eligible(pr) is None
    run["pull_requests"] = []  # Sometimes omitted for a valid head.
    assert gate.eligible(pr) is None


@pytest.mark.parametrize(("author", "repo"), [(OUTSIDER, gate.REPO), (WRITER, "visitor/fork")])
def test_external_head_needs_current_owner_approval(pr, run, author, repo):
    pr["author"] = author
    pr["headRepository"]["nameWithOwner"] = run["head_repository"]["full_name"] = repo
    assert gate.eligible(pr)
    review = {"state": "APPROVED", "commit": {"oid": HEAD}, "author": OWNER}
    maintainer = {"__typename": "User", "login": "maintainer", "id": "user3"}
    bot = {"__typename": "Bot", "login": "driches"}
    for reviewer in (author, maintainer, OWNER | {"id": "other"}, OWNER | {"login": "other"}, bot):
        pr["latestOpinionatedReviews"] = page(review | {"author": reviewer})
        assert gate.eligible(pr)
    pr["latestOpinionatedReviews"] = page(review | {"commit": {"oid": BASE}})
    assert gate.eligible(pr)
    pr["latestOpinionatedReviews"] = page(review)
    assert gate.eligible(pr) is None
    if repo != gate.REPO:
        assert gate.eligible(pr | {"author": OWNER})  # Even the owner cannot self-approve a fork.


@pytest.mark.parametrize("change", [None, {"headRefOid": BASE}, {"baseRefOid": MERGED}])
def test_dry_run_or_moving_branch_never_writes(monkeypatch, pr, change):
    snapshots = Mock(side_effect=[pr, pr | (change or {})])
    monkeypatch.setattr(gate, "snapshot", snapshots)
    gate.process(5, merge=change is not None)  # The fixture permits read calls only.
    assert snapshots.call_count == (2 if change else 1)


def test_merge_pins_reviewed_sha_and_retests_merge_sha(monkeypatch, pr):
    api = Mock(return_value={"merged": True, "sha": MERGED})
    monkeypatch.setattr(gate, "snapshot", lambda number: pr)
    monkeypatch.setattr(gate, "eligible", lambda pr: None)
    monkeypatch.setattr(gate, "api", api)
    gate.process(5, merge=True)
    merge, dispatch = api.call_args_list
    assert merge.args[0] == f"repos/{gate.REPO}/pulls/5/merge"
    assert "PUT" in merge.args and f"sha={HEAD}" in merge.args
    assert dispatch.args[0] == f"repos/{gate.REPO}/dispatches"
    assert "event_type=guide-auto-merged" in dispatch.args
    assert f"client_payload[sha]={MERGED}" in dispatch.args


@pytest.mark.parametrize("event", ["push", "repository_dispatch"])
def test_recovery_leaves_existing_main_checks_alone(monkeypatch, event):
    run = {"event": event, "actor": {"id": 41898282}, "conclusion": "failure"}
    api = Mock(side_effect=[{"object": {"sha": MERGED}}, {"workflow_runs": [run]}])
    monkeypatch.setattr(gate, "api", api)
    gate.recover_missing_run()
    assert f"head_sha={MERGED}" in api.call_args.args[0]


@pytest.mark.parametrize(
    ("merge_sha", "actor", "retry"),
    [(MERGED, 41898282, True), (HEAD, 41898282, False), (MERGED, 42, False)],
)
def test_recover_only_missing_bot_merge_even_without_open_prs(monkeypatch, merge_sha, actor, retry):
    pr = {"base": {"ref": "main"}, "merged_at": "t1", "merge_commit_sha": merge_sha, "number": 5}

    def read(path, *options):
        if path.endswith("/git/ref/heads/main"):
            return {"object": {"sha": MERGED}}
        if "workflows/ci.yml/runs" in path:
            return {
                "workflow_runs": [
                    {"event": "workflow_dispatch"},
                    {"event": "repository_dispatch", "actor": {"id": 42}},
                ]
            }
        if path.endswith(f"/commits/{MERGED}/pulls"):
            return [pr]
        if path.endswith("/pulls/5"):
            return {"merged_by": {"id": actor}}
        assert "pulls?state=open" in path
        return [[]]

    send = Mock()
    monkeypatch.setattr(gate, "api", read)
    monkeypatch.setattr(gate, "dispatch", send)
    monkeypatch.setattr(gate.sys, "argv", ["merge_reviewed.py", "--merge"])
    monkeypatch.setenv("GITHUB_REPOSITORY", gate.REPO)
    monkeypatch.setenv("GITHUB_REF", "refs/heads/main")
    assert gate.main() == 0
    if retry:
        send.assert_called_once_with(MERGED)
    else:
        send.assert_not_called()


def test_private_security_result_needs_fresh_connector_all_clear(pr):
    private = CLEAN | {"has_any_findings": None, "has_unresolved_findings": None}
    comment = summary(security=private)
    pr["comments"] = page(comment)
    assert gate.eligible(pr)
    positive = {"user": {"id": gate.BOT}, "createdAt": "t2"}
    for invalid in (positive | {"user": {"id": "other"}}, positive | {"createdAt": "t0"}):
        pr["reactions"] = page(invalid)
        assert gate.eligible(pr)
    pr["reactions"] = page(positive)
    assert gate.eligible(pr) is None
    for changes in ({"status": "running"}, {"has_unresolved_findings": True}, {"commit_sha": BASE}):
        pr["comments"] = page(summary(security=private | changes))
        assert gate.eligible(pr)
    pr["comments"] = page(summary(code=private))
    assert gate.eligible(pr)
