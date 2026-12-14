"""scene_blast_show.py - Explosive Knockback 0.2.0, sc_blast_show: the blast show in the game (scene library 0.3.0).

Bars (design/concepts/ExplosiveKnockback/record.json): blast_show_fire_and_flash, blast_show_screen_shake,
blast_show_air_ripple, blast_show_crater_scar, blast_show_scales_with_damage and (0.3.0)
blast_smoke_and_soot_are_ignitions: smoke and soot are Ignition's, so EK lays neither. The kernel's sizes are decided
offline (T_BLAST_SHOW_OFFLINE). This scene reads what only the game can show: a real blast lays OUR scar and never vanilla's mark, of the kind its ground calls for and of the width its power
calls for; the show kicked the camera; and a picture of each blast right after it goes off (fire, flash, sparks, thrown
bits, ripple) and once it has settled (the scar), for the art judge (design/RimMandrake/art_judge_brief.md), whose keep
is part of this verdict.

Kind A. A fresh quicktest map on ArchSmall; one clean station with seven pads, each a vanilla explosive set off by damage
(as scene_storeroom_pit.py sets off its shells: the path every vanilla explosive takes, CompExplosive -> GenExplosion):
  he_soil, he_rough, he_tile, he_water   Shell_HighExplosive (Bomb, radius 2.9) on Soil, Granite_Rough, TileGranite, WaterShallow
  ied_soil                               TrapIED_HighExplosive (Bomb, radius 3.9) on Soil
  fire_soil                              Shell_Incendiary (Flame, radius 2.9) on Soil: fire, no thrown dirt, a scorch, no crater
  emp_soil                               Shell_EMP (EMP harms nobody): the vanilla look, no scar of ours
  anti_soil                              Shell_AntigrainWarhead (BombSuper, radius 14.9) on Soil, set off last, far from the rest
Radii and types are read from Core's Items_Resource_Shell.xml and Buildings_Security.xml (2026-11-24). No raid, no hostile pawn.

The checks (each prints PASS or FAIL with what it read):
  V_SCAR_KIND   he_soil, ied_soil, anti_soil -> RM_KnockbackBlastCrater_<n>Wide; he_rough, he_tile, fire_soil ->
                RM_KnockbackBlastScorch_<n>Wide; he_water and emp_soil -> no scar of ours
  V_NO_VANILLA  no Filth_BlastMark on any pad
  V_SCAR_SIZE   drawn widths on soil rise: he_soil < ied_soil < anti_soil (RM_KnockbackShowPlan: 7, 10, 20)
  V_SHAKE       RM_KnockbackShow.lastShakeTick moves to the blast's tick for each harmful blast in view, and its kick rises
                he_soil < anti_soil
  V_NO_SOOT_THING  the granite wall two cells from he_tile's centre wears no charred paint RM_FE_Charred after its blast
                (0.3.0: soot is Ignition's; this row reads that EK lays none, with Ignition loaded or not)
  V_NO_SOOT_PAWN   the muffalo three cells from ied_soil's centre carries no hediff RM_KnockbackSoot after its blast
  SHOTS         <pad>_fire right after each blast (fire, flash, sparks, bits, ripple; no smoke of ours), <pad>_fireball
                at 15 ticks and <pad>_fade at 36 ticks (the fireball swollen, then dying), each also cut from the game's
                own frame as <pad>_<shot>_screen.png, <pad>_scar 300 ticks after that (the scar)

    python.exe src\\RimMandrake\\Utils\\scene.py accept src\\RimMandrake\\ExplosiveKnockback\\proof\\scene_blast_show.py
    python.exe src\\RimMandrake\\Utils\\scene.py accept src\\RimMandrake\\ExplosiveKnockback\\proof\\scene_blast_show.py --plant show_off

Repaired in in-game visit 6 of 0.3.0 (its art judge: the run never showed the ripple, shake by distance or at slider none,
or the bar's Ignition half; the 0.3.0 live plan asks for those). What the scene adds:
  he_mid, he_far, he_none   three more Shell_HighExplosive pads on Soil, set off with the view 12 cells away (V_SHAKE_NEAR_FAR:
                kick above 0 and below he_soil's), 45 cells away (V_SHAKE_FAR: a far small blast does not shake the view), and
                on the pad with the strength slider showShakeStrength at 0 (V_SHAKE_NONE: no kick); each still lays its scar
  RIPPLE        each pad in view is also shot ON SCREEN 4 and 8 ticks after its blast (<pad>_ripple4_screen, _ripple8_screen):
                a shell's ring lives about 12 ticks (2 x radius / 30 s), so the 15-tick shot never held it
  SMOKE         each pad in view is shot on screen 90 ticks after (<pad>_smoke_screen): Ignition's blast smoke, or none
  V_SOOT_IS_IGNITIONS_THING / _PAWN  with Ignition loaded (read: static RimMandrake.Ignition.RM_IgnitionSettings) the wall wears
                Ignition's soot paint (RM_IgnitionSoot_*) and the muffalo Ignition's RM_IgnitionSoot hediff: one soot, Ignition's;
                with Ignition absent (run it on tier explosiveknockback) neither: no soot at all
The plants slider_ignored (the slider is not set to 0) and far_in_view (he_far is set off with the view on it) must turn
V_SHAKE_NONE and V_SHAKE_FAR red; ignition_flip (the scene reads Ignition loaded as absent) must turn the soot rows red.
What a live run cannot show cheaply stays with T_BLAST_SHOW_OFFLINE, which reads the shipped code and defs: the kick falling
with distance and none at slider 0 over the whole range (K_S_SHAKE, K_S_SHAKE_FAR_SMALL, K_S_SHAKE_ORDER), the scar defs'
rain wash, days-long life and cleaning work (B_SCAR_DEFS), grenade against antigrain in every part (K_S_PAIR), and no smoke
or soot code, def or art in EK (G_CODE_GONE, G_DEFS_GONE, G_ART_GONE).

UNRUN until Stage 6: written 2026-11-24 by RIMMANDRAKE_AUTOBUILD_EXPLOSIVEKNOCKBACK_FOURTEEN_BARS_LEFT and never run live.
The plant `show_off` turns the four show switches off: V_SCAR_KIND, V_NO_VANILLA and V_SHAKE must then FAIL (vanilla's
mark returns, no kick of ours), which shows that the checks can see. V_NO_SOOT_THING and V_NO_SOOT_PAWN stay PASS under
the plant (nothing lays soot); their instrument is proved able to see by its "read" state: an unread path is a FAIL,
never an absence. Open point: the read paths PaintColorDef (a Building property, null when unpainted) and
health.hediffSet.hediffs[i].def.defName. Open points for the first run: whether
jawa/mod_settings_field get stamps the run EXPLORED (if so, V_SHAKE supports and the shots decide the shake), and whether
the off-screen capture draws flecks (if not, the _fire shots are taken on screen with rimworld/jump_camera_to_cell).
"""
import json
import re

