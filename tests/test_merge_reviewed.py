"""Exercise the merge policy offline using GitHub's review and CI response shapes."""

import json
from copy import deepcopy
from pathlib import Path
from unittest.mock import Mock

import pytest
import yaml

from scripts import merge_reviewed as gate

HEAD, BASE, MERGED = "a" * 40, "b" * 40, "c" * 40
PUBLISHER = 375730805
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


def status(context, state="PENDING", creator=PUBLISHER):
    return {
        "__typename": "StatusContext",
        "context": context,
        "state": state,
        "description": "PR #5",
        "creator": {"__typename": "Bot", "databaseId": creator},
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
        "uniqueHead": True,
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
        status("Lint"),
        status("Lint", "FAILURE"),
    ],
)
def test_other_checks_must_pass(pr, extra):
    commit = pr["commits"]["nodes"][0]["commit"]
    commit["statusCheckRollup"]["contexts"]["nodes"].append(extra)
    assert gate.preflight(pr)
    assert gate.eligible(pr)


def test_preflight_can_start_when_required_status_is_absent(pr):
    pr["mergeStateStatus"] = "BLOCKED"
    assert gate.preflight(pr) is None
    assert gate.eligible(pr)


@pytest.mark.parametrize("merge_state", ["BLOCKED", "UNSTABLE"])
def test_preflight_can_clear_its_own_pending_status(pr, merge_state):
    pr["mergeStateStatus"] = merge_state
    rollup = pr["commits"]["nodes"][0]["commit"]["statusCheckRollup"]
    rollup["state"] = "PENDING"
    rollup["contexts"]["nodes"].append(status(gate.GATE))
    assert gate.preflight(pr) is None
    assert gate.eligible(pr)
    assert gate.preflight(pr | {"mergeable": "CONFLICTING"})


def test_preflight_cannot_ignore_a_different_pending_status(pr):
    rollup = pr["commits"]["nodes"][0]["commit"]["statusCheckRollup"]
    rollup["state"] = "PENDING"
    checks = rollup["contexts"]["nodes"]
    checks.append(status(gate.GATE))
    for other in (
        status(gate.GATE + " copy"),
        status(gate.GATE, creator=42),
        status(gate.GATE) | {"creator": None},
        check(gate.GATE) | {"status": "IN_PROGRESS"},
    ):
        checks[-1] = other
        assert gate.preflight(pr)
    checks[-1] = status(gate.GATE)
    checks.append(status("Lint", "FAILURE"))
    assert gate.preflight(pr)


@pytest.mark.parametrize("state", ["SUCCESS", "PENDING"])
@pytest.mark.parametrize("creator", [gate.ACTIONS_BOT, 42, None])
def test_shared_or_unknown_status_cannot_authorize_merge(pr, state, creator):
    impostor = status(gate.GATE, state, creator)
    impostor["description"] = gate.status_description(pr, None)
    gate.rollup(pr)["contexts"]["nodes"].append(impostor)
    assert not gate.status_matches(pr, None)
    assert gate.preflight(pr)
    assert gate.eligible(pr)


def test_same_named_check_run_cannot_stand_in_for_the_app(pr):
    gate.rollup(pr)["contexts"]["nodes"].append(check(gate.GATE))
    assert gate.preflight(pr)


def test_status_creator_must_be_a_bot(pr):
    check = status(gate.GATE, "SUCCESS")
    check["creator"]["__typename"] = "User"
    assert not gate.gate_status(check)


def test_confirm_the_token_issuer_before_evaluating_any_pr(monkeypatch):
    monkeypatch.setenv("GITHUB_REPOSITORY", gate.REPO)
    monkeypatch.setenv("GITHUB_REF", "refs/heads/main")
    monkeypatch.setenv("REVIEW_APP_SLUG", "driches-tutorial-review-gate")
    monkeypatch.setenv("REVIEW_APP_TOKEN", "publisher")
    monkeypatch.setattr(gate.sys, "argv", ["merge_reviewed.py", "--merge"])
    monkeypatch.setattr(gate, "recover_missing_run", Mock())
    account = Mock(return_value={"type": "Bot", "id": gate.ACTIONS_BOT})
    monkeypatch.setattr(gate, "api", account)
    with pytest.raises(RuntimeError, match="installed App"):
        gate.main()
    account.assert_called_once_with("users/driches-tutorial-review-gate%5Bbot%5D")
    account.return_value = {"type": "Bot", "id": PUBLISHER}
    gate.verify_publisher()
    monkeypatch.delenv("REVIEW_APP_TOKEN")
    with pytest.raises(RuntimeError, match="Incomplete"):
        gate.verify_publisher()


