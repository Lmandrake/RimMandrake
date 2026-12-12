"""Ignition scene sc_fire_start_mark, bar fire_start_mark: "After a large fire the player finds a mark on the map where
the fire started and reads what lit it."

Staged on Soil with RM_IgnitionFixture_WindScript_Steady and RM_IgnitionFixture_OutsideHome: three separate 6x4 dry
grass patches (spaced apart so they do not merge), started by three distinct causes:
  - Patch L at (4, 6):  RM_IgnitionFixture_LightningFire -> lightning
  - Patch B at (14, 6): RM_IgnitionFixture_HotBlast      -> hot blast
  - Patch D at (24, 6): RM_IgnitionFixture_DeclaredIgniter (placed at (23, 6), lights (24, 6)) -> declared device
After the fires spread past LargeFireCells (>= 6 cells), reads fireStartMarksPlaced and the spawned RM_FireStartMark
at each start cell, including its saved `cause` and player-facing `inspectText`, plus captures for the art judge.
Then (the bar's "after a large fire") it plays on until no fire burns in the station, reads every thing at each start
cell with its def.altitudeLayer, and takes the burned-out picture: the mark must draw above everything left on its cell,
the ash its fire leaves included (sealed refusal fire_start_mark e0ae7e62191fe4ed: at FloorEmplacement it drew under
the ash and nobody could find it).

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
MARK = "RM_FireStartMark"
BURN_STEP, BURN_LIMIT = 600, 30000   # play on in 10 s steps, at most half a day, until the station's fires are out
# Verse.AltitudeLayer in declaration order (decompiled 1.6 Verse/AltitudeLayer.cs; Utils/plant_draw_layers.py ALT): a
# thing on a later layer draws over a thing on an earlier one.
ALT = ["BelowTerrain", "TerrainEdges", "Terrain", "TerrainScatter", "Floor", "Conduits", "FloorCoverings",
       "FloorEmplacement", "Filth", "Zone", "SmallWire", "LowPlant", "MoteLow", "Shadows", "DoorMoveable", "Building",
       "BuildingBelowTop", "BuildingOnTop", "Item", "ItemImportant", "LayingPawn", "PawnRope", "Projectile", "Pawn",
       "PawnUnused", "PawnState", "Blueprint", "MoteOverheadLow", "MoteOverhead", "Gas", "Skyfaller", "Weather",
       "LightingOverlay", "VisEffects", "FogOfWar", "Darkness", "WorldClipper", "Silhouettes", "MapDataOverlay",
       "MetaOverlays"]


def alt_index(layer):
    """An altitudeLayer as the bridge gives it (its name, or its number) -> its draw order, or None."""
    if isinstance(layer, bool):
        return None
    if isinstance(layer, (int, float)):
        return int(layer)
    return ALT.index(str(layer)) if str(layer) in ALT else None


def mark_on_top(cell_things):
    """[[defName, altitudeLayer], ...] of every thing at a start cell -> the mark is there and draws above every other
    thing on the cell (the ash its fire left included)."""
    marks = [alt_index(l) for d, l in cell_things if d == MARK]
    others = [alt_index(l) for d, l in cell_things if d != MARK]
    if not marks or marks[0] is None or any(o is None for o in others):
        return False
    return all(marks[0] > o for o in others)


def contract():
    return K.standard_contract("three large fires with distinct causes each leave a selectable fire-start mark naming what lit it",
                               ["wind"])


def _read_mark(s, rd, tag, cell):
    got = W.things(s, rd, "S1.marks_" + tag, cell, "RM_FireStartMark")
    if got["state"] == K.OK and got["v"]:
        rd.read("S1.inspect_" + tag, got["v"][0], "inspectText")
    elif got["state"] == K.OK:
        rd.put("S1.inspect_" + tag, K.ok(""))
    else:
        rd.put("S1.inspect_" + tag, got)


def _fires_in_station(s, rd, key):
    """How many Fire things burn in the station now (one read of def.defName over its rect) -> a number reading."""
    try:
        vals = s.read_many(rect=rd.rect((0, 0) + STATION["size"]), path="def.defName")
    except Exception as e:   # a refusal is this reading's state, never zero fires
        return rd.put(key, K.unread("%s: %s" % (type(e).__name__, e)))
    bad = [v for v in vals if getattr(v, "state", "error") != "ok"]
    if bad:
        return rd.put(key, K.unread("%s: %s" % (getattr(bad[0], "state", "error"), getattr(bad[0], "detail", ""))))
    return rd.put(key, K.ok(sum(1 for v in vals if getattr(v, "v", None) == "Fire")))


def _cell_things(s, rd, key, cell):
    """Every thing at one station cell with its def.altitudeLayer -> [[defName, altitudeLayer], ...] under `key`."""
    rect = rd.rect((cell[0], cell[1], 1, 1))
    try:
        names = s.read_many(rect=rect, path="def.defName")
        layers = s.read_many(rect=rect, path="def.altitudeLayer")
    except Exception as e:
        return rd.put(key, K.unread("%s: %s" % (type(e).__name__, e)))
    bad = [v for v in list(names) + list(layers) if getattr(v, "state", "error") != "ok"]
    if bad:
        return rd.put(key, K.unread("%s: %s" % (getattr(bad[0], "state", "error"), getattr(bad[0], "detail", ""))))
    layer_of = {str(getattr(v, "of", "")): getattr(v, "v", None) for v in layers}
    return rd.put(key, K.ok([[getattr(v, "v", None), layer_of.get(str(getattr(v, "of", "")))] for v in names]))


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
    waited = 0
    got = _fires_in_station(s, rd, "S2.fires")
    while got["state"] == K.OK and got["v"] and waited < BURN_LIMIT:
        K.play(s, BURN_STEP)
        waited += BURN_STEP
        got = _fires_in_station(s, rd, "S2.fires")
    rd.put("S2.waited", K.ok(waited))
    for tag, cell in PATCHES.items():
        _cell_things(s, rd, "S2.top_" + tag, cell)
    rd.shot("shot.S2", (0, 0, 34, 16), "fire_start_mark_S2_burned_out")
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
    R.check("fires_out", "no fire burns in the station when the marks are looked at after the fires (S2)",
            lambda n: n == 0, "S2.fires")
    for tag, name in (("L", "lightning"), ("B", "blast"), ("D", "device")):
        R.check("mark_on_top_" + tag, "after the %s fire the mark at its start cell draws above everything left there, "
                "the ash included (S2)" % name, mark_on_top, "S2.top_" + tag)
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
    "S2.fires": 0,
    "S2.top_L": [["RM_IgnitionFixture_LightningFire", "FloorEmplacement"], ["Filth_Ash", "Filth"], [MARK, "Zone"]],
    "S2.top_B": [["RM_IgnitionFixture_HotBlast", "FloorEmplacement"], ["Filth_Ash", "Filth"], [MARK, "Zone"]],
    "S2.top_D": [["Filth_Ash", "Filth"], [MARK, "Zone"]],
}
PLANTS = {
    "no_marks": {"S1.marks": 0, "S1.marks_L": [], "S1.marks_B": [], "S1.marks_D": [],
                 "S1.inspect_L": "", "S1.inspect_B": "", "S1.inspect_D": ""},
    "all_unknown": {"S1.inspect_L": "Fire started here. Started from an unknown cause.",
                    "S1.inspect_B": "Fire started here. Started from an unknown cause.",
                    "S1.inspect_D": "Fire started here. Started from an unknown cause."},
    "missing_blast_mark": {"S1.marks": 2, "S1.marks_B": [], "S1.inspect_B": ""},
    "mark_under_ash": {"S2.top_D": [["Filth_Ash", "Filth"], [MARK, "FloorEmplacement"]]},
    "still_burning": {"S2.fires": 72},
}

if __name__ == "__main__":
    K.run(sys.modules[__name__])
