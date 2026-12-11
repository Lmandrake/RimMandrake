#!/usr/bin/env python3
"""Selftest of infrastructure/stevedesktop/rm_ssd/pool_margin_check.py, the outcome checks of SteveDesktop's run-clone
pool that run from Archmagi over ssh. Page: design/specs/2026-11-30-stevedesktop-pool-checks/boundary.md. One test
per promise, named as the promise. A fake `ssh` on PATH runs the command here, with HOME at a temp folder that stands
for SteveDesktop's home. Exit 0 green, 1 a red."""
import importlib.util
import json
import os
import shutil
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPT = os.environ.get("POOL_MARGIN_CHECK_UNDER_TEST") or os.path.join(
    HERE, "..", "..", "..", "infrastructure", "stevedesktop", "rm_ssd", "pool_margin_check.py")
FAILS = []
FAKE_SSH = """#!/bin/bash
# the fake ssh: the last argument is the command; FAKE_SSH_FAIL set: the machine cannot be reached
[ -n "$FAKE_SSH_FAIL" ] && { echo "ssh: connect to host: Connection timed out" >&2; exit 255; }
exec bash -c "${@: -1}"
"""


def check(ok, what):
    print("%s %s" % ("PASS" if ok else "FAIL", what))
    if not ok:
        FAILS.append(what)


def load():
    spec = importlib.util.spec_from_file_location("pool_margin_check", SCRIPT)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def room_file(home, at, verdict="ROOM", runs=12):
    st = os.path.join(home, ".local", "state", "rm-ssd")
    os.makedirs(st, exist_ok=True)
    with open(os.path.join(st, "pool_room.json"), "w") as f:
        json.dump({"at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(at)), "verdict": verdict, "runs_it_holds": runs,
                   "free_gb": 31.0, "floor_gb": 12.0, "why": "fixture"}, f)


def t_room_holds_when_the_pool_holds_the_runs(m, home):
    room_file(home, time.time() - 60, "ROOM", 12)
    rc, line = m.room(6)
    check(rc == 0 and "HOLDS" in line, "room-holds-when-the-pool-holds-the-runs: 12 runs, want 6: holds (%s)" % line)
    room_file(home, time.time() - 60, "SHORT", 3)
    rc, line = m.room(6)
    check(rc == 1 and "FAILS" in line, "room-holds-when-the-pool-holds-the-runs: 3 runs, want 6: fails (%s)" % line)


def t_room_could_not_look_on_a_stale_or_missing_reading(m, home):
    room_file(home, time.time() - m.ROOM_MAX_AGE_S - 600, "ROOM", 12)
    rc, line = m.room(6)
    check(rc == 5, "room-could-not-look-on-a-stale-or-missing-reading: a reading older than ROOM_MAX_AGE_S is no "
          "reading (%s)" % line)
    room_file(home, time.time() - 60, "COULD_NOT_LOOK", 0)
    rc, line = m.room(6)
    check(rc == 5, "room-could-not-look-on-a-stale-or-missing-reading: a COULD_NOT_LOOK reading (%s)" % line)
    os.remove(os.path.join(home, ".local", "state", "rm-ssd", "pool_room.json"))
    rc, line = m.room(6)
    check(rc == 5, "room-could-not-look-on-a-stale-or-missing-reading: no reading file (%s)" % line)


def t_trees_counts_the_kept_check_trees(m, home):
    kept = os.path.join(home, "rm", "treecheck-kept")
    rc, line = m.trees(1)
    check(rc == 5, "trees-counts-the-kept-check-trees: no kept-tree folder: could not look (%s)" % line)
    os.makedirs(os.path.join(kept, "rm-treecheck-kept-0"))
    open(os.path.join(kept, "rm-treecheck-kept-0.lock"), "w").close()
    rc, line = m.trees(1)
    check(rc == 0 and "1 kept" in line, "trees-counts-the-kept-check-trees: one tree and its lock: holds (%s)" % line)
    os.makedirs(os.path.join(kept, "rm-treecheck-text"))
    rc, line = m.trees(1)
    check(rc == 1 and "rm-treecheck-text" in line, "trees-counts-the-kept-check-trees: a second tree: fails, named (%s)"
          % line)


