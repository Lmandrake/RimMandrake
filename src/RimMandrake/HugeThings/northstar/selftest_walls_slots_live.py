"""Offline selftest of walls_slots_live.py: the kernel mirror equals design section 3/4, --dry-run and --table exit 0, a clean
--mock run has no FAIL row, and every --mock-fault turns the rows it is meant to turn into FAIL (the proof that the rows can fail).
python3 src/RimMandrake/HugeThings/northstar/selftest_walls_slots_live.py"""
# selftest temp containment (wave 7, DIRTY_CODE_REVIEW_STANDING_LOOP_1): every mkdtemp/mkstemp below,
# and every child process via TMPDIR, lands in one private dir removed at exit — this
# test used to leave its temp dirs behind in the seat TMPDIR on every run.
import atexit as _st_atexit, os as _st_os, shutil as _st_shutil, tempfile as _st_tempfile  # noqa: E401
_st_tempfile.tempdir = _st_os.environ["TMPDIR"] = _st_tempfile.mkdtemp(prefix="st_selftest_walls_slots_live_")
_st_atexit.register(_st_shutil.rmtree, _st_tempfile.tempdir, True)
import json
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import walls_slots_live as W  # noqa: E402

FAILS = []


def check(cond, what):
    print(("ok   " if cond else "FAIL ") + what)
    if not cond:
        FAILS.append(what)


def run(*extra):
    out = tempfile.mkdtemp(prefix="wsl_selftest_")
    p = subprocess.run([sys.executable, os.path.join(HERE, "walls_slots_live.py"), "--out-dir", out] + list(extra),
                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT, universal_newlines=True)
    rows = []
    try:
        rows = json.load(open(os.path.join(out, "session.json")))["rows"]
    except (OSError, ValueError):
        pass
    return p.returncode, rows, p.stdout


check(W.selftest() == [], "kernel mirror equals design section 3 (blows per cell) and section 4 (squeeze costs)")
check(W.ladder_ts(3, 510.0, False) == [1, 2, 3], "ladder_ts B3 granite: 1, B-1, B")
check(W.ladder_ts(6, 195.0, False, full=True) == [1, 2, 3, 4, 5, 6], "full ladder is 1..6")
check(W.stops_up_to(3) == 3 and W.stops_up_to(1) == 1 and W.stops_up_to(0) == 0, "wall inspect: StopsUpTo")
check(W.creature_line(4, 4, dict(hold_line=1.0, per=100.0), True)
      == "Breadth 4 cells · Squeezes through gaps of 2 cells · Walks through walls of up to 400 hit points · Smashes walls up to 3 cells thick · Held by walls 4 cells thick",
      "creature card rows for B4 (design 5.9 example, on the card since 2026-12-24)")
check(W.creature_line(2, 2, dict(hold_line=1.0, per=100.0), True)
      == "Breadth 2 cells · Squeezes through gaps of 1 cell · Walks through walls of up to 200 hit points · Smashes walls up to 1 cell thick · Held by walls 2 cells thick",
      "creature card rows for B2: one cell is '1 cell' (a thrumbo's card read '1 cells' live, 2026-12-24)")
check(W.wall_line(3, 3) == "Holds huge creatures up to breadth 3 · 3 thick here" and W.wall_line(0, 1) == "Holds huge creatures none · 1 thick here",
      "wall card row as one line")