import scene
from scene import cond as c

GAME = "ArchSmall"
STAGE = "RM_Stage_ExplosiveKnockback"
SETTINGS = "RimMandrake.ExplosiveKnockback.RimMandrakeExplosiveKnockbackSettings"
SHOW = "RimMandrake.ExplosiveKnockback.RM_KnockbackShow"
SWITCHES = ("showFireAndFlash", "showScreenShake", "showAirRipple", "showCraterScars")
STATION = (2, 20, 96, 40)
# pad -> (explosive, terrain, centre relative to the station's corner); a pad is 9 x 9 cells around its centre
PADS = {
    "he_soil": ("Shell_HighExplosive", "Soil", (6, 6)),
    "he_rough": ("Shell_HighExplosive", "Granite_Rough", (18, 6)),
    "he_tile": ("Shell_HighExplosive", "TileGranite", (30, 6)),
    "he_water": ("Shell_HighExplosive", "WaterShallow", (42, 6)),
    "ied_soil": ("TrapIED_HighExplosive", "Soil", (54, 6)),
    "fire_soil": ("Shell_Incendiary", "Soil", (6, 24)),
    "emp_soil": ("Shell_EMP", "Soil", (24, 24)),
    "he_mid": ("Shell_HighExplosive", "Soil", (42, 24)),         # the view 12 cells west of it
    "he_far": ("Shell_HighExplosive", "Soil", (54, 24)),         # the view 45 cells west of it
    "he_none": ("Shell_HighExplosive", "Soil", (42, 34)),        # the view on it, the shake slider at none
    "anti_soil": ("Shell_AntigrainWarhead", "Soil", (80, 20)),      # last: its 14.9-cell blast reaches no other pad
}
# ied_soil goes first: its muffalo is staged at the start and, after four earlier pads' settles (1,200+ ticks), had walked
# out of the blast's reach in the first live run (visit 1 of 0.2.0: V_SOOT_PAWN read no soot, no muffalo in ied_soil's frame)
ORDER = ["ied_soil", "he_soil", "he_rough", "he_tile", "he_water", "fire_soil", "emp_soil", "he_mid", "he_far", "he_none",
         "anti_soil"]
