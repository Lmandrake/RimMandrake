"""scene_tank_port_first_hose.py - FlowWorks row TANKPORT_first_hose_on_spigot_rest_behind, on the scene library 0.3.0.

RIMMANDRAKE_CONNECT_HOSES_AT_TANK_PORT_FIRST_THEN_BEHIND (owner by card 2026-11-28: "test pipe & hose connectivity to them ...
connect a hose to the port the first time and just have additional hoses connect "behind" it"). Kind A: one valid run decides.

CONTRACT (stated before the first run)
  claim     on each of the six v4 tall / cargo / extra-tall tanks (Industrial, Futuristic) two hoses and one pipe all carry
            water into the tank, and the first hose's end holds the drawn spigot (on the four pictures that draw one) while
            the second hose stays behind it.
  entry     HoseProbe.Now("lay:...") lays each hose (jawa/static_call: the library's order verb is not built,
            RIMMANDRAKE_BUILD_CAST_ASSERTS_AND_ORDER_THROUGH_GIVER), so the run is stamped EXPLORED.
  valid     every hose reads laid, every pump stands on its pond with a charged battery (exposure).
  success   at the end: each hose's credited units > 0 (liquid passed through it), each pipe pump's Moved > 0 (its only outlet
            is the pipe into the tank), hose A (the lower reel id) drawnPortHeld == the picture draws a spigot, at the bore's x
            measured from the art (Machinery/TankDrawnPortTable.cs) within 0.01 cell. Station 6 (Industrial cargo): hose A is
            reeled in before the run, and hose B holds the spigot and carries water.
  forbidden hose B of stations 0-5 reads drawnPortHeld on any tick (two ends drawn on one spigot), hose A does on a tall
            tank (its picture draws no spigot), or station 6's wound-in hose A does. No raid, no pawn is staged.
  end       900 ticks (three pump cycles of 250 and the hose's 60-tick discovery), limit 1000.

Each tank stands on its own station (26 x 24, cleaned first). Station-relative layout, copied from proof_hose scene 0 and
pond_pump (pond south of the pump, battery within the pump's connect range):
  tank T 2x2 at (16, 13); hose A ends on (16, 12), hose B on (17, 12) -- both in front of the south spigot
  line A: WaterShallow pond (2..4, 5..6), pump (3, 7), Battery (6, 6), reel A footprint (3, 8) (couples to the pump)
  line B: WaterShallow pond (2..4, 16..17), pump (3, 18), Battery (6, 17), reel B footprint (3, 19), built after reel A
  pipe:   pump (17, 17) with its pond (16..18, 18..19) north of it, Battery (20, 17), RM_UniversalPipe (17, 16), (17, 15)
          into T's north side
PLANT second_hose_uncoupled: hose B is laid to (17, 10), two cells short of the tank, so it is not coupled: the scene must FAIL.

    python.exe src\\RimMandrake\\Utils\\scene.py accept src\\RimMandrake\\FlowWorks\\northstar\\scene_tank_port_first_hose.py
    python.exe src\\RimMandrake\\Utils\\scene.py accept src\\RimMandrake\\FlowWorks\\northstar\\scene_tank_port_first_hose.py --plant second_hose_uncoupled
"""
import json
import os
import re

import scene
from scene import cond as c

GAME = "ArchSmall"
TICKS, LIMIT = 900, 1000
HERE = os.path.dirname(os.path.abspath(__file__))
TABLE = os.path.join(HERE, "..", "Source", "Machinery", "TankDrawnPortTable.cs")
PROBE = "RimMandrake.FlowWorks.Hose.HoseProbe"
REEL = "comp<CompHoseReel>"
TANKS = [(d, l) for d in ("RM_LiquidTankTall", "RM_UniversalCargoTank", "RM_UniversalCargoTankXTall") for l in ("Industrial", "Futuristic")]
# stations in the map's south-west: live run 1 (2026-11-28) put station 2 at the map centre, where the quicktest colony
# stands, and both its hoses came unlaid there with no liquid moved (cause unread)
ST_W, ST_H, ST_X0, ST_Z0, ST_GAP = 26, 24, 20, 20, 4
REELIN = len(TANKS)        # station 6: an Industrial cargo tank whose first hose is reeled in before the run
T, END_A, END_B, END_B_PLANT = (16, 13), (16, 12), (17, 12), (17, 10)
REEL_A, REEL_B = (3, 8), (3, 19)


def drawn_ports():
    """(def, look) -> (along, inset) from the generated art table: the expectation, read from the art, never typed here."""
    t = open(TABLE, encoding="utf-8").read()
    col = {k: [x.strip().strip('"') for x in re.search(r"\b%s = \{([^}]*)\}" % k, t).group(1).split(",") if x.strip()]
           for k in ("Defs", "Looks", "Side", "Along", "Inset")}
    return {(d, l): (float(a), float(i)) for d, l, sd, a, i in zip(col["Defs"], col["Looks"], col["Side"], col["Along"], col["Inset"])
            if sd == "0"}


PORTS = drawn_ports()


