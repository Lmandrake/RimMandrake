#!/usr/bin/env python3
"""process.share_* counts chosen work only (RIMMANDRAKE_REPAIR_OPS_READING_PROCESS_SHARE_7D_IT_COUNTS; boundary page
design/specs/2026-11-22-sense-families-cheap/boundary.md, promises the-share-counts-chosen-commits and
the-share-target-waits-while-no-mod-may-run). Measured 2026-12-17: 8406 of 11821 commits in 7 days touched record paths
only (ledger shards, said, control, conversations, outside-reviewer log, a mod's stage records), and they held the
reading at 91.5 against the 61 target.

  records   a week of record-only commits gives no share at all (UNMEASURED, no chosen commit), never 100;
  mixed     records beside mod and process commits are left out: the share is process commits of chosen commits, and
            a commit with a record file and a mod file counts as mod work;
  process   a week of real process commits raises the PROCESS_SHARE target flag of the shipped rules;
  no mods   with mod_pipeline.mods_at_once 0 the share is still read, its target reads not applicable with the cause
            on the digest row, and no flag rises (so nothing escalates);
  unread    a setting that cannot be read leaves the target applicable, with the cause on the reading.
Fixture-only: a temp git repo as the data clone, a stub setting reader."""
import atexit
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE / "ops_core"))
TMP = Path(tempfile.mkdtemp(prefix="selftest_ops_watch_process_share_records_"))
atexit.register(shutil.rmtree, TMP, ignore_errors=True)
os.environ["RM_OPS_WATCH_DIR"] = str(TMP / "ops")
os.environ["RM_STREAMS_BENCH"] = str(TMP / "repo")
os.environ.pop("METRONOME_DEADLINE", None)
(TMP / "ops").mkdir()
import ops_watch as OW  # noqa: E402

FAILS = []
NOW = float(int(time.time()))
DAY = 86400
RULES = json.loads((HERE.parent / "rimflow/fixtures/settings/Utils/ops_watch_rules.json").read_text())   # its target rows
REPO = TMP / "repo"
REPO.mkdir()
G = ["git", "-C", str(REPO), "-c", "user.name=t", "-c", "user.email=t@t", "-c", "commit.gpgsign=false"]
subprocess.run(G + ["init", "-q", "-b", "main"], check=True)
SEQ = [0]


def check(name, cond, detail=""):
    print(("PASS " if cond else "FAIL ") + name + ("" if cond else "  -- %s" % (detail,)))
    if not cond:
        FAILS.append(name)


def commit(paths, msg, when):
    SEQ[0] += 1
    for p in paths:
        (REPO / p).parent.mkdir(parents=True, exist_ok=True)
        (REPO / p).write_text("%s %d\n" % (msg, SEQ[0]))
    subprocess.run(G + ["add"] + list(paths), check=True)
    env = dict(os.environ, GIT_COMMITTER_DATE="@%d" % when, GIT_AUTHOR_DATE="@%d" % when)
    subprocess.run(G + ["commit", "-q", "-m", msg], check=True, env=env)


# what the programs wrote in the measured week (the subject prefixes of 2026-12-17's count)
RECORDS = [
    ["infrastructure/state/ledger/events/BENCH.jsonl"],                                        # ledger
    ["infrastructure/state/ledger/events/OWNER.jsonl", "infrastructure/state/items/RIMMANDRAKE_FIX_A_THING_NOW.md"],
    ["infrastructure/agents/outside_reviewer_log.md", "infrastructure/state/code_review/RIMMANDRAKE_X_Y_Z.jsonl"],
    ["design/concepts/Pyrelands/version/stage_record.json", "design/concepts/Pyrelands/version/test_table.json"],
    ["conversations/2026-12-15-0803-6eaa5efc.md", "infrastructure/state/ledger/events/BENCH.jsonl"],  # seat_dirt
    ["infrastructure/state/said/2026-12-15.jsonl"],
    ["infrastructure/state/control/snapshot.json"],
    ["design/concepts/Pyrelands/ledger/DISPATCH.jsonl", "design/concepts/Pyrelands/ledger/views/state.md"],  # modledger
    ["design/concepts/Pyrelands/version/in_game/visit_1/evidence/row_1.json"],
]


def process(setting=(2, None)):
    with patch.object(OW, "mods_at_once", lambda: setting, create=True):
        return OW.c_process(NOW, RULES, {"events": []})


def share_flags(points):
    return [f for f in OW.andon(points, {}, {}, RULES, NOW) if f.get("tag") == "PROCESS_SHARE"]


n_rec = 0
for d in range(7):
    for i, paths in enumerate(RECORDS):
        commit(paths, "record %d %d" % (d, i), NOW - d * DAY - 600 - i * 60)
        n_rec += 1