def test_no_automatic_merge_without_app_authentication(monkeypatch):
    monkeypatch.delenv("REVIEW_APP_TOKEN", raising=False)
    monkeypatch.delenv("REVIEW_APP_SLUG", raising=False)
    monkeypatch.setenv("GITHUB_REPOSITORY", gate.REPO)
    monkeypatch.setenv("GITHUB_REF", "refs/heads/main")
    monkeypatch.setattr(gate.sys, "argv", ["merge_reviewed.py", "--merge"])
    monkeypatch.setattr(gate, "recover_missing_run", Mock())
    api = Mock()
    monkeypatch.setattr(gate, "api", api)
    with pytest.raises(RuntimeError, match="Incomplete"):
        gate.main()
    api.assert_not_called()


@pytest.mark.parametrize("token", ["", "workflow"])
def test_status_never_falls_back_to_workflow_token(monkeypatch, token):
    monkeypatch.setenv("GH_TOKEN", "workflow")
    monkeypatch.setenv("REVIEW_APP_TOKEN", token)
    run = Mock()
    monkeypatch.setattr(gate.subprocess, "run", run)
    with pytest.raises(RuntimeError, match="dedicated review publisher"):
        gate.api(f"repos/{gate.REPO}/statuses/{HEAD}", "-f", "state=pending")
    run.assert_not_called()


def test_only_status_requests_use_app_credentials(monkeypatch):
    monkeypatch.setenv("GH_TOKEN", "workflow")
    monkeypatch.setenv("REVIEW_APP_TOKEN", "publisher")
    run = Mock(return_value=Mock(stdout=b"{}"))
    monkeypatch.setattr(gate.subprocess, "run", run)
    for path, credential in [
        ("graphql", "workflow"),
        (f"repos/{gate.REPO}/statuses/{HEAD}", "publisher"),
        (f"repos/{gate.REPO}/pulls/5/merge", "workflow"),
        (f"repos/{gate.REPO}/dispatches", "workflow"),
    ]:
        gate.api(path)
        env = run.call_args.kwargs["env"]
        assert env["GH_TOKEN"] == credential
        assert "REVIEW_APP_TOKEN" not in env
        assert credential not in run.call_args.args[0]


def test_unexpected_status_author_stops_publication(pr, monkeypatch):
    monkeypatch.setattr(gate, "api", Mock(return_value={"creator": {"id": gate.ACTIONS_BOT}}))
    with pytest.raises(RuntimeError, match="Unexpected review status publisher"):
        gate.publish(pr, None)


def test_only_trusted_main_job_mints_a_status_only_token():
    policy = Path(__file__).parents[1] / ".github/workflows/merge.yml"
    workflow = yaml.safe_load(policy.read_text())
    job = workflow["jobs"]["merge"]
    assert workflow["permissions"]["statuses"] == "read"
    assert "github.ref == 'refs/heads/main'" in job["if"]
    assert job["environment"]["name"] == "review-gate"
    assert job["steps"][0]["with"]["ref"] == "refs/heads/main"
    issuer = next(s for s in job["steps"] if s.get("id") == "publisher")
    assert "if" not in issuer
    assert issuer["uses"].startswith("actions/create-github-app-token@")
    assert issuer["with"] == {
        "client-id": "${{ vars.REVIEW_APP_CLIENT_ID }}",
        "private-key": "${{ secrets.REVIEW_APP_PRIVATE_KEY }}",
        "permission-statuses": "write",
    }
    assert job["steps"][-1]["env"] == {
        "GH_TOKEN": "${{ github.token }}",
        "REVIEW_APP_TOKEN": "${{ steps.publisher.outputs.token }}",
        "REVIEW_APP_SLUG": "${{ steps.publisher.outputs.app-slug }}",
    }


@pytest.mark.parametrize(
    "changes",
    [
        {"reviewThreads": page({"isResolved": False})},
        {"comments": page(summary(code=CLEAN | {"status": "running"}))},
        {
            "comments": page(
                summary(code=CLEAN | {"has_any_findings": True, "has_unresolved_findings": True})
            )
        },
    ],
)
def test_green_ci_cannot_clear_unresolved_or_pending_reviews(pr, changes):
    # PR #21 passed CI while Codex still had an outstanding finding.
    assert gate.preflight(pr) is None
    assert gate.preflight(pr | changes)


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


