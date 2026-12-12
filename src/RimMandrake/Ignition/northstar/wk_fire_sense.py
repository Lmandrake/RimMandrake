"""Ignition 0.2.0 walk member wk_fire_sense: the Fire sense station (bar fire_sense). sc_fire_sense's three colonists on
soil: `stepper` beside a grass cell, `walled` in a closed granite room with a grass cell outside its west wall, and
`hungry` beside a packaged survival meal with a grass cell two cells east in the home area. Each is held (forced Wait) to
+585 and then let go; DeclaredIgniters placed at +290 light the three grass cells at +590, and the HungryColonist fixture
makes `hungry` starving at +590 (and marks the home area). He loads the fires 10 ticks old. Layout change from
sc_fire_sense: the home fire is at (11, 4), so its igniter at (10, 4) does not sit on the meal at (9, 4). The station's
north part (the stepper and the walled room, z 8..17) is taken out of the home area (jawa/paint_area) at staging and again
at +585: the dense stage map's home area covered it, so the stepper took fire duty (BeatFire, which fire sense exempts on
purpose) and never stepped away (judge look LOOK-Ignition-live_game-1-47dbb7, 2026-12-11). The hungry colonist's own
home area is the HungryColonist fixture's, laid at +590.
That alone did not show the bar (judge look LOOK-Ignition-live_game-1-54c45e; live reads on the 18:17 save, ArchSmall,
2026-12-11): vanilla fire duty takes ANY home-area fire on the map, so at +587 the stepper went to beat another station's
fire at (16,70); and the walled room kept the build-roof area it took while it lay in the home area, so the walled and the
hungry colonist took BuildRoof at +587, before the hungry colonist was made hungry at +590. So the stepper and the walled
colonist have fire duty off (a player's work setting; the hungry colonist keeps it, since the bar is that he eats first),
the station's build-roof area is cleared with its home area, and all three are let go at RELEASE_AT, after the fires are
lit and the hungry colonist starves, so each one's first free choice is made beside a burning fire.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "scenes"))
import common as K  # noqa: E402
import sc_fire_sense as SRC  # noqa: E402
import walk_v020 as V  # noqa: E402

BAR, SCENE, FEATURE = "fire_sense", "wk_fire_sense", None
STATION = SRC.STATION
HOME_FIRE = (11, 4)
# two lit grass cells beside the stepper: the rebuild of 2026-12-11 20:18 PST saved his one fire already out (diag.save.fire
# [false, true, true]), a loss three live experiments on that save did not reproduce; one lost flame no longer empties it
STEPPER_FIRE_2 = (SRC.STEPPER_FIRE[0], SRC.STEPPER_FIRE[1] + 1)
FIRES = (SRC.STEPPER_FIRE, STEPPER_FIRE_2, SRC.WALLED_FIRE, HOME_FIRE)
CAST = (("stepper", SRC.STEPPER), ("walled", SRC.WALLED), ("hungry", SRC.HUNGRY))
NOT_HOME = (0, 8, 22, 10)   # station cells of the stepper and the walled room: out of the home area, so no fire duty there
WHOLE = (0, 0) + tuple(STATION["size"])   # the station: no build-roof area in it, so no roof job pulls a colonist away
NO_FIRE_DUTY = ("stepper", "walled")      # fire duty off: vanilla sends a firefighter to any home-area fire on the map
RELEASE_AT = V.LIGHT_AT + 3               # after the fires light (+590) and the hungry colonist starves; before the save


def raw_of(s):
    """-> the session's raw bridge call, or None (a session with no raw call skips the act)."""
    return getattr(getattr(s, "real", None), "raw", None)


def clear_home(s, rd):
    """Take NOT_HOME out of the map's home area and the whole station out of the build-roof area."""
    raw = raw_of(s)
    if raw is None:
        return None
    x, z, w, h = rd.rect(NOT_HOME)
    s.locked(lambda: raw("jawa/paint_area", area="home", ops="%d,%d,%d,%d" % (x, z, w, h), value=False))
    x, z, w, h = rd.rect(WHOLE)
    return s.locked(lambda: raw("jawa/paint_area", area="roof", ops="%d,%d,%d,%d" % (x, z, w, h), value=False))


def no_fire_duty(s, got):
    """Fire duty off (Firefighter priority 0) for the NO_FIRE_DUTY colonists, by the ids the stage made."""
    raw = raw_of(s)
    if raw is None:
        return None
    for a in NO_FIRE_DUTY:
        pid = getattr((got or {}).get(a), "id", None)
        if pid is not None:
            s.locked(lambda pid=pid: raw("jawa/set_work_priority", pawnId=str(pid), workType="Firefighter", priority=0))


def contract():
    return K.standard_contract("walk station: colonists beside small fires", ["wall[0]"])


def collect(s, rd):
    got = K.stage(s, rd, station=STATION, things={
        "wall": dict(thing="Wall", stuff="BlocksGranite", at=SRC.WALL),
        "meal": dict(thing="MealSurvivalPack", at=SRC.MEAL),
        "grass": dict(thing="Plant_Grass", at=list(FIRES)),
    }, cast={a: dict(kind="Colonist", at=c) for a, c in CAST},
       terrain={"soil": dict(rect=(0, 0, 22, 18), terrain="Soil")})
    rd.put("station.origin", K.ok(list(rd.origin)))
    clear_home(s, rd)
    no_fire_duty(s, got)
    for a, cell in CAST:
        s.act.job(a, "Wait", cell=rd.at(cell))
    c = V.Clock(K, s)
    c.to(V.LIGHT_AT - V.IGNITER_DELAY)
    with s.act.batch() as b:
        for f in FIRES:
            b.place("RM_IgnitionFixture_DeclaredIgniter", rd.at((f[0] - 1, f[1])))
    c.to(V.LIGHT_AT)
    s.act.place("RM_IgnitionFixture_HungryColonist", rd.at(SRC.HUNGRY))
    c.to(RELEASE_AT)
    clear_home(s, rd)   # again: the HungryColonist fixture marks its own 7 x 7 home area, and a room may take a roof area
    for a, cell in CAST:
        s.act.job(a, "Goto", cell=rd.at(cell))   # ends at once on its own cell: the forced Wait is gone, he acts freely
    c.to(V.SAVE_AT)
    rd.cells("diag.save.fire", "fireNow", list(FIRES))
    rd.read("diag.save.food", "hungry", SRC.FOOD)
    c.to(V.SAVE_AT + 300)
    rd.map_field("diag.after.steps", "fireSenseSteps")
    for a, _cell in CAST:
        rd.pos("diag.after.%s.pos" % a, a)


def decide(readings):
    return []
