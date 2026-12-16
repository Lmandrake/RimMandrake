#!/usr/bin/env python3
"""selftest_scratch_reap_self_mentions.py -- a ledger note on the cleaner's own item that lists the session dirs it
refused must not pin them (the refusal wrote the note, the note renewed the refusal for 7 more days). A recent note on
any other item still pins; an old one does not; an undatable one holds."""
import json
import sys
import time
import datetime as dt
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import scratch_reap as R  # noqa: E402

now = time.time()
recent = dt.datetime.fromtimestamp(now - 3600, dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
old = dt.datetime.fromtimestamp(now - 30 * 86400, dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
F = []


def line(i, ts):
    return json.dumps({"id": i, "ts": ts, "text": "x"})


def ck(c, w):
    print(("PASS " if c else "FAIL ") + w)
    if not c:
        F.append(w)


ck(not R.mention_blocks("BENCH.jsonl", line("REAPER_FIX_OWN_SELFTEST_LITTERS_FAKE_SAVES", recent), now), "recent note on a REAPER_ item does not pin")
ck(not R.mention_blocks("BENCH.jsonl", line("OPS_SCRATCH_DIRT_MEASURE_AT_END_RVNI", recent), now), "recent note on an OPS_SCRATCH_ item does not pin")
needle = "BENCH/smokedrift"
session = "f0145142-dc2f-4bee-993b-e493549af973"
report = {"seat": "DISPATCHER", "event": "note", "id": "RIMFLOW_V3_BUILD_DISPATCHER_FIRST", "ts": recent}


def blocks(text, named, **fields):
    return R.mention_blocks("DISPATCHER.jsonl", json.dumps(dict(report, text=text, **fields)), now, named)


ck(not blocks(f"dispatcher alarm : scratch cleaner, end of run: failure at {needle}", needle),
   "the Dispatcher relay of the cleaner alarm does not pin")
ck(not blocks(f"dispatcher restart_verified BENCH: fresh BENCH window {session} (pid 432) "
              "ended its first turn at 2026-12-08T18:38:31Z", session),
   "a Dispatcher restart_verified note does not pin the window it names")
unlanded = ("dispatcher alarm BENCH: BENCH restarts with unlanded work in its scratch clone(s), kept, not deleted: "
            f"/home/mandrake/rm/scratch/{needle} (1 commit(s) on no remote); "
            "/home/mandrake/rm/scratch/BENCH/direct-line (2 dirty file(s))")
ck(not blocks(unlanded, needle) and not blocks(unlanded, "BENCH/direct-line"),
   "a Dispatcher note of a restart that kept unlanded work does not pin either reported clone")
ck(blocks(unlanded, needle, reservation=needle),
   "a reservation outside the report text still pins")
ck(R.mention_blocks("DISPATCHER.jsonl", json.dumps(dict(report, text=unlanded) | {"seat": "CONDUCTOR"}), now, needle),
   "the same words from another seat still pin")
ck(blocks(f"dispatcher lease granted for {needle}", needle), "another Dispatcher note still pins")
ck(blocks(f"Keep {needle} for the next review after the scratch cleaner finishes", needle),
   "a Dispatcher reservation still pins when it mentions the scratch cleaner")
# OPS_WORKER_CLONE_POOL_RESTORE_HMOQ_PBAL, 2026-12-16T06:50Z: an Operations alarm run's note reported a stranded clone, and
# the note pinned that clone from the reaper for 7 days while disk.pool_breach rang for it. A reading is not a use.
ops = {"seat": "CONDUCTOR", "event": "note", "id": "RIMMANDRAKE_KEEP_ROLE_NOTES_ON_ONE_LIVE_ITEM", "ts": recent,
       "text": "Ops alarm run: 1 breach = stranded scratch/BENCH/cx-x-1", "role_unit": "rm-role-operations-1797403603"}
ck(not R.mention_blocks("BENCH.jsonl", json.dumps(ops), now, "BENCH/cx-x-1", "clone"), "an Operations run's report does not pin")
ck(R.mention_blocks("BENCH.jsonl", json.dumps({k: v for k, v in ops.items() if k != "role_unit"}), now, "BENCH/cx-x-1", "clone"),
   "the same note by the Conductor still pins")
ck(R.mention_blocks("BENCH.jsonl", json.dumps(dict(ops, role_unit="rm-role-other-1797403603")), now, "BENCH/cx-x-1", "clone"),
   "a note from another role_unit still pins")
ck(R.mention_blocks("BENCH.jsonl", line("CRACKEDLANDS_FULL_RENAME_1", recent), now), "recent note on another item pins")
ck(not R.mention_blocks("BENCH.jsonl", line("CRACKEDLANDS_FULL_RENAME_1", old), now), "30-day-old note does not pin")
ck(R.mention_blocks("BENCH.jsonl", "not json", now), "an undatable line holds")
ck(R.mention_blocks("BENCH.jsonl", "[1]", now), "a non-object line holds")
print("%s: %d failure(s)" % ("FAIL" if F else "PASS", len(F)))
sys.exit(1 if F else 0)