WANT = {"he_soil": "Crater", "ied_soil": "Crater", "anti_soil": "Crater", "he_rough": "Scorch", "he_tile": "Scorch",
        "fire_soil": "Scorch", "he_water": None, "emp_soil": None, "he_mid": "Crater", "he_far": "Crater", "he_none": "Crater"}
HARMFUL = [p for p in ORDER if p != "emp_soil"]
# the shake lanes: pad -> the view's x offset from the pad (cells west); the view of every other pad is on the pad
VIEW_OFF = {"he_mid": 12, "he_far": 45}
LANES = ("he_mid", "he_far", "he_none")
IN_VIEW = [p for p in ORDER if p not in ("he_mid", "he_far")]     # shot on screen too
SLIDER = "showShakeStrength"
IGNITION = ("RimMandrake.Ignition.RM_IgnitionSettings", "sootEnabled")
SETTLE = 300            # ticks after each blast: every fleck of the show is gone in under 2 s (120 ticks)
# The _fire shot is the tick of the blast, where the flash (RM_KnockbackBlastFlash: 0.06 s solid, 0.14 s fade) hides the
# fireball, so one still cannot show "a fireball that swells and dies": judges 3 and 4 of visit 2 of 0.3.0 wrote that part
# COULD NOT LOOK, and judge 5 refused it. Two later shots per pad show it: the flash gone and the fireball swollen
# (RM_KnockbackBlastFireball: 0.25 s to full, growth 2.5), then the fireball fading out (0.6 s fade).
LATER_SHOTS = ((15, "fireball"), (36, "fade"))     # ticks after the blast, in order; each under SETTLE
# every later moment, in order: (ticks after the blast, name, off-screen capture too). The ripple and smoke shots are on screen
# only: the off-screen capture draws the ripple's distortion as a disc of another part of the map, and no vanilla cell fleck
SHOTS = ((4, "ripple4", False), (8, "ripple8", False), (15, "fireball", True), (36, "fade", True), (90, "smoke", False))
# Each later moment is also shot ON SCREEN (<pad>_<name>_screen), cut from the game's own frame: the air ripple
# (RM_KnockbackBlastRipple, MoteLargeDistortionWave) bends the image already on screen, and the off-screen capture hands it the
# main screen's image, so the capture shows a disc of another part of the map over the burst (judge 6 of visit 2 of 0.3.0, the
# IED and antigrain frames). The ripple lives 2 x radius / 30 s: 0.26 s for the IED, 1 s for the antigrain, longer than its
# whole fireball (0.85 s), so only the game's frame can show what a player sees there.
SCREEN_WAIT = 10.0      # seconds for the engine's screenshot to reach the disk (it lands a frame or two after the call)
# the no-soot watchers: a granite wall on he_tile (a built floor pad) and a muffalo on ied_soil, inside where 0.2.0 laid
# soot (0.8 x the effective radius: about 2.3 cells for the 2.9-cell shell, 3.1 for the 3.9-cell IED); 0.3.0 lays none
WALL_AT = (32, 6)
BEAST_AT = (57, 6)
JOURNAL = "RimMandrake.ExplosiveKnockback.RM_KnockbackJournal"
# The Rot's living ground digests every outdoor filth (EnvironmentalHazards RM_MapComponent_AcceleratedRot.ThinOutdoorFilth:
# a 15% chance of one thinning each 250 ticks), our scars included. A fresh quicktest map can be that biome: there a scar
# laid at the blast was gone at 300 ticks in 8 of 24 IED blasts, each removal named by the journal's scar_gone record
# (RIMMANDRAKE_FIND_KNOCKBACK_IED_SCAR_MISSING_ONE_RUN_IN_THREE). The scene holds that other mod's mechanic still for
# its run, so each row judges this mod alone; the setting is put back on every exit.
ROT = ("RimMandrake.EnvironmentalHazards.RM_EnvironmentalHazardsSettings", "acceleratedRotEnabled")
# Creature Behaviors (in Baroque Biomes) darkens each cell under a tree crown with a flat quad; its shade grid recomputes every
# 2000 ticks, so the cells of the trees this scene clears keep the tint for the first pads. The game's own frame draws the tint
# under the flash, but the off-screen capture (jawa/artboard_capture) draws it over the glow flecks as hard grey squares: the
# first pad's grey cells of visit 2 of 0.3.0 (game frame 0.0% grey, capture 10.8% on one blast; visit_2/evidence/canopy_*).
# The station's trees are gone, so the right look there is no tint: the scene holds it off for its run and puts it back.
TINT = ("RimMandrake.CreatureBehaviors.RM_CreatureBehaviorsSettings", "canopyGroundTint")
SCAR_NAME = re.compile(r"RM_KnockbackBlast(Crater|Scorch)_(\d+)Wide$")   # RM_KnockbackShow.ScarDefName
CANOPY = 12             # cells round the station cleared of plants: a giant plant's canopy reaches this far over its trunk
HALF = 4                # a pad's reading rect is its centre +-4 cells; the antigrain's reaches +-12 (its 20-cell scar)

