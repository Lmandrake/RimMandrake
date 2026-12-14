"""Ignition 0.2.0 walk member wk_blast: the Blast station (bars blast_show_smoke, blast_show_soot_on_things,
blast_show_soot_on_pawns). sc_blast's ground (the granite shed with its shut door and its shielded inner wall, the granite
room with an open doorway, a concrete floor patch, hay in open reach, a granite-block stack, a colonist held two cells from
the blast, a loose muffalo beside it and a colonist held far away), with one hot blast (RM_IgnitionFixture_HotBlastRadiusSix)
at +570, so the save holds fresh soot and blast smoke 30 ticks old (at +450 the smoke 6 cells downwind read 0.0 by the
save: walk rebuild of 2026-12-11 14:49 PST). The muffalo is held too (forced Wait): loose, it wandered out of reach before
the blast and wore no soot in that rebuild. Each held pawn faces south (its Wait targets the cell south of it). No wind fixture, no later acts (walk_v020.py).
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "scenes"))
import common as K  # noqa: E402
import sc_blast as SRC  # noqa: E402
import walk_v020 as V  # noqa: E402

BAR, SCENE, FEATURE = "blast_show_soot_on_things", "wk_blast", None
STATION = SRC.STATION
BLAST_AT = 570
# 4 x 4 PavedTile (concrete tiles, renderPrecedence 230 with crisp tile seams) north-east of the shed's NE corner:
# z 16..19 (world z 73..76) puts row 1 (z 16) in charred reach (d 3.0..3.6), rows 2-3 (z 17..18) in smudged reach
# (d 4.0..5.4), and row 4 (z 19, d >= 6.0) outside the radius-6 blast as clean unpainted concrete grey
# (walk_look_arrival_1.json, Run 5).
FLOOR_RECT = (10, 16, 4, 4)
FLOOR_CELL = (11, 16)


def contract():
    return K.standard_contract("walk station: a hot blast's soot and smoke beside a shed", ["door", "shed[0]", "room[0]"])


def collect(s, rd):
    K.stage(s, rd, station=STATION, things={
        "open_fuel": dict(thing="Hay", at=SRC.OPEN_FUEL),
        "inert": dict(thing="BlocksGranite", at=SRC.INERT),
        "shed": dict(thing="Wall", stuff="BlocksGranite", at=SRC.SHED),
        "door": dict(thing="Door", stuff="BlocksGranite", at=SRC.DOOR),
        "shielded_wall": dict(thing="Wall", stuff="BlocksGranite", at=SRC.WALL_FAR),
        "shed_fuel": dict(thing="Hay", at=SRC.SHED_FUEL),
        "room": dict(thing="Wall", stuff="BlocksGranite", at=SRC.ROOM),
    }, cast={"sooted": dict(kind="Colonist", at=SRC.SOOTED), "far": dict(kind="Colonist", at=SRC.FAR),
             "animal": dict(kind="Muffalo", at=SRC.ANIMAL)},
       terrain={"floor": dict(rect=FLOOR_RECT, terrain="PavedTile")})
    rd.put("station.origin", K.ok(list(rd.origin)))
    # each is held facing south, the camera: a Wait turns its pawn to its target cell and keeps it where it stands (the
    # walk of 2026-12-11 saved Grief and the muffalo facing north, the default, and he saw no face; selftest_walk_v020.py)
    for name, cell in (("sooted", SRC.SOOTED), ("far", SRC.FAR), ("animal", SRC.ANIMAL)):
        s.act.job(name, "Wait", cell=rd.at((cell[0], cell[1] - 1)))
    c = V.Clock(K, s)
    c.to(BLAST_AT)
    s.act.place("RM_IgnitionFixture_HotBlastRadiusSix", rd.at(SRC.B))
    c.to(BLAST_AT + 30)
    for name, cell in (("wall_facing", SRC.WALL_FACING), ("wall_far", SRC.WALL_FAR), ("floor", FLOOR_CELL)):
        rd.map_field("diag.sootlevel." + name, "sootLevel", cell)
    for name in ("sooted", "far", "animal"):
        SRC.pawn_soot(rd, "diag.pawnsoot." + name, name)
    rd.map_field("diag.smoke.material", "smokeMaterial", (SRC.B[0] + 2, SRC.B[1]))
    rd.map_field("diag.save.smoke_down", "smokeHead", SRC.DOWN)
    rd.map_field("diag.save.smoke_root", "smokeHead", (SRC.B[0] + 2, SRC.B[1]))


def decide(readings):
    return []
