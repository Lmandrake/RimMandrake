#!/usr/bin/env python3
"""selftest_verified_pointer_data_follows_code.py -- a runner clone holds a store_setting data file with its code.

The instance, 2026-12-08 11:41-12:41 PST: rm-selftests-nightly-catchup failed hourly in ~/rm/dispatch. The overlay held
a reader at the older verified bytes while its rules file (not code) stood at HEAD's new store_setting
form; the old code read it as "missing value" (OPS_TIMER_REPAIR_PRXC_XKGA). Real git in a temp repo: the pointer's
commit has old py+json; HEAD changes both. _wanted must name both files (the json laid with its code), and a json
changed with no code change is left at HEAD."""
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import verified_pointer as VP  # noqa: E402

FAILS = []


def check(ok, msg):
    print(("PASS " if ok else "FAIL ") + msg)
    if not ok:
        FAILS.append(msg)


def git(repo, *a):
    return subprocess.run(["git", "-C", repo, "-c", "user.name=t", "-c", "user.email=t@t", *a],
                          check=True, capture_output=True, text=True).stdout.strip()


def put(repo, rel, text):
    p = os.path.join(repo, rel)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w", encoding="utf-8") as f:
        f.write(text)


def main():
    repo = tempfile.mkdtemp(prefix="vp_data_")
    git(repo, "init", "-q", "-b", "main")
    py, js = "src/RimMandrake/Utils/ops_watch.py", "src/RimMandrake/Utils/ops_watch_rules.json"
    for rel in (py, js):
        put(repo, rel, "old\n")
    git(repo, "add", "-A"); git(repo, "commit", "-qm", "pointer")
    pointer = git(repo, "rev-parse", "HEAD")
    put(repo, py, "new\n"); put(repo, js, "new\n")
    git(repo, "add", "-A"); git(repo, "commit", "-qm", "head")
    want, why = VP._wanted(repo, pointer, git(repo, "rev-parse", "HEAD"))
    check(why is None, "no refusal (%r)" % why)
    check(py in want and js in want, "ops_watch_rules.json is held with ops_watch.py (got %s)" % sorted(want))

    git(repo, "restore", "--source", pointer, "--", py)
    git(repo, "add", "-A")
    git(repo, "commit", "-qm", "rules data only relative to pointer")
    want, why = VP._wanted(repo, pointer, git(repo, "rev-parse", "HEAD"))
    check(why is None, "no refusal for a rules data-only change (%r)" % why)
    check(js not in want, "ops_watch_rules.json alone, its code unchanged, stays at HEAD")

    # 2026-12-08 blind read of 88faedc870: dispatcher_schedule.json moved values to the store too, with
    # no RULES_OF pair; the held seat_restart.py read the quiet restart as off.
    # dispatcher_schedule.json has two readers: a change to either holds it.
    dp, sp = "src/RimMandrake/rimflow/dispatcher.py", "src/RimMandrake/rimflow/seat_restart.py"
    dj = "src/RimMandrake/rimflow/dispatcher_schedule.json"
    for rel in (dp, sp, dj):
        put(repo, rel, "old\n")
    git(repo, "add", "-A"); git(repo, "commit", "-qm", "pointer two")
    pointer = git(repo, "rev-parse", "HEAD")
    put(repo, sp, "new\n"); put(repo, dj, "new\n")  # dispatcher.py unchanged
    git(repo, "add", "-A"); git(repo, "commit", "-qm", "head two")
    want, why = VP._wanted(repo, pointer, git(repo, "rev-parse", "HEAD"))
    check(why is None, "no refusal for the schedule change (%r)" % why)
    check(dj in want, "dispatcher_schedule.json is held when seat_restart.py, one of its readers, changed (got %s)"
          % sorted(want))
    git(repo, "restore", "--source", pointer, "--", sp)
    git(repo, "add", "-A"); git(repo, "commit", "-qm", "data only")
    want, why = VP._wanted(repo, pointer, git(repo, "rev-parse", "HEAD"))
    check(dj not in want, "dispatcher_schedule.json alone stays at HEAD (got %s)"
          % sorted(want))
    put(repo, dp, "new\n")  # seat_restart.py remains at the pointer
    git(repo, "add", "--", dp)
    git(repo, "commit", "-qm", "dispatcher and schedule changed relative to pointer")
    want, why = VP._wanted(repo, pointer, git(repo, "rev-parse", "HEAD"))
    check(why is None, "no refusal for the dispatcher/schedule change (%r)" % why)
    check(dj in want, "dispatcher_schedule.json is held when dispatcher.py, one of its readers, changed (got %s)"
          % sorted(want))

    # 2026-12-23: the public mod roadmap stood still for 24 minutes: the held mod_roadmap.py read the new plan, KeyError.
    rp, rj, rh = ("src/RimMandrake/Utils/mod_roadmap." + x for x in ("py", "json", "html"))
    for rel in (rp, rj, rh):
        put(repo, rel, "old\n")
    git(repo, "add", "-A"); git(repo, "commit", "-qm", "pointer three")
    pointer = git(repo, "rev-parse", "HEAD")
    put(repo, rj, "new\n")
    git(repo, "add", "-A"); git(repo, "commit", "-qm", "plan only")
    want, why = VP._wanted(repo, pointer, git(repo, "rev-parse", "HEAD"))
    check(why is None and rj not in want, "a hand edit of the roadmap plan alone stays at HEAD (got %s)" % sorted(want))
    put(repo, rp, "new\n"); put(repo, rh, "new\n")
    git(repo, "add", "-A"); git(repo, "commit", "-qm", "roadmap code, plan and template")
    want, why = VP._wanted(repo, pointer, git(repo, "rev-parse", "HEAD"))
    check(why is None and {rp, rj, rh} <= set(want), "the roadmap's plan and template are held with its code (got %s)" % sorted(want))
    print("FAIL" if FAILS else "PASS", "selftest_verified_pointer_data_follows_code")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
