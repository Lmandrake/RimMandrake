#!/usr/bin/env bash
# findings_judge.sh - the daily findings judge (and Friday memory sweep) that replaced FOUNDRY's window duty.
# Owner by card 2026-11-02: "What should happen to FOUNDRY? -> Retire it (Recommended)" ("the daily findings read
# becomes a scheduled job"). Run by rm-findings-judge.timer on BENCH's clone. Model: opus (Agent_Policy.md: its
# decisions become recorded facts other work cites). Reading: $OUT/last.json, written on every run, ok or not.
set -uo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../../.." && pwd)"
OUT="${FINDINGS_JUDGE_OUT:-/mnt/d/ClaudeWork/rimmandrake/findings_judge}"
MODEL="${FINDINGS_JUDGE_MODEL:-opus}"
mkdir -p -- "$OUT" || exit 2
OUT="$(CDPATH= cd -- "$OUT" && pwd)" || exit 2
cd "$ROOT" || exit 2
export AGENT_SEAT=BENCH RIMFLOW_SEAT=BENCH
started="$(date -u +%Y-%m-%dT%H:%M:%SZ)"
./sync >"$OUT/sync.last" 2>&1 || true
prompt="$(cat src/RimMandrake/Utils/findings_judge_prompt.md)"
friday=false
if [ "$(date +%u)" = 5 ] || [ "${FINDINGS_JUDGE_FRIDAY:-}" = 1 ]; then
  friday=true
  prompt="$prompt
$(cat src/RimMandrake/Utils/findings_judge_friday.md)"
fi
# the title from the one door (job_title.py): intention and detail in words, never a bare clock number
what="daily findings of ${started%%T*}"
$friday && what="Friday memory sweep and $what"
src/RimMandrake/Utils/claude_bounded.sh -p "$prompt" --model "$MODEL" \
  --name "$(python3 src/RimMandrake/rimflow/job_title.py name "Findings judge" "$what")" \
  --effort "$(python3 src/RimMandrake/rimflow/effort.py level --model "$MODEL")" \
  --output-format json --dangerously-skip-permissions >"$OUT/run.json" 2>"$OUT/run.err"
rc=$?
python3 - "$OUT" "$started" "$rc" "$friday" "$MODEL" <<'PY'
import json, sys, time
out, started, rc, friday, model = sys.argv[1], sys.argv[2], int(sys.argv[3]), sys.argv[4] == "true", sys.argv[5]
try:
    res = json.load(open(out + "/run.json"))
    text = str(res.get("result") or "")
    cost = res.get("total_cost_usd")
except (OSError, ValueError):
    text, cost = "", None
line = next((ln for ln in reversed(text.splitlines()) if ln.startswith("JUDGED ")), None)
rec = {"started": started, "ended": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "rc": rc, "friday": friday,
       "model": model, "ok": rc == 0 and line is not None, "judged": line, "cost_usd": cost}
json.dump(rec, open(out + "/last.json", "w"), indent=1)
with open(out + "/history.jsonl", "a") as f:
    f.write(json.dumps(rec) + "\n")
print(json.dumps(rec))
PY
# an account death (usage limit / 429) retries ONCE after the reset, not 24 h later on the timer
# (ROLE_RUNS_BUILD_RESUME_AFTER_ACCOUNT_LOSS); the retry runs with FINDINGS_JUDGE_RETRY=1, so it schedules none
if [ "$rc" != 0 ] && [ -z "${FINDINGS_JUDGE_RETRY:-}" ] && \
   verdict="$(python3 src/RimMandrake/Utils/findings_judge_retry.py decide "$OUT/run.json")"; then
  wait_s="$(echo "$verdict" | awk '{print $2}')"
  unit=rm-findings-judge-retry     # one name: systemd-run refuses a second retry while one is pending
  # a wall-clock due time, never --on-active: every daemon-reload restarts an OnActiveSec count
  due="$(python3 -c 'import sys, time; print(time.strftime("%Y-%m-%d %H:%M:%S UTC", time.gmtime(time.time() + int(sys.argv[1]))))' "$wait_s")"
  "${FINDINGS_JUDGE_SYSTEMD_RUN:-systemd-run}" --user --quiet --collect --unit "$unit" --on-calendar="$due" \
    --timer-property=AccuracySec=1s --timer-property=RemainAfterElapse=no \
    --working-directory "$ROOT" --setenv FINDINGS_JUDGE_RETRY=1 --setenv "PATH=$PATH" \
    --setenv "FINDINGS_JUDGE_OUT=$OUT" --setenv "FINDINGS_JUDGE_MODEL=$MODEL" \
    -- "$ROOT/src/RimMandrake/Utils/findings_judge.sh" >"$OUT/retry.last" 2>&1
  src=$?
  echo "{\"at\": \"$(date -u +%Y-%m-%dT%H:%M:%SZ)\", \"verdict\": \"$verdict\", \"unit\": \"$unit\", \"systemd_run_rc\": $src}" \
    >>"$OUT/retries.jsonl"
fi
exit "$rc"
