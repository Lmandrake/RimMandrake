"""DRAWBRIDGE_LOOKS_WIRE_PICTURES_IN_WINGS: every drawbridge picture the code can ask for resolves to an installed PNG
(no magenta, no silent stand-in) for every material x look, through the same candidate order the game uses
(Source/RM_DrawbridgeMath.cs DrawbridgeArtPaths; 0.2.0 bar drawbridge_clean_shores_and_looks, which replaces the card of
2026-10-22 "Material picks win": a STEEL drawbridge asks its look's picture first, the material's as stand-in, and its winch
the look's rope winch before the material's (the Scrapper look hauls with rope); a TIMBER drawbridge asks only its
material's pictures, whatever look its record carries). Multi pictures need their facing files: winch _south/_east/_north,
gate _south/_east (north reuses south). A steel drawbridge in each look must resolve to that look's OWN picture for every
part, its frame (the look's open gate, both facings) and its pegs (the dedicated ring-peg picture) included ("the art resolver returns
each look's own installed picture", README "The steel drawbridge draws its look"); each look's post top
(DrawbridgeArtPaths.PostTopPx) is re-measured from the installed picture. Also: every Drawbridge/ texPath a def names
exists, and the laid raid plank's two pieces exist.

Nothing is owed now: the shut Timber gate and the Scrapper shut gate were installed 2026-10-22 (owner card, drafts A-D). A newly missing picture FAILS.

Pair honesty: the candidate formulas below are mirrored from the C#; each C# formula string is checked to be present.

Can-fail: --canfail points the Textures root at an empty folder and must FAIL.

    python3 src/RimMandrake/FlowWorks/selftest_flowworks_drawbridge_art.py [--canfail]
"""
from __future__ import annotations

import os
import re
import sys
import tempfile

from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
TEX = os.path.join(HERE, "Textures")
MATH = os.path.join(HERE, "Source", "RM_DrawbridgeMath.cs")
DEFS = os.path.join(HERE, "Defs", "Pits", "ThingDefs", "RM_Drawbridge.xml")
DIR = "Things/Building/FlowWorks/Drawbridge/"
LOOKS = ["Scrapper", "Industrial", "Modern", "Futuristic"]
MATS = ["Timber", "Steel"]
VIEWS = ["Face", "Underside", "Edge"]

# (part, material, look) that resolve to NO picture today; the stand-in draws. Owed art, not a code gap.
OWED: set = set()

# the C# formulas this file mirrors (whitespace-collapsed source must contain each)
CS_FORMULAS = [
    'Dir + "RM_DrawbridgeLeafUp_" + view + "_" + look, Dir + "RM_DrawbridgeLeafUp_" + Material(t) + "_" + view',
    'Dir + "RM_DrawbridgePlanks_" + look, Dir + "RM_DrawbridgePlanks_" + Material(t)',
    'Dir + "RM_DrawbridgeWinch_" + Material(t) + "_" + look, Dir + "RM_DrawbridgeWinch_" + Material(t)',
    'Dir + "RM_DrawbridgeGate_" + state + "_" + look, Dir + "RM_DrawbridgeGate_" + Material(t) + "_" + state',
    'return look == null ? new[] { materialPath } : new[] { lookPath, materialPath };',
    'return t == SuspensionTier.Steel ? look : null;',
    'return new[] { c[0], Dir + "RM_DrawbridgeWinch_Timber_" + look, c[1] };',
    'face = Dir + "RM_DrawbridgeGate_Open_" + look + "_south";',
    'edge = Dir + "RM_DrawbridgeGate_Open_" + look + "_east";',
    'Moor = new Cut(Dir + "RM_DrawbridgePeg_" + peg, 256, 384, 0, 0, 256, 384),',
    'public const string RaidPlankLaid = Dir + "RM_RaidPlank_Laid";',
    'public const string RaidPlankLaidEnd = Dir + "RM_RaidPlank_LaidEnd";',
]


def look_for(m, look):
    return look if m == "Steel" else None


def cands(m, look, look_path, mat_path):
    return [mat_path] if look_for(m, look) is None else [look_path, mat_path]


def parts(m, look):
    """(part, candidate base paths, facing suffixes every candidate must have to count)."""
    out = []
    for v in VIEWS:
        out.append(("LeafUp_" + v, cands(m, look, DIR + "RM_DrawbridgeLeafUp_" + v + "_" + str(look), DIR + "RM_DrawbridgeLeafUp_" + m + "_" + v), [""]))
    out.append(("Planks", cands(m, look, DIR + "RM_DrawbridgePlanks_" + str(look), DIR + "RM_DrawbridgePlanks_" + m), [""]))
    w = cands(m, look, DIR + "RM_DrawbridgeWinch_" + m + "_" + str(look), DIR + "RM_DrawbridgeWinch_" + m)
    if len(w) == 2:
        w = [w[0], DIR + "RM_DrawbridgeWinch_Timber_" + look, w[1]]
    out.append(("Winch", w, ["_south", "_east", "_north"]))
    for state in ("Closed", "Open"):
        out.append(("Gate" + state, cands(m, look, DIR + "RM_DrawbridgeGate_" + state + "_" + str(look), DIR + "RM_DrawbridgeGate_" + m + "_" + state), ["_south", "_east"]))
    if look_for(m, look) is not None:
        out.append(("FrameFace", [DIR + "RM_DrawbridgeGate_Open_" + look], ["_south", "_east"]))
    peg = "Timber" if m == "Timber" else (look or "Industrial")
    out.append(("Pegs", [DIR + "RM_DrawbridgePeg_" + peg], [""]))
    return out


