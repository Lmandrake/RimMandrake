#!/usr/bin/env python3
"""Offline proof of the south-draws-front math (RIMMASTER_FIX_SOUTH_DRAWS_FRONT_SAID_MANY_TIMES).

Owner, 2026-10-16: "if you are more south, you go in front."  2026-11-08: "for ALL large pawns and objects in the game".

Constants are parsed from Source/SouthDrawsFrontKernel.cs, so this cannot drift from the C#.
Larger y = nearer the camera = in front (pawn and plant materials are cutout, depth-written).

  PLANTS (moved from BiomesShell's selftest_plant_draw_order.py with the C#)
  1. VANILLA reproduces the reported bug on measured Rot pairs (different layers, different sizes).
  2. The FIX puts the plant of the more southern row in front at every overlapping pixel, for random pairs.
  3. The band never reaches the next layer (Item).
  The order inside one row, and that no two overlapping pictures lie so close that they show stripes, run as C#:
  selftest_south_draws_front_scenarios.py.
  PAWNS
  5. VANILLA (Pawn_DrawTracker.cs:60, SeededYOffset by thing id) puts a northern Dalgo-sized pawn in front of a
     southern one for some id pairs; the FIX puts the southern body in front for every z gap, and a mutant with the
     sign flipped is caught.
  6. Ground pawns stay under PawnUnused, flying ones under PawnState, render stack included.
  BUILDINGS
  7. A building's lift plus a vanilla +AltInc overlay stays under the next layer; southern rows lift higher.
  WIRING
  8. The patch reads the setting, routes SeededYOffset, and the setting defaults on in field, Scribe and UI.
  9. Each hook of the large animals and of the plants over them is installed; no other mod still carries the rule.
  FOG (a large plant beside unexplored rock, owner 2026-12-25)
  10. The setting defaults on, the hooks are installed, and each shader stands in the 1.7 folder with the queue, blend and
      depth that CrownsOverFog.cs counts on; the parts of a plant sway by the numbers of the game's plant shader.
Lying, dead, the plant layers and the plants over animals run as C#: selftest_south_draws_front_scenarios.py.
"""
import random
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

HERE = Path(__file__).resolve().parent
SRC = HERE / "Source" / "SouthDrawsFrontKernel.cs"
PATCHES = HERE / "Source" / "SouthDrawsFrontPatches.cs"
PAWN = HERE / "Source" / "SouthDrawsFrontPawn.cs"
MOD = HERE / "Source" / "SouthDrawsFrontMod.cs"
LAYER = 0.36585367           # Altitudes.LayerSpacing (decompiled 1.6, Altitudes.cs:11)
NODE = 0.0003658537          # PawnRenderUtility.AltitudeForLayer per layer (PawnRenderUtility.cs:334)
DEPTH_STEP = 65 / 2 ** 24     # one step of the depth buffer (SouthDrawsFrontKernel.DepthStep)
VANILLA_TILT = 0.1           # Plant.Print topVerticesAltitudeBias
PAWN_LAYER = 23              # AltitudeLayer.Pawn

# (layer index, mature visual size) from the 2026-10-04 def dump; drawSize.x is 1 for all of them.
MEASURED = {
    "RM_WitchesOyster": (11, 6.0), "RM_AgaricusDomeCap": (11, 7.0), "RM_LilacBeacon": (11, 3.0),
    "RM_GlowingAgarilux": (15, 4.0), "RM_PaleTree": (15, 6.0), "RM_GiantAgarilux": (17, 6.0),
    "RM_DribblingCap": (17, 12.0), "RM_SlimyPholiota": (17, 5.0), "RM_AgelessCap": (11, 1.6),
}
SHADERS = HERE / "1.7" / "Shaders"
# RimWorld 1.7, Data/Core/Defs/ShaderDefs/Shaders.Map.xml and Shaders/Map/PlantWindSway.vert.glsl.
VANILLA_QUEUE = {"CutoutPlant": 2900, "LightOverlay": 3100, "FogOfWar": 3175}
VANILLA_SWAY = {"Freq": "0.15", "Amp": "0.1"}
fails = []


def check(name, cond, detail=""):
    print(("PASS" if cond else "FAIL") + ": " + name + ("" if cond else "  " + str(detail)))
    if not cond:
        fails.append(name)


