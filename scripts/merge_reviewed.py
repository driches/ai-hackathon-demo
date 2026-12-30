"""Check PRs against live GitHub data. Only the trusted main workflow can write."""

import json
import os
import re
import subprocess
import sys
import time
from urllib.parse import quote

REPO = "driches/ai-hackathon-demo"
ACTIONS_BOT = 41898282  # github-actions[bot]
OWNER_ID = "MDQ6VXNlcjMyMjAwNzA="  # driches
BOT = "BOT_kgDOC98s_g"  # chatgpt-codex-connector
MARKER = "<!-- codex-pull-request-review-summary -->"
RECEIPT = "<!-- codex-review-receipt:v1 -->"
MATRIX = {f"Python 3.{minor}" for minor in range(12, 16)}
GATE = "Codex review and approval"
PUBLISHER = 375730805  # driches-tutorial-review-gate[bot], GitHub App 6470940
SHARED_HEAD = "Commit must belong to exactly one open pull request targeting main"
PUBLISH = "Publish learn.douglasriches.com"

# Fetch review, thread and check state together. An incomplete page cannot approve a PR.
QUERY = """
query($number: Int!) {
  repository(owner: "driches", name: "ai-hackathon-demo") {
    openMain: pullRequests(first: 100, states: [OPEN], baseRefName: "main") {
      pageInfo { hasNextPage }
      nodes { number headRefOid }
    }
    pullRequest(number: $number) {
      number state isDraft baseRefOid baseRefName headRefName headRefOid mergeable mergeStateStatus reviewDecision
      headRepository { nameWithOwner }
      author { __typename login }
      reactions(content: THUMBS_UP, last: 100) { nodes { user { id } createdAt } }
      comments(last: 100) {
        pageInfo { hasPreviousPage }
        nodes {
          author { ... on Bot { id } } editor { ... on Bot { id } }
          id body createdAt updatedAt lastEditedAt isMinimized
        }
      }
      reviewThreads(first: 100) {
        pageInfo { hasNextPage }
        nodes { isResolved }
      }
      latestOpinionatedReviews(first: 100) {
        pageInfo { hasNextPage }
        nodes { author { __typename login ... on User { id } } state commit { oid } }
      }
      commits(last: 1) {
        nodes { commit {
          oid statusCheckRollup {
            state contexts(first: 100) {
              pageInfo { hasNextPage }
              nodes {
                __typename
                ... on StatusContext {
                  context state description creator { __typename ... on Bot { databaseId } }
                }
                ... on CheckRun {
                  name status conclusion
                  checkSuite { app { databaseId } workflowRun { databaseId event } }
                }
              }
            }
          }
        } }
      }
    }
  }
}
"""

# Fetch only the trusted summary's history, and only for a written decision.
CLEARANCE_QUERY = """
query($id: ID!, $short: String!) {
  repository(owner: "driches", name: "ai-hackathon-demo") {
    object(expression: $short) { __typename oid }
  }
  node(id: $id) {
    ... on IssueComment {
      userContentEdits(first: 100) {
        nodes { editor { ... on Bot { id } } editedAt deletedAt diff }
      }
    }
  }
}
"""


def api(path, *options):
    env = os.environ.copy()
    publisher = env.pop("REVIEW_APP_TOKEN", None)
    if path.startswith(f"repos/{REPO}/statuses/"):
        if not publisher or publisher == env.get("GH_TOKEN"):
            raise RuntimeError("A dedicated review publisher is required")
        env["GH_TOKEN"] = publisher
    result = subprocess.run(
        ["gh", "api", path, *options], env=env, check=True, stdout=subprocess.PIPE, timeout=45
    )
    return json.loads(result.stdout) if result.stdout else None


def snapshot(number):
    data = api("graphql", "-f", f"query={QUERY}", "-F", f"number={number}")
    repo = data["data"]["repository"]
    pr = repo["pullRequest"]
    # A status applies to a commit, including other PRs from forks and drafts.
    # Refresh this evidence with every snapshot, including the final merge check.
    candidates = repo["openMain"]
    owners = [p["number"] for p in candidates["nodes"] if p["headRefOid"] == pr["headRefOid"]]
    pr["uniqueHead"] = not candidates["pageInfo"]["hasNextPage"] and owners == [number]
    return pr