rec = process()
p7 = rec["process.share_7d"]
p24 = rec["process.share_24h"]
check("records: a week of record-only commits gives no share (UNMEASURED) with the left-out count, never a process share",
      p7.get("m") == "UNMEASURED" and "chosen" in (p7.get("why") or "") and str(n_rec) in (p7.get("why") or ""), p7)
check("records: a 24h window of record-only commits gives no share (UNMEASURED) with its left-out count",
      p24.get("m") == "UNMEASURED" and "chosen" in (p24.get("why") or "") and str(len(RECORDS)) in (p24.get("why") or ""),
      p24)
check("records: no PROCESS_SHARE flag rises on records alone", not share_flags(rec), share_flags(rec))

commit(["src/RimMandrake/Pyrelands/Defs/A.xml"], "Pyrelands: mod work", NOW - 2 * DAY)
commit(["src/RimMandrake/Pyrelands/Source/B.cs"], "Pyrelands: more mod work", NOW - 3 * DAY)
commit(["src/RimMandrake/Pyrelands/Defs/C.xml", "infrastructure/state/ledger/events/BENCH.jsonl"],
       "Pyrelands: mod work and its ledger line", NOW - 4000)
commit(["src/RimMandrake/Utils/tool.py", "infrastructure/state/ledger/events/BENCH.jsonl", "observed/snapshot.json"],
       "tool: process work beside ledger and non-process record files", NOW - 5000)
mix = process()
m7 = mix["process.share_7d"]
m24 = mix["process.share_24h"]
check("mixed: the share is process commits of chosen commits (1 of 4 = 25.0)",
      m7.get("m") == "MEASURED" and m7.get("v") == 25.0 and (m7.get("x") or {}).get("commits") == 4, m7)
check("mixed: the reading says how many record-only commits it left out",
      (m7.get("x") or {}).get("records_left_out") == n_rec, m7)
check("mixed: share_24h is process commits of chosen commits in 24h (1 of 2 = 50.0) with its left-out count",
      m24.get("m") == "MEASURED" and m24.get("v") == 50.0 and (m24.get("x") or {}).get("commits") == 2
      and (m24.get("x") or {}).get("records_left_out") == len(RECORDS), m24)

for d in range(7):
    for i, p in enumerate(["design/specs/2026-12-17-x/boundary.md", "src/RimMandrake/rimflow/tool_%d.py" % d,
                           "src/RimMandrake/Utils/helper_%d.py" % d]):
        commit([p], "process %d %d" % (d, i), NOW - d * DAY - 300 - i * 30)
pro = process()
r7 = pro["process.share_7d"]
r24 = pro["process.share_24h"]
check("process: a week of real process commits reads above the target (22 of 25 = 88.0)", r7.get("v") == 88.0, r7)
check("process: share_24h reads chosen commits in 24h (4 of 5 = 80.0)", r24.get("v") == 80.0, r24)
check("process: the PROCESS_SHARE target flag rises", len(share_flags(pro)) == 1, share_flags(pro))
check("process: no not-applicable cause while mods may run", "na" not in r7 and "na" not in r24, (r7, r24))

off = process(setting=(0, None))
o7 = off["process.share_7d"]
o24 = off["process.share_24h"]
check("no mods: the share is still read", o7.get("m") == "MEASURED" and o7.get("v") == 88.0
      and o24.get("m") == "MEASURED" and o24.get("v") == 80.0, (o7, o24))
check("no mods: the reading carries the not-applicable cause naming the setting",
      "mod_pipeline.mods_at_once" in str(o7.get("na") or "")
      and "mod_pipeline.mods_at_once" in str(o24.get("na") or ""), (o7, o24))
check("no mods: no PROCESS_SHARE flag rises, so nothing escalates", not share_flags(off), share_flags(off))
alarm_rules = dict(RULES, targets=[dict(t, alarm=True) for t in RULES["targets"] if t.get("tag") == "PROCESS_SHARE"])
st = OW.target_state(off, alarm_rules)
check("no mods: an alarm target on the share reads clear, never crossed",
      st.get("PROCESS_SHARE:process.share_7d") is False, st)
dg = OW.build_digest(off, {}, [], {}, NOW, 1.0)
row = dg["kpis"]["process.share_7d"]["flags"]
check("no mods: the digest row reads the target not applicable, with the cause",
      any("not applicable" in x and "mods_at_once" in x for x in row), row)

un = process(setting=(None, "control store unreadable: boom"))
u7 = un["process.share_7d"]
u24 = un["process.share_24h"]
check("unread: a setting that cannot be read leaves the target applicable", len(share_flags(un)) == 1, share_flags(un))
check("unread: the reading says why the setting was not read",
      "boom" in str((u7.get("x") or {}).get("mods_at_once_unread"))
      and "boom" in str((u24.get("x") or {}).get("mods_at_once_unread")), (u7, u24))

print("ALL PASS" if not FAILS else "FAILED: %s" % ", ".join(FAILS))
sys.exit(1 if FAILS else 0)