show = scene.contract(
    claim="a harmful blast shows our own fire, flash, shake, ripple and scar, sized by its power, never vanilla's mark",
    kind="A",
    exposure=c.state("he_soil_x", "positionInt") == "gone",
    success=[c.played(SETTLE)],                   # c.played counts the judged run only: the last pad's settle
    forbidden=[],
    end=SETTLE, limit=len(ORDER) * SETTLE + 900)


def screen_shot(s, pad, name):
    """Cut the pad's rect from the game's own frame into the run folder as <name>_screen.png; -> its path, or a note."""
    try:
        return s.shot(rect(pad), name=name + "_screen", screen=True).path
    except scene.Fault as e:
        return "could not look: %s" % e


def rect(pad):
    x, z = PADS[pad][2]
    h = 12 if pad == "anti_soil" else HALF
    return (STATION[0] + x - h, STATION[1] + z - h, 2 * h + 1, 2 * h + 1)


def scars_on(s, pad):
    """-> ([(kind, width)] of our scar filth on a pad, the count of vanilla blast marks there)."""
    names = [str(v.v) for v in s.read_many(rect=rect(pad), path="def.defName") if v.state == "ok"]
    ours = []
    for n in names:
        m = SCAR_NAME.match(n)
        if m:
            ours.append((m.group(1), int(m.group(2))))
    return ours, names.count("Filth_BlastMark")


def journal_lines(s):
    v = s.read("static:" + JOURNAL, "lines")
    return [str(x) for x in v.v] if v.state == "ok" and isinstance(v.v, (list, tuple)) else None


