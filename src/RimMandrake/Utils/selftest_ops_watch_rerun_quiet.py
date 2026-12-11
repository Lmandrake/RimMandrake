#!/usr/bin/env python3
"""rerun-reds reads the ledger only when it has work (design/specs/2026-12-11-waste-reads/ops_watch.md: 124 of 141
runs a day reported "0 group reading(s)", and each read and replayed the whole 112,000-event ledger for it).

A pass that would rerun nothing and has no held group to verify prints the same line without reading the ledger:
  quiet   every group of the night has its verdict, no nightly-red alarm is held, the known-red list is empty;
and reads it, as before, when:
  new     a group has no verdict yet (a rerun is owed);
  held    a nightly-red alarm is held (its closed fix is verified from the ledger);
  listed  the known-red list has an entry (which items are open decides which reds it parks).
Fixture-only: a temp store, a fake night, a counted ledger reader."""
import os
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE / "ops_core"))
TMP = Path(tempfile.mkdtemp(prefix="selftest_ops_watch_rerun_quiet_"))
os.environ["RM_OPS_WATCH_DIR"] = str(TMP / "ops")
os.environ["RM_NIGHTLY_HELD"] = "0"
(TMP / "ops").mkdir()
import ops_watch as OW  # noqa: E402
import known_reds as K  # noqa: E402
import ops_ledger  # noqa: E402

K.new_items_per_pass = lambda: 8
FAILS = []
NIGHT = "2026-12-11T11:00:00Z"
T1, T2 = ["src/x/selftest_a.py"], ["src/x/selftest_b.py", "src/x/selftest_c.py"]


def check(name, cond, detail=""):
    print(("PASS " if cond else "FAIL ") + name + ("" if cond else "  -- %s" % (detail,)))
    if not cond:
        FAILS.append(name)


def grp(key, tests):
    return {"key": "testing.red_" + key, "tests": list(tests), "said": "%d red" % len(tests), "due": "2026-12-14T11:00:00Z"}


def night(groups):
    reds = sorted(t for g in groups for t in g["tests"])
    return {"night": NIGHT, "news": [], "listed": [], "cured": [], "reds": reds, "unlisted": reds, "expired": [],
            "cop": {"detail_read": True, "overdue": [], "overdue_said": "", "groups": groups}}


def one_pass(groups, verdicts, alarms=None, entries=(), recorded=None):
    """-> (the printed line, whole-ledger reads, reruns). `verdicts` {group key: verdict} is nightly_rerun.json, kept for
    the tests of `recorded` (default: of `groups`)."""
    rp, ap = OW.rerun_path(), OW.ops_dir() / "alarms.json"
    OW.atomic_json(rp, {"night": NIGHT, "groups": {g["key"]: {"verdict": verdicts[g["key"]], "tests": g["tests"], "sha": "b" * 40}
                                                    for g in (recorded or groups) if g["key"] in verdicts}})
    OW.atomic_json(ap, alarms or {})
    reads, reruns = [], []

    def read_ledger(*a, **k):
        reads.append(1)
        return []

    def rerun(tests, timeout, **kw):
        reruns.append(list(tests))
        return "green", "fake", "c" * 40
    with patch.object(ops_ledger, "read_ledger", read_ledger), patch.object(K, "measure", lambda o, n, with_cop=False: night(groups)), \
            patch.object(K, "read_list", lambda path=None: (list(entries), [])), patch.object(OW, "qhome", return_value=TMP), \
            patch.object(OW, "ghost_runs_reading", return_value=OW.M(0)), patch.object(OW, "RERUN_REDS", rerun):
        line = OW.rerun_reds(now=OW.epoch(NIGHT), rules={"fixture": True})
    return line, len(reads), reruns


G = [grp("aaaaaa", T1), grp("bbbbbb", T2)]
line, reads, reruns = one_pass(G, {"testing.red_aaaaaa": "green", "testing.red_bbbbbb": "red"})
check("quiet: the line says what it said before (2 verdicts kept, 1 green, 1 reading)",
      line == "rerun-reds: night %s, 2 group verdict(s) kept, 1 green; 1 group reading(s)" % NIGHT, line)
check("quiet: the ledger is not read and nothing reruns", reads == 0 and not reruns, (reads, reruns))

line, reads, reruns = one_pass(G, {"testing.red_aaaaaa": "green"})
check("new: a group with no verdict reruns, with the ledger read as before", reads == 1 and reruns == [T2], (reads, reruns))
check("new: its verdict is kept and counted", "2 group verdict(s) kept, 2 green; 0 group reading(s)" in line, line)

line, reads, reruns = one_pass(G, {"testing.red_aaaaaa": "green", "testing.red_bbbbbb": "red"},
                               alarms={"NIGHTLY_RED:testing.red_bbbbbb": {"state": "OPEN", "item": "X_FIX_ABCD"}})
check("held: a held nightly-red alarm reads the ledger for its closed fix", reads == 1, reads)

line, reads, reruns = one_pass(G, {"testing.red_aaaaaa": "green", "testing.red_bbbbbb": "red"},
                               entries=[{"test": "src/x/selftest_z.py", "item": "Z_ITEM_ABCD", "expires": "2027-01-01T00:00:00Z"}])
check("listed: a known-red list entry reads the ledger (its item's state decides the groups)", reads == 1, reads)

G2 = [grp("aaaaaa", T1 + ["src/x/selftest_new.py"]), grp("bbbbbb", T2)]
line, reads, reruns = one_pass(G2, {"testing.red_aaaaaa": "green", "testing.red_bbbbbb": "red"}, recorded=G)
check("changed: a group whose tests changed since its verdict reruns", reads == 1 and reruns == [G2[0]["tests"]], (reads, reruns))

print("\n%d failed" % len(FAILS))
sys.exit(1 if FAILS else 0)
