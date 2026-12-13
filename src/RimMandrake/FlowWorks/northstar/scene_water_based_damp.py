"""scene_water_based_damp.py - FlowWorks: only water-based liquids dampen the ground. Kind A.

RIMMANDRAKE_ADD_ONLY_WATER_BASED_LIQUIDS_DAMPEN_GROUND (owner, FlowWorks 0.2.0 walk 2026-12-12, station 25: "Ooh! I see damp ground
around station 25 pit. Nice! We should indicate which of the fluids dampens ground. The slimes should also do so, but oil,
chemfuel, astrofuel should not. Only water-based things."). Bar water_based_liquids_dampen_ground. The offline rule and its
wiring are selftest_flowworks_water_based_damp.py; this scene shows the shipped build draws by that rule in the game.

Contract, before the first run:
- claim: a player who fills one pit with water, one with a slime and one with chemfuel sees damp, darker ground round the first
  two and dry ground round the third, and the readout of each says whether that liquid dampens the ground.
- entry point: the fixture save FLOWWORKS_WATER_BASED_DAMP_FIXTURE that scene_water_based_damp_stage.py makes (walk station 98,
  walk_map.row_damp, at x 100, z 100: three 1 m holes 3 x 3, 7 apart, full, west to east water, green slime, chemfuel). The walls layer
  traces what it drew round each dug square (RM_MapComponent_Excavation.dampDrawn[x,z]: 1 the damp band, 2 a liquid with no
  band, 0 dry or not meshed), read by path on the centre square of each hole, on every tick.
- valid opportunity: all three centre squares are meshed holding their liquid (each trace reads 1 or 2).
- success (last sample, after 120 ticks): water 1, green slime 1, chemfuel 2; the Mod Settings switch on; the three defs state
  water-based true, true, false (the readout line is RM_GroundSoak.Line of that field and that switch, read offline).
- forbidden (any tick): the chemfuel trace reads 1 (a band round fuel), or the water or slime trace reads 2 (no band).
- end: 120 ticks (the sections round the station re-mesh in the first frames; 120 is a margin of many frames), limit 600.
The planted fault (--plant switch_off) turns the switch off in the session's overlay; RM_GroundSoak.RedrawOnRuleChange redraws the
maps on the next frame, every liquid then dampens, and the chemfuel trace reads 1: the scene must read MOD FAILURE.

    eval "$(python3 src/RimMandrake/Utils/game_instance.py env ArchSmall)"
    python3 src/RimMandrake/FlowWorks/northstar/scene_water_based_damp_stage.py      (then restart the game: staging is EXPLORED)
    python.exe src\\RimMandrake\\Utils\\scene.py accept src\\RimMandrake\\FlowWorks\\northstar\\scene_water_based_damp.py
    python.exe src\\RimMandrake\\Utils\\scene.py accept src\\RimMandrake\\FlowWorks\\northstar\\scene_water_based_damp.py --plant switch_off
"""
import scene
from scene import cond as c

GAME, SAVE = "ArchSmall", "FLOWWORKS_WATER_BASED_DAMP_FIXTURE"
X0, Z0 = 100, 100                                   # scene_water_based_damp_stage.X0, Z0
PITCH = 7                                           # walk_map.DAMP_PITCH
CENTRES = {"water": (X0 + 1, Z0 + 3), "slime": (X0 + PITCH + 1, Z0 + 3), "chemfuel": (X0 + 2 * PITCH + 1, Z0 + 3)}
FLUIDS = {"water": "RM_Fluid_Water", "slime": "RM_Fluid_SlimeGreen", "chemfuel": "RM_Fluid_Chemfuel"}
SETTINGS = "RimMandrake.FlowWorks.RimMandrakeFlowWorksSettings"
BAND, NO_BAND = 1, 2
TICKS = 120


def trace(name):
    x, z = CENTRES[name]
    return c.value("map", "comp<RM_MapComponent_Excavation>.dampDrawn[%d,%d]" % (x, z))


damp = scene.contract(
    claim="a pit of water or of slime has damp, darker ground round it and a pit of chemfuel has dry ground round it",
    kind="A",
    exposure=[c.any_(trace(n) == BAND, trace(n) == NO_BAND) for n in CENTRES],
    success=[
        c.played(TICKS),
        trace("water") == BAND,
        trace("slime") == BAND,
        trace("chemfuel") == NO_BAND,
        c.value("static:%s" % SETTINGS, "waterBasedDampOnlyEnabled") == True,   # noqa: E712
    ],
    forbidden=[trace("chemfuel") == BAND, trace("water") == NO_BAND, trace("slime") == NO_BAND],
    end=TICKS, limit=TICKS * 5)


def check_reads(reads):
    """Turn the def dampensGround and switch reads into a judge check row and the LINES summary."""
    want = [True, True, False, True]
    states = [v.state for v in reads]
    got = [v.v if v.state == "ok" else v.state for v in reads]
    if any(st != "ok" for st in states):
        verdict = "UNMEASURED"
    elif got == want:
        verdict = "PASS"
    else:
        verdict = "FAIL"
    if len(got) >= 4 and got[3] is True:
        shown = ", ".join("Dampens the ground" if g is True else "Does not soak into the ground" for g in got[:3])
    elif len(got) >= 4 and got[3] is False:
        shown = "hidden (switch off)"
    else:
        shown = "unknown (switch %r)" % (got[3] if len(got) >= 4 else None,)
    text = "dampensGround water, slime, chemfuel and the switch read %s (want %s): the readout says %s" % (got, want, shown)
    return [{"id": "defs_and_switch", "verdict": verdict, "text": text}], text


if __name__ == "__main__":
    planted = scene.plant() == "switch_off"
    overlay = {"name": "switch_off", "entries": [{"typeName": SETTINGS, "field": "waterBasedDampOnlyEnabled", "value": "False"}]} \
        if planted else "none"

    with scene.open(GAME, contract=damp, needs={"mods": ["FlowWorks"], "map": SAVE, "calm": "standard", "overlay": overlay}) as s:
        # the station in view: its sections mesh now, and the judge gets the picture beside the state reads
        s.shot((X0 - 3, Z0 - 1, 2 * PITCH + 3 + 6, 10), name="station_98_three_holes")
        run = s.run(until=damp.end, limit=damp.limit)
        print(run, run.receipt)
        reads = s.read_many(reads=[("def:RimMandrake.FlowWorks.FluidDef/%s" % FLUIDS[n], "dampensGround") for n in CENTRES]
                            + [("static:%s" % SETTINGS, "waterBasedDampOnlyEnabled")])
        folder = s.run_dir
    checks, summary = check_reads(reads)
    print("LINES %s: %s" % ("ok" if checks[0]["verdict"] == "PASS" else "NOT", summary))
    print(scene.judge(folder, checks=checks))
