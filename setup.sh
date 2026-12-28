#!/bin/sh
set -eu
cd "$(dirname "$0")"
if ! command -v uv >/dev/null 2>&1; then
    echo "Install uv from https://docs.astral.sh/uv/ and run make setup again." >&2
    exit 1
fi
uv sync --locked
echo 'Ready. Run make run for local Q&A or make test to check the installation.'
