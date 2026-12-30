#!/usr/bin/env bash
# Shared by the publication and recovery checks. Allow time for edge propagation.
set -euo pipefail

revision=$1
expected_index=$2
host=https://learn.douglasriches.com
guide="$host/ai-agents-document-tools-tutorial"
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT

check_index() {
  curl -fsS --max-time 10 "$guide/search.json" -o "$work/search.json" || return 1
  if [[ -n "$expected_index" ]]; then
    [[ "$(sha256sum "$work/search.json" | cut -d' ' -f1)" == "$expected_index" ]]
  else
    # Versions published before rollback support lack an index digest.
    jq -e 'type == "array" and length > 0 and all(.[]; .url and .heading and .text)' "$work/search.json" >/dev/null
  fi
}

for attempt in {1..12}; do
  if curl -fsS --max-time 10 -D "$work/headers" "$guide/workflow/" | grep -F "/blob/$revision/" >/dev/null &&
     grep -qi "^content-security-policy: .*script-src 'self' 'nonce-" "$work/headers" &&
     check_index &&
     curl -fsS --max-time 10 "$host/" | grep -F 'class="course" href="/ai-agents-document-tools-tutorial/"' >/dev/null &&
     curl -fsS --max-time 10 "$guide/retrieval/" | grep -F "<link rel=\"canonical\" href=\"$guide/retrieval/\">" >/dev/null &&
     [[ "$(curl -sS --max-time 10 -o /dev/null -w '%{http_code}' "$host/retrieval/")" == 404 ]]; then
    echo "Verified $revision on $host." >> "$GITHUB_STEP_SUMMARY"
    exit 0
  fi
  echo "Waiting for $revision (attempt $attempt of 12)."
  sleep 5
done
echo "::error::The public guide failed its URL, revision, script policy or search index check."
exit 1
