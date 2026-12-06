"""measure_knockback.py -- Ignition beside Explosive Knockback: is blast smoke or soot doubled, and is the knockback unchanged?
(a find-out measurement, item RIMMANDRAKE_MEASURE_IGNITION_BESIDE_PYRELANDS_AND_KNOCKBACK_DOUBLED_EFFECTS; page
doubled_effects.md beside this file).

Run with python.exe on a game that holds the Ignition+ExplosiveKnockback joint small list:
    python.exe design/specs/2026-12-05-ignition-handoffs/measure_knockback.py <config> [--game ArchSmall]
config: both (no overlay) | ign_alone (Explosive Knockback's master switch and its show's smoke, soot and scar switches off) | ek_alone (Ignition blastAftermathEnabled off)
Writes <run_dir>/measure.json. Every raw call stamps the run EXPLORED: this counts for no bar.

Staged on one 40 x 20 station of the stage save (Soil, a 12 x 12 Concrete pad at x 20..31, z 4..15):
  G  a vanilla Bomb explosion (jawa/explosion_at, GenExplosion.DoExplosion) radius 2.9 at (8, 10), dry grass on the
     7 x 7 square round it (centre left bare).
  W  a Bomb radius 3.9, damage 12 (so the colonist lives to be read), at (23, 10) on the pad; a granite wall x 26,
     z 6..14; colonist pw at (25, 10) between blast and wall; a stack of Steel at (24, 12). W goes off 900 ticks after G (the show's smoke window is 60 ticks).
Readings, written before the run (the page's verdict rules):
  smoke  EK: RM_KnockbackShow.smokeInWindow (puffs it drew in this window) 2 ticks after the blast. Ignition: smokeHead
         and smokeMaterial (3 = Blast) at the blast cell, and blastNotices. Both > 0 on one blast = DOUBLED.
  soot   EK: the wall's paint (RM_FE_Charred) and the pad's charred cells (Pyrelands' ProbeCharred) and the pawn's
         RM_KnockbackSoot. Ignition: sootDepth and vanilla Filth_Ash on the reached cells. Both on one cell = DOUBLED.
  throw  pw's and the steel's cells before and 300 ticks after W, compared across the three configs.
  fire   fires and Ignition blastLitTick in G's grass 300 ticks after G.
"""
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
sys.path.insert(0, os.path.join(REPO, "src", "RimMandrake", "Utils"))
sys.path.insert(0, os.path.join(REPO, "src", "RimMandrake", "Ignition", "scenes"))
import scene  # noqa: E402
from scene import cond as c  # noqa: E402
import surface as S  # noqa: E402

CONFIG = sys.argv[1] if len(sys.argv) > 1 else "both"
GAME = sys.argv[sys.argv.index("--game") + 1] if "--game" in sys.argv else "ArchSmall"
EK_SETTINGS = "RimMandrake.ExplosiveKnockback.RimMandrakeExplosiveKnockbackSettings"
SHOW = "RimMandrake.ExplosiveKnockback.RM_KnockbackShow"
CHARRED = "RimMandrake.Pyrelands.PyrelandsAsh"
OVERLAYS = {
    "both": None,
    "ign_alone": {"name": "knockback_off", "entries": [{"typeName": EK_SETTINGS, "field": f, "value": "False"} for f in
                                                       ("enabled", "showSmoke", "showSootOnThings", "showSootOnPawns", "showCraterScars")]},
    "ek_alone": {"name": "blastAftermathEnabled_off", "entries": [{"typeName": S.SETTINGS, "field": "blastAftermathEnabled", "value": "False"}]},
}
G, W = (8, 10), (23, 10)
GRASS = [(x, z) for x in range(5, 12) for z in range(7, 14) if (x, z) != G]
WALL = [(26, z) for z in range(6, 15)]
PW, STEEL = (25, 10), (24, 12)
PAD = (20, 4, 12, 12)
G_SOOT = [(9, 10), (10, 10), (8, 12), (6, 9)]
W_SOOT = [(24, 10), (25, 10), (26, 10), (27, 10), (23, 12), (21, 9)]   # (26, 10) is a wall cell