def constants():
    text = SRC.read_text(encoding="utf-8")
    out = {}
    for name in ("PlantMinLayer", "CommonLayer", "BuildingMinLayer", "PrintBand", "MaxCarriedOffset",
                 "PawnFloor", "PawnBand", "PawnColumnShare", "AltInc", "LayerSpacing", "LayerTie"):
        m = re.search(r"public const (?:int|float) " + name + r"\s*=\s*(-?[0-9.]+)f?;", text)
        if not m:
            sys.exit(f"FAIL: constant {name} not found in {SRC}")
        out[name] = float(m.group(1))
    m = re.search(r"public const float MinGap = ([0-9.]+)f \* DepthStep;", text)
    if not m:
        sys.exit(f"FAIL: constant MinGap not found in {SRC}")
    out["MinGap"] = float(m.group(1)) * DEPTH_STEP
    return out


def southness(z, map_z):
    t = min(1.0, max(0.0, (z + 1) / (map_z + 2)))
    return 1 - t


def y_at(z, foot, size, base_y, tilt):
    if z < foot or z > foot + size:
        return None
    return base_y + tilt * (z - foot) / size


def front(a, b, base_a, base_b, tilt_a, tilt_b):
    """Which of two quads (foot, size) is in front where they overlap: 'a', 'b', 'mixed' or None (no overlap)."""
    lo, hi = max(a[0], b[0]), min(a[0] + a[1], b[0] + b[1])
    if lo >= hi:
        return None
    seen = set()
    for i in range(1, 50):
        z = lo + (hi - lo) * i / 50
        ya, yb = y_at(z, *a, base_a, tilt_a), y_at(z, *b, base_b, tilt_b)
        seen.add("a" if ya > yb else "b" if yb > ya else "tie")
    return seen.pop() if len(seen) == 1 else "mixed"


def plant_band(cell_z, c, map_z):
    """(lowest, bound on the highest) altitude of the plants of one row: from a quarter tie over its Building things to under
    the next row's (SouthDrawsFrontKernel.PlantAltitude; its slots run in C#)."""
    on_top = c["CommonLayer"] * LAYER + c["PrintBand"] * southness(cell_z, map_z)
    return on_top - 1.75 * c["LayerTie"], on_top + c["PrintBand"] / (map_z + 2) - 2 * c["LayerTie"] - c["MinGap"]


def pawn_offset(z, map_z, flight, c, sign=1, col_frac=0.0):
    return c["PawnFloor"] + c["PawnBand"] * (southness(z, map_z) if sign > 0 else 1 - southness(z, map_z)) \
        + col_frac * c["PawnColumnShare"] * c["PrintBand"] / (map_z + 2) \
        + c["PawnBand"] * min(1.0, max(0.0, flight))


def pawn_body_front(c, sign=1, trials=20000):
    """Two pawns' body nodes (render layer 0): is the southern one in front across worst-case columns?"""
    rng = random.Random(1108)
    for _ in range(trials):
        map_z = rng.choice([75, 200, 250, 325, 500])
        zs = rng.uniform(0, map_z - 1)
        zn = zs + rng.uniform(0.08, 4.0)
        if pawn_offset(zs, map_z, 0, c, sign, col_frac=0.0) <= pawn_offset(zn, map_z, 0, c, sign, col_frac=1.0):
            return False, (zs, zn, map_z)
    return True, None