check(W.parse_cell({"x": 3, "z": 9}) == (3, 9) and W.parse_cell("(3, 0, 9)") == (3, 9) and W.parse_cell([3, 0, 9]) == (3, 9), "cell parsing")
check(W.interp_cross([(0, 5, 0), (10, 7, 0)], 6) == 5.0, "interp_cross is linear between samples")
z = W.shelf_pack([("a", 30, 41), ("b", 30, 41), ("c", 30, 41)], (15, 15, 100, 120))
check(all(not W.overlaps(z[a], z[b], 2) for a in z for b in z if a < b), "shelf_pack zones do not overlap")
# pass 3 (2026-10-19): the lanes are sealed. Pass 2's open-ended lanes let the creature walk round (the decider breaks toward
# a REACHABLE goal only past a 2.5x detour), so a plan that leaks is refused before it is staged.
zone = (20, 20, W.LEAD + 6 + W.LEAD, W.LANE_H)
lanes = [W.build_ladder_lane("t%d" % t, "B4", "wood", False, t, zone) for t in range(1, 7)]
lanes += [W.build_canyon_lane("S%d" % sl, "B6", sl, (20, 20, W.LEAD + W.CANYON_LEN + W.LEAD, W.CANYON_H)) for sl in range(1, 7)]
check(all(not W.lane_leaks(ln, ln.meta.get("gap_cells") or ()) for ln in lanes), "every sealed ladder/canyon plan: no way to the goal round the structure")
check(all(W.lane_leaks(ln) for ln in lanes if ln.kind == "canyon"), "a canyon's gap IS a way through (the flood fill sees the gap)")
open_lane = W.build_ladder_lane("open", "B4", "wood", False, 1, zone, sealed=False)
check(W.lane_leaks(open_lane), "the same wall without its moat leaks (pass 2's layout)")
ln = lanes[0]
check(all(zone[1] < c[1] < zone[1] + zone[3] - 1 for c in ln.walls) and len(ln.walls) == W.LANE_H - 2, "a ladder wall spans the interior moat to moat")
check(ln.start not in W.moat_cells(zone) and ln.goal not in W.moat_cells(zone), "start and goal inside the moat")
for b_ in (2, 3, 4, 6):
    line = W.creature_line(b_, b_, dict(hold_line=1.0, per=100.0), True).lower()
    check(W.REPORT_SMASH not in line and W.REPORT_SQUEEZE not in line,
          "B%d creature line never reads as a smash/squeeze job report (pass 2 matched 'smash'/'squeez' in it)" % b_)
rc, rows, out = run("--dry-run")
check(rc == 0 and "DRY RUN" in out, "--dry-run exits 0")
rc, rows, out = run("--mock")
check(rc != 0 and rows and not [r for r in rows if r["status"] == "FAIL"], "clean --mock: owed work prevents strict success; no FAIL row (%d rows)" % len(rows))
check(len([r for r in rows if r["status"] == "PASS"]) > 80, "clean --mock exercises > 80 PASS rows")
# review wave 6 (2026-10-19): a mock run wrote seven ledger-ready `rimflow verify --result pass` lines against the fake game.
check("verify lines 0 " in out, "a --mock run writes no ledger-ready verify line (a mock proves paths, never the game)")
rc, rows, out = run("--mock", "--only", "A3")
check("verify lines 0 " in out, "a partial (--only) run writes no ledger-ready verify line (never recordable)")
for fault, prefix in (("hold", "A3_"), ("squeeze", "A2_cost"), ("roof", "A3_"), ("rock", "A2_"), ("scrape", "A6_scrape"),
                      ("defaults", "A8_defaults"), ("label", "A8_dialog_group")):
    rc, rows, out = run("--mock", "--mock-fault", fault)
    check(rc != 0, "planted %s fault returns nonzero strict exit" % fault)
    check(any(r["status"] == "FAIL" and r["id"].startswith(prefix) for r in rows), "--mock-fault %s turns a %s row to FAIL" % (fault, prefix))
rc, rows, out = run("--mock", "--mock-fault", "unsealed")
a3 = [r for r in rows if r["criterion"] == "A3"]
check(a3 and all(r["status"] == "UNMEASURED" and r["cls"] == "SITE" for r in a3),
      "--mock-fault unsealed (no moat): every A3 row is SITE/UNMEASURED (the creature walked round), never PASS")
rc, rows, out = run("--mock", "--mock-fault", "norock")
check(any(r["id"] == "A2_canyons" and r["status"] == "UNMEASURED" for r in rows) and not [r for r in rows if r["status"] == "FAIL"],
      "no placeable rock = A2 UNMEASURED, never PASS or FAIL")
from live_results import aggregate, scrape_widening
check(scrape_widening([], []) == "UNMEASURED", "no dead flank cannot pass widening")
check(scrape_widening([(1, 2)], []) == "FAIL", "dead flank still present fails widening")
check(scrape_widening([(1, 2)], [(1, 2)]) == "PASS", "observed removed flank passes widening")
for status, cls in (("FAIL", "MOD"), ("UNMEASURED", "SITE"), ("SKIP", "OWED"), ("PASS", "OWED")):
    check(not aggregate([dict(id="r", status=status, cls=cls)], ["r"])["gameplay_pass"],
          "%s/%s cannot pass gameplay" % (status, cls))
check(not aggregate([], ["missing"])["gameplay_pass"], "missing required row cannot pass")
check(W.verdicts([dict(id="ok", criterion="A7", status="PASS", cls="MOD"),
                  dict(id="load", criterion="A7", status="SKIP", cls="OWED")])["A7"][0] != "pass",
      "owed save/load prevents criterion PASS")

