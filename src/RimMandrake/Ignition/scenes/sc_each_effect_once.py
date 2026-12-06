"""Ignition scene sc_each_effect_once, bar each_effect_once: "With Ignition beside Explosive Knockback and Pyrelands, the player
sees each blast's smoke and soot once, one ash on burned ground, one lung condition on a colonist in smoke, one order to light
a fire and one smoke column over a large fire."

Runs on the joint list (Ignition, Explosive Knockback, Baroque Biomes with Pyrelands). The live half of the bar's decision:
what two loaded mods do to one vanilla explosion (Explosion.StartExplosion: Explosive Knockback's show and Ignition's blast
aftermath both hear it; design/specs/2026-12-05-ignition-handoffs/doubled_effects.md measured both doubled on 2026-12-05).
The other four effects (one ash, one lung condition, one light order, one column) are decided by the offline census
T_HANDOFF_CENSUS_OFFLINE, the cheaper test: a producer whose code is gone from its mod cannot produce in any game.

Staged on soil with a concrete pad: a vanilla Bomb explosion (RM_IgnitionFixture_VanillaBomb: GenExplosion.DoExplosion,
radius 3.9, damage 12 so the colonist lives to be read; measure_knockback.py's W) at B on the pad, in the camera's view
(Explosive Knockback draws its smoke only in view; RM_IgnitionFixture_CameraHere puts the camera on B first); a granite wall beside B; a colonist PW held (forced
Wait) between B and the wall. Read 2 ticks and 60 ticks after the blast:
  one_blast_smoke    Explosive Knockback drew no smoke puffs for this blast (RM_KnockbackShow.smokeInWindow 0, or the type
                     is gone) while Ignition's blast smoke stands at B (smokeMaterial Blast)
  one_wall_soot      the wall's paint is one of Ignition's soot colours, never Explosive Knockback's RM_FE_Charred
  one_floor_soot     the pad cell beside B wears Ignition's soot (sootLevel), and Explosive Knockback's charring is not on it
  one_pawn_soot      the colonist carries Ignition's RM_IgnitionSoot and not Explosive Knockback's RM_KnockbackSoot
Red today on every row (doubled_effects.md); green when Explosive Knockback 0.3.0 removes its blast smoke and soot.

    python.exe src\\RimMandrake\\Utils\\scene.py accept src\\RimMandrake\\Ignition\\scenes\\sc_each_effect_once.py --game <free game>
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common as K  # noqa: E402
import surface as S  # noqa: E402

BAR, SCENE, FEATURE = "each_effect_once", "sc_each_effect_once", None
STATION = dict(size=(24, 16), margin=4)
NEEDS_MODS = ["ExplosiveKnockback"]   # src/RimMandrake/ExplosiveKnockback -> mandrake.rm.explosiveknockback (joint list)
VANILLA_VERIFIED = {"Wall", "BlocksGranite", "Colonist", "Soil", "Concrete", "Wait"}   # RimSage 1.7 / sc_blast, 2026-12-06
SHOW = "RimMandrake.ExplosiveKnockback.RM_KnockbackShow"   # Explosive Knockback 0.2.0's show (its static smoke window)
EK_CHARRED = "RM_FE_Charred"                               # the one charred colour Explosive Knockback 0.2.0 paints
IGN_SOOT = ("RM_IgnitionSoot_Charred", "RM_IgnitionSoot_Smudged")
B = (8, 8)
PAD = (5, 5, 8, 7)
WALL = [(11, z) for z in range(5, 12)]
PW, FLOOR = (10, 8), (7, 9)
HEDIFF_SLOTS = 8   # the colonist's first hediffs read by index (a fresh colonist carries a few; soot is added last)


def contract():
    return K.standard_contract("one blast shows one smoke and one soot with Ignition beside Explosive Knockback",
                               ["wall[0]"])


def collect(s, rd):
    K.stage(s, rd, station=STATION, things={"wall": dict(thing="Wall", stuff="BlocksGranite", at=WALL)},
            cast={"pw": dict(kind="Colonist", at=PW)},
            terrain={"soil": dict(rect=(0, 0, 24, 16), terrain="Soil"), "pad": dict(rect=PAD, terrain="Concrete")})
    s.act.job("pw", "Wait", cell=rd.at(PW))
    s.act.place("RM_IgnitionFixture_CameraHere", rd.at(B))   # Explosive Knockback draws smoke only for a blast in view
    K.play(s, 60)
    s.act.place("RM_IgnitionFixture_VanillaBomb", rd.at(B))
    K.play(s, 2)
    _none_if_unread(rd, rd.read("t2.ek_smoke", "static:" + SHOW, "smokeInWindow"), "t2.ek_smoke")
    rd.map_field("t2.material", "smokeMaterial", B)
    K.play(s, 58)
    rd.read("t60.wall_paint", "wall[3]", "paintColorDef.defName")
    rd.map_field("t60.floor_soot", "sootLevel", FLOOR)
    _none_if_unread(rd, rd.read("t60.floor_color", "map", "terrainGrid.colorGrid[%d,%d]" % rd.at(FLOOR)), "t60.floor_color")
    for i in range(HEDIFF_SLOTS):
        k = "t60.pw.hediff%d" % i
        _none_if_unread(rd, rd.read(k, "pw", "health.hediffSet.hediffs[%d].def.defName" % i), k)
    rd.shot("shot.t60", (0, 0, 24, 16), "each_effect_once_blast")
    K.final_run(s, contract())


def _none_if_unread(rd, got, key):
    """A read of a type or a list slot that is not there (Explosive Knockback's show removed at 0.3.0; a hediff index past
    the list's end) is the reading 'none', with the read's own detail kept beside it (diag.*), never a missing number."""
    if got.get("state") != K.OK:
        rd.put("diag." + key, got)
        rd.put(key, K.ok(None))


def _hediffs(*vals):
    return [v for v in vals if isinstance(v, str)]


def decide(readings):
    R = K.Rows(readings)
    hed = ["t60.pw.hediff%d" % i for i in range(HEDIFF_SLOTS)]
    R.check("one_blast_smoke", "Explosive Knockback drew no smoke for the blast while Ignition's blast smoke stands at it",
            lambda ek, m: (ek in (None, 0)) and m == S.SMOKE_MATERIAL["Blast"], "t2.ek_smoke", "t2.material")
    R.check("one_wall_soot", "the wall wears Ignition's soot colour, never Explosive Knockback's charred paint",
            lambda p: p in IGN_SOOT, "t60.wall_paint")
    R.check("one_floor_soot", "the pad beside the blast wears Ignition's soot and not Explosive Knockback's charring",
            lambda lv, col: lv >= 1 and (col is None or EK_CHARRED not in str(col)), "t60.floor_soot", "t60.floor_color")
    R.check("one_pawn_soot", "the colonist carries Ignition's soot and not Explosive Knockback's",
            lambda *h: "RM_IgnitionSoot" in _hediffs(*h) and "RM_KnockbackSoot" not in _hediffs(*h), *hed)
    return R.rows


# ---------------------------------------------------------------- offline fixtures (selftest_ignition_scenes.py)
GOOD = {"t2.ek_smoke": 0, "t2.material": 3, "t60.wall_paint": "RM_IgnitionSoot_Charred", "t60.floor_soot": 2,
        "t60.floor_color": "RM_IgnitionSoot_Charred", "t60.pw.hediff0": "RM_IgnitionSoot"}
for _i in range(1, HEDIFF_SLOTS):
    GOOD["t60.pw.hediff%d" % _i] = None
PLANTS = {
    # today (doubled_effects.md, 2026-12-05): Explosive Knockback's puffs beside Ignition's smoke
    "ek_smoke_doubled": {"t2.ek_smoke": 6},
    # Explosive Knockback's charred paint on the wall
    "ek_wall_paint": {"t60.wall_paint": EK_CHARRED},
    # Explosive Knockback's charring over the floor (Ignition's soot overwritten)
    "ek_floor_charred": {"t60.floor_soot": 0, "t60.floor_color": EK_CHARRED},
    # both soots on the colonist
    "pawn_soot_doubled": {"t60.pw.hediff1": "RM_KnockbackSoot"},
    # no Ignition soot at all (Ignition stood down instead of Explosive Knockback)
    "no_ignition_soot": {"t60.pw.hediff0": "RM_KnockbackSoot", "t60.wall_paint": EK_CHARRED},
}

if __name__ == "__main__":
    K.run(sys.modules[__name__])
