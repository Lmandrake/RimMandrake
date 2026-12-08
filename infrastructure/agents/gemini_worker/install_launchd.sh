#!/usr/bin/env bash
# Install and load the Work Desktop Gemini worker LaunchAgent (macOS).
set -euo pipefail

LABEL="com.mandrake.rimmandrake-gemini-worker"
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
REPO="$(cd "$SCRIPT_DIR/../../.." && pwd)"
TMPL="$SCRIPT_DIR/${LABEL}.plist.tmpl"
DEST="$HOME/Library/LaunchAgents/${LABEL}.plist"

PYTHON3="$(command -v python3)"
AGENT_ROOT="$("$PYTHON3" "$HOME/dev/Lodestar/bin/lib/agent_storage.py")"
STATE_DIR="${AGENT_ROOT}/gemini_worker"
CLEAR_FINDINGS_TOOLS="${HOME}/dev/MandrakeWorkflows/skills/clear-findings/tools"

mkdir -p "$HOME/Library/LaunchAgents" "$STATE_DIR/logs"

"$PYTHON3" - "$TMPL" "$DEST" "$REPO" "$HOME" "$STATE_DIR" "$PYTHON3" <<'PY'
import sys
from xml.sax.saxutils import escape

tmpl_path, dest_path, repo, home, state_dir, py3 = sys.argv[1:7]
with open(tmpl_path, encoding="utf-8") as f:
    text = f.read()
for key, val in (
    ("__REPO__", repo),
    ("__HOME__", home),
    ("__STATE_DIR__", state_dir),
    ("__PYTHON3__", py3),
):
    text = text.replace(key, escape(val))
with open(dest_path, "w", encoding="utf-8") as f:
    f.write(text)
PY

if grep -nE '__[A-Z0-9_]+__' "$DEST"; then
  echo "ERROR: unreplaced placeholders remain in $DEST" >&2
  exit 1
fi

plutil -lint "$DEST"

UID_NUM="$(id -u)"
launchctl bootout "gui/${UID_NUM}/${LABEL}" 2>/dev/null || true
for _ in 1 2 3 4 5 6 7 8 9 10; do
  if ! launchctl print "gui/${UID_NUM}/${LABEL}" >/dev/null 2>&1; then
    break
  fi
  sleep 0.5
done
launchctl bootstrap "gui/${UID_NUM}" "$DEST"
echo "INSTALLED $DEST"
echo "STATE_DIR $STATE_DIR"
echo "CLEAR_FINDINGS_TOOLS $CLEAR_FINDINGS_TOOLS"
launchctl print "gui/${UID_NUM}/${LABEL}" | grep -E 'state =|runs =|last exit code =|pid =' || true
