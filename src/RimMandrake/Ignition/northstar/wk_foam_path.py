"""Ignition 0.2.0 walk member wk_foam_path: the Foam path station (bar foam_path_through_fire). sc_foam_path_through_fire's
granite enclosure on soil with a grass line across it; the colonist `carrier` equips the firefoam sprayer, then is held at
the start to +585. DeclaredIgniters placed at +290 light the grass line at x = 10 at +590. His order replaces the scene's
Goto (an undrafted colonist takes no move order in play): a cloth cowboy hat lies past the fire (the scene's goal cell)
and a cloth duster lies behind the start, so "Wear" sends the carrier through the fire and back.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "scenes"))
import common as K  # noqa: E402
import sc_foam_path_through_fire as SRC  # noqa: E402
import walk_v020 as V  # noqa: E402

BAR, SCENE, FEATURE = "foam_path_through_fire", "wk_foam_path", None
STATION = SRC.STATION
WHOLE = (0, 0) + tuple(STATION["size"])   # clear auto-created build-roof area so carrier never roofs the enclosed lane
BACK = (2, 9)


def _clear_roof_area(s, rd):
    """Take the whole Foam path station out of RimWorld's auto-created BuildRoof area (Run 12 Station 8: idle carrier
    otherwise built 21 cells of RoofConstructed over x 178..182, z 49..53 between Equip and +290)."""
    raw = getattr(getattr(s, "real", None), "raw", None)
    if raw is None:
        return None
    x, z, w, h = rd.rect(WHOLE)
    return s.locked(lambda: raw("jawa/paint_area", area="roof", ops="%d,%d,%d,%d" % (x, z, w, h), value=False))


def contract():
    return K.standard_contract("walk station: a sprayer carrier and a fire line", ["walls[0]"])


def collect(s, rd):
    K.stage(s, rd, station=STATION, things={
        "sprayer": dict(thing="RM_IgnitionFirefoamSprayer", at=SRC.SPRAYER),
        "hat": dict(thing="Apparel_CowboyHat", stuff="Cloth", at=SRC.GOAL),
        "duster": dict(thing="Apparel_Duster", stuff="Cloth", at=BACK),
        "walls": dict(thing="Wall", stuff="BlocksGranite", at=SRC.WALLS),
        "grass": dict(thing="Plant_Grass", at=SRC.GRASS),
        "home_clear": dict(thing="RM_IgnitionFixture_OutsideHome", at=(10, 8)),
    }, cast={"carrier": dict(kind="Colonist", at=SRC.START)},
       terrain={"soil": dict(rect=(0, 0, 20, 16), terrain="Soil")})
    rd.put("station.origin", K.ok(list(rd.origin)))
    _clear_roof_area(s, rd)
    s.act.job("carrier", "Equip", target="sprayer")
    c = V.Clock(K, s)
    c.to(V.LIGHT_AT - V.IGNITER_DELAY)
    _clear_roof_area(s, rd)
    with s.act.batch() as b:
        for cell in SRC.FIRE_LINE:
            b.place("RM_IgnitionFixture_DeclaredIgniter", rd.at((cell[0] - 1, cell[1])))
    rd.read("diag.gun", "carrier", "equipment.Primary.def.defName")
    s.act.job("carrier", "Goto", cell=rd.at(SRC.START))
    c.to(V.LIGHT_AT - 200)
    s.act.job("carrier", "Wait", cell=rd.at(SRC.START))
    c.to(V.LIGHT_AT - 5)
    # Wait facing south so the colonist stands clearly front-on at the save instead of sideways in a Thin profile
    s.act.job("carrier", "Wait", cell=rd.at((SRC.START[0], SRC.START[1] - 1)))
    c.to(V.SAVE_AT)
    rd.cells("diag.save.fire", "fireNow", list(SRC.FIRE_LINE))
    rd.pos("diag.save.carrier", "carrier")


def decide(readings):
    return []
