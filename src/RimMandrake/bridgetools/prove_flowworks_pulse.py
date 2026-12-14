"""Live proof for the FlowWorks Northstar v2 owed tools (plan
design/RimMandrake/flowworks_northstar_script_plan_2026-10-02.md section 8, items 1-3):
jawa/flowworks_pulse, jawa/flowworks_excavation_rect, jawa/flowworks_pit_report.

Run under Windows python.exe against a live bridge whose mod list carries FlowWorks
(modset_builder tier `flowworks`). Starts a debug quicktest map if none is up.

Checks (each prints PASS/FAIL; exit 1 on any FAIL):
  P1  refusal path: count=0 and count=501 fail and run nothing
  P2  a 1x4 D=1 strip fed by a painted 1-cell WaterShallow SOURCE at its west end; 3 pulses at
      0 ticks: pulsesRun==3, ticksGame unchanged, nextPulseTick untouched, pulse-0 vector ==
      [0,0,0,0], something moved, and every per-pulse vector == PulseOracle (exact level; it models no recession).
      The oracle carries the game's film pass (level_water.film_pass, RIMMANDRAKE_TEACH_PULSE_ORACLE_THE_SHEET_PASS): its
      ground is read from the game (each square's sheet kind, and its soak from the game's own SoakCmPerDay of its
      terrain), drying and plant drink are off for the three pulses (refill too), and the film the game holds after them
      must equal the oracle's, square by square.
      (Before 2026-10-02 the strip had NO source: F=1 at its west end on a uniform D=1 strip is
      already a fixed point of the engine, so 'something moved' could never pass -- HARNESS.)
  P3  second instrument: excavation_rect over the strip == the last pulse vector
  P4  engine toggle OFF -> pulse REFUSED (setting restored in finally)
  P5  pit_report: a D=4 cell reads superdeep with no legacy holder Thing and no pawns; a D=1 strip cell is not superdeep
Each pulse's vector is printed so the flow itself can be eyeballed against the oracle.
"""
_RM_ROOT = __import__("pathlib").Path(__file__).resolve().parents[3]
import json
import sys
import time

sys.path.insert(0, str(_RM_ROOT / "src" / "RimMandrake" / "Utils"))
import rimbridge_client as rb  # noqa: E402
import proof_exit  # noqa: E402

SETTINGS = "RimMandrake.FlowWorks.RimMandrakeFlowWorksSettings"
S_SHEET = "RimMandrake.FlowWorks.Sheet.RM_SheetSettings"
SHEET_PROOFS = "RimMandrake.FlowWorks.Sheet.RM_SheetProofs"
SHEET_COMP = "RimMandrake.FlowWorks.Sheet.RM_MapComponent_Sheet"
HOLDS_KINDS = ("Open", "Door", "Grate")   # RM_SheetMath.World.HoldsSheet
S = proof_exit.connect(timeout=600.0)
FAILS = []


def call(t, **p):
    r = S.call(t, p) or {}
    if isinstance(r, dict) and r.get("content"):
        try:
            r = json.loads(r["content"][0]["text"])
        except Exception:
            pass
    return r


def check(name, ok, detail=""):
    print(("PASS " if ok else "FAIL ") + name + ("" if ok else "  " + str(detail)[:600]))
    if not ok:
        FAILS.append(name)


import os as _os
sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), '..', 'Utils'))
from await_lifecycle import await_lifecycle  # noqa: E402
_lc = await_lifecycle(call, "map_ready", 400, start=True)
if not _lc.ok:
    print("UNMEASURED: %s" % _lc.reason)
    sys.exit(2)

eng = call("jawa/flowworks_engine_state")
if not eng.get("success"):
    proof_exit.could_not_look("FlowWorks engine not reachable: %r" % eng)

# Find a dry, undug 1x5 strip (4 channel cells + a D=4 cell) near the map centre.
info = call("jawa/map_info")
cx, cz = (info.get("sizeX") or info.get("size", {}).get("x") or 250) // 2, (info.get("sizeZ") or info.get("size", {}).get("z") or 250) // 2
rect = call("jawa/flowworks_excavation_rect", x=cx - 15, z=cz - 15, w=30, h=30)
check("rect read on the search area", rect.get("success") and rect.get("cellsScanned") == 900, rect)
ok_cells = {(r["x"], r["z"]) for r in rect.get("rows", [])
            if r["d"] == 0 and r["dl"] == 0 and not r["isSource"] and "Water" not in (r.get("terrain") or "")}