def review_state(body):
    lines = body.splitlines()
    if len(lines) < 2 or lines[0] != MARKER:
        return None
    match = re.fullmatch(r"<!-- codex-review-state:v1 (.+) -->", lines[1])
    if not match:
        return None
    try:
        receipt = json.loads(match[1])
    except ValueError:
        return None
    if not isinstance(receipt, dict) or set(receipt) != {"code_review", "security_review"}:
        return None
    return receipt


def clean_decision(body, short):
    """Match the entire v1 decision, apart from the connector's help section."""
    body, footer, details = body.partition(
        "\n\n<details> <summary>ℹ️ About Codex security reviews in GitHub</summary>"
    )
    if footer and (details.count("</details>") != 1 or not details.rstrip().endswith("</details>")):
        return False
    fields = body.split("\n\n")
    return (
        len(fields) == 6
        and fields[0] == RECEIPT
        and fields[1] == "### 🛡️ Codex Security Review"
        and fields[2]
        == "Security review completed. No security issues were found in this pull request."
        and fields[3] == f"**Reviewed commit:** `{short}`"
        and re.fullmatch(
            r"\[View security finding report\]\(https://chatgpt\.com/codex/cloud/tasks/task_e_[0-9a-f]{32}\)",
            fields[4],
        )
        is not None
        and fields[5] == "_Only the user who started this review can view the report in Codex._"
    )


def security_window(summary, sha, edits):
    """Find the latest security completion, even if code review finished later."""
    if not edits or not edits[0] or edits[0]["diff"] != summary["body"]:
        return None
    if edits[0]["editedAt"] != summary["lastEditedAt"]:
        return None
    completed = {
        "commit_sha": sha,
        "status": "completed",
        "has_any_findings": None,
        "has_unresolved_findings": None,
    }
    finished = None
    # Newest first. Cross only uninterrupted, trusted edits with the same
    # security result. Never search past a rerun or a gap for an older pass.
    for edit in edits:
        if not edit or edit["deletedAt"] or (edit["editor"] or {}).get("id") != BOT:
            return None
        state = review_state(edit["diff"] or "")
        if not state or (finished and edit["editedAt"] > finished):
            return None
        security = state["security_review"]
        if security == completed:
            finished = edit["editedAt"]
        elif finished and security == (completed | {"status": "running"}):
            return edit["editedAt"], finished
        else:
            return None
    return None


def written_clearance(summary, sha, comments):
    """Pair one unedited connector decision with its running → completed transition."""
    decisions = [
        c
        for c in comments
        if (c["author"] or {}).get("id") == BOT and c["body"].startswith(RECEIPT)
    ]
    if not decisions or not summary["lastEditedAt"] or not re.fullmatch("[0-9a-f]{40}", sha):
        return False
    # The receipt uses ten hex characters. Resolve them independently and require both
    # summary revisions to name the full current commit, even on a repeated review.
    short = sha[:10]
    result = api(
        "graphql",
        "-f",
        f"query={CLEARANCE_QUERY}",
        "-f",
        f"id={summary['id']}",
        "-f",
        f"short={short}",
    )["data"]
    if result["repository"]["object"] != {"__typename": "Commit", "oid": sha}:
        return False
    edits = ((result["node"] or {}).get("userContentEdits") or {}).get("nodes") or []
    window = security_window(summary, sha, edits)
    if not window:
        return False
    started, finished = window
    # Codex posts the decision *before* editing the summary to completed.
    recent = [c for c in decisions if c["createdAt"] > started]
    if len(recent) != 1:
        return False
    decision = recent[0]
    return (
        decision["createdAt"] <= finished
        and decision["isMinimized"] is False
        and decision["editor"] is None
        and decision["lastEditedAt"] is None
        and decision["createdAt"] == decision["updatedAt"]
        and clean_decision(decision["body"], short)
    )


