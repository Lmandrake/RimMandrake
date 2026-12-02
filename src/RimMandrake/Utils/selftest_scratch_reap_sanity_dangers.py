#!/usr/bin/env python3
"""Selftest: every shipped scratch-reap sanity line names the danger it guards (OPS_SCRATCH_DIRT_MEASURE_AT_START_SANF).

CLAUDE.md, No limit without the danger it guards: a line that cannot name its danger and the evidence for it is removed.
The instance: from 2026-11-23 to 2026-11-25 the sanity alarms rang about 300 times on count lines that named no danger
(selftest_stale 917 over 500, session_stale 122 over 100, refused 111 over 100, oldest_h 496.5 over 480) while / stood at
57% and the disk lines (root_disk_pct, refused_gb, rm_scratch_gb) read clear. Each line in scratch_reap_sanity.json
"start" and "end" must have separate "danger" and "evidence" fields in "_dangers". An entry with no line is stale.

rm_scratch_gb is a reading, never a line (OPS DECISION OP-20261202T1020Z, the Conductor's act, 2026-12-02): it rang
SCRATCH_DIRTY_START/END on every hourly run of 2026-12-02 on young Codex- and Gemini-lane clones (60.88 to 80.24 GB, 41
clones, none past the 24 h TTL) while / stood at 52 to 55% and the pool floor margin at 217 GB. A full / keeps its own
line (root_disk_pct); bytes the cleaner may not take keep refused_gb; clones past their TTL keep rm_scratch_left.

`--at <rev>` runs the cases against scratch_reap.py and scratch_reap_sanity.json as they were at <rev>, so a class guard
can be shown red on the parent of a fix (`rimflow guard <ID> --test ... --instance "--at <fix>^"`). Their Utils and
rimflow dependencies come from this checkout.
"""
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
LINES = HERE / "scratch_reap_sanity.json"
FAILS = []


def load_at(at: str, td: Path) -> None:
    """Put scratch_reap.py and its sanity lines as of <at> in td, ahead of this checkout's on the import path."""
    global LINES
    for name in ("scratch_reap.py", "scratch_reap_sanity.json"):
        body = subprocess.run(["git", "-C", str(HERE), "show", f"{at}:./{name}"], capture_output=True, check=True).stdout
        (td / name).write_bytes(body)
    LINES = td / "scratch_reap_sanity.json"
    os.environ["SCRATCH_REAP_SANITY"] = str(LINES)
    sys.path[:0] = [str(td), str(HERE), str(HERE.parent / "rimflow")]


def check(cond, msg):
    print(("PASS " if cond else "FAIL ") + msg)
    if not cond:
        FAILS.append(msg)


def young_pile(d: dict):
    """The Archmagi readings of 2026-12-02 20:04Z (start) and 20:21Z (end), sanity.json: young work, / far from full."""
    if str(HERE) not in sys.path:
        sys.path.insert(0, str(HERE))
    import scratch_reap as SR
    seen = {"pool_clones": 5, "pool_clones_cap": 16, "pool_floor_margin_gb": 217.33, "rm_scratch_clones": 41,
            "rm_scratch_gb": 80.21, "refused_gb": 1.83, "root_disk_pct": 55.4}
    for phase, extra in (("start", {}), ("end", {"rm_scratch_left": 0})):
        m = dict(seen, **extra)
        check(SR.judge_sanity(phase, m) == [], "%s: 80 GB of young rm/scratch work with / at 55%% raises nothing: %s"
              % (phase, SR.judge_sanity(phase, m)))
        check(SR.judge_sanity(phase, dict(m, rm_scratch_gb=None)) == [],
              "%s: an unread rm/scratch size (du gave no total, 2026-12-02 00:03Z) is a missing reading, not dirt" % phase)
        for key in ("root_disk_pct", "refused_gb", "rm_scratch_left"):
            if key == "rm_scratch_left" and phase == "start":
                continue
            over = dict(m, **{key: d[phase][key] + 1})
            check(any(p.startswith(key + " ") for p in SR.judge_sanity(phase, over)),
                  "%s: %s above its shipped limit raises a problem" % (phase, key))
    check("rm_scratch_gb" not in (d.get("start") or {}) and "rm_scratch_gb" not in (d.get("end") or {}),
          "rm_scratch_gb is a reading at both ends, not a line")


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if "--at" in argv:
        td = tempfile.TemporaryDirectory(prefix="selftest_sanity_dangers_")
        load_at(argv[argv.index("--at") + 1], Path(td.name))
    d = json.loads(LINES.read_text())
    dangers = d.get("_dangers") or {}
    keys = set()
    for phase in ("start", "end"):
        for key in d.get(phase) or {}:
            keys.add(key)
            entry = dangers.get(key)
            for field in ("danger", "evidence"):
                value = entry.get(field) if isinstance(entry, dict) else None
                check(isinstance(value, str) and bool(value.strip()),
                      "%s line %s has a nonempty %s field in _dangers" % (phase, key, field))
    for key in dangers:
        check(key in keys, "_dangers entry %s has a line (a danger with no line is stale text)" % key)
    young_pile(d)
    print("selftest_scratch_reap_sanity_dangers: %s" % ("FAIL %d" % len(FAILS) if FAILS else "PASS"))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