def scar_log(before, after):
    """-> the journal's scar and scar_gone records written between two reads (LayScar: laid, or why the cell refused;
    RM_Patch_Filth_ScarGone: who removed it), or a could-not-look line."""
    if before is None or after is None:
        return ["journal unread"]
    seen = set(before)
    new = after[len(before):] if after[:len(before)] == before else [x for x in after if x not in seen]
    out = []
    for line in new:
        try:
            r = json.loads(line)
        except ValueError:
            continue
        if r.get("type") in ("scar", "scar_gone"):
            out.append({k: r[k] for k in ("type", "at", "def", "laid", "why", "cell", "mode", "by") if k in r})
    return out


def static(s, field, of=SHOW):
    v = s.read("static:" + of, field)
    if v.state != "ok":
        return None
    try:
        return float(v.v)
    except (TypeError, ValueError):
        return None


def blasts(s, rows):
    """Set off each pad in turn, and read its scars, marks and shake into rows[pad]."""
    for pad in ORDER:
        # the show's kick falls with the blast's distance from the centre of the view (RM_KnockbackShowPlan.ShakeMag): the
        # contract reads "each harmful blast in view", so the view is put on the pad first (visit 1 of 0.2.0: with the
        # view elsewhere only the antigrain's kick was above the one-pixel floor)
        cx, cz = PADS[pad][2]
        off = 0 if (pad == "he_far" and planted == "far_in_view") else VIEW_OFF.get(pad, 0)
        s.focus((STATION[0] + cx - off, STATION[1] + cz))    # a pad's centre is station-relative
        t0 = static(s, "lastShakeTick")
        j0 = journal_lines(s)
        hp = s.read(pad + "_x", "hitPointsInt")
        # a prior scene on the same stage save can leave static lastShakeTick equal to this map's current tick; step 1
        # tick before firing so a real shake of this blast writes a distinct tick while a suppressed shake leaves t0
        if t0 is not None and hp.tick is not None and int(t0) == int(hp.tick):
            s.run(until=1, limit=5)
        slider = None
        if pad == "he_none" and planted != "slider_ignored":
            if static(s, SLIDER, of=SETTINGS) is None:
                raise scene.Fault("STAGING_FAULT", detail="%s.%s could not be read before he_none" % (SETTINGS, SLIDER))
            slider = static(s, SLIDER, of=SETTINGS)      # a float field of the settings class, not of the show
            slider = None if slider is None else "%g" % slider
            s.act.tune("setting:%s.%s" % (SETTINGS, SLIDER), "0")
        s.act.damage(pad + "_x", (hp.v if hp.state == "ok" else 100) + 60, kind="Crush", name=pad)
        s.shot(rect(pad), name=pad + "_fire")
        t1, kick = static(s, "lastShakeTick"), static(s, "lastShakeKick")
        if slider is not None:
            s.act.tune("setting:%s.%s" % (SETTINGS, SLIDER), slider)
        # the kick tick is a static: it outlives a map, so the first pad's t0 can be a later tick of the last map (visit 1 of
        # 0.2.0: ied_soil first read "not moved"). A shake of this blast writes the tick now, so a change is the reading;
        # leave unread ticks as None so an unreadable static never passes V_NO_SHAKE.
        shook = None if (t0 is None or t1 is None) else (t1 >= 0 and t1 != t0)
        if shook is not True:
            kick = None             # a kick read with no shake of this blast is an earlier blast's: never compare it
        played = 0
        for at, name, capture in SHOTS:
            if not capture and pad not in IN_VIEW:
                continue
            s.run(until=at - played, limit=at - played + 60)
            if capture:
                s.shot(rect(pad), name=pad + "_" + name)
            if pad in IN_VIEW:
                print("INFO screen %s_%s: %s" % (pad, name, screen_shot(s, pad, pad + "_" + name)))
            played = at
        s.run(until=SETTLE, limit=SETTLE + 120)     # a whole settle after the last shot: c.played(SETTLE) reads the last run
        s.shot(rect(pad), name=pad + "_scar")
        ours, vanilla = scars_on(s, pad)
        rows[pad] = dict(scars=ours, vanilla=vanilla, shook=shook, kick=kick, log=scar_log(j0, journal_lines(s)), slider=slider)
        if pad == "he_tile":
            # the def itself, not .defName: an unpainted wall has a null PaintColorDef, and a step through null is state error
            # (scene_contracts/read.md), which would read as "unread" exactly when the wall is clean; a Def prints its defName
            paint = s.read("soot_wall", "PaintColorDef")
            rows[pad]["paint"] = (str(paint.v) if paint.v is not None else "none") if paint.state == "ok" else "unread (%s)" % paint.state
        if pad == "ied_soil":
            rows[pad]["sooted"] = sooted(s, "soot_beast")
            rows[pad]["hediffs"] = hediff_names(s, "soot_beast")