def reviewed(comment, sha, thumbs_up=(), comments=()):
    """Only the connector's own machine-readable summary can authorize."""
    if (comment["author"] or {}).get("id") != BOT or comment["isMinimized"]:
        return False
    edited = (
        comment["editor"] or comment["lastEditedAt"] or comment["updatedAt"] != comment["createdAt"]
    )
    if edited and (comment["editor"] or {}).get("id") != BOT:
        return False
    receipt = review_state(comment["body"])
    if not receipt:
        return False
    for name, review in receipt.items():
        if not isinstance(review, dict) or set(review) != {
            "commit_sha",
            "status",
            "has_any_findings",
            "has_unresolved_findings",
        }:
            return False
        if review["status"] != "completed" or review["commit_sha"] != sha:
            return False
        # Only a completed security review with both flags omitted needs extra proof.
        findings = review["has_any_findings"]
        unresolved = review["has_unresolved_findings"]
        if name == "security_review" and findings is None and unresolved is None:
            reacted = any(
                (r["user"] or {}).get("id") == BOT and r["createdAt"] >= comment["updatedAt"]
                for r in thumbs_up
            )
            if not reacted and not written_clearance(comment, sha, comments):
                return False
        elif not isinstance(findings, bool) or unresolved is not False:
            return False
    return True


def verify_publisher():
    """Check the token issuer against the protected bot ID before any status writes."""
    slug = os.getenv("REVIEW_APP_SLUG")
    token = os.getenv("REVIEW_APP_TOKEN")
    if not slug or not token or token == os.getenv("GH_TOKEN"):
        raise RuntimeError("Incomplete review App authentication")
    account = api("users/" + quote(f"{slug}[bot]", safe=""))
    if account["type"] != "Bot" or account["id"] != PUBLISHER:
        raise RuntimeError("The installed App does not match the configured publisher")


def gate_status(check):
    if check["__typename"] != "StatusContext" or check["context"] != GATE:
        return False
    author = check["creator"] or {}
    return author.get("__typename") == "Bot" and author.get("databaseId") == PUBLISHER


def passing_run(commit):
    """Require the complete Actions matrix in one PR run, plus all other checks."""
    rollup = commit["statusCheckRollup"]
    if (
        not rollup
        or rollup["state"] not in {"PENDING", "SUCCESS"}
        or rollup["contexts"]["pageInfo"]["hasNextPage"]
    ):
        return None
    pending_gate = False
    matrix = {}
    skipped_publish = set()
    for check in rollup["contexts"]["nodes"]:
        if check["__typename"] == "StatusContext":
            # This workflow supersedes its own pending decision, never other checks.
            if gate_status(check) and check["state"] in {"PENDING", "SUCCESS"}:
                pending_gate |= check["state"] == "PENDING"
                continue
            if check["context"] == GATE or check["state"] != "SUCCESS":
                return None
            continue
        if (
            check["__typename"] != "CheckRun"
            or check["status"] != "COMPLETED"
            or check["name"] == GATE
        ):
            return None
        suite = check["checkSuite"]
        run = suite["workflowRun"]
        actions = (suite["app"] or {}).get("databaseId") == 15368
        ours = actions and run and run["event"] == "pull_request"
        if ours and check["name"] in MATRIX:
            if check["name"] in matrix:
                return None
            matrix[check["name"]] = run["databaseId"]
        elif ours and check["name"] == PUBLISH and check["conclusion"] == "SKIPPED":
            skipped_publish.add(run["databaseId"])
            continue
        if check["conclusion"] != "SUCCESS":
            return None
    if rollup["state"] == "PENDING" and not pending_gate:
        return None
    if matrix.keys() == MATRIX and len(set(matrix.values()) | skipped_publish) == 1:
        return next(iter(matrix.values()))
    return None


def can_write(author):
    if not author or author["__typename"] != "User":
        return False
    login = quote(author["login"], safe="")
    permission = api(f"repos/{REPO}/collaborators/{login}/permission")
    return permission["permission"] in {"admin", "maintain", "write"}