def t_margin_reads_a_pool_under_its_floor(m, home):
    bench = os.path.join(home, "rm", "bench", "src", "RimMandrake", "Utils")
    os.makedirs(bench, exist_ok=True)
    with open(os.path.join(bench, "scratch_clone.py"), "w") as f:     # scratch_clone.py pool exits 1 on a breach
        f.write("import json, sys\nprint(json.dumps({'margin_gb': -2.5, 'root_free_gb': 10, 'floor_gb': 12, "
                "'largest_clone_gb': 0.5, 'count': 3, 'root': 'x', 'breach': 1}))\nsys.exit(1)\n")
    rc, line = m.margin(100)
    check(rc == 1 and "-2.50" in line, "margin-reads-a-pool-under-its-floor: a breached pool's reading is a fail, "
          "never could not look (%s)" % line)


FAKE_DH = """import os
def pool_root():
    return os.path.expanduser("~/rm/runs")
def runs_dir():
    return os.path.expanduser("~/runs")
"""


def t_run_after_counts_a_returned_clone(m, home):
    rf = os.path.join(home, "rm", "bench", "src", "RimMandrake", "rimflow")
    os.makedirs(rf, exist_ok=True)
    with open(os.path.join(rf, "detached_helper.py"), "w") as f:
        f.write(FAKE_DH)
    clones, runs = os.path.join(home, "rm", "runs", "clones"), os.path.join(home, "runs")
    os.makedirs(clones, exist_ok=True)
    os.makedirs(runs, exist_ok=True)
    now = time.time()

    def rec(name, result, clone):
        with open(os.path.join(runs, name + ".json"), "w") as f:
            json.dump({"unit": name, "item": "X", "at": now, "result": result, "clone": clone}, f)
    rec("r-fail", "failed (exited 1)", os.path.join(clones, "A.det"))
    outside = os.path.join(home, "elsewhere", "B.det")
    rec("r-elsewhere", "success (exited 0)", outside)
    since = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(now - 60))
    rc, line = m.run_after(since)
    check(rc == 1, "run-after-counts-a-returned-clone: a failed run, and a success whose gone clone was never in the "
          "pool: fails (%s)" % line)
    os.makedirs(outside)
    rc, line = m.run_after(since)
    check(rc == 1, "run-after-counts-a-returned-clone: an existing outside clone on the same device fails (%s)" % line)
    rec("r-ok", "success (exited 0)", os.path.join(clones, "C.det"))      # C.det was returned: gone from the pool now
    rc, line = m.run_after(since)
    check(rc == 0 and "r-ok" in line, "run-after-counts-a-returned-clone: a success whose clone sat in the pool and was "
          "returned since: holds (%s)" % line)


def t_an_unreachable_machine_is_could_not_look(m, home):
    os.environ["FAKE_SSH_FAIL"] = "1"
    try:
        out = [m.room(6), m.trees(1), m.margin(100)]
    finally:
        os.environ.pop("FAKE_SSH_FAIL", None)
    check(all(rc == 5 and "COULD NOT LOOK" in line for rc, line in out),
          "an-unreachable-machine-is-could-not-look: room, trees and margin (%s)" % out)


def main():
    tmp = tempfile.mkdtemp(prefix="poolmargin-", dir=os.path.expanduser("~/.cache"))
    saved = {k: os.environ.get(k) for k in ("HOME", "PATH")}
    try:
        bindir, home = os.path.join(tmp, "bin"), os.path.join(tmp, "home")
        os.makedirs(bindir)
        os.makedirs(home)
        with open(os.path.join(bindir, "ssh"), "w") as f:
            f.write(FAKE_SSH)
        os.chmod(os.path.join(bindir, "ssh"), 0o755)
        os.environ["PATH"] = bindir + os.pathsep + os.environ["PATH"]
        os.environ["HOME"] = home
        m = load()
        for t in (t_room_holds_when_the_pool_holds_the_runs, t_room_could_not_look_on_a_stale_or_missing_reading,
                  t_trees_counts_the_kept_check_trees, t_margin_reads_a_pool_under_its_floor, t_run_after_counts_a_returned_clone,
                  t_an_unreachable_machine_is_could_not_look):
            try:
                t(m, home)
            except Exception as e:      # a crash of one test is a red of that promise, named
                check(False, "%s crashed: %r" % (t.__name__[2:].replace("_", "-"), e))
    finally:
        for k, v in saved.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
        shutil.rmtree(tmp, True)
    print("RESULT: %s" % ("GREEN" if not FAILS else "RED, %d failing" % len(FAILS)))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
