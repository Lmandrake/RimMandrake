#!/usr/bin/env python3
"""A 9p read of the Dispatcher's journal.jsonl refused with ENOMEM is read again (OPS_SEATS_READING_RESTORE_IMJA_SQKP).

Instance: 2026-12-01T22:10Z, one read of /mnt/d/ClaudeWork/rimmandrake/dispatcher/journal.jsonl in ops_watch.c_seats
failed "[Errno 12] Cannot allocate memory" and opened SEATS_BLIND ("journal.jsonl unreadable: ..."). Its twin on the
series reads is OPS_SCRATCH_OUTSIDE_READING_RESTORE_WLTC (selftest_ops_watch_series_enomem.py). Two cases:
  one_fail   one ENOMEM, then good reads: tail_json_lines retries, seats.blind is a measured 0 and the seats measured;
  always     every read fails ENOMEM: the source truly was not seen, seats.blind is 1 and names the cause.
Fixture-only: a temp Dispatcher state dir, the shipped rules fixture, the retry's waits recorded, never slept.
"""
import builtins
import errno
import json
import os
import shutil
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "rimflow"))
TMP = Path(tempfile.mkdtemp(prefix="selftest_seats_journal_enomem_"))
os.environ["RM_OPS_WATCH_DIR"] = str(TMP / "ops")
os.environ["RM_DISPATCHER_STATE"] = str(TMP / "disp")
import ops_watch as OW  # noqa: E402
import deploy_index as DI  # noqa: E402

FIXTURE_ROOT = HERE.parent / "rimflow/fixtures/settings"
RULES = json.loads((FIXTURE_ROOT / "Utils/ops_watch_rules.json").read_text(encoding="utf-8"))
ROOT = TMP / "disp"
T0 = OW.epoch("2026-12-01T22:10:00Z")
FAILS = []


def check(name, cond, detail=""):
    print(("PASS " if cond else "FAIL ") + name + ("" if cond else "  %s" % (detail,)))
    if not cond:
        FAILS.append(name)


class Refused:
    """The real open file; its read() raises ENOMEM while budget["left"] != 0 (-1: every read)."""
    def __init__(self, f, budget):
        self.f, self.budget = f, budget

    def read(self, *a):
        if self.budget["left"] != 0:
            self.budget["left"] -= 1
            raise OSError(errno.ENOMEM, "Cannot allocate memory")
        return self.f.read(*a)

    def __getattr__(self, k):
        return getattr(self.f, k)

    def __enter__(self):
        return self

    def __exit__(self, *a):
        self.f.close()


def journal_refused(left):
    """-> (c_seats points, the retry's waits) with journal.jsonl's first `left` reads refused."""
    shutil.rmtree(ROOT, ignore_errors=True)
    ROOT.mkdir(parents=True)
    (ROOT / "journal.jsonl").write_text(json.dumps({"at": OW.iso(T0 - 60), "do": "tick", "seat": "FOUNDRY"}) + "\n")
    (ROOT / "state.json").write_text(json.dumps({"last_ok_tick": OW.iso(T0), "seats": {"FOUNDRY": {}}}))
    budget, real_open, slept = {"left": left}, builtins.open, []
    jp = str(ROOT / "journal.jsonl")
    OW.open = lambda p, *a, **k: Refused(real_open(p, *a, **k), budget) if str(p) == jp else real_open(p, *a, **k)
    real_time, DI.time = DI.time, type("T", (), {"sleep": staticmethod(slept.append)})
    try:
        return OW.c_seats(T0, RULES, {}), slept
    finally:
        del OW.open
        DI.time = real_time


pts, slept = journal_refused(0)
check("good reads: not blind, the seats measured", pts["seats.blind"]["v"] == 0
      and pts["seats.idle_with_work_min"]["m"] == "MEASURED", pts)
pts, slept = journal_refused(1)
check("one ENOMEM on journal.jsonl is read again: not blind, the seats measured",
      pts["seats.blind"]["v"] == 0 and pts["seats.idle_with_work_min"]["m"] == "MEASURED", pts)
check("  and the retry waited, without a real sleep", slept, slept)
pts, slept = journal_refused(-1)
check("a journal that refuses every read is still not seen: blind, with the cause",
      pts["seats.blind"]["v"] == 1 and "Cannot allocate memory" in pts["seats.blind"]["x"]["cause"], pts)

# 2026-12-08T20:02Z: control act ct_000837 retired three rows that load_schedule's overlay still read, so
# dispatcher.load_schedule raised SettingMiss for 3 min; the swallowed error read "missing or torn" and hid the cause.
import dispatcher as D  # noqa: E402
real_load = D.load_schedule


def _miss():
    raise KeyError("SettingMiss: slot_allocator.presence.afk_min_alias")


D.load_schedule = _miss
try:
    pts, slept = journal_refused(0)
finally:
    D.load_schedule = real_load
check("a schedule load that raises is blind, and the cause names the error",
      pts["seats.blind"]["v"] == 1 and "SettingMiss" in pts["seats.blind"]["x"]["cause"]
      and "KeyError" in pts["seats.blind"]["x"]["cause"]
      and "slot_allocator.presence.afk_min_alias" in pts["seats.blind"]["x"]["cause"], pts["seats.blind"])

shutil.rmtree(TMP, ignore_errors=True)
print("selftest_seats_journal_enomem: %s" % ("FAIL " + ", ".join(FAILS) if FAILS else "OK"))
sys.exit(1 if FAILS else 0)
