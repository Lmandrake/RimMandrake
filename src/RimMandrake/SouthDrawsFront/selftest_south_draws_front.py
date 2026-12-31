#!/usr/bin/env python3
"""Offline proof of South Draws Front: the numbers of the band, and that the mod's hooks are installed on what it says.

Owner, 2026-12-31: "Can we simply set this to true for ALL objects in the game, that south means above always, forever?"
(2026-10-16: "if you are more south, you go in front."  2026-11-08: "for ALL large pawns and objects in the game".)

Constants are parsed from Source/SouthDrawsFrontKernel.cs, so this cannot drift from the C#.
Larger y = nearer the camera = in front.

  VANILLA   the model shows the reported faults: the layer decides first, a random number between pawns.
  THE BAND  its limits, the order of the places inside one row, each place with room for its columns, and a mutant that is caught.
  WIRING    each hook is installed, reads the setting, and allocates nothing where it runs for every picture.
  FOG       (a large plant beside unexplored rock, owner 2026-12-25) the setting, the hooks, and each shader in the 1.7 folder with
            the queue, blend and depth that CrownsOverFog.cs counts on.
Every kind of thing against every kind runs as C#: selftest_south_draws_front_scenarios.py. Other mods' tests read `constants`,
`building_y` and `plant_band` here (Gimme Some Slack); selftest_gss_mast_behind_tall_south_picture.py holds them to the compiled kernel.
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
BAND = HERE / "Source" / "Band.cs"
MOD = HERE / "Source" / "SouthDrawsFrontMod.cs"
LAYER = 0.36585367           # Altitudes.LayerSpacing (decompiled 1.6, Altitudes.cs:11)
DEPTH_STEP = 65 / 2 ** 24     # one step of the depth buffer (SouthDrawsFrontKernel.DepthStep)
VANILLA_TILT = 0.1           # Plant.Print topVerticesAltitudeBias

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
    out = {"DepthStep": DEPTH_STEP}
    for line in re.findall(r"^\s*public const (?:int|float) ([^;]+);", text, re.M):
        for part in line.split(","):
            m = re.fullmatch(r"\s*(\w+)\s*=\s*(.+?)\s*", part)
            if not m:
                sys.exit("FAIL: could not read %r in %s" % (part, SRC))
            expr = re.sub(r"(?<=[0-9.])f\b", "", m.group(2))
            if not re.fullmatch(r"[\w\s.+*/()-]+", expr):
                sys.exit("FAIL: could not read %r in %s" % (part, SRC))
            out[m.group(1)] = float(eval(expr, {"__builtins__": {}}, out))
    for name in ("ThingAt", "ThingTo"):
        m = re.search(r"float\[\] " + name + r" =\s*\{([^}]*)\}", text)
        if not m:
            sys.exit("FAIL: %s not found in %s" % (name, SRC))
        out[name] = [out[x] if x in out else float(x.rstrip("f")) for x in re.split(r"[,\s]+", m.group(1).strip(" \n,")) if x]
    need = {"BandBottom", "BandTop", "PlantsFrom", "PlantsTo", "LayerTie", "AltInc", "LayerSpacing", "MinGap", "CommonLayer", "BuildingMinLayer"}
    if not need <= set(out) or len(out["ThingAt"]) != len(out["ThingTo"]):
        sys.exit("FAIL: not found in %s: %s" % (SRC, need - set(out)))
    return out


def row_step(map_z, c, over=False):
    return ((c["OverTop"] - c["OverBottom"]) if over else (c["BandTop"] - c["BandBottom"])) / (map_z + 1)


def row_base(foot, map_z, c):
    return c["BandBottom"] + min(map_z, max(0, map_z - foot)) * row_step(map_z, c)


def place(v, c):
    """Where a building's picture at v layers lies in its row (SouthDrawsFrontKernel.Place, first column)."""
    at, to = c["ThingAt"], c["ThingTo"]
    i = 1
    while i < len(at) - 1 and v >= at[i]:
        i += 1
    return to[i - 1] + (min(max(v, at[i - 1]), at[i]) - at[i - 1]) * (to[i] - to[i - 1]) / (at[i] - at[i - 1])


def building_y(layer, foot, map_z, c):
    """SouthDrawsFrontKernel.BuildingAltitude."""
    return row_base(foot, map_z, c) + place(layer, c) * row_step(map_z, c)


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
    """(lowest, bound on the highest) altitude of the plants of one row (SouthDrawsFrontKernel.PlantAltitude; its slots run in C#)."""
    y, step = row_base(cell_z, map_z, c), row_step(map_z, c)
    return y + c["PlantsFrom"] * step, y + c["PlantsTo"] * step - c["MinGap"]