def preflight(pr):
    """Evaluate all inputs without waiting for the status we are about to publish."""
    if not pr["uniqueHead"]:
        return SHARED_HEAD
    if pr["state"] != "OPEN" or pr["isDraft"] or pr["baseRefName"] != "main":
        return "not a ready main PR"
    if pr["mergeable"] != "MERGEABLE":
        return "GitHub has not cleared the merge"
    if any(
        any(pr[key]["pageInfo"].values())
        for key in ("comments", "reviewThreads", "latestOpinionatedReviews")
    ):
        return "review data truncated"
    sha = pr["headRefOid"]
    receipts = [
        c
        for c in pr["comments"]["nodes"]
        if (c["author"] or {}).get("id") == BOT and c["body"].startswith(MARKER)
    ]
    if len(receipts) != 1 or not reviewed(
        receipts[0], sha, pr["reactions"]["nodes"], pr["comments"]["nodes"]
    ):
        return "waiting for clean Codex code and security reviews of this commit"
    if any(not t["isResolved"] for t in pr["reviewThreads"]["nodes"]):
        return "unresolved review threads"
    reviews = pr["latestOpinionatedReviews"]["nodes"]
    if pr["reviewDecision"] in {"CHANGES_REQUESTED", "REVIEW_REQUIRED"} or any(
        r["state"] == "CHANGES_REQUESTED" for r in reviews
    ):
        return "outstanding review decision"
    commit = pr["commits"]["nodes"][0]["commit"]
    run_id = passing_run(commit)
    if not run_id or commit["oid"] != sha:
        return "checks missing or not green"
    # Only same-repository branches have repository-controlled push access.
    internal = pr["headRepository"] and pr["headRepository"]["nameWithOwner"] == REPO
    if not (internal and can_write(pr["author"])) and not any(
        r["state"] == "APPROVED"
        and (r["commit"] or {}).get("oid") == sha
        and (r["author"] or {}).get("id") == OWNER_ID
        and r["author"]["login"] == "driches"
        and (pr["author"] or {}).get("login") != "driches"
        for r in reviews
    ):
        return "outside contribution needs driches approval on this commit"
    run = api(f"repos/{REPO}/actions/runs/{run_id}")
    if not (
        run["path"] == ".github/workflows/ci.yml"
        and run["event"] == "pull_request"
        and run["head_sha"] == sha
        and run["head_branch"] == pr["headRefName"]
        and pr["headRepository"]
        and run["head_repository"]["full_name"] == pr["headRepository"]["nameWithOwner"]
        and (
            not run["pull_requests"]
            or any(
                link["number"] == pr["number"]
                and link["base"]["ref"] == "main"
                and link["base"]["sha"] == pr["baseRefOid"]
                for link in run["pull_requests"]
            )
        )
        and run["status"] == "completed"
        and run["conclusion"] == "success"
    ):
        return "CI run does not match this PR"
    return None


def rollup(pr):
    return pr["commits"]["nodes"][0]["commit"]["statusCheckRollup"]


def eligible(pr):
    """GitHub must independently clear branch rules before the merge request."""
    if pr["mergeStateStatus"] != "CLEAN" or (rollup(pr) or {}).get("state") != "SUCCESS":
        return "GitHub has not cleared the merge"
    return preflight(pr)


def status_description(pr, reason):
    if reason == SHARED_HEAD:
        return reason
    return f"PR #{pr['number']} - {reason or 'Reviews, approval and checks passed'}"


def status_matches(pr, reason):
    state = "PENDING" if reason else "SUCCESS"
    description = status_description(pr, reason)
    checks = (rollup(pr) or {}).get("contexts", {}).get("nodes", [])
    return any(
        gate_status(c) and c["state"] == state and c["description"] == description for c in checks
    )


def publish(pr, reason, *, force=False):
    if not reason and not pr["uniqueHead"]:
        raise RuntimeError(SHARED_HEAD)
    if not force and status_matches(pr, reason):
        return
    posted = api(
        f"repos/{REPO}/statuses/{pr['headRefOid']}",
        "-f",
        f"context={GATE}",
        "-f",
        "state=pending" if reason else "state=success",
        "-f",
        f"description={status_description(pr, reason)}",
        "-f",
        f"target_url=https://github.com/{REPO}/pull/{pr['number']}",
    )
    if (posted.get("creator") or {}).get("id") != PUBLISHER:
        raise RuntimeError("Unexpected review status publisher")


def dispatch(sha):
    # A merge with GITHUB_TOKEN does not emit a new Actions push run.
    for attempt in range(3):
        try:
            api(
                f"repos/{REPO}/dispatches",
                "-f",
                "event_type=guide-auto-merged",
                "-F",
                f"client_payload[sha]={sha}",
            )
            return
        except subprocess.SubprocessError:
            if attempt == 2:
                raise
            time.sleep(5)


