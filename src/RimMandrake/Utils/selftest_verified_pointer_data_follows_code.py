#!/usr/bin/env python3
"""selftest_verified_pointer_data_follows_code.py -- a runner clone holds a store_setting data file with its code.

The instance, 2026-12-08 11:41-12:41 PST: rm-selftests-nightly-catchup failed hourly in ~/rm/dispatch. The overlay held
testing_policy.py at the older verified bytes while testing_policy.json (not code) stood at HEAD's new store_setting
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
    py, js = "src/RimMandrake/rimflow/testing_policy.py", "src/RimMandrake/rimflow/testing_policy.json"
    lp, lj = "src/RimMandrake/rimflow/list_dispatch.py", "src/RimMandrake/rimflow/list_dispatch.json"
    for rel in (py, js, lp, lj):
        put(repo, rel, "old\n")
    git(repo, "add", "-A"); git(repo, "commit", "-qm", "pointer")
    pointer = git(repo, "rev-parse", "HEAD")
    put(repo, py, "new\n"); put(repo, js, "new\n"); put(repo, lj, "new\n")   # list_dispatch.py unchanged
    git(repo, "add", "-A"); git(repo, "commit", "-qm", "head")
    want, why = VP._wanted(repo, pointer, git(repo, "rev-parse", "HEAD"))
    check(why is None, "no refusal (%r)" % why)
    check(py in want and js in want, "testing_policy.json is held with testing_policy.py (got %s)" % sorted(want))
    check(lj not in want, "list_dispatch.json alone, its code unchanged, stays at HEAD")

    git(repo, "restore", "--source", pointer, "--", py, lj)
    git(repo, "add", "-A")
    git(repo, "commit", "-qm", "testing policy data only relative to pointer")
    want, why = VP._wanted(repo, pointer, git(repo, "rev-parse", "HEAD"))
    check(why is None, "no refusal for a testing policy data-only change (%r)" % why)
    check(js not in want, "testing_policy.json alone, its code unchanged, stays at HEAD")

    # 2026-12-08 blind read of 88faedc870: modledger.json and dispatcher_schedule.json moved values to the store too, with
    # no RULES_OF pair; the held modledger.py raised KeyError and the held seat_restart.py read the quiet restart as off.
    # dispatcher_schedule.json has two readers: a change to either holds it.
    mp, mj = "src/RimMandrake/rimflow/modledger.py", "src/RimMandrake/rimflow/modledger.json"
    dp, sp = "src/RimMandrake/rimflow/dispatcher.py", "src/RimMandrake/rimflow/seat_restart.py"
    dj = "src/RimMandrake/rimflow/dispatcher_schedule.json"
    for rel in (mp, mj, dp, sp, dj):
        put(repo, rel, "old\n")
    git(repo, "add", "-A"); git(repo, "commit", "-qm", "pointer two")
    pointer = git(repo, "rev-parse", "HEAD")
    put(repo, mp, "new\n"); put(repo, mj, "new\n"); put(repo, sp, "new\n"); put(repo, dj, "new\n")  # dispatcher.py unchanged
    git(repo, "add", "-A"); git(repo, "commit", "-qm", "head two")
    want, why = VP._wanted(repo, pointer, git(repo, "rev-parse", "HEAD"))
    check(why is None, "no refusal for the modledger/schedule change (%r)" % why)
    check(mj in want, "modledger.json is held with modledger.py (got %s)" % sorted(want))
    check(dj in want, "dispatcher_schedule.json is held when seat_restart.py, one of its readers, changed (got %s)"
          % sorted(want))
    git(repo, "restore", "--source", pointer, "--", mp, sp)
    git(repo, "add", "-A"); git(repo, "commit", "-qm", "data only")
    want, why = VP._wanted(repo, pointer, git(repo, "rev-parse", "HEAD"))
    check(mj not in want and dj not in want, "modledger.json and dispatcher_schedule.json alone stay at HEAD (got %s)"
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
