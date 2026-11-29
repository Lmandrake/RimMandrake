"""scene_tank_port_first_hose_stage.py - stage and save the two fixture saves of scene_tank_port_first_hose.py.

    python.exe src\\RimMandrake\\FlowWorks\\northstar\\scene_tank_port_first_hose_stage.py --game ArchBig
    python.exe src\\RimMandrake\\FlowWorks\\northstar\\scene_tank_port_first_hose_stage.py --game ArchBig --plant second_hose_uncoupled

Why a fixture: the scene's staging lays each hose and charges each battery with raw bridge calls (HoseProbe.Now "lay:" and
"reelin:", jawa/battery_set): the scene library has no order verb for a hose (RIMMANDRAKE_BUILD_CAST_ASSERTS_AND_ORDER_THROUGH_GIVER),
so a run that stages them itself is stamped EXPLORED and counts for no bar. This script does that staging once, on a fresh
quicktest map, and saves it; the scene loads the save in a fresh game process and only takes what the save holds. The process
that stages is marked EXPLORED: restart the game before `scene.py accept` loads the save (a save written in a marked process
does not carry the mark, scene_contracts/raw.md).

Seven stations (26 x 24, cleaned first) in the map's south-west, the layout of scene_tank_port_first_hose.py's docstring:
stations 0-5 the six v4 tanks (tall, cargo, extra-tall; Industrial, Futuristic), station 6 an Industrial cargo tank whose first
hose is reeled in before the save. The planted save (--plant second_hose_uncoupled) lays hose B to (17, 10), two cells short of
the tank, so it is not coupled.

Writes the ids the scene takes into scene_tank_port_first_hose_fixture.json (one block for each save), prints FIXTURE lines,
exit 0 when every staging step was done, 1 when one was not (the line says which), 5 when no fresh map came up.
"""
import argparse
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
UTILS = os.path.normpath(os.path.join(HERE, "..", "..", "Utils"))
for p in (HERE, UTILS):
    if p not in sys.path:
        sys.path.insert(0, p)

import scene  # noqa: E402
from scene import cond as c  # noqa: E402

FIXTURE_JSON = os.path.join(HERE, "scene_tank_port_first_hose_fixture.json")
SAVES = {"real": "FLOWWORKS_TANK_PORT_FIXTURE", "second_hose_uncoupled": "FLOWWORKS_TANK_PORT_FIXTURE_PLANT_SECOND_HOSE_UNCOUPLED"}
PROBE = "RimMandrake.FlowWorks.Hose.HoseProbe"
TANKS = [(d, l) for d in ("RM_LiquidTankTall", "RM_UniversalCargoTank", "RM_UniversalCargoTankXTall") for l in ("Industrial", "Futuristic")]
# stations in the map's south-west: live run 1 (2026-11-28) put station 2 at the map centre, where the quicktest colony
# stands, and both its hoses came unlaid there with no liquid moved (cause unread)
ST_W, ST_H, ST_X0, ST_Z0, ST_GAP = 26, 24, 20, 20, 4
REELIN = len(TANKS)        # station 6: an Industrial cargo tank whose first hose is reeled in before the save
T, END_A, END_B, END_B_PLANT = (16, 13), (16, 12), (17, 12), (17, 10)
REEL_A, REEL_B = (3, 8), (3, 19)
# validation_core.REEL_POS_SHIFT / reel_facing / reel_pos, copied: the scene library refuses a script that imports that layer
REEL_POS_SHIFT = {0: (0, 0), 1: (0, 1), 2: (1, 1), 3: (1, 0)}