def recover_missing_run():
    """An accepted merge may outlive a failed dispatch or even a lost merge response."""
    sha = api(f"repos/{REPO}/git/ref/heads/main")["object"]["sha"]
    runs = api(
        f"repos/{REPO}/actions/workflows/ci.yml/runs?branch=main&head_sha={sha}&per_page=100"
    )
    if any(
        run["event"] == "push"
        or (run["event"] == "repository_dispatch" and run["actor"]["id"] == ACTIONS_BOT)
        for run in runs["workflow_runs"]
    ):
        return  # Includes queued and failed runs. Never retry a failed check here.
    for pr in api(f"repos/{REPO}/commits/{sha}/pulls"):
        if pr["base"]["ref"] != "main" or pr["merge_commit_sha"] != sha or not pr["merged_at"]:
            continue
        merged = api(f"repos/{REPO}/pulls/{pr['number']}")
        if (merged["merged_by"] or {}).get("id") == ACTIONS_BOT:
            print(f"PR #{pr['number']}: recovering missing main checks for {sha}")
            dispatch(sha)
            return


def process(number, merge):
    pr = snapshot(number)
    reason = preflight(pr) if merge else eligible(pr)
    if not merge or pr["state"] != "OPEN" or pr["baseRefName"] != "main":
        print(f"PR #{number}: {reason or 'eligible (dry run)'}")
        return
    if reason:
        publish(pr, reason)
        print(f"PR #{number}: {reason}")
        return
    if snapshot(number) != pr:
        print(f"PR #{number}: state changed, waiting for next evaluation")
        return

    result = publish_and_merge(pr)
    if result:
        print(f"PR #{number}: merged {result}, requesting main checks")
        dispatch(result)


def publish_and_merge(pr):
    # Publish only after preflight, then wait for GitHub to apply the rules.
    result = None
    try:
        publish(pr, None)
        result = merge_if_clear(pr)
        return result
    finally:
        # Don't leave a reusable success when a race or an API error stops us.
        if not result:
            publish(pr, "waiting for a fresh evaluation", force=True)


def merge_if_clear(pr):
    number = pr["number"]
    for delay in (1, 2, 4, 8):
        time.sleep(delay)
        current = snapshot(number)
        if (
            current["headRefOid"] != pr["headRefOid"]
            or current["state"] != "OPEN"
            or not current["uniqueHead"]
        ):
            return
        if status_matches(current, None) and current["mergeStateStatus"] == "CLEAN":
            break
    else:
        print(f"PR #{number}: waiting for GitHub to clear branch rules")
        return

    reason = eligible(current)
    if reason or current["baseRefOid"] != pr["baseRefOid"] or snapshot(number) != current:
        print(f"PR #{number}: state changed, waiting for next evaluation")
        return
    result = api(
        f"repos/{REPO}/pulls/{number}/merge",
        "--method",
        "PUT",
        "-f",
        f"sha={pr['headRefOid']}",
        "-f",
        "merge_method=merge",
    )
    if not result["merged"]:
        raise RuntimeError("GitHub declined the merge")
    return result["sha"]


def main():
    merge = sys.argv[1:] == ["--merge"]
    if merge and (
        os.getenv("GITHUB_REPOSITORY") != REPO or os.getenv("GITHUB_REF") != "refs/heads/main"
    ):
        raise SystemExit("Only the main workflow can merge")
    if merge:
        recover_missing_run()
        verify_publisher()
    pages = api(f"repos/{REPO}/pulls?state=open&base=main&per_page=100", "--paginate", "--slurp")
    failed = False
    for page in pages:
        for entry in page:
            try:
                process(entry["number"], merge)
            except (
                subprocess.SubprocessError,
                RuntimeError,
                KeyError,
                ValueError,
                TypeError,
                IndexError,
            ) as err:
                print(
                    f"PR #{entry['number']}: could not complete evaluation ({type(err).__name__})"
                )
                failed = True
    return int(failed)


if __name__ == "__main__":
    sys.exit(main())