def post_top_px(tex, look, x_start, x_stop):
    """First opaque row in the given post's columns, or None."""
    path = os.path.join(tex, DIR + "RM_DrawbridgeGate_Open_" + look + "_south.png")
    if not os.path.isfile(path):
        return None
    im = Image.open(path).convert("RGBA")
    a = im.getchannel("A")
    for y in range(im.height):
        if any(a.getpixel((x, y)) > 16 for x in range(x_start, x_stop)):
            return y
    return None


def exists(tex, path):
    return os.path.isfile(os.path.join(tex, path + ".png"))


def run(tex):
    fails, lines, fallbacks = [], [], 0
    decoded = {}

    def valid_png(path):
        if path not in decoded:
            try:
                with Image.open(os.path.join(tex, path + ".png"), formats=["PNG"]) as picture:
                    picture.load()
            except OSError as exc:
                fails.append("invalid PNG %s.png: %s" % (path, exc))
                decoded[path] = False
            else:
                decoded[path] = True
        return decoded[path]

    src = re.sub(r"\s+", " ", open(MATH, encoding="utf-8").read())
    for f in CS_FORMULAS:
        if f not in src:
            fails.append("C# formula drifted from this mirror: " + f)
    for m in MATS:
        for look in [None] + LOOKS:
            for part, cs, facings in parts(m, look):
                hit = None
                for c in cs:
                    # a candidate counts only with every facing; the game checks the facing it draws, so a half set is a defect too
                    have = [exists(tex, c + f) for f in facings]
                    if any(have) and not all(have):
                        fails.append("%s: half a facing set (%s)" % (c, [f for f, h in zip(facings, have) if not h]))
                    if all(have):
                        for facing in facings:
                            valid_png(c + facing)
                        hit = c
                        break
                key = (part, m, look)
                if hit is None and key not in OWED:
                    fails.append("no picture for %s %s %s (candidates %s)" % (part, m, look, cs))
                elif hit is not None and key in OWED:
                    fails.append("OWED picture now installed, drop it from OWED: %s -> %s" % (key, hit))
                elif hit is not None and look_for(m, look) is not None and look not in hit:
                    fails.append("steel %s %s resolves to a picture not of its look: %s" % (look, part, hit))
                elif hit is not None and hit != cs[0]:
                    fallbacks += 1
                    lines.append("  fallback %-14s %-6s %-10s -> %s" % (part, m, look, hit.split("/")[-1]))
    post_method = re.search(r"public static float PostTopPx\([^)]*\)\s*\{(.*?)\}\s*\}", src)
    table = dict(re.findall(r'case "(\w+)": return (\d+)f;', post_method.group(1) if post_method else ""))
    for look in LOOKS:
        path = DIR + "RM_DrawbridgeGate_Open_" + look + "_south"
        if not exists(tex, path) or not valid_png(path):
            continue
        left = post_top_px(tex, look, 11, 66)
        right = post_top_px(tex, look, 189, 244)
        if None in (left, right):
            fails.append("both post tops of %s must be measurable (left %s, right %s)" % (look, left, right))
        elif str(min(left, right)) != table.get(look):
            fails.append("PostTopPx(%s) = %s in the C#, measured left %s and right %s" % (look, table.get(look), left, right))
        else:
            lines.append("  post tops %-10s measured left %d px and right %d px" % (look, left, right))
    for p in ("RM_RaidPlank_Laid", "RM_RaidPlank_LaidEnd", "RM_RaidPlank"):
        if not exists(tex, DIR + p):
            fails.append("raid plank picture missing: " + p)
        else:
            valid_png(DIR + p)
    xml = open(DEFS, encoding="utf-8").read()
    for tp in re.findall(r"<texPath>(Things/Building/FlowWorks/Drawbridge/[^<]+)</texPath>", xml):
        if not exists(tex, tp):
            fails.append("def texPath not installed (would load magenta): " + tp)
        else:
            valid_png(tp)
    return fails, lines, fallbacks


def main():
    if "--canfail" in sys.argv:
        with tempfile.TemporaryDirectory() as empty:
            fails, _, _ = run(empty)
        if not fails:
            print("CANFAIL BROKEN: an empty Textures root passed")
            return 1
        print("canfail ok: empty Textures root -> %d failures" % len(fails))
        return 0
    fails, lines, fallbacks = run(TEX)
    for l in lines:
        print(l)
    for k in sorted(OWED, key=str):
        print("  owed (stand-in draws): %s %s %s" % k)
    # DRAWBRIDGE_CABLES_FIX_STOP_SHORT: the rope fixture the SelfTest grades the cable math against is a fresh measurement
    import subprocess
    mc = subprocess.run([sys.executable, os.path.join(HERE, "art_source", "Drawbridge", "measure_cable_art.py"), "--check"],
                        capture_output=True, text=True)
    print(mc.stdout.strip())
    if mc.returncode != 0:
        fails.append("anchor_cable_art.json is stale: re-run art_source/Drawbridge/measure_cable_art.py, then the SelfTest " + mc.stderr.strip()[-200:])
    if fails:
        for f in fails:
            print("FAIL", f)
        return 1
    print("ok: drawbridge art resolves for 2 materials x 5 looks (incl. none), each steel look to its own picture; %d fall back past the first candidate; %d owed" % (fallbacks, len(OWED)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
