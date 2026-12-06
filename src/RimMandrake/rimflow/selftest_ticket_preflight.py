#!/usr/bin/env python3
"""Selftest for ticket_preflight (spine): each check has one planted bad input it must FAIL and one good it must PASS,
a cut-off and a failed instrument read UNMEASURED, prose is never read. python3 src/RimMandrake/rimflow/selftest_ticket_preflight.py"""
import os
import re
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import ticket_preflight as TP  # noqa: E402

FAILS = []
RUNS = os.path.join(tempfile.mkdtemp(prefix="pf_selftest_"), "runs.jsonl")
DEFS = {"capture": "T", "mods": ["pkg.a", "pkg.b"], "defs": [["ThingDef", "RM_On", 1, "pkg.a"], ["ThingDef", "RM_Off", 2, "pkg.b"]]}
KW = dict(paths=["src/x.py"], defs=DEFS, src={}, tiers={"small": ["pkg.a"], "wide": ["pkg.a", "pkg.zz"]}, runs_path=RUNS)


def check(ok, msg):
    print(("ok    " if ok else "FAIL  ") + msg)
    if not ok:
        FAILS.append(msg)


def st(text, cid, ref, proof="", **kw):
    r = TP.run_text("## refs\n" + text + "\n", proof, **dict(KW, **kw))
    return [c["status"] for c in r["checks"] if c["id"] == cid and c["ref"] == ref], r


check(st("file: src/x.py", "B1", "src/x.py")[0] == ["PASS"], "B1 good: tracked path passes")
check(st("file: src/nope.py", "B1", "src/nope.py")[0] == ["FAIL"], "B1 bad: untracked path fails")
check(st("tier: small", "C1", "small")[0] == ["PASS"] and st("tier: nosuch", "C1", "nosuch")[0] == ["FAIL"], "C1 good and bad")
check(st("def: RM_On\ntier: small", "C2", "RM_On")[0] == ["PASS"], "C2 good: def on the list")
check(st("def: RM_Off\ntier: small", "C2", "RM_Off")[0] == ["FAIL"], "C2 bad: def off the list")
check(st("def: RM_Gone\ntier: small", "B4", "RM_Gone")[0] == ["FAIL"], "B4 bad: def known nowhere")
check(st("def: RM_Gone\ntier: wide", "B4", "RM_Gone")[0] == ["UNMEASURED"], "C10 bad: undumped mod makes 'missing' UNMEASURED")


class _Cut(object):          # the accessor's answer, planted: RM_Off is in the dump and cut by Cherry Picker
    def ask(self, t, n):
        return ("CUT", "cut by Cherry Picker") if n == "RM_Off" else ("IN_GAME", "")


TP._GAME[:] = [_Cut()]
check(st("def: ThingDef/RM_Off\ntier: small", "B4", "RM_Off")[0] == ["FAIL"],
      "B4 bad: a def in the dump that Cherry Picker cuts is not in the game (game_defs)")
check(st("def: ThingDef/RM_On\ntier: small", "B4", "RM_On")[0] == ["PASS"], "B4 good: a kept def in the dump passes")
TP._GAME[:] = []
_s10, _r10 = st("tier: wide", "C10", None)
check(_s10 == ["FAIL"] and any(c["id"] == "C10" and c["origin"] == "instrument" for c in _r10["checks"]),
      "C10 reports a stale instrument when the declared tier itself may be right")
check(st("def: RM_Ours\ntier: small", "B5", "RM_Ours", src={"RM_Ours": [["ThingDef", "pkg.a"]]})[0] == ["PASS"], "B5 src-only def is ours")
check(st("def: RM_Off", "C2", "RM_Off", proof="live-mods: pkg.a\n")[0] == ["FAIL"], "proof file live-mods is read")
check(st("this is prose", "P0", "line 2")[0] == ["FAIL"], "a malformed refs line is reported")
_LISTED = os.path.join(os.path.dirname(RUNS), "listed")


def _listing():              # the tracked-path list, planted: it leaves a mark when the run asks for it (the child forks)
    open(_LISTED, "a").close()
    return ["src/x.py"]


st("def: RM_On\ntier: small", "C2", "RM_On", paths=_listing)
check(not os.path.exists(_LISTED), "B1 asks for the tracked paths only when a `file:` or `new:` line names one (a `git "
      "ls-files` of the whole tree ties every test that files a ticket to every added file; item "
      "RIMMANDRAKE_CUT_PUBLISH_GATE_TESTS_REDUNDANT_SLOW_UNSCOPED)")
check(st("file: src/x.py", "B1", "src/x.py", paths=_listing)[0] == ["PASS"] and os.path.exists(_LISTED),
      "B1 still lists the tracked paths for a `file:` line")
r = TP.run_text("## spec\nsrc/gone.py RM_Gone tier: nosuch\n", **KW)
_ITS = {"OLD_A": {"state": "superseded", "successor": "MERGED_X"}, "OLD_B": {"state": "superseded", "successor": "OTHER_Y"}}
check(st("item: OLD_A", "B10", "OLD_A", items=_ITS, item_id="MERGED_X")[0] == ["PASS"],
      "B10 good: a merged ticket may cite the tickets superseded into it (their successor is the ticket itself)")
