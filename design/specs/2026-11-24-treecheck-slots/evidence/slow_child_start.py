#!/usr/bin/env python3
"""Read the case a-check-under-a-held-slot-never-waits-again with every gate child's start slowed by SLOW_START_S
(a sitecustomize.py on PYTHONPATH sleeps in each `python -c` process: the DRIVER children), the way a loaded machine
slows an interpreter start (4.16 s on a correct gate at a door, RIMMANDRAKE_REPAIR_TREECHECK_SLOT_TIMING_FALSE_RED_UNDER_LOAD).

    python3 design/specs/2026-11-24-treecheck-slots/evidence/slow_child_start.py

Exit 0: the case is GREEN on the real gate and RED on the plant held-env-ignored, both under the slow start.
Exit 1: either reading is wrong. Exit 2: the plant no longer applies (the harness broke).
"""
import os
import subprocess
import sys
import tempfile

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..", ".."))
UTILS = os.path.join(ROOT, "src", "RimMandrake", "Utils")
OLD = "if self.fd is not None or (self.held_env and os.environ.get(self.held_env)):"
NEW = "if self.fd is not None:"
ONE = r'''
import os, sys, tempfile
sys.argv = [sys.argv[0]]
sys.path.insert(0, %r)
import selftest_treecheck_slots as T
T.t_a_check_under_a_held_slot_never_waits_again(tempfile.mkdtemp(dir=T.BASE))
print("RED" if T.FAILS else "GREEN")
''' % UTILS


def main():
    cache = os.path.expanduser("~/.cache")
    os.makedirs(cache, exist_ok=True)
    tmp = tempfile.mkdtemp(prefix="tcslow-", dir=cache)
    site = os.path.join(tmp, "site")
    os.makedirs(site)
    with open(os.path.join(site, "sitecustomize.py"), "w") as f:
        f.write('import os, sys, time\nif sys.argv and sys.argv[0] == "-c":\n'
                '    time.sleep(float(os.environ.get("SLOW_START_S", "2.5")))\n')
    one = os.path.join(tmp, "one.py")               # a file, not -c: the reader itself starts at full speed
    with open(one, "w") as f:
        f.write(ONE)
    src = open(os.path.join(UTILS, "treecheck_slots.py")).read()
    if src.count(OLD) != 1:
        print("HARNESS BROKEN: the plant held-env-ignored no longer applies")
        return 2
    plant = os.path.join(tmp, "plant", "treecheck_slots.py")
    os.makedirs(os.path.dirname(plant))
    with open(plant, "w") as f:
        f.write(src.replace(OLD, NEW))
    got = {}
    for label, under in (("real", ""), ("plant", plant)):
        env = dict(os.environ, PYTHONPATH=site, TREECHECK_SLOTS_UNDER_TEST=under)
        env.pop("RM_TREECHECK_SLOT_HELD", None)
        r = subprocess.run([sys.executable, one], env=env, capture_output=True, text=True, timeout=1800)  # hang guard
        print("== %s\n%s" % (label, (r.stdout + r.stderr).strip()))
        got[label] = (r.stdout.strip().splitlines() or ["?"])[-1]
    ok = got == {"real": "GREEN", "plant": "RED"}
    print("%s: real %s, plant held-env-ignored %s, under a %s s child start"
          % ("OK" if ok else "WRONG", got["real"], got["plant"], os.environ.get("SLOW_START_S", "2.5")))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
