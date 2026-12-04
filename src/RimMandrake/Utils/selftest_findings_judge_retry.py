#!/usr/bin/env python3
"""ROLE_RUNS_BUILD_RESUME_AFTER_ACCOUNT_LOSS, the findings judge half: an account death retries ONCE after the reset
(findings_judge_retry.decide), and findings_judge.sh schedules exactly that one retry. The script runs for real in a
temp tree whose claude_bounded.sh, sync and systemd-run are fakes; nothing touches systemd or the clone."""
import json
import os
import shlex
import shutil
import subprocess
import sys
import tempfile
from datetime import datetime, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import findings_judge_retry as FR  # noqa: E402

FAILS = []
NOW = 1_793_808_000.0     # 2026-11-04T14:40Z, inside the measured outage
OUTAGE = {"type": "result", "subtype": "success", "is_error": True, "terminal_reason": "api_error",
          "api_error_status": 429, "api_error": "usage_limit_reached", "total_cost_usd": 0,
          "result": "You've hit your weekly limit · resets 12pm (America/Los_Angeles)"}
GOOD = {"type": "result", "subtype": "success", "is_error": False, "total_cost_usd": 1.2,
        "result": "work\nJUDGED 4 findings"}


def check(name, ok):
    if not ok:
        FAILS.append(name)
    print(("ok   " if ok else "FAIL ") + name)


def test_decide():
    verdict = FR.decide(OUTAGE, NOW)
    reset = FR.RL.limit_reset_at(OUTAGE["result"], NOW)
    check("the outage result retries at its reset", verdict[0] == "RETRY" and reset is not None
          and verdict[1] == int(reset + FR.RETRY_MARGIN_S - NOW) and verdict[2] == "usage_limit_reached")
    check("12pm Los Angeles is 20:00Z that day", reset == 1_793_822_400.0)
    check("no reset named: RESUME_WAIT_S", FR.decide({"is_error": True, "api_error_status": 429}, NOW)
          == ("RETRY", FR.RL.RESUME_WAIT_S, "429"))
    check("a good run does not retry", FR.decide(GOOD, NOW)[0] == "NO")
    check("an auth death does not retry", FR.decide({"is_error": True, "terminal_reason": "api_error",
                                                     "result": "Failed to authenticate: OAuth session expired"}, NOW)[0] == "NO")


def tree(d, result, rc):
    u = os.path.join(d, "src", "RimMandrake", "Utils")
    os.makedirs(u)
    for f in ("findings_judge.sh", "findings_judge_retry.py", "findings_judge_prompt.md", "findings_judge_friday.md"):
        shutil.copy(os.path.join(HERE, f), u)
    for name in os.listdir(HERE):            # rimflow imports Utils helpers (account_stop_notice, rmpaths, ...)
        if name.endswith(".py") and not os.path.exists(os.path.join(u, name)):
            os.symlink(os.path.join(HERE, name), os.path.join(u, name))
    for pkg in ("rimflow", "contracts"):     # role_launch (the classifier) and what it imports
        os.symlink(os.path.join(HERE, "..", pkg), os.path.join(d, "src", "RimMandrake", pkg))
    fake = {os.path.join(u, "claude_bounded.sh"): "#!/bin/sh\ncat <<'J'\n%s\nJ\nexit %d\n" % (json.dumps(result), rc),
            os.path.join(d, "sync"): "#!/bin/sh\nexit 0\n",
            os.path.join(d, "systemd-run"): "#!/bin/sh\necho \"$@\" >> \"%s/calls\"\n" % d}
    for p, body in fake.items():
        with open(p, "w") as f:
            f.write(body)
        os.chmod(p, 0o755)


