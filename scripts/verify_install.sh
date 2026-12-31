#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
root=$PWD
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
uv build --out-dir "$tmp/dist"
uv venv --python 3.12 "$tmp/env"
uv pip install --python "$tmp/env/bin/python" "$tmp"/dist/*.whl
cd "$tmp"
"$tmp/env/bin/python" "$root/scripts/smoke_stdio.py" "$tmp/env/bin/korean-security-mcp"
