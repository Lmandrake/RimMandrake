"""Ignition 0.2.0 walk member wk_foam_path: the Foam path station (bar foam_path_through_fire). sc_foam_path_through_fire's
granite enclosure on soil with a grass line across it; the colonist `carrier` equips the firefoam sprayer, then is held at
the start to +585. DeclaredIgniters placed at +290 light the grass line at x = 10 at +590. His order replaces the scene's
Goto (an undrafted colonist takes no move order in play): a cloth cowboy hat lies past the fire (the scene's goal cell)
and a cloth duster lies behind the start, so "Wear" sends the carrier through the fire and back.
The member raises after it has staged to the save when the build-roof clear did not take, or when the station holds a roof
(or its roof could not be read) at the save.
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


def _station_call(s, rd, tool, faults, **args):
    """One raw call over the whole station -> (reply or None, the station's cell count). None with no raw hand (offline),
    or when the call raised (added to `faults`)."""
    raw = getattr(getattr(s, "real", None), "raw", None)
    if raw is None:
        return None, 0
    x, z, w, h = rd.rect(WHOLE)
    key = "rects" if tool == "jawa/get_roof_batch" else "ops"
    args[key] = "%d,%d,%d,%d" % (x, z, w, h)
    try:
        return s.locked(lambda: raw(tool, **args)), w * h
    except Exception as e:
        faults.append("could not call %s: %s: %s" % (tool, type(e).__name__, e))
        return None, w * h


def _clear_roof_area(s, rd, faults):
    """Take the whole Foam path station out of RimWorld's auto-created BuildRoof area (Run 12 Station 8: idle carrier
    otherwise built 21 cells of RoofConstructed over x 178..182, z 49..53 between Equip and +290). The game creates that
    area on the first tick after the walls stand (Verse/Map.cs MapPreTick), so a clear before that tick takes nothing."""
    r, n = _station_call(s, rd, "jawa/paint_area", faults, area="roof", value=False)
    if r is not None and not (r.get("success") is True and r.get("setCount") == n and not r.get("failedVerify")):
        faults.append("jawa/paint_area did not take the station out of the build-roof area: %s" % K.short(r))


def _check_no_roof(s, rd, faults):
    """The station's roof at the save: a roof, or a roof that could not be read, goes to `faults`."""
    r, n = _station_call(s, rd, "jawa/get_roof_batch", faults)
    if r is None:
        return
    if not (r.get("success") is True and r.get("cellsRead") == n and isinstance(r.get("roofs"), list)):
        faults.append("could not read the station's roof: jawa/get_roof_batch answered %s" % K.short(r))
        return
    rd.put("diag.save.roof", K.ok(r["roofs"]))
    built = [name for name in r["roofs"] if name != "None"]
    if built:
        faults.append("the station has a roof at the save: %s (%s)" % (", ".join(built), K.short(r.get("ops"))))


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
    faults = []
    s.act.job("carrier", "Equip", target="sprayer")
    c = V.Clock(K, s)
    c.to(1)   # the tick that creates the build-roof area
    _clear_roof_area(s, rd, faults)
    c.to(V.LIGHT_AT - V.IGNITER_DELAY)
    _clear_roof_area(s, rd, faults)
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
    _check_no_roof(s, rd, faults)
    if faults:
        raise RuntimeError("; ".join(faults))


def decide(readings):
    return []