check(st("item: OLD_B", "B10", "OLD_B", items=_ITS, item_id="MERGED_X")[0] == ["FAIL"],
      "B10 bad: a ticket that cites an item superseded into another ticket still fails")
check(not r["checks"], "prose is never read")


def stuck():
    time.sleep(30)


t = time.monotonic()
s, r = st("file: src/x.py", "B1", "src/x.py", paths=stuck, deadline_s=1.0)
check(s == ["UNMEASURED"] and r["cut_off"] and time.monotonic() - t < 6, "a stuck instrument is cut off, UNMEASURED")
n0 = len(open(RUNS).read().splitlines())
check(TP.run_text("", **KW)["checks"] == [] and len(open(RUNS).read().splitlines()) == n0 + 1, "an empty ticket is clean; every run logged")
# core (ticket 2): one planted bad and one good each; the full matrix is acceptance/preflight_core_accept.py
e = [c for c in TP.run_text("## refs\ndfe: RM_On\n", **KW)["checks"] if c["id"] == "E11"]
check(e and e[0]["status"] == "FAIL" and "`def:`" in e[0]["evidence"], "E11 bad: a typo'd key FAILs naming the nearest key")
check(not [c for c in TP.run_text("## refs\ndef: RM_On\n", **KW)["checks"] if c["id"] == "E11"], "E11 good: a clean block is silent")
a = [c for c in TP.run_text("## refs\nfile: src/x.py (auto)\n", **KW)["checks"] if c["id"] == "B1"]
check(a and a[0]["origin"] == "auto", "an (auto) line carries origin auto")
check([c["status"] for c in TP.run_text("## spec\nx\n", kind="build", **KW)["checks"] if c["id"] == "E12"] == ["FAIL"], "E12 bad: a build ticket with no refs")
check([c["status"] for c in TP.run_text("## refs\nnone: names nothing\n", kind="fix", **KW)["checks"] if c["id"] == "E12"] == ["PASS"], "E12 good: none: <why>")
check([c["status"] for c in TP.run_text("## refs\ntier: full\n", **KW)["checks"] if c["id"] == "C4"] == ["FAIL"], "C4 bad: Full with no reason")
# the tier a repair proposes must be one C1 accepts, and `tier: full`, as C4 asks for it, is not "no tier"
# (RIMMANDRAKE_FIX_PREFLIGHT_TIER_FULL_ITS_OWN_REPAIR_FAILS: there is no small, wide or full tier in modset_builder)
check(st("tier: full", "C1", "full")[0] == ["PASS"], "C1 good: `tier: full` names the Full list, not an unknown tier")
check(st("tier: Full\nfull-why: performance: only at scale", "C4", None)[0] == ["PASS"], "C4 good: Full with a reason")
real = TP._real_tiers()
c4 = [c for c in TP.run_text("## refs\ntier: full\n", **KW)["checks"] if c["id"] == "C4"][0]["fix"]
named = [t for fx in (TP.E12_FIX, c4) for m in re.findall(r"tier: (<[^>]*>|[a-z_0-9|]+)", fx)
         if " " not in m for t in m.strip("<>").split("|")]        # a `<a tier from ...>` placeholder names none
check(all(t == "full" or real.get(t) is not None for t in named), "a repair proposes only real tiers (%s)" % ", ".join(named))

# CHARTER §The expensive list: at `rimflow file` (trigger create) E12 is owed only by a ticket on that list (it needs the
# game, a deploy or a harvest, or carries a live-proof file); pickup keeps its own rule (the owner's card 2026-12-05,
# "Known now, rest measured": the find-out process is not cut)
def _e12(rep):
    return [c["status"] for c in rep["checks"] if c["id"] == "E12"]


r_off = TP.run_text("## spec\nx\n", kind="build", trigger="create", **KW)
check(_e12(r_off) == [] and r_off.get("on_expensive_list") is False,
      "create: an offline build ticket off the expensive list owes no refs (%s)" % _e12(r_off))
r_br = TP.run_text("## spec\nx\n", kind="build", needs="bridge", trigger="create", **KW)
check(_e12(r_br) == ["FAIL"] and r_br.get("on_expensive_list") is True, "create: a needs: bridge ticket still owes refs")
for needs in ("deploy", "harvest"):
    r_live = TP.run_text("## spec\nx\n", kind="build", needs=needs, trigger="create", **KW)
    check(_e12(r_live) == ["FAIL"] and r_live.get("on_expensive_list") is True,
          "create: a needs: %s ticket still owes refs" % needs)
r_pr = TP.run_text("## spec\nx\n", "run the proof", kind="task", trigger="create", **KW)
check(_e12(r_pr) == ["FAIL"], "create: a ticket with a live-proof file still owes refs")
check(_e12(TP.run_text("## spec\nx\n", kind="build", **KW)) == ["FAIL"],
      "pickup keeps its rule: an offline build ticket with no refs FAILs there")