strip = None
# The WHOLE 9x3 block around source+strip+deep must be undug and dry: on 2026-10-02 a previous
# run's D=4 cell sat west of the new source, joined the source to ITS component first, and the
# strip then stalled at [1,0,0,0] (the engine marks a source cell visited by the first component
# that reaches it -- FLOWWORKS_SHARED_SOURCE_STALL_1). SITE defect of this search, now excluded.
def static(method, args, ty=SHEET_PROOFS):
    r = call("jawa/static_call", type=ty, method=method, args=args)
    txt = str(r.get("result") or r.get("message") or r.get("error") or "")
    if r.get("success") is not True or txt.startswith("REFUSED"):
        proof_exit.could_not_look("%s.%s(%s) answered %r" % (ty, method, args, r))
    return txt


def kv(txt):
    return dict(t.split("=", 1) for t in txt.split()[1:] if "=" in t)


# RIMMANDRAKE_TEACH_PULSE_ORACLE_THE_SHEET_PASS: the film reaches 2 squares round the strip, so the block is 9x5 and holds
# no film water before the run (a square the oracle does not know is dug or wet would read as dry soil to it).
for z in range(cz - 14, cz + 14):
    for x in range(cx - 14, cx + 7):
        if all((x + i, z + j) in ok_cells for i in range(-1, 8) for j in (-2, -1, 0, 1, 2)) \
                and kv(static("ProofSheetRect", "%d;%d;9;5" % (x - 1, z - 2))).get("dl") == "0":
            source = (x, z)            # painted WaterShallow: a 1-cell limited body (cap V2.pond_capacity(1))
            strip = [(x + 1 + i, z) for i in range(4)]
            deep = (x + 6, z)          # one dry gap cell between the strip and the D=4 cell
            break
    if strip:
        break
if not strip:
    proof_exit.could_not_look("no undug dry 9x5 block free of film near the centre - use a fresh map")

# validation_v2's PulseOracle (the exact-level engine) and its pond rule, for P2's expectations
import importlib.util  # noqa: E402
_spec = importlib.util.spec_from_file_location(
    "fw_v2", str(_RM_ROOT / "src" / "RimMandrake" / "FlowWorks" / "northstar" / "validation_v2.py"))
V2 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(V2)

# P1 refusal path
for bad in (0, 501):
    r = call("jawa/flowworks_pulse", count=bad)
    check("P1 count=%d refused" % bad, r.get("success") is False, r)

# P2 source + strip + 3 pulses
# The film needs ground that soaks round the strip; the quicktest colony's flagstone does not (Steve3, lane job
# J20261214T104718Z-af6fbd: no film square formed, so the film half of P2 read nothing). Soil over the whole 9x5 block makes
# the film pass act on every run; the soak itself is still read from the game below.
r = call("jawa/set_terrain_batch", ops="Soil:%d,%d,9,5" % (source[0] - 1, source[1] - 2), clearOverlays=True)
check("P2 paint the 9x5 block Soil", r.get("success") and r.get("cellsChanged") is not None, r)
r = call("jawa/set_terrain_batch", ops="WaterShallow:%d,%d,1,1" % source)
check("P2 paint source %s" % (source,), r.get("success") and r.get("cellsChanged") == 1, r)
b = call("jawa/flowworks_body_report", x=source[0], z=source[1], classify=True)
cap1 = V2.pond_capacity(1)
check("P2 source classified (limited, cap %g)" % cap1, b.get("success") and (b.get("body") or {}).get("limitless") is False
      and abs(((b.get("body") or {}).get("capacity") or 0) - cap1) < 1e-3 and abs(((b.get("body") or {}).get("stock") or 0) - cap1) < 1e-3, b)
for i, (x, z) in enumerate(strip):
    r = call("jawa/flowworks_excavation_drive", x=x, z=z, deepenLevels=1, setBodyWaterM=-1)
    check("P2 drive %s" % ((x, z),), r.get("success") and r.get("depth") == 1, r)
for _ in range(4):
    call("jawa/flowworks_excavation_drive", x=deep[0], z=deep[1], deepenLevels=1, setBodyWaterM=-1)
def read_toggle(field):
    reply = call("jawa/mod_settings_field", typeName=SETTINGS, action="get", field=field)
    value = reply.get("value")
    if reply.get("success") is not True or str(value).lower() not in ("true", "false"):
        proof_exit.could_not_look("cannot read FlowWorks setting %s: %s" % (field, reply))
    return value


# Refill OFF for the three pulses: the exact oracle models no refill, and refill adds a few dL a pulse to the pond, which
# the per-dL compare sees (live 2026-11-13 round 4: [3336,3336] against [3334,3333]; validation_v2 reds the same way).
def read_field(ty, field):
    reply = call("jawa/mod_settings_field", typeName=ty, action="get", field=field)
    if reply.get("success") is not True or reply.get("value") is None:
        proof_exit.could_not_look("cannot read setting %s.%s: %s" % (ty, field, reply))
    return reply.get("value")