def places(c):
    """The parts of one row from the bottom up: (name, from, to), each with the room of its columns."""
    b = lambda v: place(v, c)
    shift = 3 * c["ColumnShift"]
    return [("doors", b(14), b(14.999)), ("buildings", b(15), b(15.999) + shift), ("buildings, BuildingBelowTop", b(16), b(16.999) + shift),
            ("buildings, BuildingOnTop", b(17), b(17.999) + shift), ("plants", c["PlantsFrom"], c["PlantsTo"]),
            ("items", c["ItemsFrom"], c["ItemsFrom"] + c["ItemSlots"] * c["ItemSlot"] + 0.0045),
            ("who lies", c["LyingFrom"], c["LyingFrom"] + c["LyingColumns"] * c["PawnSlot"]),
            ("who stands", c["StandingFrom"], c["StandingFrom"] + c["StandingColumns"] * c["PawnSlot"]),
            ("fire", c["FireFrom"], c["FireTo"] + 3 * 0.0012)]


def disorder(rows):
    """The first place of a row that starts under the end of the one before it, or None."""
    for a, b in zip(rows, rows[1:]):
        if b[1] < a[2]:
            return "%s (to %.4f) reach into %s (from %.4f)" % (a[0], a[2], b[0], b[1])
    return None if 0 <= rows[0][1] and rows[-1][2] < 1 else "the row is left"


def method(source, name):
    """The text of the C# method of this name, by its braces."""
    m = re.search(r"\b(?:void|bool|float) %s\(" % name, source)
    if not m:
        return ""
    at = source.index("{", m.end())
    depth = 0
    for i in range(at, len(source)):
        depth += {"{": 1, "}": -1}.get(source[i], 0)
        if depth == 0:
            return source[at:i + 1]
    return ""


def hooked(patches, target, hook):
    """Does one harmony.Patch statement name both?"""
    name = "nameof(%s)" % hook
    if target.startswith("LastDrawMesh"):
        target = "harmony.Patch(last,"
    return any(target in x and (name in x or "nameof(%s)" % hook.split(".")[-1] in x) for x in patches.split(";"))


