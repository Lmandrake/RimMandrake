#!/usr/bin/env python3
"""selftest_scratch_reap_unit_priority.py: the hourly expiry is never starved to a 3 h silence by CPU load
(OPS_SCRATCH_EXPIRY_RESTORE_YAQA, third outage, 2026-11-28).

The failure (Archmagi, 2026-11-27 8:00 PM PST on): rm-scratch-reap.service ran 1.5 h and counting. Its borrower `find`
had 44 s of CPU and 242 s waiting in the run queue (/proc/<pid>/schedstat) at load 38 on 14 CPUs. The unit ran at
Nice=19 beside the other services of app.slice, so every one of them outranked it. Last clean run 6:01 PM, so
disk.scratch_ok_age_h passed its 3 h line. The expiry is the root disk's backstop; it may be slow, not starved.

Proves, on the repo copy of the unit (the installed copy is synced from the dispatch clone, so it is not the commit's):
(1) the unit sets Nice no higher than 5 (Nice=19 weighs 15 against 1024 at Nice=0).

`--at <rev>` reads the unit as committed at <rev> instead of the working copy: the instance replay for `rimflow guard`
(`--at 0795df5b32^` is the starved Nice=19 unit, so the test fails there)."""
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
F = []


def ck(c, w):
    print(("PASS " if c else "FAIL ") + w)
    if not c:
        F.append(w)


def nice(text: str):
    m = re.search(r"^Nice=(-?\d+)\s*$", text, re.M)
    return int(m.group(1)) if m else 0


repo = HERE / "systemd" / "rm-scratch-reap.service"
if "--at" in sys.argv:
    rev = sys.argv[sys.argv.index("--at") + 1]
    root = subprocess.run(["git", "rev-parse", "--show-toplevel"], cwd=HERE, capture_output=True, text=True,
                          check=True).stdout.strip()
    text = subprocess.run(["git", "show", "%s:%s" % (rev, repo.relative_to(root))], cwd=root, capture_output=True,
                          text=True, check=True).stdout
    where = "unit at " + rev
else:
    text, where = repo.read_text(), "repo unit"
n = nice(text)
ck(n <= 5, f"(1) {where} Nice={n}, at most 5")
sys.exit(1 if F else 0)