# The film ground, as the game's sheet kernel sees it (RIMMANDRAKE_TEACH_PULSE_ORACLE_THE_SHEET_PASS): each square of the
# 9x5 block holds a film where its sheet kind holds sheet and its terrain soaks (RM_FilmMath.Holds); its soak a pulse is
# the game's SoakCmPerDay of its terrain at the pulse in force. Read before the pulses.
film_on = str(read_field(S_SHEET, "canalFilmEnabled")).lower() == "true"
ledger0 = kv(static("ProofSheetLedger", "-"))
block_rect = call("jawa/flowworks_excavation_rect", x=source[0] - 1, z=source[1] - 2, w=9, h=5)
terrain = {(r["x"], r["z"]): r.get("terrain") for r in block_rect.get("rows", [])}
soak_cm, soak_milli = {}, {}
block = [(source[0] + i, source[1] + j) for i in range(-1, 8) for j in (-2, -1, 0, 1, 2)]
for c in block:
    if c == source or c in strip or c == deep:
        continue
    kind = kv(static("ProofSheetCell", "%d,%d" % c)).get("kind")
    t = terrain.get(c)
    if t not in soak_cm:
        soak_cm[t] = float(static("SoakCmPerDay", t, ty=SHEET_COMP))
    soak_milli[c] = V2.level_water.soak_milli_per_pulse(soak_cm[t], int(ledger0["pulseTicks"])) if kind in HOLDS_KINDS else 0
print("   film %s: retention %s dL, pulse %s ticks, soak cm/day by terrain %s, %d of %d block squares hold a film" % (
    "ON" if film_on else "OFF", ledger0.get("retention"), ledger0.get("pulseTicks"), soak_cm,
    sum(1 for v in soak_milli.values() if v > 0), len(soak_milli)))

# Refill, drying and plant drink OFF for the three pulses: the exact oracle models no refill (it adds a few dL a pulse to the
# pond, which the per-dL compare sees: live 2026-11-13 round 4, [3336,3336] against [3334,3333]), and drying and drink
# depend on each square's temperature and plant, which this proof does not read (they change the film from the first
# pulse after it forms; the film's soak stays on, read above). Each is restored in the finally.
OFF = [(SETTINGS, "refillEnabled", "False"), (S_SHEET, "dryCmPerDayAt20C", "0"), (S_SHEET, "cropDrinkCmPerDay", "0")]
before_off = [(ty, f, read_field(ty, f)) for ty, f, _ in OFF]
try:
    for ty, f, v in OFF:
        call("jawa/mod_settings_field", typeName=ty, action="set", field=f, value=v)
    p = call("jawa/flowworks_pulse", count=3, x=strip[0][0], z=strip[0][1], w=4, h=1)
finally:
    for ty, f, v in before_off:
        call("jawa/mod_settings_field", typeName=ty, action="set", field=f, value=str(v))
