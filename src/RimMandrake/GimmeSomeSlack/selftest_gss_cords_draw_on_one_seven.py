#!/usr/bin/env python3
"""T_CORD_DRAW_WIRING_OFFLINE (item RIMMANDRAKE_FIX_GIMMESOMESLACK_GROUND_CORDS_FLAT_ON_ONE_SEVEN; owner, ArchBig, RimWorld 1.7.5028, 2026-12-04).

Reads the shipped C# source; runs no game. Three wiring checks of the two fixes of that sitting, each red on the source before them:

RIBBONS  SectionLayer_RM_MessyCords.Ribbon (the static cords) and .RibbonInto (the per-frame tails and the selection band) take their u from the
         cut stations (CutStations -> Core/UvRun.Stations) and write the station's own u (s.U), never a u summed along the cord. Why: RimWorld 1.7's
         Map/Transparent ShaderDef declares `_MainTex` wrap Clamp, which overrides the texture's Repeat, so a u past 1 drew the strip picture's
         last column all along the cord (the flat cords). The cut itself is checked by the C# T_RIBBON_NEVER_WRAPS_OFFLINE (UvRunChecks.cs).
FACES    every wall-face print site of Regenerate (a strand hanging over a face, a face decal, a plug over a side outlet, a lead into a hole)
         takes its altitude from Core/FaceAltitude.Of, through WallFaceLift (the wall the South Draws Front mod lifts). Why: that rule
         printed walls over the pieces (the holes and outlets gone). The rule itself: the C# T_WALL_FACE_OVER_LIFTED_WALL_OFFLINE.
CONTRACT the names WallFaceLift reads by reflection still exist in the South Draws Front mod with the types it binds (a rename there would turn the fix off
         in silence): SouthDrawsFrontSettings.southDrawsFront (public static bool), SouthDrawsFrontKernel.Orders(bool, int) -> bool,
         .BuildingAltitude(int, int, int) -> float, .LayerTie (const float); its print patch prints a building's quads flat
         (`topVerticesAltitudeBias = 0f`), and a map layer that asked BuildingAltitude for its heights keeps them. Every new file is compiled by its project. The face-height C# suite also exercises
         the adapter with its fixture wall and the reflected setting on and off.

    python3 src/RimMandrake/GimmeSomeSlack/selftest_gss_cords_draw_on_one_seven.py [--root <a tree holding src/>]
exit 0 PASS, 1 FAIL. --root reads another tree (the parent's files exported there, to see the checks red).
"""
import os
import re
import sys
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))


def body(src, signature):
    """The text of the method whose declaration line holds `signature`, up to its closing brace at the same indent."""
    i = src.find(signature)
    if i < 0:
        return None
    start = src.rfind("\n", 0, i) + 1
    indent = len(src[start:i]) - len(src[start:i].lstrip())
    m = re.compile(r"\n" + " " * indent + r"\}").search(src, i)
    return src[i:m.end()] if m else None


