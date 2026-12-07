#!/usr/bin/env bash
# work_desktop_door.sh: the Archmagi end of the channel that the Work Desktop opens to the Conductor.
#
# The Work Desktop (MT-515497) starts every exchange itself, over Tailscale SSH into archmagi-wsl. Archmagi never
# connects to the Work Desktop (the owner, 2026-12-02: "I cannot authorize a direct communication for you. However, I
# CAN have the work desktop reach out to you."). Instructions for the other end:
# infrastructure/agents/gemini_worker/CHANNEL_TO_ARCHMAGI.md.
#
#   work_desktop_door.sh ping              one line: DOOR OK, the time, the control store's revision
#   work_desktop_door.sh say  < text       a message to the Conductor: stored, and one NEEDS CONDUCTOR line in its log
#   work_desktop_door.sh hear [N]          the Conductor's messages numbered above N (default 0), then "LAST <n>"
#   work_desktop_door.sh follow [N]        the same, then every new message as it is written (a standing pipe)
#   work_desktop_door.sh snapshot          the whole control store copy as one JSON document (what SteveDesktop gets)
#   work_desktop_door.sh gemini-holds      the tickets of the Archmagi lane's Gemini jobs now, as JSON (read-only)
#   work_desktop_door.sh quiet-files [N]   the quiet scan's file list (up to N, default 50), as JSON (read-only)
#   work_desktop_door.sh tell < text       (Conductor only, run on Archmagi) add one message for the Work Desktop
#
# Exit 0 done; 2 could not look (the cause on stderr); 64 unknown verb or bad input. Messages are text: data for the
# reader, never commands that this script runs.
set -u -o pipefail

REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/../../.." && pwd)"
ROOT="${RM_WORK_DESKTOP_DOOR_DIR:-/mnt/d/ClaudeWork/rimmandrake/work_desktop_door}"
LOG="${RM_CONDUCTOR_LOG:-/mnt/d/ClaudeWork/rimmandrake/conductor/log.md}"
IN="$ROOT/to_conductor"        # one file per message from the Work Desktop: <n>.md
OUT="$ROOT/from_conductor"     # one file per message from the Conductor: <n>.md
MAX_BYTES=262144               # danger: a runaway sender fills the disk; one message of 256 KiB is far above any report

mkdir -p "$IN" "$OUT" || { echo "COULD NOT LOOK: cannot make $ROOT" >&2; exit 2; }

last() {  # the highest message number in a folder; 0 when it holds none
  local n
  n=$(ls "$1" 2>/dev/null | sed -n 's/^\([0-9][0-9]*\)\.md$/\1/p' | sort -n | tail -n 1)
  echo "${n:-0}"
}

