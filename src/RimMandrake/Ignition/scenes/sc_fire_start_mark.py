"""Ignition scene sc_fire_start_mark, bar fire_start_mark: "After a large fire the player finds a mark on the map where
the fire started and reads what lit it."

Staged on Soil with RM_IgnitionFixture_WindScript_Steady and RM_IgnitionFixture_OutsideHome: three separate 6x4 dry
grass patches (spaced apart so they do not merge), started by three distinct causes:
  - Patch L at (4, 6):  RM_IgnitionFixture_LightningFire -> lightning
  - Patch B at (14, 6): RM_IgnitionFixture_HotBlast      -> hot blast
  - Patch D at (24, 6): RM_IgnitionFixture_DeclaredIgniter (placed at (23, 6), lights (24, 6)) -> declared device
After the fires spread past LargeFireCells (>= 6 cells), reads fireStartMarksPlaced and the spawned RM_FireStartMark
at each start cell, including its saved `cause` and player-facing `inspectText`, plus captures for the art judge.

    python.exe src\\RimMandrake\\Utils\\scene.py accept src\\RimMandrake\\Ignition\\scenes\\sc_fire_start_mark.py --game <free game>
    python.exe src\\RimMandrake\\Utils\\scene.py accept src\\RimMandrake\\Ignition\\scenes\\sc_fire_start_mark.py --plant fireStartMarkEnabled_off
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as K  # noqa: E402
import whole_reads as W  # noqa: E402

BAR, SCENE, FEATURE = "fire_start_mark", "sc_fire_start_mark", "fireStartMarkEnabled"
STATION = dict(size=(34, 16), margin=4)
VANILLA_VERIFIED = {"Soil", "Plant_Grass"}
PATCHES = {
    "L": (4, 6),
    "B": (14, 6),
    "D": (24, 6),
}


def contract():
    return K.standard_contract("three large fires with distinct causes each leave a selectable fire-start mark naming what lit it",
                               ["wind"])


def _read_mark(s, rd, tag, cell):
    got = W.things(s, rd, "S1.marks_" + tag, cell, "RM_FireStartMark", 1)
    if got["state"] == K.OK and got["v"]:
        rd.read("S1.inspect_" + tag, got["v"][0], "inspectText")
    elif got["state"] == K.OK:
        rd.put("S1.inspect_" + tag, K.ok(""))
    else:
        rd.put("S1.inspect_" + tag, got)


def stage_trial(s, rd):
    grass = []
    for cx, cz in PATCHES.values():
        for x in range(cx, cx + 6):
            for z in range(cz - 1, cz + 3):
                grass.append((x, z))
    things = {
        "wind": dict(thing="RM_IgnitionFixture_WindScript_Steady", at=(1, 1)),
        "home_clear": dict(thing="RM_IgnitionFixture_OutsideHome", at=(17, 8)),
        "grass": dict(thing="Plant_Grass", at=grass),
    }
    K.stage(s, rd, station=STATION, things=things,
            terrain={"soil": dict(rect=(0, 0, 34, 16), terrain="Soil")})


def read_trial(s, rd):
    rd.map_field("t0.marks", "fireStartMarksPlaced")
    K.play(s, 30)
    with s.act.batch() as b:
        b.place("RM_IgnitionFixture_LightningFire", rd.at(PATCHES["L"]))
        b.place("RM_IgnitionFixture_HotBlast", rd.at(PATCHES["B"]))
        b.place("RM_IgnitionFixture_DeclaredIgniter", rd.at((PATCHES["D"][0] - 1, PATCHES["D"][1])))
    K.play(s, 1800)
    rd.map_field("S1.marks", "fireStartMarksPlaced")
    for tag, cell in PATCHES.items():
        _read_mark(s, rd, tag, cell)
    rd.shot("shot.S1", (0, 0, 34, 16), "fire_start_mark_S1_three_causes")
    K.final_run(s, contract())


def collect(s, rd):
    stage_trial(s, rd)
    read_trial(s, rd)


def decide(readings):
    R = K.Rows(readings)
    R.check("marks_placed", "at least three fire-start marks placed after three large fires (S1)",
            lambda m0, m1: (m1 - m0) >= 3, "t0.marks", "S1.marks")
    R.check("mark_lightning", "Patch L holds a mark whose inspect text names lightning (S1)",
            lambda ids, txt: len(ids) >= 1 and "lightning" in str(txt).lower(), "S1.marks_L", "S1.inspect_L")
    R.check("mark_blast", "Patch B holds a mark whose inspect text names a blast (S1)",
            lambda ids, txt: len(ids) >= 1 and "blast" in str(txt).lower(), "S1.marks_B", "S1.inspect_B")
    R.check("mark_device", "Patch D holds a mark whose inspect text names a device (S1)",
            lambda ids, txt: len(ids) >= 1 and ("device" in str(txt).lower() or "declared" in str(txt).lower()),
            "S1.marks_D", "S1.inspect_D")
    R.check("three_distinct_texts", "the three fire-start marks carry three distinct inspect texts (S1)",
            lambda a, b, c: len({str(a), str(b), str(c)}) == 3 and all(bool(str(x).strip()) for x in (a, b, c)),
            "S1.inspect_L", "S1.inspect_B", "S1.inspect_D")
    return R.rows


GOOD = {
    "t0.marks": 0,
    "S1.marks": 3,
    "S1.marks_L": ["thing:RM_FireStartMark101"],
    "S1.marks_B": ["thing:RM_FireStartMark102"],
    "S1.marks_D": ["thing:RM_FireStartMark103"],
    "S1.inspect_L": "Fire started here. Lit by lightning. Spread across 10 cells.",
    "S1.inspect_B": "Fire started here. Lit by a hot blast. Spread across 9 cells.",
    "S1.inspect_D": "Fire started here. Lit by device: RM_IgnitionFixture_DeclaredIgniter. Spread across 8 cells.",
}
PLANTS = {
    "no_marks": {"S1.marks": 0, "S1.marks_L": [], "S1.marks_B": [], "S1.marks_D": [],
                 "S1.inspect_L": "", "S1.inspect_B": "", "S1.inspect_D": ""},
    "all_unknown": {"S1.inspect_L": "Fire started here. Started from an unknown cause.",
                    "S1.inspect_B": "Fire started here. Started from an unknown cause.",
                    "S1.inspect_D": "Fire started here. Started from an unknown cause."},
    "missing_blast_mark": {"S1.marks": 2, "S1.marks_B": [], "S1.inspect_B": ""},
}

if __name__ == "__main__":
    K.run(sys.modules[__name__])