def main(argv):
    root = argv[argv.index("--root") + 1] if "--root" in argv else ROOT
    gss = os.path.join(root, "src", "RimMandrake", "GimmeSomeSlack", "Source")
    pat = os.path.join(root, "src", "RimMandrake", "SouthDrawsFront", "Source")
    fails = []

    def read(p):
        try:
            with open(p) as f:
                return f.read()
        except OSError:
            fails.append("cannot read " + os.path.relpath(p, root))
            return ""

    layer = read(os.path.join(gss, "SectionLayer_RM_MessyCords.cs"))
    # RIBBONS
    for sig in ("private int Ribbon(Material mat", "internal static void RibbonInto("):
        b = body(layer, sig)
        if b is None:
            fails.append("RIBBONS: no method %r" % sig)
            continue
        if "CutStations(" not in b:
            fails.append("RIBBONS: %s does not cut its ribbon (no CutStations)" % sig.split("(")[0].split()[-1])
        if re.search(r"\bu\s*\+=", b):
            fails.append("RIBBONS: %s still sums u along the cord (u +=)" % sig.split("(")[0].split()[-1])
        if not re.search(r"\.Add\(new Vector[23]\(\(float\)s\.U,", b):
            fails.append("RIBBONS: %s does not write the station's own u (s.U)" % sig.split("(")[0].split()[-1])
    cut = body(layer, "private static List<UvRun.Station> CutStations(")
    if cut is None or "UvRun.Stations(" not in cut:
        fails.append("RIBBONS: CutStations does not call Core/UvRun.Stations")
    # A split 1.28 cells into a 2.56-cell taped repeat starts at U=0.5.
    wet = body(layer, "private int WetRibbon(") or ""
    ribbon = body(layer, "private int Ribbon(Material mat") or ""
    if ("(tile > 1.0 ? 0.0 : s0 * 4.0) + distanceBefore / tile" not in (cut or "") or
            "CutStations(pts, s0, tile, distanceBefore)" not in ribbon or
            "Part(grow, a, b), distanceBefore: cum[a]" not in wet):
        fails.append("RIBBONS: liquid opacity runs must carry the full ribbon's texture phase across liquid boundaries")
    # FACES
    reg = body(layer, "public override void Regenerate()") or ""
    if "FaceAltitude.Of(" not in reg or "WallFaceLift.RowTopAt(" not in reg:
        fails.append("FACES: Regenerate has no FaceAt over WallFaceLift.RowTopAt")
    for what, pat_ in (("a strand hanging over a face", r"s\.OverFace \? FaceAltitude\.Of\(onTop, 0f, WallFaceLift\.RowTopAlong\(Map, s\.Pts\)"),
                       ("a face decal", r"face \? FaceAt\(d\.Pos, 0\.002f\)"),
                       ("a plug over a side outlet", r"OverFaceOf\(m\); y = FaceAt\(d\.Pos, 0\.004f\)"),
                       ("a lead into a hole", r"FaceAt\(p\.Decals\[l\.Decal\]\.Pos, 0\.003f\)")):
        if not re.search(pat_, reg):
            fails.append("FACES: %s does not take its altitude from the face rule" % what)
    if re.search(r"faceY \+ 0\.00[234]f;", reg.replace("faceY + 0.003f;", "")) or "float y = s.OverFace ? faceY" in reg:
        fails.append("FACES: a face site still prints at the fixed faceY")
    # CONTRACT
    lift = read(os.path.join(gss, "WallFaceLift.cs"))
    for name in ("RimMandrake.SouthDrawsFront.SouthDrawsFrontSettings:southDrawsFront", "RimMandrake.SouthDrawsFront.SouthDrawsFrontKernel:Orders",
                 "RimMandrake.SouthDrawsFront.SouthDrawsFrontKernel:BuildingAltitude", "RimMandrake.SouthDrawsFront.SouthDrawsFrontKernel:LayerTie"):
        if name not in lift:
            fails.append("CONTRACT: WallFaceLift does not read " + name)
    settings = read(os.path.join(pat, "SouthDrawsFrontMod.cs"))
    if not re.search(r"namespace RimMandrake\.SouthDrawsFront", settings) or not re.search(r"class SouthDrawsFrontSettings\b", settings) \
            or not re.search(r"public static bool southDrawsFront\b", settings):
        fails.append("CONTRACT: RimMandrake.SouthDrawsFront.SouthDrawsFrontSettings.southDrawsFront (public static bool) is gone")
    kernel = read(os.path.join(pat, "SouthDrawsFrontKernel.cs"))
    for sig in (r"public static bool Orders\(bool \w+, int \w+\)", r"public static float BuildingAltitude\(int \w+, int \w+, int \w+\)",
                r"public const float LayerTie\b", r"namespace RimMandrake\.SouthDrawsFront", r"public static class SouthDrawsFrontKernel"):
        if not re.search(sig, kernel):
            fails.append("CONTRACT: the kernel lost %s" % sig.replace("\\", ""))
    patches = read(os.path.join(pat, "SouthDrawsFrontPatches.cs"))
    pp = body(patches, "public static void PrintPlanePrefix(") or ""
    if "topVerticesAltitudeBias = 0f;" not in pp:
        fails.append("CONTRACT: the print patch no longer prints a building's quads flat (the wall print the face rule assumes)")
    band = read(os.path.join(pat, "Band.cs"))
    if "bool placed = K.Asked != askedBefore" not in band or "Asked++;" not in (body(kernel, "public static float BuildingAltitude(") or ""):
        fails.append("CONTRACT: a map layer that asks BuildingAltitude for its own heights is no longer left as it is (the face pieces would be moved twice)")
    proj = read(os.path.join(gss, "RimMandrake_GimmeSomeSlack.csproj"))
    for f in ("Core\\UvRun.cs", "Core\\FaceAltitude.cs", "WallFaceLift.cs"):
        if '<Compile Include="%s" />' % f not in proj:
            fails.append("the mod's project does not compile " + f)
    st = read(os.path.join(gss, "SelfTest", "RimMandrakeGimmeSomeSlack.SelfTest.csproj"))
    try:
        compiled = {item.get("Include", "").replace("\\", "/")
                    for item in ET.fromstring(st).findall("ItemGroup/Compile")}
    except ET.ParseError as error:
        fails.append("cannot parse the SelfTest project: %s" % error)
        compiled = set()
    for f in ("../Core/UvRun.cs", "UvRunChecks.cs", "../Core/FaceAltitude.cs", "FaceAltitudeChecks.cs",
              "../WallFaceLift.cs", "WallFaceLiftChecks.cs",
              "../../../SouthDrawsFront/Source/SouthDrawsFrontKernel.cs"):
        if f not in compiled:
            fails.append("the SelfTest project does not compile " + f)
    for f in fails:
        print("FAIL " + f)
    print("T_CORD_DRAW_WIRING_OFFLINE: %s (%d faults)" % ("PASS" if not fails else "FAIL", len(fails)))
    return 0 if not fails else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