# the doors (ticket 3 shadow): never raise, record every attempt
import io  # noqa: E402
import json  # noqa: E402
import contextlib  # noqa: E402
SRUNS = os.path.join(os.path.dirname(RUNS), "shadow_runs.jsonl")
sh = TP.Shadow("file", "RIMMANDRAKE_NO_SUCH_SELFTEST_ITEM", "BENCH", runs_path=SRUNS)
# needs: bridge puts it on the CHARTER's expensive list, so the create door still owes E12 (2026-12-05: an offline build
# owes no prose at filing; this check is about one line holding gates and new checks both)
sh.run(paths=["src/x.py"], defs=DEFS, src={}, tiers=KW["tiers"], items={}, kind="build", needs="bridge")
sh.gate("E1", lambda: ["spec"], judge=lambda g: ("FAIL", "missing %s" % g) if g else ("PASS", ""))
f = sh.fields()
txt = sh.finish()
ln = json.loads(open(SRUNS).read().splitlines()[-1])
check(ln["door"] == "file" and ln["run_id"] == f["preflight_run"] and {"E1", "E12"} <= {c["id"] for c in ln["checks"]},
      "shadow: one line per run, door and run id as on the event, gates and new checks both")
check("E1" in txt and "warns only" in txt and f["preflight"].startswith("fail"),
      "shadow: the FAILs print, the door's mode is said, verdict on the event")

# the fork copies none of the parent's heap when the child collects (RIMMANDRAKE_SLIM_TICK_MEMORY_AGAIN_EVERY_TICK_AT_ONE_GIG:
# a launch's preflight forks the Dispatch tick, about 430 MB, inside its 1 GB limit; a cyclic collection in the child
# writes every inherited object's header, so a bench child copied 260 of 597 MB, and with gc.freeze 45 MB)
import gc  # noqa: E402


def _private_dirty_mb():
    with open("/proc/self/smaps_rollup") as f:
        return sum(int(ln.split()[1]) for ln in f if ln.startswith("Private_Dirty")) / 1024.0


_heap = [{"k%d" % i: [i, str(i)]} for i in range(600000)]     # about 200 MB the child inherits
_real_child = TP._child


def _collecting_child(*a):
    emit = a[-1]
    _mine = [{"y": i} for i in range(50000)]
    gc.collect()
    emit({"id": "COW", "ref": None, "status": "PASS", "ms": 0.0, "fix": "", "evidence": "%.1f" % _private_dirty_mb()})


TP._child = _collecting_child
try:
    _got, _cut = TP._supervise((None,) * 9, 60)
finally:
    TP._child = _real_child
_mb = [float(o["evidence"]) for o in _got if o.get("id") == "COW"]
check(_mb and _mb[0] < 60, "fork: a child that collects copies under 60 MB of a 200 MB parent heap (read %s MB)" % _mb)
del _heap

# The legacy pickup calls are covered in selftest_preflight_enforce.py.
os.environ["RIMFLOW_PREFLIGHT_BREAK"] = "1"
sb = TP.Shadow("file", "X", runs_path=SRUNS).run()
del os.environ["RIMFLOW_PREFLIGHT_BREAK"]
check(sb.verdict() == "did not run" and "preflight did not run" in sb.finish(), "shadow bad: a raising runner says it did not run")
err = io.StringIO()
with contextlib.redirect_stderr(err):
    TP.Shadow("file", "X", runs_path=os.path.dirname(RUNS)).finish()      # a directory: the line cannot be written
check("timing" in err.getvalue(), "shadow bad: an unwritable timing file is reported, not raised")
n0 = len(open(SRUNS).read().splitlines())
try:
    TP.Shadow("file", "X", runs_path=SRUNS).gate("I2", sys.exit, 2)
    check(False, "shadow: a refusing gate's SystemExit is re-raised")
except SystemExit:
    last = json.loads(open(SRUNS).read().splitlines()[-1])
    check(len(open(SRUNS).read().splitlines()) == n0 + 1 and last["checks"][0] == {"id": "I2", "ms": last["checks"][0]["ms"],
          "status": "FAIL", "origin": "gate"}, "shadow: a gate's refusal is re-raised unchanged, and its attempt is a line")
saved = {k: os.environ.pop(k, None) for k in ("RIMFLOW_PREFLIGHT_RUNS", "RIMFLOW_LEDGER")}
os.environ["RIMFLOW_LEDGER"] = os.path.join(os.path.dirname(RUNS), "sandbox", "events.jsonl")
check(TP.runs_file() == os.path.join(os.path.dirname(RUNS), "sandbox", "preflight_runs.jsonl"),
      "a sandbox ledger's doors write beside it, never into the real timing file")
del os.environ["RIMFLOW_LEDGER"]
check(TP.runs_file() == TP.DEFAULT_RUNS, "the real ledger's doors write the real timing file")
os.environ.update({k: v for k, v in saved.items() if v is not None})
print("PASS" if not FAILS else "FAILED %d" % len(FAILS))
sys.exit(1 if FAILS else 0)