@pytest.fixture
def writes(monkeypatch):
    read = gate.api
    requests = []

    def record(path, *options):
        if not options or path == "graphql":
            return read(path, *options)
        requests.append((path, *options))
        if path.endswith(f"/statuses/{HEAD}"):
            return {"creator": {"id": PUBLISHER}}
        if path.endswith("/merge"):
            return {"merged": True, "sha": MERGED}

    monkeypatch.setattr(gate, "api", record)
    monkeypatch.setattr(gate.time, "sleep", lambda delay: None)
    return requests


def reported(pr, reason=None):
    updated = deepcopy(pr)
    check = status(gate.GATE, "PENDING" if reason else "SUCCESS")
    check["description"] = gate.status_description(pr, reason)
    gate.rollup(updated)["contexts"]["nodes"].append(check)
    return updated


def test_gate_pends_on_thread_and_does_not_repeat_unchanged_status(pr, writes, monkeypatch):
    pr["reviewThreads"] = page({"isResolved": False})
    pending = reported(pr, "unresolved review threads")
    monkeypatch.setattr(gate, "snapshot", Mock(side_effect=[pr, pending]))
    gate.process(5, merge=True)
    gate.process(5, merge=True)
    assert len(writes) == 1
    assert writes[0][0] == f"repos/{gate.REPO}/statuses/{HEAD}"
    assert "state=pending" in writes[0]


@pytest.mark.parametrize("scenario", ["shared", "missing", "truncated", "different"])
def test_snapshot_requires_complete_and_unique_ownership_of_status(pr, monkeypatch, scenario):
    peers = page({"number": 5, "headRefOid": HEAD})
    if scenario == "missing":
        peers["nodes"].clear()
    elif scenario == "truncated":
        peers["pageInfo"]["hasNextPage"] = True
    else:
        peers["nodes"].append(
            {"number": 6, "headRefOid": BASE if scenario == "different" else HEAD}
        )
    response = {"data": {"repository": {"pullRequest": pr, "openMain": peers}}}
    with monkeypatch.context() as patch:
        patch.setattr(gate, "api", Mock(return_value=response))
        current = gate.snapshot(5)
    assert gate.preflight(current) == (None if scenario == "different" else gate.SHARED_HEAD)


def test_shared_commit_only_receives_pending_even_for_a_clean_pr(pr, writes, monkeypatch):
    shared = pr | {"uniqueHead": False}
    with pytest.raises(RuntimeError, match=gate.SHARED_HEAD):
        gate.publish(shared, None)
    monkeypatch.setattr(gate, "snapshot", Mock(return_value=shared))
    gate.process(5, merge=True)
    assert len(writes) == 1 and "state=pending" in writes[0]


@pytest.mark.parametrize("duplicate_at", [1, 2, 3])
def test_shared_commit_blocks_or_withdraws_clearance(pr, writes, monkeypatch, duplicate_at):
    steps = [pr, pr, reported(pr), reported(pr)]
    steps[duplicate_at] = steps[duplicate_at] | {"uniqueHead": False}
    monkeypatch.setattr(gate, "snapshot", Mock(side_effect=steps))
    gate.process(5, merge=True)
    if duplicate_at == 1:
        assert not writes
    else:
        assert len(writes) == 2
        assert "state=success" in writes[0] and "state=pending" in writes[1]


def test_late_finding_revokes_clearance(pr, writes, monkeypatch):
    changed = reported(pr) | {"reviewThreads": page({"isResolved": False})}
    monkeypatch.setattr(gate, "snapshot", Mock(side_effect=[pr, pr, changed]))
    gate.process(5, merge=True)
    assert len(writes) == 2
    assert "state=success" in writes[0] and "state=pending" in writes[1]


def test_interrupted_merge_revokes_the_published_success(pr, writes, monkeypatch):
    monkeypatch.setattr(gate, "snapshot", Mock(side_effect=[pr, pr, RuntimeError("offline")]))
    with pytest.raises(RuntimeError, match="offline"):
        gate.process(5, merge=True)
    assert len(writes) == 2
    assert "state=success" in writes[0] and "state=pending" in writes[1]


def test_uncleared_github_rules_never_merge(pr, writes, monkeypatch):
    pr["mergeStateStatus"] = "BLOCKED"
    monkeypatch.setattr(gate, "snapshot", lambda number: reported(pr))
    gate.process(5, merge=True)
    assert len(writes) == 1 and "state=pending" in writes[0]


def test_preflight_blocks_failed_or_unexplained_pending_rollup(pr):
    for state in ("FAILURE", "PENDING"):
        gate.rollup(pr)["state"] = state
        assert gate.preflight(pr)


