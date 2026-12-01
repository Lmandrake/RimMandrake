#!/usr/bin/env python3
"""selftest_scratch_reap_unit_priority.py: the hourly expiry is never starved to a 3 h silence by CPU load
(OPS_SCRATCH_EXPIRY_RESTORE_YAQA, third outage, 2026-11-28).

The failure (Archmagi, 2026-11-27 8:00 PM PST on): rm-scratch-reap.service ran 1.5 h and counting. Its borrower `find`
had 44 s of CPU and 242 s waiting in the run queue (/proc/<pid>/schedstat) at load 38 on 14 CPUs. The unit ran at
Nice=19 beside the other services of app.slice, so every one of them outranked it. Last clean run 6:01 PM, so
disk.scratch_ok_age_h passed its 3 h line. The expiry is the root disk's backstop; it may be slow, not starved.

Proves, on the repo copy of the unit (the installed copy is synced from the dispatch clone, so it is not the commit's):
(1) the unit sets Nice no higher than 5 (Nice=19 weighs 15 against 1024 at Nice=0).
(2) the unit sets MemoryHigh, with the danger it guards named beside it, no lower than 1G and no higher than 4G
    (RIMMANDRAKE_SLIM_SCRATCH_REAP_MEMORY_EIGHT_GIG_EVERY_HOUR: with no line its cgroup took 5.4 to 10.7 GB of file cache
    and slab an hour on a 27 GB machine, while its own heap stayed near 70 MB; a line under 1G would throttle the git
    children that map 850 MB of pack).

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


def memory_high(text: str):
    """-> (bytes or None, the comment block just above the line)."""
    lines = text.splitlines()
    for i, ln in enumerate(lines):
        m = re.fullmatch(r"MemoryHigh=(\d+)([KMG]?)\s*", ln)
        if m:
            above = []
            for prev in reversed(lines[:i]):
                if not prev.startswith("#"):
                    break
                above.append(prev)
            return int(m.group(1)) * {"": 1, "K": 1 << 10, "M": 1 << 20, "G": 1 << 30}[m.group(2)], "\n".join(above)
    return None, ""


hi, why = memory_high(text)
ck(hi is not None and (1 << 30) <= hi <= (4 << 30), f"(2) {where} MemoryHigh={hi}, between 1G and 4G")
ck("danger=" in why, f"(2) {where} names the danger MemoryHigh guards beside it")
sys.exit(1 if F else 0)