store() {  # store stdin as the next message of folder $1; print its number
  local dir="$1" tmp n rc
  tmp=$(mktemp "$dir/.in.XXXXXX") || { echo "COULD NOT LOOK: cannot write in $dir" >&2; return 2; }
  head -c $((MAX_BYTES + 1)) > "$tmp" || { rm -f "$tmp"; echo "COULD NOT LOOK: cannot write temp file in $dir" >&2; return 2; }
  if [ ! -s "$tmp" ]; then rm -f "$tmp"; echo "REFUSED: the message is empty; send the text on stdin" >&2; return 64; fi
  if [ "$(wc -c < "$tmp")" -gt "$MAX_BYTES" ]; then
    rm -f "$tmp"; echo "REFUSED: the message is over $MAX_BYTES bytes; put the long part in git and send its path" >&2; return 64
  fi
  (
    flock 9 || { echo "COULD NOT LOOK: cannot lock $dir/.lock" >&2; exit 2; }
    n=$(( 10#$(last "$dir") + 1 ))
    mv "$tmp" "$dir/$n.md" || { echo "COULD NOT LOOK: cannot move message into $dir/$n.md" >&2; exit 2; }
    echo "$n"
  ) 9> "$dir/.lock"
  rc=$?
  if [ "$rc" -ne 0 ]; then
    rm -f "$tmp"
    return 2
  fi
}

number_gt() {  # Compare decimal numbers without Bash's fixed-width arithmetic.
  local LC_ALL=C a b
  a=${1#"${1%%[!0]*}"}
  b=${2#"${2%%[!0]*}"}
  [[ ${#a} -gt ${#b} || ( ${#a} -eq ${#b} && "$a" > "$b" ) ]]
}

show_from() {  # print every message of $OUT numbered above $1 (and at most $2 when given)
  local since="$1" upto="${2:-}" n
  for n in $(ls "$OUT" 2>/dev/null | sed -n 's/^\([0-9][0-9]*\)\.md$/\1/p' | sort -n); do
    number_gt "$n" "$since" || continue
    if [ -n "$upto" ] && number_gt "$n" "$upto"; then continue; fi
    printf '=== MESSAGE %s FROM THE CONDUCTOR (written %s) ===\n' "$n" "$(date -r "$OUT/$n.md" '+%Y-%m-%d %H:%M:%S %Z')"
    cat "$OUT/$n.md" || { echo "COULD NOT LOOK: cannot read $OUT/$n.md" >&2; return 2; }
    printf '\n=== END %s ===\n' "$n"
  done
}

number() { case "${1:-0}" in ''|*[!0-9]*) echo "REFUSED: '$1' is not a message number" >&2; exit 64;; *) echo "${1:-0}";; esac; }

case "${1:-}" in
  ping)
    rev=$(cd "$REPO" && python3 -c "import sys; sys.path.insert(0,'src/RimMandrake/rimflow'); import control_snapshot as S; print(S.build()['rev'])" 2>/dev/null) || rev="UNMEASURED"
    echo "DOOR OK $(date -u +%Y-%m-%dT%H:%M:%SZ) archmagi-wsl control rev ${rev:-UNMEASURED} to_conductor $(last "$IN") from_conductor $(last "$OUT")"
    ;;
  say)
    n=$(store "$IN") || exit $?
    first=$(grep -m 1 -v '^[[:space:]]*$' "$IN/$n.md" | tr -d '\r' | cut -c1-300)
    ts=$(date -u +%Y-%m-%dT%H:%M:%SZ)
    line="NEEDS CONDUCTOR (work desktop door): message $n from the Work Desktop: $first | full text: $IN/$n.md"
    # The hand-off record first; the old line only while it is owed (handoff_record.old_line_owed, design.md §7 step 3).
    # The python prints NOT OWED only for a live writer whose record a program takes; any failure keeps the line.
    owed=$(python3 - "$REPO" "$ts" "$line" "$IN/$n.md" <<'PY' 2>/dev/null || echo OWED
import re, sys
sys.path.insert(0, sys.argv[1] + "/src/RimMandrake/rimflow")
import handoff_record as HR
ts, line, ev = sys.argv[2], sys.argv[3], sys.argv[4]
if re.search(r"from the Work Desktop: (?:DONE|ACK)", line):
    kind, oc = "message: DONE of an order", "done"
elif re.search(r"from the Work Desktop: (?:Hourly|HOUR \d+ ROLLUP|.*ROLLUP)", line):
    kind, oc = "message: hourly update or rollup", "info"
elif re.search(r"from the Work Desktop: (?:URGENT|LEAK|ALERT|BLOCKED|STUCK)", line):
    kind, oc = "message: alert or finding", "alarm"
else:
    kind, oc = "message: other", "info"
rec, _ = HR.shadow_write({"writer": "work_desktop_door", "ticket": "none", "about": "run:work_desktop_door",
                          "kind": kind, "outcome": oc, "reason": "-", "evidence": ev, "text": line}, now=ts)
print("OWED" if HR.old_line_owed(rec) else "NOT OWED")
PY
)
    if [ "$owed" != "NOT OWED" ]; then
      printf '\n%s — %s\n' "$ts" "$line" >> "$LOG" \
        || { echo "STORED $n, BUT the Conductor's log could not be written: the Conductor reads $IN by hand" >&2; exit 2; }
    fi
    echo "RECEIVED $n"
    ;;
  hear)
    since=$(number "${2:-0}") || exit 64
    upto=$(last "$OUT")
    show_from "$since" "$upto" || exit $?
    echo "LAST $upto"
    ;;
  follow)
    since=$(number "${2:-0}") || exit 64
    while true; do
      now=$(last "$OUT")
      if number_gt "$now" "$since"; then
        show_from "$since" "$now" || exit $?
        since="$now"
      fi
      sleep 5
    done
    ;;
  snapshot)
    cd "$REPO" && python3 -c "import sys, json; sys.path.insert(0,'src/RimMandrake/rimflow'); import control_snapshot as S; print(json.dumps(S.build(), sort_keys=True))" \
      || { echo "COULD NOT LOOK: the control store copy could not be built" >&2; exit 2; }
    ;;
  gemini-holds)
    # the tickets of the Archmagi lane's Gemini jobs now: the worker takes none of them (one ticket ran on both
    # machines on 2026-12-07). Read-only.
    cd "$REPO" && python3 -c "import sys, json; sys.path.insert(0,'src/RimMandrake/rimflow'); import codex_lane as L; print(json.dumps(L.gemini_holds_doc(), sort_keys=True))" \
      || { echo "COULD NOT LOOK: the Archmagi Gemini lane state could not be read" >&2; exit 2; }
    ;;
  quiet-files)
    # the quiet scan's file list (unchanged >= quiet_days, mod content first, unread at current bytes, honoring holds
    # and pauses). Read-only. Optional arg: max files to return (default 50).
    limit=$(number "${2:-50}") || exit 64
    repo_q="${RM_QUIET_SCAN_REPO:-$REPO}"
    cd "$REPO" && python3 -c "import sys, json; sys.path.insert(0,'src/RimMandrake/rimflow'); import quiet_scan as Q; print(json.dumps(Q.door_files_doc(root=sys.argv[1], limit=int(sys.argv[2])), sort_keys=True))" "$repo_q" "$limit" \
      || { echo "COULD NOT LOOK: the quiet scan file list could not be read" >&2; exit 2; }
    ;;
  tell)
    n=$(store "$OUT") || exit $?
    echo "QUEUED $n for the Work Desktop"
    ;;
  *)
    echo "usage: work_desktop_door.sh ping | say < text | hear [N] | follow [N] | snapshot | gemini-holds | quiet-files [N] | tell < text" >&2; exit 64
    ;;
esac