def test_merge_pins_reviewed_sha_and_retests_merge_sha(monkeypatch, pr, writes):
    green = reported(pr)
    pr["mergeStateStatus"] = "BLOCKED"
    monkeypatch.setattr(gate, "snapshot", Mock(side_effect=[pr, pr, green, green]))
    gate.process(5, merge=True)
    allow, merge, dispatch = writes
    assert allow[0] == f"repos/{gate.REPO}/statuses/{HEAD}"
    assert f"context={gate.GATE}" in allow and "state=success" in allow
    assert merge[0] == f"repos/{gate.REPO}/pulls/5/merge"
    assert "PUT" in merge and f"sha={HEAD}" in merge
    assert dispatch[0] == f"repos/{gate.REPO}/dispatches"
    assert "event_type=guide-auto-merged" in dispatch
    assert f"client_payload[sha]={MERGED}" in dispatch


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
    monkeypatch.setattr(gate, "verify_publisher", Mock())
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


PRIVATE = CLEAN | {"has_any_findings": None, "has_unresolved_findings": None}
DECISION = """<!-- codex-review-receipt:v1 -->

### 🛡️ Codex Security Review

Security review completed. No security issues were found in this pull request.

**Reviewed commit:** `aaaaaaaaaa`

[View security finding report](https://chatgpt.com/codex/cloud/tasks/task_e_0123456789abcdef0123456789abcdef)

_Only the user who started this review can view the report in Codex._

<details> <summary>ℹ️ About Codex security reviews in GitHub</summary>
Help
</details>"""


@pytest.fixture
def written(pr, monkeypatch):
    # As on PR #26, the written decision precedes completion by one second.
    current = summary(security=PRIVATE) | {
        "id": "summary",
        "editor": {"id": gate.BOT},
        "lastEditedAt": "t4",
        "updatedAt": "t5",
    }
    decision = summary() | {"body": DECISION, "createdAt": "t3", "updatedAt": "t3"}
    pr["comments"] = page(current, decision)
    running = summary(security=PRIVATE | {"status": "running"})
    edit = {"editor": {"id": gate.BOT}, "deletedAt": None}
    edits = [
        edit | {"editedAt": "t4", "diff": current["body"]},
        edit | {"editedAt": "t2", "diff": running["body"]},
    ]
    data = {
        "repository": {"object": {"__typename": "Commit", "oid": HEAD}},
        "node": {"userContentEdits": {"nodes": edits}},
    }
    read = gate.api

    def with_history(path, *options):
        if path == "graphql":
            assert "id=summary" in options and f"short={HEAD[:10]}" in options
            return {"data": data}
        return read(path, *options)

    monkeypatch.setattr(gate, "api", with_history)
    return data


def test_written_clearance_permits_pinned_merge_and_dispatch(pr, written, writes, monkeypatch):
    green = reported(pr)
    monkeypatch.setattr(gate, "snapshot", Mock(side_effect=[pr, pr, green, green]))
    gate.process(5, merge=True)
    allow, merge, dispatch = writes
    assert "state=success" in allow
    assert f"sha={HEAD}" in merge and f"client_payload[sha]={MERGED}" in dispatch


def test_security_can_finish_before_code_review(pr, written):
    current, decision = pr["comments"]["nodes"]
    edits = written["node"]["userContentEdits"]["nodes"]
    # Security finishes at t4. Code finishes at t6 and edits the same summary.
    running = PRIVATE | {"status": "running"}
    edits[1]["diff"] = summary(code=running, security=running)["body"]
    edits[0]["diff"] = summary(code=running, security=PRIVATE)["body"]
    current.update(lastEditedAt="t6", updatedAt="t6")
    edits.insert(0, edits[0] | {"editedAt": "t6", "diff": current["body"]})
    assert gate.preflight(pr) is None
    # A later code update must not extend the time allowed for security clearance.
    decision.update(createdAt="t5", updatedAt="t5")
    assert gate.preflight(pr)


@pytest.mark.parametrize(
    "change",
    [
        {"editor": {}},
        {"deletedAt": "t4"},
        {"diff": None},
        {"diff": summary(security=PRIVATE | {"commit_sha": BASE})["body"]},
        {"diff": summary(security=PRIVATE | {"has_unresolved_findings": True})["body"]},
        {"diff": summary(security=PRIVATE | {"status": "running"})["body"]},
    ],
)
def test_never_skip_intervening_review_or_missing_history(pr, written, change):
    edits = written["node"]["userContentEdits"]["nodes"]
    edits.insert(1, edits[0] | {"editedAt": "t3"} | change)
    assert gate.preflight(pr)


