#!/bin/sh
# Exercise a private checkout without changing permissions in the working tree.
set -eu
umask 077
context=$(mktemp -d)
trap 'rm -rf "$context"' EXIT
mkdir "$context/common" "$context/knowledge"
cp Dockerfile .dockerignore pyproject.toml uv.lock "$context/"
cp main.py fetch_nasa_data.py ingest.py mcp_filesystem.py "$context/"
cp common/*.py "$context/common/"
cp knowledge/*.md "$context/knowledge/"
chmod 600 "$context"/*.py "$context"/common/*.py "$context"/knowledge/*.md

image="nasa-demo-permissions:${context##*/}"
echo "Checking the Docker image with owner-only scripts and notes"
docker build --quiet --tag "$image" "$context"
trap 'rm -rf "$context"; docker image rm "$image" >/dev/null' EXIT

# Exercise the real entry point and retrieval as the image's default user.
answer=$(docker run --rm --read-only --network none "$image" "Artemis I objectives")
printf '%s\n' "$answer" | grep -F 'artemis_i_press_kit.pdf'

# The PDF setup commands use the caller's UID, which can differ from UID 10001.
docker run --rm --read-only --network none --user 12345:12345 --entrypoint sh "$image" -ec '
    for path in *.py common/*.py knowledge/*.md; do
        test -r "$path" || { echo "Cannot read $path" >&2; exit 1; }
    done
'
