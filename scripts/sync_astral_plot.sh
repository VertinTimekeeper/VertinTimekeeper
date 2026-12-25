#!/bin/zsh
set -euo pipefail

export PATH="/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin"
export LANG="en_US.UTF-8"

WORKDIR="$(cd "$(dirname "$0")/.." && pwd)"
REPO="VertinTimekeeper/VertinTimekeeper"
REMOTE_PATH="assets/astral-plot-live.svg"
GENERATED="$(mktemp)"
REMOTE_COPY="$(mktemp)"
trap 'rm -f "$GENERATED" "$REMOTE_COPY"' EXIT

cd "$WORKDIR"

# The generator reads GitHub's real contribution calendar and account metrics.
python3 scripts/generate_astral_plot.py \
  --login VertinTimekeeper \
  --avatar assets/astral-avatar.jpg \
  --output "$GENERATED"

gh api "repos/$REPO/contents/$REMOTE_PATH" \
  -H "Accept: application/vnd.github.raw+json" > "$REMOTE_COPY"

if cmp -s "$GENERATED" "$REMOTE_COPY"; then
  print -r -- "$(date -u +%Y-%m-%dT%H:%M:%SZ) no data change"
  exit 0
fi

REMOTE_SHA="$(gh api "repos/$REPO/contents/$REMOTE_PATH" --jq .sha)"
python3 - "$GENERATED" "$REMOTE_SHA" <<'PY' | gh api --method PUT "repos/$REPO/contents/$REMOTE_PATH" --input - --jq '.commit.html_url'
import base64
import json
import pathlib
import sys

content, sha = sys.argv[1], sys.argv[2]
print(json.dumps({
    "message": "chore: sync Astral Plot with live GitHub activity",
    "content": base64.b64encode(pathlib.Path(content).read_bytes()).decode("ascii"),
    "sha": sha,
    "branch": "main",
}))
PY

print -r -- "$(date -u +%Y-%m-%dT%H:%M:%SZ) synced"