def hediff_names(s, alias):
    """-> the defNames of a pawn's hediffs; None when they cannot be read."""
    n = s.read(alias, "health.hediffSet.hediffs._size")
    if n.state != "ok":
        return None
    vals = s.read_many(reads=[(alias, "health.hediffSet.hediffs[%d].def.defName" % i) for i in range(int(n.v))]) if int(n.v) else []
    if any(v.state != "ok" for v in vals):
        return None
    return [str(v.v) for v in vals]


def sooted(s, alias):
    """-> True/False: the pawn carries RM_KnockbackSoot; None when its hediffs cannot be read."""
    n = s.read(alias, "health.hediffSet.hediffs._size")
    if n.state != "ok":
        return None
    vals = s.read_many(reads=[(alias, "health.hediffSet.hediffs[%d].def.defName" % i) for i in range(int(n.v))]) if int(n.v) else []
    if any(v.state != "ok" for v in vals):
        return None
    return any(str(v.v) == "RM_KnockbackSoot" for v in vals)


PLANT = scene.plant()
planted = PLANT                 # read by blasts(): slider_ignored, far_in_view
entries = [
    {"typeName": ROT[0], "field": ROT[1], "value": "False"},
    {"typeName": TINT[0], "field": TINT[1], "value": "False"},
]
if PLANT == "show_off":
    entries += [{"typeName": SETTINGS, "field": f, "value": "False"} for f in SWITCHES]
overlay = {"name": "ek_plant_" + PLANT if PLANT else "ek_blast_show_clear", "entries": entries}

with scene.open(GAME, contract=show, needs={"mods": ["ExplosiveKnockback"], "map": STAGE, "calm": "standard", "overlay": overlay}) as s:
    s.stage(station=STATION,
            terrain={p: dict(rect=(x - HALF, z - HALF, 2 * HALF + 1, 2 * HALF + 1), terrain=t) for p, (_d, t, (x, z)) in PADS.items()},
            things=dict({p + "_x": dict(thing=d, at=(x, z)) for p, (d, _t, (x, z)) in PADS.items()},
                        soot_wall=dict(thing="Wall", stuff="BlocksGranite", at=WALL_AT)),
            cast={"soot_beast": dict(kind="Muffalo", at=BEAST_AT)})
    ign = s.read("static:" + IGNITION[0], IGNITION[1])
    ignition = ign.state == "ok"        # the type exists only when Ignition is loaded
    if PLANT == "ignition_flip":
        ignition = not ignition
    print("INFO Ignition loaded: %s (static %s.%s read %s)" % (ignition, IGNITION[0], IGNITION[1], ign.state))
    rows = {}
    blasts(s, rows)
    folder = s.run_dir

fails = 0
CHECKS = []


def row(ok, ident, text):
    global fails
    fails += not ok
    print("%s %s: %s" % ("PASS" if ok else "FAIL", ident, text))
    CHECKS.append({"id": ident, "verdict": "PASS" if ok else "FAIL", "text": text})   # the judge reads these rows (scene_contracts/judge.md)