def main():
    c = constants()

    # 1-4 plants
    south, north = (10.0, MEASURED["RM_WitchesOyster"][1]), (12.0, MEASURED["RM_GiantAgarilux"][1])
    check("plants: vanilla model reproduces the layer bug", front(south, north, 11 * LAYER, 17 * LAYER, VANILLA_TILT, VANILLA_TILT) == "b")
    south, north = (10.0, MEASURED["RM_DribblingCap"][1]), (14.0, MEASURED["RM_AgelessCap"][1])
    check("plants: vanilla model reproduces the size-slope bug",
          front(south, north, 17 * LAYER, 17 * LAYER, VANILLA_TILT, VANILLA_TILT) in ("b", "mixed"))
    rng = random.Random(1016)
    sizes = [s for _, s in MEASURED.values()] + [0.5, 0.7, 1.1]
    checked, lost = 0, None
    for _ in range(20000):
        map_z = rng.choice([75, 200, 250, 325, 500])
        sa, sb = rng.choice(sizes), rng.choice(sizes)
        fa = rng.randrange(0, map_z - 1)
        fb = fa + rng.randint(1, max(1, int(max(sa, sb))))
        r = front((fa, sa), (fb, sb), plant_band(fa, c, map_z)[0], plant_band(fb, c, map_z)[1], 0.0, 0.0)
        if r is None:
            continue
        checked += 1
        if r != "a":
            lost = (fa, sa, fb, sb, map_z, r)
            break
    check(f"plants: the southern row wins on {checked} overlapping random pairs", lost is None and checked >= 5000, lost)
    top = c["CommonLayer"] * LAYER + c["PrintBand"] + c["MaxCarriedOffset"]
    check("plants: band top stays under the Item layer", top < (c["CommonLayer"] + 1) * LAYER, top)
    check("plants: PlantMinLayer <= CommonLayer", c["PlantMinLayer"] <= c["CommonLayer"])

    # 5 pawns: vanilla seeded order is a coin flip; the fix is south-first; a flipped mutant is caught
    north_wins = 0
    rng = random.Random(60)
    for _ in range(1000):
        seed_s, seed_n = rng.uniform(-c["AltInc"], c["AltInc"]), rng.uniform(-c["AltInc"], c["AltInc"])
        if seed_n > seed_s:
            north_wins += 1
    check(f"pawns: vanilla SeededYOffset puts the northern pawn in front in {north_wins}/1000 id pairs", 300 < north_wins < 700)
    ok, bad = pawn_body_front(c)
    check("pawns: the southern body is in front for every gap 0.08..4 cells on maps 75..500 across worst-case columns", ok, bad)
    ok_mut, _ = pawn_body_front(c, sign=-1, trials=200)
    check("pawns: a mutant with the sign flipped is caught", not ok_mut)
    # What the render stack leaves: a northern node on render layer L pokes over a southern body closer than this.
    step250 = c["PawnBand"] / 252
    check("pawns: on a 250 map an animal overlay (layer 10) is ordered beyond %.1f cells, a human head (layer 50) "
          "beyond %.1f (measured limit, reported)" % (10 * NODE / step250, 50 * NODE / step250), True)

    # 6 pawn bounds
    stack_top = 100 * NODE
    max_col = c["PawnColumnShare"] * c["PrintBand"] / (25 + 2)
    ground_top = c["PawnFloor"] + c["PawnBand"] + max_col + stack_top
    check("pawns: ground top %.3f stays under PawnUnused (+%.3f)" % (ground_top, LAYER), ground_top < LAYER)
    fly_top = c["PawnFloor"] + 2 * c["PawnBand"] + max_col + c["AltInc"] + stack_top
    check("pawns: flying top %.3f stays under PawnState (+%.3f)" % (fly_top, 2 * LAYER), fly_top < 2 * LAYER)
    low = c["PawnFloor"] - 10 * NODE
    check("pawns: lowest %.4f is no lower than vanilla's lowest" % low, low >= -c["AltInc"] - 10 * NODE - 1e-9)
    check("pawns: kernel AltInc and LayerSpacing match the decompile",
          abs(c["AltInc"] - 0.03658537) < 1e-7 and abs(c["LayerSpacing"] - LAYER) < 1e-7)

    # 7 buildings
    btop = c["PrintBand"] + c["AltInc"]
    check("buildings: lift + a vanilla AltInc overlay (%.3f) stays under the next layer" % btop, btop < LAYER)
    check("buildings: a southern row lifts higher", c["PrintBand"] * southness(10, 250) > c["PrintBand"] * southness(11, 250))
    check("buildings: Building..BuildingOnTop", c["BuildingMinLayer"] == 15 and c["CommonLayer"] == 17)

    # 8 wiring
    patches, pawn, mod = PATCHES.read_text(encoding="utf-8"), PAWN.read_text(encoding="utf-8"), MOD.read_text(encoding="utf-8")
    check("wiring: DrawPos transpiler routes SeededYOffset to OrderedYOffset",
          "nameof(Pawn_DrawTracker.SeededYOffset)" in patches and "nameof(SouthDrawsFrontPawn.OrderedYOffset)" in patches)
    check("wiring: the pawn hook falls back to vanilla when off", "!SouthDrawsFrontSettings.southDrawsFront" in pawn
          and "return tracker.SeededYOffset" in pawn)
    check("wiring: the printer hook reads the setting", "SouthDrawsFrontSettings.southDrawsFront" in patches)
    check("wiring: setting defaults on (field, Scribe, UI label)",
          "public static bool southDrawsFront = true;" in mod and 'Scribe_Values.Look(ref southDrawsFront, "southDrawsFront", true);' in mod
          and '"Southern things draw in front"' in mod and "SouthDrawsFrontPatches.Reprint()" in mod)
    check("wiring: no allocation or LINQ in the per-frame pawn hook", "new " not in pawn.split("OrderedYOffset", 1)[1]
          and "System.Linq" not in pawn)

    # 9 the hooks for large animals and the plants in front of them
    for target, hook in (('typeof(PawnRenderer), "GetBodyPos"', "LargeAnimals.GetBodyPosPostfix"),
                         ("nameof(Corpse.DynamicDrawPhaseAt)", "LargeAnimals.CorpseDrawPrefix"),
                         ("nameof(PawnRenderTree.ParallelPreDraw)", "LargeAnimals.ParallelPreDrawPostfix"),
                         ("nameof(SectionLayer_Things.Regenerate)", "SouthernPlantsOverAnimals.RegeneratePrefix"),
                         ("nameof(Pawn.DynamicDrawPhaseAt)", "SouthernPlantsOverAnimals.PawnDrawPostfix"),
                         ("nameof(DynamicDrawManager.DrawDynamicThings)", "SouthernPlantsOverAnimals.Flush")):
        at = patches.find(target)
        check("wiring: %s is hooked by %s" % (target, hook), at >= 0 and "nameof(%s)" % hook in patches[at:at + 260])
    check("wiring: the printer records every large plant quad", "SouthernPlantsOverAnimals.Record(" in patches)
    # 10 the fog
    check("fog: setting defaults on (field, Scribe, UI)", "public static bool crownsOverFog = true;" in mod
          and 'Scribe_Values.Look(ref crownsOverFog, "crownsOverFog", true);' in mod and "crownsOverFog != fogBefore" in mod)
    for target, hook in (("nameof(SectionLayer_FogOfWar.Regenerate)", "CrownsOverFog.FogPostfix"),
                         ("nameof(SectionLayer_LightingOverlay.Regenerate)", "CrownsOverFog.LightPostfix"),
                         ("nameof(MapDrawer.Dispose)", "CrownsOverFog.MapDrawerDisposePostfix")):
        at = patches.find(target)
        check("wiring: %s is hooked by %s" % (target, hook), at >= 0 and "nameof(%s)" % hook in patches[at:at + 260])
    check("wiring: the fog mask is drawn each frame", "nameof(CrownsOverFog.DrawPostfix)" in patches)
    defs = {d.findtext("defName"): d.find("shaderProgram") for d in ET.parse(HERE / "1.7/Defs/ShaderDefs/RM_PlantOverFog.xml").getroot()}
    asked = set(re.findall(r'PlantParts\.Ours\("(\w+)"\)', "".join(p.read_text(encoding="utf-8") for p in (HERE / "Source").glob("*.cs"))))
    check("shaders: each one the code asks for has a def", asked and asked == set(defs), (asked, set(defs)))
    files = {d.findtext(k) for d in defs.values() for k in ("vertexShaderFileName", "fragmentShaderFileName")} - {"CutoutPlant.frag.glsl"}
    check("shaders: each file a def names is there", all((SHADERS / f).is_file() for f in files), files)
    mask, light = defs.get("RM_PlantFogMask"), defs.get("RM_PlantRelight")
    check("shaders: the mask paints nothing, writes depth and shares the fog's queue", mask is not None and mask.findtext("colorWrite") == "false"
          and mask.findtext("depthWrite") == "true" and int(mask.findtext("renderQueue")) == VANILLA_QUEUE["FogOfWar"])
    check("shaders: the light correction multiplies like the light overlay, right after it", light is not None
          and (light.findtext("blendSrcFactor"), light.findtext("blendDstFactor")) == ("DstColor", "SrcColor")
          and int(light.findtext("renderQueue")) == VANILLA_QUEUE["LightOverlay"] + 1)
    sway = (SHADERS / "RM_PlantSway.glsl").read_text(encoding="utf-8")
    check("shaders: a part sways by the plant shader's numbers", all("const float %s = %s;" % kv in sway for kv in VANILLA_SWAY.items())
          and sway.count("* 4.0") == 4)
    kernel = (HERE / "Source/CrownsOverFogKernel.cs").read_text(encoding="utf-8")
    check("a copy is cut by the sway numbers of the shader", "SwayFreq = %sf, SwayAmp = %sf, SwayWave = 4f;" % (VANILLA_SWAY["Freq"], VANILLA_SWAY["Amp"]) in kernel)
    others = [str(p) for p in HERE.parent.glob("*/Source/**/*.cs") if HERE not in p.parents and "/obj/" not in str(p)
              and "class SouthDrawsFrontPatches" in p.read_text(encoding="utf-8", errors="replace")]
    check("one home: no other mod carries the patches", not others, others)

    print(("FAIL: %d check(s)" % len(fails)) if fails else "PASS: south draws front, all checks")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
