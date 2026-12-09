#!/usr/bin/env python3
"""OPS_CONTROL_PLACEHOLDER_SWITCH: a live control switch whose reason is a placeholder word ("test", "tmp", ...) or
almost no words is counted by `maturation.placeholder_switches`, and its alarm fires past 0. Danger: a test act that
leaked into the live control store holds a live scope unseen (ct_000769, why 'test', held codex_lane:mod_builds_only
from 2026-12-07 02:35 PST until the Conductor undid it by hand, ct_000845, 2026-12-09 01:13 PST). Fixture-only: switch
rows are passed in; no control store is read and nothing is filed."""
import os
import sys
import tempfile as _tf
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
_TMP = Path(_tf.mkdtemp(prefix="selftest_placeholder_switch_"))
os.environ["RM_OPS_WATCH_DIR"] = str(_TMP / "ops")
os.environ["RM_DISPATCHER_STATE"] = str(_TMP / "disp")
(_TMP / "disp").mkdir()
(_TMP / "disp" / "state.json").write_text('{"roles": {}}')
import ops_watch as OW  # noqa: E402

FAILS = []
KEY = "maturation.placeholder_switches"
NOW = 1_800_000_000


def check(name, cond, detail=""):
    print(("PASS " if cond else "FAIL ") + name + ("" if cond else "  %s" % (detail,)))
    if not cond:
        FAILS.append(name)


def row(scope, why, act="ct_1"):
    return {"scope": scope, "layer": "control", "why": why, "act": act, "who": "SEAT", "said": None}


REAL = [row("mod:FlowWorks", "Game content work is paused in full while the pipeline is repaired", "ct_10"),
        row("mod:PyrelandsMechanics", "his hold: We are not ready to do faction work", "ct_11")]

p = OW.placeholder_switches(NOW, rows=REAL)
check("real reasons read 0, MEASURED", p.get("v") == 0 and p.get("m") == "MEASURED", p)

p = OW.placeholder_switches(NOW, rows=REAL + [row("codex_lane:mod_builds_only", "test", "ct_000769")])
check("the leaked act of 2026-12-07 (why 'test') reads 1 and names its act and scope",
      p.get("v") == 1 and p.get("m") == "MEASURED" and "ct_000769" in str(p.get("x"))
      and "codex_lane:mod_builds_only" in str(p.get("x")), p)

p = OW.placeholder_switches(NOW, rows=[row("a", " Testing. "), row("b", "tmp"), row("c", ""), row("d", None),
                                       row("e", "x")])
check("placeholder words, case and punctuation aside, and empty reasons all count", p.get("v") == 5, p)

p = OW.placeholder_switches(NOW, rows=[row("a", "test the Steve lane brake before the canary")])
check("a real reason that starts with the word test is not a placeholder", p.get("v") == 0, p)


def boom():
    raise OSError("store gone")


p = OW.placeholder_switches(NOW, reader=boom)
check("a store that cannot be read is UNMEASURED, never 0", p.get("m") == "UNMEASURED" and p.get("v") is None, p)

RULES = OW.load_rules()
TG = [t for t in RULES["targets"] if t.get("key") == KEY]
check("rules: one alarm past 0 with the fixed id OPS_CONTROL_PLACEHOLDER_SWITCH",
      len(TG) == 1 and TG[0].get("alarm") is True and TG[0].get("op") == ">" and TG[0].get("value") == 0
      and TG[0].get("name") == "OPS_CONTROL_PLACEHOLDER_SWITCH", TG)

print("%d failure(s)" % len(FAILS))
sys.exit(1 if FAILS else 0)