def test_lost_history_before_merge_revokes_written_clearance(pr, written, writes, monkeypatch):
    green = reported(pr)

    def snapshots():
        yield pr
        yield pr
        written["node"] = None
        yield green

    monkeypatch.setattr(gate, "snapshot", Mock(side_effect=snapshots()))
    gate.process(5, merge=True)
    allow, revoke = writes
    assert "state=success" in allow and "state=pending" in revoke


@pytest.mark.parametrize(
    "changes",
    [
        {"author": {"id": "other"}},
        {"isMinimized": True},
        {"editor": {"id": gate.BOT}, "lastEditedAt": "t3"},
        {"editor": {}},
        {"updatedAt": "t4"},
        {"createdAt": "t2", "updatedAt": "t2"},
        {"createdAt": "t5", "updatedAt": "t5"},
        {"body": DECISION.replace(HEAD[:10], BASE[:10])},
        {"body": DECISION.replace("No security issues", "Security issues")},
        {"body": DECISION.replace("**Reviewed", "One open finding.\n\n**Reviewed")},
        {"body": DECISION.replace("chatgpt.com", "example.org")},
        {"body": DECISION + "\nAdditional findings"},
        {"body": DECISION + "\n<details>Conflicting result</details>"},
    ],
)
def test_only_original_unambiguous_connector_decision_counts(pr, written, changes):
    pr["comments"]["nodes"][1].update(changes)
    assert gate.preflight(pr)


def test_written_decision_must_be_unique_in_current_review(pr, written):
    current, decision = pr["comments"]["nodes"]
    older = decision | {"createdAt": "t1", "updatedAt": "t1"}
    pr["comments"] = page(older, current, decision)
    assert gate.preflight(pr) is None
    pr["comments"] = page(current, decision, decision)
    assert gate.preflight(pr)
    pr["comments"] = page(current, older)
    assert gate.preflight(pr)


@pytest.mark.parametrize("commit", [None, {"__typename": "Commit", "oid": HEAD[:10] + "b" * 30}])
def test_written_decision_requires_full_commit_resolution(pr, written, commit):
    written["repository"]["object"] = commit
    assert gate.preflight(pr)


@pytest.mark.parametrize(
    ("index", "changes"),
    [
        (0, {"editor": {}}),
        (0, {"diff": "more recent edit"}),
        (0, {"editedAt": "t6"}),
        (1, {"editor": {"id": "other"}}),
        (1, {"deletedAt": "t4"}),
        (1, {"editedAt": "t3"}),  # A repeated review, even on the same commit.
        (1, {"diff": summary(security=PRIVATE)["body"]}),
        (
            1,
            {"diff": summary(security=PRIVATE | {"status": "running", "commit_sha": BASE})["body"]},
        ),
    ],
)
def test_written_decision_requires_matching_summary_history(pr, written, index, changes):
    written["node"]["userContentEdits"]["nodes"][index].update(changes)
    assert gate.preflight(pr)


def test_no_history_cannot_substitute_for_a_fresh_reaction(pr, written):
    written["node"] = None
    assert gate.preflight(pr)
    pr["reactions"] = page({"user": {"id": gate.BOT}, "createdAt": "t6"})
    assert gate.preflight(pr) is None


def test_written_clearance_cannot_override_other_requirements(pr, written):
    assert gate.preflight(pr) is None
    assert gate.preflight(pr | {"reviewThreads": page({"isResolved": False})})
    assert gate.preflight(pr | {"author": OUTSIDER})
    assert gate.preflight(pr | {"reviewDecision": "CHANGES_REQUESTED"})
    gate.rollup(pr)["contexts"]["nodes"].append(check("Lint", "FAILURE"))
    assert gate.preflight(pr)


@pytest.mark.parametrize(
    "replacement",
    [
        summary(code=CLEAN | {"has_unresolved_findings": True}, security=PRIVATE),
        summary(code=PRIVATE, security=PRIVATE),
        summary(security=PRIVATE | {"status": "running"}),
        summary(security=PRIVATE | {"has_any_findings": False}),
        summary(security=PRIVATE | {"has_unresolved_findings": True}),
        summary(security=PRIVATE | {"commit_sha": BASE}),
    ],
)
def test_written_clearance_never_overrules_summary(pr, written, replacement):
    pr["comments"]["nodes"][0]["body"] = replacement["body"]
    written["node"]["userContentEdits"]["nodes"][0]["diff"] = replacement["body"]
    assert gate.preflight(pr)