def val(v):
    st = getattr(v, "state", "error")
    return getattr(v, "v", None) if st == "ok" else {"state": st, "detail": str(getattr(v, "detail", ""))[:300]}


def raw(s, tool, **args):
    try:
        r = s.raw(tool, **args)
        for name in ("result", "reply", "v"):
            if hasattr(r, name):
                return getattr(r, name)
        return r if isinstance(r, (dict, list, str)) else str(r)
    except Exception as e:  # a failed raw call is a reading that could not be taken, never a number
        return {"state": "error", "detail": "%s: %s" % (type(e).__name__, e)}


def rect_defs(s, rect):
    defs = s.read_many(rect=rect, path="def.defName")
    poss = s.read_many(rect=rect, path="positionInt")
    pos_of = {getattr(p, "of", None): getattr(p, "v", None) for p in poss if getattr(p, "state", "") == "ok"}
    out = {}
    for d in defs:
        if getattr(d, "state", "") == "ok":
            out.setdefault(d.v, []).append(pos_of.get(getattr(d, "of", None)))
    return out


def main():
    out = {"config": CONFIG, "game": GAME, "started": time.strftime("%Y-%m-%dT%H:%M:%S")}
    con = scene.contract(claim="Ignition beside Explosive Knockback: who draws blast smoke and soot (%s)" % CONFIG, kind="A",
                         exposure=[c.state("stub", "positionInt") == "ok"],
                         success=[c.played(60), c.state("stub", "positionInt") == "ok"],
                         forbidden=[c.state("stub", "positionInt") == "gone"], end=60, limit=120)
    needs = {"mods": [S.MOD, "ExplosiveKnockback"], "map": "RM_Stage_%s_settlement" % GAME, "calm": "standard"}
    if OVERLAYS[CONFIG]:
        needs["overlay"] = OVERLAYS[CONFIG]
    with scene.open(GAME, contract=con, needs=needs) as s:
        got = s.stage(station=dict(size=(40, 20), margin=4),
                      terrain={"ground": dict(rect=(0, 0, 40, 20), terrain="Soil"),
                               "pad": dict(rect=PAD, terrain="Concrete")},
                      things={"stub": dict(thing="Wall", stuff="BlocksGranite", at=(39, 19)),
                              "grass": dict(thing="Plant_Grass", at=GRASS),
                              "wall": dict(thing="Wall", stuff="BlocksGranite", at=WALL),
                              "steel": dict(thing="Steel", at=STEEL),
                              "wind": dict(thing="RM_IgnitionFixture_WindScript_Steady", at=(0, 19)),
                              "home": dict(thing="RM_IgnitionFixture_OutsideHome", at=(20, 10))},
                      cast={"pw": dict(kind="Colonist", at=PW, faction="player")})
        cell = getattr(got.get("stub"), "cell", None)
        ox, oz = int(cell[0]) - 39, int(cell[1]) - 19
        at = lambda p: (ox + p[0], oz + p[1])  # noqa: E731
        out["origin"] = (ox, oz)
        s.act.job("pw", "Wait", cell=at(PW))
        s.run(until=60, limit=200)
        out["pre"] = {"notices": val(s.read("map", S.mp("blastNotices"))),
                      "ek_smoke": val(s.read("static:" + SHOW, "smokeInWindow")),
                      "pw": val(s.read("pw", "positionInt")), "steel": val(s.read("steel", "positionInt")),
                      "wall_paint": val(s.read("wall[3]", "paintColorDef.defName")),
                      "charred_pad": raw(s, "jawa/static_call", type=CHARRED, method="ProbeCharred",
                                         args="%d,%d,%d,%d" % (at(PAD[:2]) + PAD[2:]))}
        for name, cen, rad, soot in (("G", G, 2.9, G_SOOT), ("W", W, 3.9, W_SOOT)):
            if name == "W":
                s.act.job("pw", "Wait", cell=at(PW))
                s.run(until=10, limit=60)
                out["W_before"] = {"pw": val(s.read("pw", "positionInt")), "steel": val(s.read("steel", "positionInt"))}
            # the show draws its smoke only for a blast in the camera's view (RM_KnockbackShow.BlastOf: inView)
            b = {"camera": raw(s, "rimworld/jump_camera_to_cell", x=at(cen)[0], z=at(cen)[1])}
            b["camera_state"] = raw(s, "rimworld/get_camera_state")
            b["explode"] = raw(s, "jawa/explosion_at", at="%d,%d" % at(cen), radius=rad, damType="Bomb",
                             **({"damAmount": 12} if name == "W" else {}))
            s.run(until=2, limit=30)
            b["ek_smoke"] = val(s.read("static:" + SHOW, "smokeInWindow"))
            b["ek_smoke_start"] = val(s.read("static:" + SHOW, "smokeWindowStart"))
            b["notices"] = val(s.read("map", S.mp("blastNotices")))
            b["ign_smoke_centre"] = val(s.read("map", S.mp("smokeHead", at(cen))))
            b["ign_smoke_over"] = val(s.read("map", S.mp("smokeOverhead", at(cen))))
            b["ign_material"] = val(s.read("map", S.mp("smokeMaterial", at(cen))))
            s.run(until=60, limit=120)
            b["ign_smoke_centre_60"] = val(s.read("map", S.mp("smokeHead", at(cen))))
            b["ign_material_60"] = val(s.read("map", S.mp("smokeMaterial", at(cen))))
            b["soot"] = {"%d,%d" % q: val(s.read("map", S.mp("sootDepth", at(q)))) for q in soot}
            b["things"] = {k: v for k, v in rect_defs(s, (at((cen[0] - 5, cen[1] - 5)) + (11, 11))).items()
                           if k in ("Filth_Ash", "Fire", "Filth_BlastMark") or k.startswith("RM_")}
            if name == "W":
                b["wall_paint"] = {"%d" % z: val(s.read("wall[%d]" % i, "paintColorDef.defName")) for i, (_x, z) in enumerate(WALL)}
                b["charred_pad"] = raw(s, "jawa/static_call", type=CHARRED, method="ProbeCharred",
                                       args="%d,%d,%d,%d" % (at(PAD[:2]) + PAD[2:]))
                hs = []
                for i in range(16):
                    d = s.read("pw", "health.hediffSet.hediffs[%d].def.defName" % i)
                    if getattr(d, "state", "") != "ok":
                        break
                    hs.append((d.v, val(s.read("pw", "health.hediffSet.hediffs[%d].severityInt" % i))))
                b["pw_hediffs"] = hs
            s.run(until=240, limit=320)
            b["pw"] = val(s.read("pw", "positionInt"))
            b["steel"] = val(s.read("steel", "positionInt"))
            b["lit"] = {"%d,%d" % q: val(s.read("map", S.mp("blastLitTick", at(q)))) for q in GRASS[:: 6]}
            if name == "W":
                b["wall_paint_300"] = {"%d" % z: val(s.read("wall[%d]" % i, "paintColorDef.defName")) for i, (_x, z) in enumerate(WALL)}
                b["charred_pad_300"] = raw(s, "jawa/static_call", type=CHARRED, method="ProbeCharred",
                                           args="%d,%d,%d,%d" % (at(PAD[:2]) + PAD[2:]))
            b["fires_300"] = rect_defs(s, (at((cen[0] - 5, cen[1] - 5)) + (11, 11))).get("Fire", [])
            out[name] = b
            s.run(until=600, limit=700)
        out["run_dir"] = s.run_dir
    path = os.path.join(out["run_dir"], "measure.json")
    with open(path, "w", encoding="utf-8") as f:
        json.dump(out, f, indent=1, default=str)
    print("WROTE", path)


if __name__ == "__main__":
    main()