# Regression checks: unreadable settings / restless / roof-pair lanes report UNMEASURED rather than crashing or false MOD verdicts,
# and failed settings restores preserve UNRESTORED_SETTINGS.json.
import argparse as _ap
def _mk_session(mock=True):
    a = _ap.Namespace(mock=mock, dry_run=False, mock_fault=None, full_ladder=False, wave=8, long_restless=False, frame_budget_ms=150.0)
    s = W.Session(a, tempfile.mkdtemp(prefix="wsl_unit_"))
    s.knobs = dict(per=100.0, blow=20.0, hold_line=1.0, roof_hp=1.5, roof_dmg=0.6667, at_half=2.0, b2_breaks=True)
    s.canyon, s.roof_blows = {}, {}
    s.arena = W.plan_arena(s.size)
    return s

# 1) b1_a8_defaults: unreadable setting (None) -> UNMEASURED HARNESS, never FAIL MOD
_s = _mk_session()
_g = W.FakeHugeGame()
_g.settings.pop("wallsSlotsEnabled")
_s.B = _g
W.b1_a8_defaults(_s)
_r = next(r for r in _s.rows if r["id"] == "A8_defaults")
check(_r["status"] == "UNMEASURED" and _r["cls"] == "HARNESS", "unreadable setting in A8_defaults -> UNMEASURED HARNESS")

# 2) pen_runner: unreadable Restless (None across >=2 polls) -> UNMEASURED HARNESS, no TypeError crash
_s = _mk_session()
_g = W.FakeHugeGame()
_g.t_j_static_call = lambda method=None, args="", **kw: (
    {"success": False, "error": "unreadable"} if method == "Restless"
    else W.FakeHugeGame.t_j_static_call(_g, method=method, args=args, **kw))
_g.t_j_inspect_string = lambda **kw: {"success": True, "things": []}
_s.B = _g
W.b7_pen(_s)
_hs = next((r for r in _s.rows if r["id"] == "A5_hungry_small"), None)
check(_hs is not None and _hs["status"] == "UNMEASURED" and _hs["cls"] == "HARNESS"
      and not [r for r in _s.rows if r["id"].endswith("_crashed")],
      "unreadable Restless in pen_runner -> UNMEASURED HARNESS without TypeError crash")

# 3) roof_row + roof_compare: a lost open lane does not pollute roof_blows with 0 (no false PASS on roof_ratio)
_s = _mk_session()
_s.B = W.FakeHugeGame()
_ln_open = W.build_ladder_lane("roofpair_open", "B4", "granite", False, 1, (20, 20, 20, W.LANE_H))
_ln_open.out.update(lost="pawn dead", blows_seen=0)
W.roof_row(_s, _ln_open, "P1", {"b": 4, "p": 4, "f": 3}, [])
_s.roof_blows[True] = 10
W.roof_compare(_s, [])
_rr = next(r for r in _s.rows if r["id"] == "A6_roof_ratio")
check(_rr["status"] == "UNMEASURED" and _rr["cls"] == "HARNESS",
      "lost roof-pair lane leaves A6_roof_ratio UNMEASURED instead of false PASS against 0 blows")

# 4) UNRESTORED_SETTINGS.json survives a failed restore and clears only when set succeeds
_s = _mk_session(mock=False)
_s.UNRESTORED = os.path.join(tempfile.mkdtemp(prefix="wsl_unrest_"), "UNRESTORED_SETTINGS.json")
with open(_s.UNRESTORED, "w", encoding="utf-8") as _fh:
    json.dump({"temperamentEnabled": "True"}, _fh)
class _DownBridge(object):
    ok = False
    def call(self, tool, **kw):
        return {"success": self.ok}
_s.B = _DownBridge()
check(_s.restore_left_over() == {} and os.path.exists(_s.UNRESTORED), "failed restore_left_over keeps UNRESTORED_SETTINGS.json")
_s.restore_settings()
check(os.path.exists(_s.UNRESTORED), "failed restore_settings keeps UNRESTORED_SETTINGS.json")
_s.B.ok = True
_s.restore_settings()
check(not os.path.exists(_s.UNRESTORED), "successful restore_settings removes UNRESTORED_SETTINGS.json")

print("FAILS: %d" % len(FAILS))
sys.exit(1 if FAILS else 0)