def run(result, rc, retry=False):
    d = tempfile.mkdtemp(prefix="fjr_")
    try:
        tree(d, result, rc)
        out = os.path.join(d, "out")
        env = dict(os.environ, FINDINGS_JUDGE_OUT=out, FINDINGS_JUDGE_SYSTEMD_RUN=os.path.join(d, "systemd-run"))
        # macOS date supports the timestamp reads here, but rejects GNU date -d.
        date = os.path.join(d, "date")
        with open(date, "w", encoding="utf-8") as f:
            f.write("#!/bin/sh\n[ \"$1\" = -u ] && [ \"$2\" = -d ] && exit 1\n"
                    f"exec {shlex.quote(shutil.which('date'))} \"$@\"\n")
        os.chmod(date, 0o755)
        env["PATH"] = d + os.pathsep + env["PATH"]
        env.pop("FINDINGS_JUDGE_RETRY", None)
        if retry:
            env["FINDINGS_JUDGE_RETRY"] = "1"
        p = subprocess.run(["bash", os.path.join(d, "src", "RimMandrake", "Utils", "findings_judge.sh")], env=env,
                           capture_output=True, text=True, timeout=120)
        calls_p = os.path.join(d, "calls")
        calls = open(calls_p, encoding="utf-8").read().splitlines() if os.path.exists(calls_p) else []
        retries_p = os.path.join(out, "retries.jsonl")
        retries = open(retries_p, encoding="utf-8").read().splitlines() if os.path.exists(retries_p) else []
        with open(os.path.join(out, "last.json"), encoding="utf-8") as fh:
            last = json.load(fh)
        return p.returncode, calls, retries, last
    finally:
        shutil.rmtree(d, ignore_errors=True)


def due_matches_verdict(call, retries):
    """The armed due time, read back as UTC, sits the verdict's seconds after the retries.jsonl stamp, and the
    verdict's wait matches decide(OUTAGE, at) (not a silent ImportError fallback to RESUME_WAIT_S)."""
    if "--on-calendar=" not in call or not retries:
        return False
    text = call.split("--on-calendar=")[1].split(" --")[0]
    if not text.endswith(" UTC"):
        return False
    due = datetime.strptime(text, "%Y-%m-%d %H:%M:%S UTC").replace(tzinfo=timezone.utc).timestamp()
    rec = json.loads(retries[0])
    at = datetime.strptime(rec["at"], "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc).timestamp()
    wait = int(rec["verdict"].split()[1])
    want = FR.decide(OUTAGE, at)[1]
    return wait >= 60 and abs(wait - want) <= 5 and abs(due - at - wait) <= 5


def test_relative_output():
    with tempfile.TemporaryDirectory(prefix="fjr_relative_") as d:
        root = os.path.join(d, "repo")
        tree(root, GOOD, 0)
        script = os.path.join(root, "src", "RimMandrake", "Utils", "findings_judge.sh")
        env = dict(os.environ, FINDINGS_JUDGE_OUT="judge-output", FINDINGS_JUDGE_RETRY="1")
        p = subprocess.run(["bash", script], cwd=d, env=env, capture_output=True, text=True, timeout=120)
        last = os.path.join(d, "judge-output", "last.json")
        recorded = False
        if os.path.isfile(last):
            with open(last, encoding="utf-8") as f:
                recorded = json.load(f)["ok"]
        check("relative output is written under the caller's working directory", p.returncode == 0 and recorded)


def test_script():
    test_relative_output()
    rc, calls, retries, last = run(OUTAGE, 1)
    check("an account death schedules exactly one retry", len(calls) == 1 and len(retries) == 1)
    c = calls[0] if calls else ""
    check("the retry is a user timer running the same script, marked as the retry",
          "--user" in c and "FINDINGS_JUDGE_RETRY=1" in c and c.endswith("findings_judge.sh"))
    # every daemon-reload restarts an OnActiveSec count (FINDINGS_RETRY_FIX_RELOAD_RESETS_THE_WAIT), so the wait is a due time
    check("the retry is armed at a wall-clock due time, never a count a reload restarts",
          "--on-calendar=" in c and "--on-active" not in c)
    check("one fixed unit name, so systemd refuses a second pending retry", "--unit rm-findings-judge-retry " in c)
    check("the elapsed timer unloads, so the next outage's retry is not refused", "RemainAfterElapse=no" in c)
    check("a one-shot due time fires when due, not on the calendar default's minute", "AccuracySec=1s" in c)
    check("its wait is the decided one", due_matches_verdict(c, retries))
    check("the run still reads failed", rc == 1 and not last["ok"])
    rc, calls, retries, _ = run(OUTAGE, 1, retry=True)
    check("the retry itself schedules none (one retry only)", rc == 1 and not calls and not retries)
    rc, calls, _, last = run(GOOD, 0)
    check("a good run schedules none", rc == 0 and not calls and last["ok"])
    rc, calls, _, _ = run({"is_error": True, "result": "some other failure"}, 1)
    check("a non-account failure schedules none", rc == 1 and not calls)


def main():
    test_decide()
    test_script()
    print("%d FAIL" % len(FAILS) if FAILS else "ALL PASS")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
