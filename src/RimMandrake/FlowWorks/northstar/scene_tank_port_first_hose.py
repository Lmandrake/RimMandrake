"""scene_tank_port_first_hose.py - FlowWorks row TANKPORT_first_hose_on_spigot_rest_behind, on the scene library 0.3.0.

RIMMANDRAKE_CONNECT_HOSES_AT_TANK_PORT_FIRST_THEN_BEHIND (owner by card 2026-11-28: "test pipe & hose connectivity to them ...
connect a hose to the port the first time and just have additional hoses connect "behind" it"). Kind A: one valid run decides.

CONTRACT (stated before the first run)
  claim     on each of the six v4 tall / cargo / extra-tall tanks (Industrial, Futuristic) two hoses and one pipe all carry
            water into the tank, and the first hose's end holds the drawn spigot (on the four pictures that draw one) while
            the second hose stays behind it.
  entry     the fixture save FLOWWORKS_TANK_PORT_FIXTURE (planted: FLOWWORKS_TANK_PORT_FIXTURE_PLANT_SECOND_HOSE_UNCOUPLED) that
            scene_tank_port_first_hose_stage.py makes: it lays each hose with HoseProbe.Now and charges each battery
            (raw calls: the library's order verb is not built, RIMMANDRAKE_BUILD_CAST_ASSERTS_AND_ORDER_THROUGH_GIVER), and
            saves; this scene only takes the ids that scene_tank_port_first_hose_fixture.json names, so its run is unstamped.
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
The plant is staged in its own fixture save; the scene loads that save instead.

    python.exe src\\RimMandrake\\FlowWorks\\northstar\\scene_tank_port_first_hose_stage.py --game ArchBig [--plant second_hose_uncoupled]
    (restart the game: the staging process is marked EXPLORED)
    python.exe src\\RimMandrake\\Utils\\scene.py accept src\\RimMandrake\\FlowWorks\\northstar\\scene_tank_port_first_hose.py
    python.exe src\\RimMandrake\\Utils\\scene.py accept src\\RimMandrake\\FlowWorks\\northstar\\scene_tank_port_first_hose.py --plant second_hose_uncoupled
"""
import json
import os
import re
import sys

import scene
from scene import cond as c

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:                  # `scene.py accept` runs the file by path: its folder is not on sys.path
    sys.path.insert(0, HERE)
from scene_tank_port_first_hose_stage import REELIN, T, TANKS, station   # one copy of the layout: the stage that saved the fixture

GAME = "ArchBig"
TICKS, LIMIT = 900, 1000
TABLE = os.path.join(HERE, "..", "Source", "Machinery", "TankDrawnPortTable.cs")
REEL = "comp<CompHoseReel>"
FIXTURE = json.load(open(os.path.join(HERE, "scene_tank_port_first_hose_fixture.json"), encoding="utf-8"))


def drawn_ports():
    """(def, look) -> (along, inset) from the generated art table: the expectation, read from the art, never typed here."""
    t = open(TABLE, encoding="utf-8").read()
    col = {k: [x.strip().strip('"') for x in re.search(r"\b%s = \{([^}]*)\}" % k, t).group(1).split(",") if x.strip()]
           for k in ("Defs", "Looks", "Side", "Along", "Inset")}
    return {(d, l): (float(a), float(i)) for d, l, sd, a, i in zip(col["Defs"], col["Looks"], col["Side"], col["Along"], col["Inset"])
            if sd == "0"}


PORTS = drawn_ports()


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


planted = scene.plant() == "second_hose_uncoupled"
fix = FIXTURE["second_hose_uncoupled" if planted else "real"]
takes = [a % i for i in range(len(TANKS) + 1) for a in ("hoseA%d", "hoseB%d", "pumpP%d")]

with scene.open(GAME, contract=contract, needs={"mods": ["FlowWorks"], "map": fix["save"], "calm": "standard"}) as s:
    s.stage(cast={a: dict(take=fix["ids"][a]) for a in takes})
    run = s.run(until=contract.end, limit=contract.limit)
    print(run, run.receipt)
    folder = s.run_dir
print(scene.judge(folder))
