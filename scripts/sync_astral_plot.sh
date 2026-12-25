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

# Commit as an unlinked bot identity. The sync commit is real repository
# history, but it must not inflate the owner's contribution graph and trigger
# a new commit on every polling run.
python3 - "$GENERATED" <<'PY'
import base64
import datetime
import json
import pathlib
import subprocess
import sys
import time

generated = pathlib.Path(sys.argv[1])
repo = "VertinTimekeeper/VertinTimekeeper"
remote_path = "assets/astral-plot-live.svg"


def api(method, path, payload=None):
    command = ["gh", "api", "--method", method, f"repos/{repo}/{path}"]
    if payload is not None:
        command += ["--input", "-"]
    last = ""
    for attempt in range(6):
        result = subprocess.run(
            command,
            input=None if payload is None else json.dumps(payload),
            text=True,
            capture_output=True,
        )
        if result.returncode == 0:
            return json.loads(result.stdout)
        last = result.stderr or result.stdout
        if any(token in last for token in ("EOF", "timeout", "TLS", "connection reset", "502", "503")):
            time.sleep(1 + attempt)
            continue
        break
    raise RuntimeError(last)


head = api("GET", "git/ref/heads/main")["object"]["sha"]
base_tree = api("GET", f"git/commits/{head}")["tree"]["sha"]
blob = api(
    "POST",
    "git/blobs",
    {
        "content": base64.b64encode(generated.read_bytes()).decode("ascii"),
        "encoding": "base64",
    },
)
tree = api(
    "POST",
    "git/trees",
    {
        "base_tree": base_tree,
        "tree": [
            {
                "path": remote_path,
                "mode": "100644",
                "type": "blob",
                "sha": blob["sha"],
            }
        ],
    },
)
now = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
identity = {"name": "Astral Plot Bot", "email": "astral-plot-bot@users.noreply.github.com", "date": now}
commit = api(
    "POST",
    "git/commits",
    {
        "message": "chore: sync Astral Plot with live GitHub activity",
        "tree": tree["sha"],
        "parents": [head],
        "author": identity,
        "committer": identity,
    },
)
api("PATCH", "git/refs/heads/main", {"sha": commit["sha"], "force": False})
print(commit["html_url"])
PY

print -r -- "$(date -u +%Y-%m-%dT%H:%M:%SZ) synced"
