"""Find a verified guide version and restore it only over our own failed deployment."""

import json
import os
import re
import subprocess
import sys
from pathlib import Path
from uuid import UUID

CONFIG = "docs/reader/wrangler.toml"
WORKER = "douglasriches-document-qa"
REPO = "driches/ai-hackathon-demo"
CHECKS = {
    "Verify the live tutorial, script policy and search index",
    "Verify live Cloudflare Web Analytics and JavaScript Detections in Chrome",
}


def query(*args):
    return json.loads(subprocess.check_output(args, timeout=45))


def cloudflare(*args):
    return query("wrangler", *args, "--config", CONFIG, "--json")


def identify(deployment):
    """Traffic splits require an operator, including a staged version at zero percent."""
    versions = deployment["versions"]
    if len(versions) != 1 or versions[0]["percentage"] != 100:
        raise RuntimeError("Expected one Worker version serving 100% of traffic")
    return str(UUID(deployment["id"])), str(UUID(versions[0]["version_id"]))


def active():
    return identify(cloudflare("deployments", "status"))


def verified(version):
    """Match the immutable upload tag to both live checks on that exact Actions attempt."""
    info = cloudflare("versions", "view", version)
    annotations = info["annotations"]
    tag = re.fullmatch(r"ci-(\d+)-(\d+)", annotations.get("workers/tag", ""))
    message = re.fullmatch(
        r"Guide ([0-9a-f]{40})(?: ([0-9a-f]{64}))?", annotations.get("workers/message", "")
    )
    if info["id"] != version or not tag or not message:
        return None

    path = f"repos/{REPO}/actions/runs/{tag[1]}/attempts/{tag[2]}"
    run = query("gh", "api", path)
    if not (
        run["conclusion"] == "success"
        and run["path"] == ".github/workflows/ci.yml"
        and run["event"] in ("push", "repository_dispatch")
        and run["head_branch"] == "main"
        and run["head_sha"] == message[1]
    ):
        return None

    for job in query("gh", "api", path + "/jobs")["jobs"]:
        if job["name"] == "Publish learn.douglasriches.com" and job["conclusion"] == "success":
            passed = {s["name"] for s in job["steps"] if s["conclusion"] == "success"}
            if CHECKS <= passed:
                return message[1], message[2] or ""
    return None


def baseline():
    current, version = active()
    proof = verified(version)
    if proof:
        return current, version, *proof

    # A failed recovery or a cancelled job can leave an unverified release active.
    seen = {version}
    history = cloudflare("deployments", "list")
    for deployment in sorted(history, key=lambda d: d["created_on"], reverse=True):
        if len(deployment["versions"]) != 1:
            continue
        _, version = identify(deployment)
        if version not in seen:
            proof = verified(version)
            if proof:
                return current, version, *proof
            seen.add(version)
    raise RuntimeError("No verified guide deployment found. Leaving production untouched.")


def receipt(kind, field):
    log = Path(os.environ["WRANGLER_OUTPUT_FILE_PATH"])
    records = (json.loads(line) for line in log.read_text().splitlines())
    (value,) = [r[field] for r in records if r["type"] == kind and r["worker_name"] == WORKER]
    return str(UUID(value))


def restore(target):
    candidate = receipt("version-deploy", "deployment_id"), receipt("version-upload", "version_id")
    if active() != candidate:
        raise RuntimeError("Deployment changed. Refusing to roll back over another release.")
    print(f"Restoring {target} over failed Worker version {candidate[1]}.", flush=True)
    subprocess.run(
        [
            "wrangler",
            "rollback",
            str(UUID(target)),
            "--config",
            CONFIG,
            "--yes",
            "--message",
            f"Failed guide verification in run {os.environ['GITHUB_RUN_ID']}",
        ],
        check=True,
        timeout=90,
    )
    deployment, version = active()
    if deployment == candidate[0] or version != target:
        raise RuntimeError("Cloudflare did not confirm the restored version")


def main():
    command = sys.argv[1]
    if command == "baseline":
        current, version, revision, digest = baseline()
        print(f"Verified rollback target {version} at {revision}.")
        with Path(os.environ["GITHUB_OUTPUT"]).open("a") as output:
            print(
                f"current={current}\nversion={version}\nrevision={revision}\ndigest={digest}",
                file=output,
            )
    elif command == "guard":
        uploaded = receipt("version-upload", "version_id")
        if active()[0] != sys.argv[2]:
            raise RuntimeError("Deployment changed during upload. Refusing to publish.")
        print(uploaded)
    elif command == "restore":
        restore(sys.argv[2])
    else:
        raise ValueError(command)


if __name__ == "__main__":
    main()