check("P2 refill, drying and drink restored", all(str(read_field(ty, f)) == str(v) for ty, f, v in before_off), before_off)
check("P2 pulse call", p.get("success"), p)
pulses = p.get("pulses") or []
LV = lambda row: [d // 10000 for d in row["dl"]]   # noqa: E731  whole levels from the one water number (no notch vector since it)
for row in pulses:
    print("   pulse %d  levels=%s  dL=%s  D=%s  sumDl=%s changed=%s" % (row["pulse"], LV(row), row["dl"], row["depth"], row["sumDl"], row["cellsDlChanged"]))
check("P2 pulsesRun==3 and 4 records", p.get("pulsesRun") == 3 and len(pulses) == 4, p.get("pulsesRun"))
check("P2 zero ticks spent", p.get("ticksBefore") == p.get("ticksGame"), (p.get("ticksBefore"), p.get("ticksGame")))
check("P2 scheduler untouched", p.get("nextPulseTickUntouched") is True, p)
check("P2 pulse-0 vector == [0,0,0,0]", pulses and pulses[0]["dl"] == [0, 0, 0, 0], pulses[:1])
check("P2 something moved in 3 pulses", any(r["cellsDlChanged"] for r in pulses[1:]), pulses)
# The oracle seeded with the LIVE body (stock and capacity as classified): the exact engine solves the pond and the strip it
# reaches to ONE surface each pulse, and a still pond sheds no squares (POND_DEPTH_BUILD_SHALLOWS_BEFORE_MUD). The old P2
# (notch era) expected a cap-5 source that receded after one level (RIMMANDRAKE_RECHECK_PULSE_PROOF_P2_BUILT_FOR_NOTCHES).
bod = b.get("body") or {}
film = V2.level_water.FilmGround(soak_milli=soak_milli, evap_milli=0, drink_milli=0,
                                 retention=int(ledger0["retention"])) if film_on else None
o = V2.PulseOracle(info.get("sizeX") or 250, info.get("sizeZ") or 250, {source: 0},
                   {0: {"limitless": False, "stock": float(bod.get("stock") or 0), "capacity": float(bod.get("capacity") or 0),
                        "cells": [source]}}, recession=True,
                   beds={source: V2.POND_LEVELS_PER_CELL},   # a painted WaterShallow square's bed, as validation_v2.site_beds()
                   film=film)
for c in strip:
    o.dig(c, 1)
pred = o.run(strip, 3)
# the oracle is the exact-level engine: its vectors are decilitres, compared to the bridge's per-cell dL
check("P2 every pulse vector == oracle %s" % pred, pulses and [list(r["dl"]) for r in pulses[1:]] == pred,
      [r["dl"] for r in pulses[1:]])
# the second instrument of the film pass: the film the game holds after the pulses, square by square, against the oracle's
if film is not None:
    live_film = {c: int(kv(static("ProofSheetCell", "%d,%d" % c)).get("dl") or 0) for c in soak_milli}
    live_film = {c: d for c, d in live_film.items() if d}
    print("   film after 3 pulses: game %d squares %d dL, oracle %d squares %d dL" % (
        len(live_film), sum(live_film.values()), len(film.dl), sum(film.dl.values())))
    check("P2 the film the game holds == the oracle's film (%d squares, %d dL)" % (len(film.dl), sum(film.dl.values())),
          live_film == film.dl, sorted(set(live_film.items()) ^ set(film.dl.items()))[:12])
    # without a film the two halves above cannot tell this oracle from one with no film pass (SITE, not a pass of the film)
    check("P2 the film pass acted: the canal paid the ground (%d dL), a film stands" % film.taken,
          film.taken > 0 and bool(film.dl), (film.taken, film.dl))
# A receded cell is no longer liquid terrain, so body_report AT it answers body=null; read the
# body by id from the pulse tool's own per-pulse bodies[] instead.
bid = (b.get("body") or {}).get("id")
last = next((x for x in ((pulses[-1].get("bodies") or []) if pulses else []) if x.get("id") == bid), {})
want = o.stock_of(0)
got = last.get("stock") if last.get("stock") is not None else -9
check("P2 source paid into the strip, stock == oracle %.4f, nothing receded" % want,
      abs(got - want) < 0.0005 and got < float(bod.get("capacity") or 0) - 0.5 and last.get("recededCount") == 0, last)

# P3 independent read
r = call("jawa/flowworks_excavation_rect", x=strip[0][0], z=strip[0][1], w=4, h=1)
check("P3 rect == last pulse vector", r.get("success") and pulses and [c["dl"] for c in r["rows"]] == pulses[-1]["dl"],
      (r.get("rows"), pulses[-1:] if pulses else None))

# P4 engine OFF refuses
before = read_toggle("depthEngineEnabled")
try:
    call("jawa/mod_settings_field", typeName=SETTINGS, action="set", field="depthEngineEnabled", value="False")
    r = call("jawa/flowworks_pulse", count=1)
    check("P4 engine OFF refused", r.get("success") is False and (r.get("details") or {}).get("refused") is True, r)
finally:
    call("jawa/mod_settings_field", typeName=SETTINGS, action="set", field="depthEngineEnabled",
         value=str(before))
after = call("jawa/mod_settings_field", typeName=SETTINGS, action="get", field="depthEngineEnabled")
check("P4 toggle restored", str(after.get("value")) == str(before), (before, after))

# P5 pit report
# SUPERDEEP_HOLDER_RETIRE_1: a pit is a D=4 grid cell with no holder Thing, so the report reads the grid.
r = call("jawa/flowworks_pit_report", x=deep[0], z=deep[1])
check("P5 D=4 cell is superdeep, no legacy holder, no pawns", r.get("success") and r.get("depthRaw") == 4
      and r.get("isSuperdeep") is True and r.get("legacyHolders") == [] and r.get("pawns") == [], r)
r = call("jawa/flowworks_pit_report", x=strip[1][0], z=strip[1][1])
check("P5 D=1 cell is not superdeep", r.get("success") and r.get("depthRaw") == 1 and r.get("isSuperdeep") is False, r)

print("\n%d FAIL(s): %s" % (len(FAILS), FAILS) if FAILS else "\nALL PASS")
sys.exit(1 if FAILS else 0)