for pad in ORDER:
    r, want = rows[pad], WANT[pad]
    kinds = sorted({k for k, _w in r["scars"]})
    row(kinds == ([want] if want else []), "V_SCAR_KIND " + pad, "scars %s, want %s; journal %s" % (r["scars"], want or "none", r.get("log")))
    row(r["vanilla"] == 0, "V_NO_VANILLA " + pad, "%d Filth_BlastMark" % r["vanilla"])
    if pad in ("he_far", "he_none"):
        continue                    # read by V_SHAKE_FAR and V_SHAKE_NONE below
    if pad in HARMFUL:
        row(r["shook"] is True and r["kick"] is not None and r["kick"] > 0, "V_SHAKE " + pad,
            "the show's kick tick moved: %s (kick %s)" % (r["shook"], r["kick"]))
    else:
        row(r["shook"] is False, "V_NO_SHAKE " + pad, "harmless blast did not shake (shook %s, kick %s)" % (r["shook"], r["kick"]))
ws = [max((w for _k, w in rows[p]["scars"]), default=0) for p in ("he_soil", "ied_soil", "anti_soil")]
row(ws[0] < ws[1] < ws[2], "V_SCAR_SIZE", "drawn widths he_soil, ied_soil, anti_soil = %s, strictly rising" % ws)
ka, kb = rows["he_soil"]["kick"], rows["anti_soil"]["kick"]
row(ka is not None and kb is not None and ka > 0 and kb > ka, "V_SHAKE_SIZE", "kick he_soil %s < anti_soil %s" % (ka, kb))
km = rows["he_mid"]["kick"]
row(rows["he_mid"]["shook"] is True and km is not None and ka is not None and 0 < km < ka, "V_SHAKE_NEAR_FAR",
    "a like blast 12 cells from the view kicks less than in view: he_mid %s (shook %s) < he_soil %s" % (km, rows["he_mid"]["shook"], ka))
row(rows["he_far"]["shook"] is False, "V_SHAKE_FAR",
    "a shell 45 cells from the view adds no kick: shook %s (kick %s), want False" % (rows["he_far"]["shook"], rows["he_far"]["kick"]))
row(rows["he_none"]["shook"] is False and rows["he_none"]["slider"] is not None, "V_SHAKE_NONE",
    "slider %s at 0 for the blast (was %s): shook %s (kick %s), want False" % (SLIDER, rows["he_none"]["slider"], rows["he_none"]["shook"], rows["he_none"]["kick"]))
paint = rows["he_tile"].get("paint")
row(paint is not None and not paint.startswith("unread") and "RM_FE_Charred" not in paint, "V_NO_SOOT_THING",
    "the wall by he_tile wears %s, want anything read but RM_FE_Charred" % paint)
soot = rows["ied_soil"].get("sooted")
row(soot is False, "V_NO_SOOT_PAWN", "the muffalo by ied_soil carries RM_KnockbackSoot: %s, want False (read, absent)" % soot)
ign_paint = paint is not None and paint.startswith("RM_IgnitionSoot_")
row(paint is not None and not paint.startswith("unread") and ign_paint == ignition, "V_SOOT_IS_IGNITIONS_THING",
    "Ignition loaded %s; the wall by he_tile wears %s; want Ignition's RM_IgnitionSoot_* paint when loaded, none when absent" % (ignition, paint))
hd = rows["ied_soil"].get("hediffs")
ign_soot = hd is not None and "RM_IgnitionSoot" in hd
row(hd is not None and ign_soot == ignition and "RM_KnockbackSoot" not in hd, "V_SOOT_IS_IGNITIONS_PAWN",
    "Ignition loaded %s; the muffalo's hediffs %s; want RM_IgnitionSoot when loaded, none when absent, never RM_KnockbackSoot" % (ignition, hd))
print("%s sc_blast_show: %d failing row(s); the pictures in %s go to the art judge" % ("PASS" if fails == 0 else "FAIL", fails, folder))
print(scene.judge(folder, checks=CHECKS))