def main():
    c = constants()

    # vanilla's faults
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
    # the band
    check("kernel: AltInc and LayerSpacing match the decompile", abs(c["AltInc"] - 0.03658537) < 1e-7 and abs(c["LayerSpacing"] - LAYER) < 1e-7)
    check("band: over the ground's shadows (Shadows + 0.0457), its top 0.30 over BuildingOnTop",
          c["BandBottom"] > 13 * LAYER + 0.0457 and abs(c["BandTop"] - 17 * LAYER - 0.30) < 1e-6, (c["BandBottom"], c["BandTop"]))
    check("band: the second one lies over the first and other mods' dark, under who flies; who flies is under PawnState + a layer",
          c["BandTop"] < c["OverBottom"] < c["OverTop"] < 23 * LAYER + c["FlightFloor"] and 23 * LAYER + c["FlightFloor"] + 2 * c["FlightBand"] < 26 * LAYER)
    rows = places(c)
    check("row: doors, buildings, plants, items, who lies, who stands, fire, none into the next", disorder(rows) is None, disorder(rows))
    mutant = list(rows)
    mutant[4], mutant[5] = mutant[5], mutant[4]
    check("row: a mutant with items under plants is caught", disorder(mutant) is not None)
    check("row: the heights of a building's parts always rise", all(a < b for k in ("ThingAt", "ThingTo") for a, b in zip(c[k], c[k][1:])))
    for map_z in (200, 250, 325):
        gap = row_step(map_z, c) * min(b[1] - a[2] for a, b in zip(rows, rows[1:]))
        check("row, map %d: two columns of pawns lie more than MinGap apart" % map_z,
              row_step(map_z, c) * (c["PawnSlot"] - 0.076) > c["MinGap"] and gap >= 0, row_step(map_z, c) * (c["PawnSlot"] - 0.076) / DEPTH_STEP)
    rng = random.Random(60)
    north_wins = sum(rng.uniform(-1, 1) > rng.uniform(-1, 1) for _ in range(1000))
    check(f"pawns: vanilla SeededYOffset puts the northern pawn in front in {north_wins}/1000 id pairs", 300 < north_wins < 700)

    # wiring
    patches, pawn, mod, band = (p.read_text(encoding="utf-8") for p in (PATCHES, PAWN, MOD, BAND))
    check("wiring: DrawPos transpiler routes SeededYOffset to OrderedYOffset",
          "nameof(Pawn_DrawTracker.SeededYOffset)" in patches and "nameof(SouthDrawsFrontPawn.OrderedYOffset)" in patches)
    check("wiring: the pawn hook falls back to vanilla when off", "SouthDrawsFrontSettings.southDrawsFront ? pawn?.Map : null" in pawn
          and "return tracker.SeededYOffset" in pawn)
    check("wiring: setting defaults on (field, Scribe, UI label)",
          "public static bool southDrawsFront = true;" in mod and 'Scribe_Values.Look(ref southDrawsFront, "southDrawsFront", true);' in mod
          and '"Southern things draw in front"' in mod and "SouthDrawsFrontPatches.Reprint()" in mod)
    bodies = {name: method(band, name) for name in ("ThingDrawPrefix", "DrawMeshPrefix", "LayerFinalizePrefix")}
    check("wiring: every hook on a picture reads the setting", all("SouthDrawsFrontSettings.southDrawsFront" in b for b in bodies.values())
          and "SouthDrawsFrontSettings.southDrawsFront" in method(patches, "TakePrintFromPrefix"))
    hot = [pawn.split("OrderedYOffset", 1)[1]] + [method(band, n) for n in ("ThingDrawPrefix", "ThingDrawFinalizer", "DrawMeshPrefix", "DrawMeshQueuePrefix", "Height", "Loose")]
    check("wiring: no allocation or LINQ in what runs for every picture", not any(re.search(r"\bnew (?!IntVec3\b)", h) for h in hot) and "System.Linq" not in band + pawn)
    for target, hook in (("LastDrawMesh(out bool queue)", "Band.DrawMeshQueuePrefix"), ("LastDrawMesh(out bool queue)", "Band.DrawMeshPrefix"),
                         ("nameof(Thing.DynamicDrawPhase)", "Band.ThingDrawPrefix"), ("nameof(Thing.DynamicDrawPhase)", "Band.ThingDrawFinalizer"),
                         ('typeof(SectionLayer_ThingsGeneral), "TakePrintFrom"', "SouthDrawsFrontPatches.TakePrintFromPostfix"),
                         ("nameof(MapDrawLayer.GetSubMesh)", "Band.GetSubMeshPostfix"), ("nameof(LayerSubMesh.FinalizeMesh)", "Band.LayerFinalizePrefix"),
                         ("nameof(MapDrawer.DrawMapMesh)", "Band.MapMeshPrefix"), ("nameof(PawnRenderTree.ParallelPreDraw)", "PawnPictures.ParallelPreDrawPostfix")):
        check("wiring: %s is hooked by %s" % (target, hook), hooked(patches, target, hook))
    check("wiring: what a thing prints is moved when its Print is done", "Band.PrintDone()" in method(patches, "TakePrintFromPostfix"))

    # the copies over a pawn under another mod's dark
    for target, hook in (("nameof(SectionLayer_Things.Regenerate)", "SouthernPlantsOverAnimals.RegeneratePrefix"),
                         ("nameof(Pawn.DynamicDrawPhaseAt)", "SouthernPlantsOverAnimals.PawnDrawPostfix"),
                         ("nameof(DynamicDrawManager.DrawDynamicThings)", "SouthernPlantsOverAnimals.Flush")):
        check("wiring: %s is hooked by %s" % (target, hook), hooked(patches, target, hook))
    check("wiring: the printer records every large plant quad", "SouthernPlantsOverAnimals.Record(" in patches)
    # the fog
    check("fog: setting defaults on (field, Scribe, UI)", "public static bool crownsOverFog = true;" in mod
          and 'Scribe_Values.Look(ref crownsOverFog, "crownsOverFog", true);' in mod and "crownsOverFog != fogBefore" in mod)
    for target, hook in (("nameof(SectionLayer_FogOfWar.Regenerate)", "CrownsOverFog.FogPostfix"),
                         ("nameof(SectionLayer_LightingOverlay.Regenerate)", "CrownsOverFog.LightPostfix"),
                         ("nameof(MapDrawer.Dispose)", "CrownsOverFog.MapDrawerDisposePostfix")):
        check("wiring: %s is hooked by %s" % (target, hook), hooked(patches, target, hook))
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