def station(i):
    return (ST_X0 + (i % 4) * (ST_W + ST_GAP), ST_Z0 + (i // 4) * (ST_H + ST_GAP), ST_W, ST_H)


# validation_core.REEL_POS_SHIFT / reel_facing / reel_pos, copied: `scene.py accept` refuses a script that imports that layer
REEL_POS_SHIFT = {0: (0, 0), 1: (0, 1), 2: (1, 1), 3: (1, 0)}


def reel_at(corner, target):
    """The build Position and facing (Rot4 int) of a 2x2 reel on footprint corner `corner` facing its hose's target."""
    dx, dz = target[0] + 0.5 - (corner[0] + 1), target[1] + 0.5 - (corner[1] + 1)
    rot = (1 if dx > 0 else 3) if abs(dx) >= abs(dz) else (0 if dz > 0 else 2)
    sx, sz = REEL_POS_SHIFT[rot]
    return (corner[0] + sx, corner[1] + sz), rot


def success_for(i, d, l):
    ox, oz = station(i)[:2]
    out = [c.value("hoseA%d" % i, REEL + ".unitsSeen") > 0, c.value("hoseB%d" % i, REEL + ".unitsSeen") > 0,
           c.value("pumpP%d" % i, "Moved") > 0]
    if (d, l) in PORTS:
        along, inset = PORTS[(d, l)]
        px, pz = ox + T[0] + along, oz + T[1] + inset
        # X only: the judge reads at most 64 nodes in one condition; Z is on the same art-table row as X
        out += [c.value("hoseA%d" % i, REEL + ".drawnPortHeld") == True,                                     # noqa: E712
                c.value("hoseA%d" % i, REEL + ".drawnPortX").in_(px - 0.01, px + 0.01)]
    return out


contract = scene.contract(
    claim="on each v4 tall, cargo and extra-tall tank two hoses and a pipe all carry water in; the first hose holds the drawn "
          "spigot and the second stays behind it",
    kind="A",
    exposure=[c.value(a % i, REEL + ".laid") == True for i in range(len(TANKS)) for a in ("hoseA%d", "hoseB%d")]   # noqa: E712
    + [c.value("hoseB%d" % REELIN, REEL + ".laid") == True, c.value("hoseA%d" % REELIN, REEL + ".laid") == False],   # noqa: E712
    success=[c.played(TICKS)] + [x for i, (d, l) in enumerate(TANKS) for x in success_for(i, d, l)]
    # station 6: the first hose was wound in, so the second takes the spigot and carries water
    + [c.value("hoseB%d" % REELIN, REEL + ".drawnPortHeld") == True, c.value("hoseB%d" % REELIN, REEL + ".unitsSeen") > 0,  # noqa: E712
       c.value("pumpP%d" % REELIN, "Moved") > 0],
    # two hose ends on one spigot on any tick: the second hose was not put behind the first
    # and a hose held on a spigot that the picture does not draw (the two tall v4 tanks)
    forbidden=[c.value("hoseB%d" % i, REEL + ".drawnPortHeld") == True for i in range(len(TANKS))]                  # noqa: E712
    + [c.value("hoseA%d" % i, REEL + ".drawnPortHeld") == True for i, t in enumerate(TANKS) if t not in PORTS]    # noqa: E712
    # a wound-in hose still reading the spigot (live run 1: the field went stale when a hose stopped lying)
    + [c.value("hoseA%d" % REELIN, REEL + ".drawnPortHeld") == True],                                             # noqa: E712
    end=TICKS, limit=LIMIT)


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


def stage_tank(s, i, d, l, planted, reelin=False):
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
    tank_cell = getattr(cast["tank%d" % i], "cell", None)
    for bat in ("batA%d", "batB%d", "batP%d"):
        tid = getattr(cast[bat % i], "id", None)
        s.raw("jawa/battery_set", thing=tid, mode="setPct", value=1.0)     # a battery is built empty
        e = s.read(bat % i, "comp<CompPowerBattery>.storedEnergy")
        if e.state != "ok" or not e.v > 0:
            raise scene.Fault("STAGING_FAULT", detail="battery %s holds no energy after battery_set: %r" % (bat % i, e))
    probe(s, "lay:%d,%d,%d,%d" % (ox + REEL_A[0], oz + REEL_A[1], ox + END_A[0], oz + END_A[1]))
    probe(s, "lay:%d,%d,%d,%d" % (ox + REEL_B[0], oz + REEL_B[1], ox + end_b[0], oz + end_b[1]))
    if reelin:
        probe(s, "reelin:%d,%d" % (ox + REEL_A[0], oz + REEL_A[1]))     # the first hose leaves before the run
    return tank_cell


with scene.open(GAME, contract=contract, needs={"mods": ["FlowWorks"], "map": "fresh:quicktest", "calm": "standard"}) as s:
    planted = scene.plant() == "second_hose_uncoupled"
    staged = {}
    for i, (d, l) in enumerate(TANKS):
        staged["%s_%s" % (d, l)] = stage_tank(s, i, d, l, planted)
    staged["reelin"] = stage_tank(s, REELIN, "RM_UniversalCargoTank", "Industrial", planted, reelin=True)
    print("staged tanks at", staged)
    run = s.run(until=contract.end, limit=contract.limit)
    print(run, run.receipt)
    folder = s.run_dir
print(scene.judge(folder))