def station(i):
    """(x, z, w, h) of station i in map cells (pure)."""
    return (ST_X0 + (i % 4) * (ST_W + ST_GAP), ST_Z0 + (i // 4) * (ST_H + ST_GAP), ST_W, ST_H)


def reel_at(corner, target):
    """The build Position and facing (Rot4 int) of a 2x2 reel on footprint corner `corner` facing its hose's target (pure)."""
    dx, dz = target[0] + 0.5 - (corner[0] + 1), target[1] + 0.5 - (corner[1] + 1)
    rot = (1 if dx > 0 else 3) if abs(dx) >= abs(dz) else (0 if dz > 0 else 2)
    sx, sz = REEL_POS_SHIFT[rot]
    return (corner[0] + sx, corner[1] + sz), rot


def probe(s, cmd):
    """HoseProbe.Now through jawa/static_call: the probe's own JSON (the reply's "result" string), or a STAGING_FAULT."""
    r = s.raw("jawa/static_call", type=PROBE, method="Now", args=cmd)
    reply = next((x for x in (r, getattr(r, "v", None), getattr(r, "reply", None)) if isinstance(x, dict)), {})
    try:
        ans = json.loads(reply.get("result") or "{}")
    except (TypeError, ValueError):
        ans = {}
    if not ans.get("success"):
        raise scene.Fault("STAGING_FAULT", detail="hose probe %r answered %s" % (cmd, json.dumps(reply, default=str)[:400]))
    return ans


def reel_ids(s):
    """{(x, z): id} of every RM_HoseReel on the map, read from the game."""
    r = s.raw("jawa/list_things", defName="RM_HoseReel", limit=100)
    reply = next((x for x in (r, getattr(r, "v", None), getattr(r, "reply", None)) if isinstance(x, dict)), {})
    return {(t.get("x"), t.get("z")): t.get("id") or t.get("thingId") for t in (reply.get("things") or [])}


def stage_tank(s, i, d, l, planted, reelin=False):
    """Stage station i; -> {alias: thing id} of what the scene takes (hose B's reel id is filled in by the caller)."""
    rect = station(i)
    ox, oz = rect[:2]
    terrain = {"soil%d" % i: dict(rect=(0, 0, ST_W, ST_H), terrain="Soil"),
               "pondA%d" % i: dict(rect=(2, 5, 3, 2), terrain="WaterShallow"),
               "pondB%d" % i: dict(rect=(2, 16, 3, 2), terrain="WaterShallow"),
               "pondP%d" % i: dict(rect=(16, 18, 3, 2), terrain="WaterShallow")}
    pos_a, rot_a = reel_at(REEL_A, END_A)
    things = {
        "tank%d" % i: dict(thing=d, at=T, style="%s_%s" % (d, l)),
        "pumpA%d" % i: dict(thing="RM_LiquidPump", at=(3, 7)), "batA%d" % i: dict(thing="Battery", at=(6, 6)),
        "pumpB%d" % i: dict(thing="RM_LiquidPump", at=(3, 18)), "batB%d" % i: dict(thing="Battery", at=(6, 17)),
        "pumpP%d" % i: dict(thing="RM_LiquidPump", at=(17, 17)), "batP%d" % i: dict(thing="Battery", at=(20, 17)),
        "pipe%d" % i: dict(thing="RM_UniversalPipe", at=[(17, 16), (17, 15)]),
        "hoseA%d" % i: dict(thing="RM_HoseReel", at=pos_a, rot=rot_a),
    }
    cast = s.stage(station=rect, terrain=terrain, things=things)
    # reel B after reel A: the lower reel id is the FIRST hose (TankDrawnPort.Holder)
    end_b = END_B_PLANT if planted else END_B
    pos_b, rot_b = reel_at(REEL_B, end_b)
    # s.act.place takes map cells (s.stage's station positions are relative to its corner)
    s.act.place("RM_HoseReel", at=(ox + pos_b[0], oz + pos_b[1]), rot=rot_b, bind="hoseB%d" % i, name="reelB%d" % i)
    for bat in ("batA%d", "batB%d", "batP%d"):
        tid = getattr(cast[bat % i], "id", None)
        s.raw("jawa/battery_set", thing=tid, mode="setPct", value=1.0)     # a battery is built empty
        e = s.read(bat % i, "comp<CompPowerBattery>.storedEnergy")
        if e.state != "ok" or not e.v > 0:
            raise scene.Fault("STAGING_FAULT", detail="battery %s holds no energy after battery_set: %r" % (bat % i, e))
    probe(s, "lay:%d,%d,%d,%d" % (ox + REEL_A[0], oz + REEL_A[1], ox + END_A[0], oz + END_A[1]))
    probe(s, "lay:%d,%d,%d,%d" % (ox + REEL_B[0], oz + REEL_B[1], ox + end_b[0], oz + end_b[1]))
    if reelin:
        probe(s, "reelin:%d,%d" % (ox + REEL_A[0], oz + REEL_A[1]))     # the first hose leaves before the save
    ids = {a % i: getattr(cast[a % i], "id", None) for a in ("tank%d", "pumpA%d", "pumpB%d", "pumpP%d", "hoseA%d")}
    return ids, (ox + pos_b[0], oz + pos_b[1])


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--game", default=os.environ.get("RM_GAME_NAME") or "ArchBig")
    ap.add_argument("--plant", choices=sorted(set(SAVES) - {"real"}))
    a = ap.parse_args(argv)
    which = a.plant or "real"
    planted = a.plant == "second_hose_uncoupled"
    ids = {}
    # the stage session plays no tick: its contract is only the form the library asks for (made here, so that the scene,
    # which imports this module for its layout, holds one contract)
    stage = scene.contract(claim="stage the tank port fixture (no run)", kind="A", exposure=c.played(1), success=[c.played(1)],
                           forbidden=[], end=1, limit=1)
    with scene.open(a.game, contract=stage, needs={"mods": ["FlowWorks"], "map": "fresh:quicktest", "calm": "standard"}) as s:
        reels_b = {}
        for i, (d, l) in enumerate(TANKS):
            got, reels_b[i] = stage_tank(s, i, d, l, planted)
            ids.update(got)
        got, reels_b[REELIN] = stage_tank(s, REELIN, "RM_UniversalCargoTank", "Industrial", planted, reelin=True)
        ids.update(got)
        found = reel_ids(s)
        for i, cell in reels_b.items():
            ids["hoseB%d" % i] = found.get(cell)
        missing = sorted(k for k, v in ids.items() if not v)
        if missing:
            print("NOT STAGED: no id read for %s (reels found: %s)" % (", ".join(missing), sorted(found)))
            return 1
        r = s.raw("rimworld/save_game", saveName=SAVES[which])
        reply = next((x for x in (r, getattr(r, "v", None), getattr(r, "reply", None)) if isinstance(x, dict)), {})
        if reply.get("success") is False or not reply.get("path"):
            print("NOT SAVED: save_game answered %s" % json.dumps(reply, default=str)[:300])
            return 1
        tick = s.read("game", "tickManager.TicksGame")
    book = json.load(open(FIXTURE_JSON, encoding="utf-8")) if os.path.exists(FIXTURE_JSON) else {}
    book[which] = {"save": SAVES[which], "game": a.game, "path": reply.get("path"), "tick": getattr(tick, "v", None), "ids": ids}
    with open(FIXTURE_JSON, "w", encoding="utf-8") as f:
        json.dump(book, f, indent=1, sort_keys=True)
        f.write("\n")
    for k in sorted(ids):
        print("FIXTURE %s %s = %s" % (which, k, ids[k]))
    print("TANK PORT FIXTURE %s saved as %s (%s); restart the game before scene.py accept loads it" % (
        which, SAVES[which], reply.get("path")))
    return 0


if __name__ == "__main__":
    sys.exit(main())
