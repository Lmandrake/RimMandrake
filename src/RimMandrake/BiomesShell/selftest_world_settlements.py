#!/usr/bin/env python3
"""Offline check of the settlements of the world map. Page: design/specs/2026-12-30-world-map-settlements/boundary.md.

Every check runs on the files as they are and then on planted faults (MUTANTS); a fault that no check reports fails the run.
What it cannot see: how it looks (bench_world_settlements.py draws the real shaders), clicks and cost (prove_world_settlements_live.py).

    python3 src/RimMandrake/BiomesShell/selftest_world_settlements.py
"""
import hashlib
import math
import os
import re
import subprocess
import sys
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
SRC = os.path.join(HERE, "Source")
V17 = os.path.join(os.path.dirname(HERE), "TerminalBiomes", "1.7")
PATCHES = os.path.join(ROOT, "src", "RimUtinni", "UtinniPatches")
DLL = os.path.join(HERE, "Assemblies", "RimMandrake.Biomes.dll")
CODE, MOD, LOOK, FX, SIGN = "RM_WorldSettlements.cs", "RM_BiomesMod.cs", "RM_WorldLook.cs", "RM_WorldEffects.cs", "RM_PlaceSigns.cs"
GAME_FACTIONS = {"Empire", "OutlanderCivil", "Pirate", "TribeCivil"}      # the factions of the rows that the game ships, not this repository
HOLO, SEAL, TOWN, GROUND = ("RM_WorldSettle%s.frag.glsl" % n for n in ("Holo", "Seal", "Town", "Ground"))


def read(p):
    with open(p, encoding="utf-8-sig") as fh:
        return fh.read().replace("\r\n", "\n")


def bare(s):
    return re.sub(r"//.*", "", s)


def load():
    f = {n: read(os.path.join(SRC, n)) for n in (CODE, MOD, LOOK, FX, SIGN)}
    shaders = os.path.join(V17, "Shaders")
    f.update({n: read(os.path.join(shaders, n)) for n in os.listdir(shaders)})
    f["rows"] = read(os.path.join(PATCHES, "Defs", "WorldMap", "RUT_SettlementLooks.xml"))
    f["defs"] = read(os.path.join(V17, "Defs", "ShaderDefs", "RM_WorldSettle.xml"))
    f["pictures"] = "\n".join(subprocess.run(["git", "-C", ROOT, "ls-files", "-co", "--exclude-standard", d], capture_output=True, text=True, check=True).stdout
                              for d in ("src/RimUtinni/UtinniPatches/Textures/World", "src/RimMandrake/TerminalBiomes/Textures/World"))
    f["factions"] = "\n".join(sorted(GAME_FACTIONS | our_factions()))
    return f


def our_factions():
    """The FactionDefs that the repository's own Defs ship."""
    files = subprocess.run(["git", "-C", ROOT, "grep", "-l", "--untracked", "<FactionDef", "--", "src/*.xml"], capture_output=True, text=True, check=True).stdout
    return {d.findtext("defName") for p in files.splitlines() for d in ET.parse(os.path.join(ROOT, p)).getroot().findall("FactionDef") if d.findtext("defName")}


def number(f, name):
    return float(re.search(r"\b%s = ([\d.]+)f" % name, f[CODE]).group(1))


def body(f, start):
    """A member of the C#, from its first words to the end of its braces."""
    s = bare(f[CODE])
    if start not in s:
        return ""
    s = s[s.index(start):]
    depth = 0
    for i, c in enumerate(s):
        depth += (c == "{") - (c == "}")
        if c == "}" and depth == 0:
            return s[:i + 1]
    return s


def smooth(a, b, x):
    t = min(1.0, max(0.0, (x - a) / (b - a)))
    return t * t * (3 - 2 * t)


def t_every_settlement_is_seen(f):
    bad = []
    for name, member in (("the flat icon", "SkipPostfix"), ("the icon that keeps its size", "IconSharePostfix")):
        if "Ours(" not in body(f, "static void " + member):
            bad.append("%s of the game is not left out by what we draw" % name)
    ours = re.search(r"static bool Ours\(.*?;", bare(f[CODE]))
    if not ours or not all(w in ours.group(0) for w in ("On &&", "is Settlement", "Tile.Layer ==")):
        bad.append("Ours() takes more than the settlements of the ground, or takes them while nothing of ours is ready")
    if "RM_BiomesSettings.worldSettlements && ready" not in bare(f[CODE]):
        bad.append("the icons of the game are left out while the shaders are not there")
    if "ready = false;" not in body(f, "static void Fail"):
        bad.append("a fault does not give the icons of the game back")
    if not re.search(r"float share = t\.built \? sealShare : 1f;", body(f, "static void Place")):
        bad.append("a settlement without a town has no seal close by")
    if "Must(Blank)" not in body(f, "static People NewPeople") or "FactionIcon" not in body(f, "static People NewPeople"):
        bad.append("a faction with no row gets no seal of its own")
    return bad


def t_seals_apart_and_inside(f):
    s, bad = body(f, "static void Spread"), []
    gap = re.search(r"Radius\(a\) \+ Radius\(b\) \+ \(a\.ring \|\| b\.ring \? ([\d.]+)f : ([\d.]+)f\) \* sealPx", s)
    if not gap or float(gap[1]) < 0.45 or float(gap[2]) < 0.2:                 # the ring stands at 1.17 of the seal, its dark ends at 1.62
        bad.append("two seals may touch")
    if not re.search(r"float push = \(want - l\) / 2f;", s) or "b.seen += d * (2f * push);" not in s or "a.seen -= d * push; b.seen += d * push;" not in s:
        bad.append("two seals that are too close are not pushed as far apart as they must stand")
    room = re.search(r"disc - Radius\(t\) \* ([\d.]+)f\), l = t\.seen\.magnitude;\s*if \(l > room\) t\.seen \*= room / l;", s)
    if not room or float(room[1]) < 1.0:
        bad.append("a seal may hang over the rim")
    if not re.search(r"on = 1\.0 - smoothstep\(vWind\.w - [\d.]+, vWind\.w \+ 0\.0\d, length\(q - vWind\.yz\)\);\s*light \+= on \*", bare(f[SEAL])):
        bad.append("the glow of a seal goes on past the planet")
    return bad


def t_others_stay(f):
    """Each patch of the game asks first whether the thing is ours; t_every_settlement_is_seen holds Ours() to the settlements of the ground."""
    asked = (("SkipPostfix", "if (!__result && Ours(worldObject))"), ("IconSharePostfix", "__result != 0f && Ours(wo)"), ("IconRectPostfix", "if (Seen(o,"))
    bad = ["%s changes a thing that is not ours" % m for m, words in asked if words not in body(f, "static void " + m)]
    if not re.search(r"if \(![^)]*Drawing \|\| !Seen\(obj[^;]*return true;", body(f, "static bool BracketPrefix")):
        bad.append("BracketPrefix changes a thing that is not ours")
    if "|| !Ours(o) ||" not in body(f, "static bool Seen"):
        bad.append("Seen() moves a thing that is not ours")
    return bad


def t_signs_beside_the_seals(f):
    aside, bad = body(f, "public static bool StepAside"), []
    if not re.search(r"if \(!RM_WorldSettlements\.StepAside\(ref c, size / 2f\)\) \{ faded\[i\] = 0\.0; continue; \}(?:(?!\bc [+]?= ).)*?var r = new Rect\(c\.x", bare(f[SIGN]), re.S):
        bad.append("a sign of a marked place is drawn before it steps aside")
    keep = re.search(r"Radius\(t\) \* \(t\.ring \? ([\d.]+)f : ([\d.]+)f\) : townPx \* ([\d.]+)f\) \+ r \* ([\d.]+)f", aside)
    if not keep or float(keep[1]) < 1.17 or float(keep[2]) < 1 or float(keep[3]) < 0.4 or float(keep[4]) < 0.7 or not re.search(r"p \+= .*\* \(keep - l\);", aside):
        bad.append("a sign stays on a seal or on a town")
    if "if (!calm) continue;" not in aside or not aside.rstrip("} \n").endswith("return false;"):
        bad.append("a sign with no room is drawn")
    if "holoOf != null && InHologram(p, r)) return false;" not in aside:
        bad.append("a sign lies over the hologram")
    if "c = new Vector2((p.x + w) / scale, (h - p.y) / scale);" not in aside or "new Vector2(c.x * scale - w, h - c.y * scale)" not in aside:
        bad.append("the place of a sign is turned into points of the screen in one way and back in another")
    return bad


def t_lit_once(f):
    s = bare(f[FX]).split("static void FollowTowns")[1]
    return [] if re.search(r"ours && RM_WorldSettlements\.LitByUs\(s\)\) continue;", s) and "ours == townsOurs" in s else ["a town of ours also stands in the lights of RM_FxTowns"]


def t_the_click_finds_the_picture(f):
    rect, seen = body(f, "static void IconRectPostfix"), body(f, "static bool Seen")
    bad = [] if "Seen(o" in rect and "__result = new Rect(" in rect else ["the rectangle of the game does not move to the picture"]
    if "t.seen.x - t.spot.x" not in seen or "t.spot.y - t.seen.y" not in seen or "Prefs.UIScale" not in seen:
        bad.append("the rectangle does not stand on the seal")
    return bad


def t_town_or_seal(f):
    n = [number(f, k) for k in ("townFrom", "townGone", "sealFrom", "sealWhole")]
    out = [a for a in range(125, 1101) if not 0.85 <= 1 - smooth(n[0], n[1], a) + smooth(n[2], n[3], a) <= 1.45]
    bad = ["town and seal together are not about one at the heights %d to %d" % (out[0], out[-1])] if out else []
    both = [a for a in range(125, 1101) if smooth(n[0], n[1], a) < 1 and smooth(n[2], n[3], a) > 0]
    if both and both[-1] - both[0] > 0.15 * both[0]:      # "a tenth of the height"
        bad.append("town and seal are both seen over a wide band, the heights %d to %d" % (both[0], both[-1]))
    return bad


def t_dark_behind_the_hologram(f):
    s, bad = bare(f[HOLO]), []
    c = {k: float(v) for k, v in re.findall(r"\b(Back|Edge|Up|NameAt) = ([\d.]+)", s)}
    num = r"([\d.]+)"
    e = re.search(r"d2 = dot\(m, m\) / \(# \* #\), back = Back \* exp\(-d2 \* d2 \* d2\);".replace("#", num), s)
    n = re.search(r"vec2\(uMaterial\._Name\.w, NameAt\)\) / vec2\(uMaterial\._Name\.x \* # \+ #, uMaterial\._Name\.y \+ #\);\s*float oval = dot\(n, n\), behind = Back \* exp\(-oval \* oval\);".replace("#", num), s)
    if not e or not n or len(c) != 4:
        return ["the dark of the hologram cannot be read from the shader"]
    d2 = 0.25 / (float(e[1]) * float(e[2]))
    if c["Back"] * math.exp(-d2 ** 3) < 0.30 or c["Edge"] < 0.5 or not re.search(r"\(1\.0 - Edge \* smoothstep\([\d.]+, [\d.]+, wide\)\)", s):
        bad.append("it is not dark enough behind the sign")
    k, px, py = (float(v) for v in n.groups())
    w, h = 0.8, 0.13     # half of a short name
    if c["Back"] * math.exp(-((w / (w * k + px)) ** 2 + (h / (h + py)) ** 2) ** 2) < 0.20 or not re.search(r"i < 9.*?Widgets\.Label", f["RM_WorldSettlements.cs"], re.S):
        bad.append("it is not dark enough behind the name, or its letters have no dark edge")
    if not 0.15 <= py <= 0.40 or float(e[1]) > 0.80:
        bad.append("the dark behind the name ends hard, or it is a cloud")
    if c["Back"] > 0.55:
        bad.append("the dark is soot on bright sand")
    if not re.search(r"cover = 1\.0 - \(1\.0 - dark\)", s) or not re.search(r"dark = 1\.0 - \(1\.0 - glass\)", s) or not re.search(r"pow\(back, 4\.0\) \+ pow\(behind, 4\.0\)", s):
        bad.append("the dark does not cover the ground")
    if number(f, "SignUp") != c["Up"] or number(f, "NameAt") != c["NameAt"]:
        bad.append("the C# writes the name where the shader has no dark")
    return bad


def t_own_is_marked(f):
    people, place, spread = body(f, "static People NewPeople"), body(f, "static void Place"), body(f, "static void Spread")
    bad = [] if "own ? sealQueue + 1 : sealQueue" in people and "|| own) return p;" in people else ["the player's own is not over the others, or loses its seal to a town"]
    if "ring = own ||" not in body(f, "static void Follow") or "t.ring ? 1f : 0f" not in place or "vWind.x > 0.5" not in bare(f[SEAL]):
        bad.append("the player's own has no ring")
    if not re.search(r"if \(a\.own\) b\.seen \+=", spread) or "a.own ? -1 : 1" not in body(f, "static void Follow"):
        bad.append("the player's own is pushed aside")
    return bad


def t_a_row_is_whole(f):
    bad, taken = [], set()
    for r in ET.fromstring(f["rows"].encode()):
        name = r.findtext("defName")
        if r.get("MayRequire") != "mandrake.rm.biomes":
            bad.append("%s is an error without Baroque Biomes" % name)
        for x in [li.text for li in r.findall("factions/li")] or [None]:
            if x not in f["factions"].split("\n") or x in taken:
                bad.append("%s names no faction that exists, or one that another row has: %s" % (name, x))
            taken.add(x)
        for part in ("town", "ground", "lamps", "seal", "sign"):
            if "/Textures/%s.png\n" % r.findtext(part) not in f["pictures"] + "\n":
                bad.append("%s has no picture %s" % (name, r.findtext(part)))
        spots = [[float(v) for v in re.findall(r"-?[\d.]+", li.text)] for li in r.findall("chimneys/li")]
        if len(spots) > 3 or any(len(p) != 2 or not 0 <= min(p) <= max(p) <= 1 for p in spots):
            bad.append("%s has a chimney off its town, or more than three" % name)
    if "/Textures/%s.png" % re.search(r'Blank = "(.+?)"', f[CODE]).group(1) not in f["pictures"]:
        bad.append("the blank seal has no picture")
    return bad


def t_the_shaders_are_whole(f):
    bad, defs = [], {d.findtext("defName"): d.find("shaderProgram") for d in ET.fromstring(f["defs"].encode())}
    asked = set(re.findall(r'NewMaterial\("(\w+)"', f[CODE]))
    if asked != set(defs):
        bad.append("the C# asks for %s and there is %s" % (sorted(asked), sorted(defs)))
    fields = set(re.findall(r"vec4 (_\w+);", f["RM_WorldSettle.glsl"]))
    for w in set(re.findall(r'(?:SetVector|PropertyToID)\("(_\w+?)"', f[CODE])) - fields - {"_Smoke"}:
        bad.append("the C# sets %s, which the shaders do not have" % w)
    for n, p in defs.items():
        for tag in ("vertexShaderFileName", "fragmentShaderFileName"):
            if p.findtext(tag) not in f:
                bad.append("%s needs %s" % (n, p.findtext(tag)))
        if p.findtext("depthWrite") != "false" or (p.findtext("blendSrcFactor"), p.findtext("blendDstFactor")) != ("One", "OneMinusSrcAlpha"):
            bad.append("%s writes depth or mixes in another way than its shader gives" % n)
    for file in (HOLO, SEAL, TOWN, GROUND, "RM_WorldSettle.glsl"):
        for lo, hi in re.findall(r"smoothstep\(\s*(-?[0-9.]+)\s*,\s*(-?[0-9.]+)\s*,", bare(f[file])):
            if float(lo) >= float(hi):
                bad.append("%s has undefined smoothstep edges %s, %s" % (file, lo, hi))
    return bad


def t_over_and_under(f):
    q = {k: int(v) for k, v in re.findall(r"(groundQueue|townQueue|sealQueue) = (\d+)", f[CODE])}
    fx = {r.findtext("defName"): int(r.findtext("queue")) for r in ET.fromstring(read(os.path.join(V17, "Defs", "WorldEffects", "RM_WorldEffects.xml")).encode())}
    ok = 3512 < q["groundQueue"] < 3540 < q["townQueue"] < fx["RM_FxClouds"] and 3610 < q["sealQueue"]
    return [] if ok else ["the ground, the towns or the seals are drawn in the wrong place of the order"]


def t_ships_on_and_switches(f):
    m, reset = f[MOD], f[MOD].split("public static void ResetWorldLook()")[1].split("}")[0]
    bad = [] if "public static bool worldSettlements = true;" in m else ["it does not ship on"]
    if 'Scribe_Values.Look(ref worldSettlements, "worldSettlements", true);' not in m:
        bad.append("the switch is not saved")
    if "worldSettlements = true;" not in reset:
        bad.append("a reset does not switch it on")
    if not re.search(r"CheckboxLabeled\([^;]*ref RM_BiomesSettings\.worldSettlements", m):
        bad.append("the settings page has no switch")
    if "RM_WorldSettlements.Build(layer);" not in f[LOOK] or "RM_WorldSettlements.Patch(harmony);" not in f[LOOK]:
        bad.append("it is never built, or never drawn")
    draw = body(f, "static void DrawPostfix")
    if "On != wasOn" not in draw or "Notify_StaticWorldObjectPosChanged" not in draw:
        bad.append("the icons of the game do not come back at once")
    return bad


def t_the_hide_button_places_again(f):
    """Place() reads the game's button that hides the icons; a press moves nothing else, so Draw() has to see it."""
    draw = body(f, "static void Draw()")
    seen = re.search(r"Follow\(layer\.planetLayer\);.*foreach \(Town (\w+) in order\) (\w+) = [^;]*ExpandableWorldObjectsUtility\.HiddenByRules\(\1\.s\)[^;]*;\s*"
                     r"if \(\2 != (\w+)\) \{ \3 = \2; changed = true; \}.*if \(changed \|\| now != placedFor[^;]*\) Place\(", draw, re.S)
    return [] if seen else ["a press of the button that hides the icons does not place the seals again"]


def t_dll_built_from_source():
    rows_ = [l.split() for l in read(DLL + ".srchash").splitlines() if l.strip()]
    with open(DLL, "rb") as fh:
        if [r[2] for r in rows_ if r[:2] == ["#", "dll:"]] != [hashlib.sha256(fh.read()).hexdigest()]:
            return ["the committed DLL is not the one its .srchash stamped"]
    have = {os.path.basename(r[1]): r[0] for r in rows_ if r[0] != "#"}
    bad = []
    for n in (CODE, MOD, LOOK, FX, SIGN):
        with open(os.path.join(SRC, n), "rb") as fh:
            if have.get(n) != hashlib.sha256(fh.read()).hexdigest():
                bad.append("the DLL was not built from this %s: run winbuild.py" % n)
    return bad


MUTANTS = (  # (the check that must go red, file, old, new)
    (t_every_settlement_is_seen, CODE, "if (!__result && Ours(worldObject)) __result = true;", ""),
    (t_every_settlement_is_seen, CODE, "RM_BiomesSettings.worldSettlements && ready", "RM_BiomesSettings.worldSettlements"),
    (t_every_settlement_is_seen, CODE, "ready = false; tellGame = true;", "tellGame = true;"),
    (t_every_settlement_is_seen, CODE, "t.built ? sealShare : 1f;", "sealShare;"),
    (t_every_settlement_is_seen, CODE, ": f.def.FactionIcon }", ": null }"),
    (t_seals_apart_and_inside, CODE, "0.56f : 0.34f", "0.10f : 0.34f"),
    (t_seals_apart_and_inside, CODE, "0.56f : 0.34f", "0.56f : 0.00f"),
    (t_seals_apart_and_inside, CODE, "a.seen -= d * push; b.seen += d * push;", "b.seen += d * push;"),
    (t_seals_apart_and_inside, CODE, "if (l > room) t.seen *= room / l;", ""),
    (t_seals_apart_and_inside, CODE, "disc - Radius(t) * 1.20f", "disc - Radius(t) * 0.50f"),
    (t_seals_apart_and_inside, SEAL, "light += on * ", "light += "),
    (t_others_stay, CODE, "!__result && Ours(worldObject)", "!__result"),
    (t_others_stay, CODE, "__result != 0f && Ours(wo)", "__result != 0f"),
    (t_others_stay, CODE, "|| !Ours(o) ||", "||"),
    (t_others_stay, CODE, "if (Seen(o, out", "if (!Seen(o, out"),
    (t_others_stay, CODE, "!Drawing || !Seen(obj", "!Drawing || Seen(obj"),
    (t_signs_beside_the_seals, SIGN, "if (!RM_WorldSettlements.StepAside(ref c, size / 2f)) { faded[i] = 0.0; continue; }", ""),
    (t_signs_beside_the_seals, CODE, "t.ring ? 1.25f : 1.03f", "t.ring ? 0.50f : 1.03f"),
    (t_signs_beside_the_seals, CODE, "* (keep - l);", "* 0f;"),
    (t_signs_beside_the_seals, CODE, "if (!calm) continue;", ""),
    (t_signs_beside_the_seals, CODE, "holoOf != null && InHologram(p, r)", "false"),
    (t_signs_beside_the_seals, CODE, "(h - p.y) / scale", "(h + p.y) / scale"),
    (t_lit_once, FX, "ours && RM_WorldSettlements.LitByUs(s)", "false"),
    (t_lit_once, FX, "&& ours == townsOurs", ""),
    (t_the_click_finds_the_picture, CODE, "t.spot.y - t.seen.y", "0f"),
    (t_the_click_finds_the_picture, CODE, "if (Seen(o, out Vector2 moved, out float size))", "Vector2 moved = default; float size = 1f;"),
    (t_town_or_seal, CODE, "townGone = 200f", "townGone = 250f"),
    (t_town_or_seal, CODE, "sealFrom = 176f, sealWhole = 194f", "sealFrom = 196f, sealWhole = 230f"),
    (t_town_or_seal, CODE, "townFrom = 180f, townGone = 200f;          // the town fades between these\n        public static float sealFrom = 176f, sealWhole = 194f;",
     "townFrom = 150f, townGone = 300f;          // the town fades between these\n        public static float sealFrom = 150f, sealWhole = 300f;"),   # the sum is 1 everywhere, the band is wide
    (t_dark_behind_the_hologram, HOLO, "Back = 0.38", "Back = 0.20"),
    (t_dark_behind_the_hologram, HOLO, "Back = 0.38", "Back = 0.70"),
    (t_dark_behind_the_hologram, HOLO, "(0.66 * 0.66)", "(0.45 * 0.45)"),
    (t_dark_behind_the_hologram, HOLO, "_Name.y + 0.24", "_Name.y + 0.02"),
    (t_dark_behind_the_hologram, HOLO, "(1.0 - glass)", "1.0"),
    (t_dark_behind_the_hologram, HOLO, "+ pow(behind, 4.0)", ""),
    (t_dark_behind_the_hologram, HOLO, "Edge = 0.78", "Edge = 0.10"),
    (t_dark_behind_the_hologram, HOLO, "* 1.15 + 0.20", "* 0.50 + 0.20"),
    (t_dark_behind_the_hologram, HOLO, "vec2(uMaterial._Name.w, NameAt)", "vec2(0.0, NameAt)"),
    (t_dark_behind_the_hologram, "RM_WorldSettlements.cs", "i < 9; i++", "i < 0; i++"),
    (t_dark_behind_the_hologram, CODE, "NameAt = 2.18f", "NameAt = 2.50f"),
    (t_own_is_marked, CODE, "own ? sealQueue + 1 : sealQueue", "sealQueue"),
    (t_own_is_marked, CODE, "ring = own || s.HasMap", "ring = s.HasMap"),
    (t_own_is_marked, CODE, "if (a.own) b.seen += d * (2f * push);", "if (false) { }"),
    (t_a_row_is_whole, "rows", "<li>TribeCivil</li>", "<li>?</li>"),
    (t_a_row_is_whole, "rows", "<li>TribeCivil</li>", "<li>Empire</li>"),
    (t_a_row_is_whole, "rows", "<li>TribeCivil</li>", "<li>TribeCivill</li>"),
    (t_a_row_is_whole, "rows", "<li>RUT_Jawa_Junkers</li>", "<li>RUT_Jawa_Junker</li>"),
    (t_a_row_is_whole, "rows", "Seals/Hutts<", "Seals/Hutt<"),
    (t_a_row_is_whole, "rows", ' MayRequire="mandrake.rm.biomes"', ""),
    (t_a_row_is_whole, CODE, "World/RM_Settlements/Blank", "World/RM_Settlements/None"),
    (t_the_shaders_are_whole, "defs", "RM_WorldSettleSeal.frag.glsl", "RM_WorldSettleSeals.frag.glsl"),
    (t_the_shaders_are_whole, "defs", "<blendSrcFactor>One</blendSrcFactor>", "<blendSrcFactor>SrcAlpha</blendSrcFactor>"),
    (t_the_shaders_are_whole, "RM_WorldSettle.glsl", "vec4 _Coast;", "vec4 _Shore;"),
    (t_over_and_under, CODE, "groundQueue = 3530", "groundQueue = 3545"),
    (t_over_and_under, CODE, "sealQueue = 3611", "sealQueue = 3551"),
    (t_ships_on_and_switches, MOD, "public static bool worldSettlements = true;", "public static bool worldSettlements;"),
    (t_ships_on_and_switches, MOD, 'Scribe_Values.Look(ref worldSettlements, "worldSettlements", true);', ""),
    (t_ships_on_and_switches, LOOK, "RM_WorldSettlements.Build(layer);", ""),
    (t_ships_on_and_switches, CODE, "if (On != wasOn || tellGame)", "if (tellGame)"),
    (t_the_hide_button_places_again, CODE, "hiddenFor = hidden; changed = true;", "hiddenFor = hidden;"),
    (t_the_hide_button_places_again, CODE, "ExpandableWorldObjectsUtility.HiddenByRules(t.s) ? 2 : 1", "1"),
)


def main():
    f = load()
    checks = (t_every_settlement_is_seen, t_seals_apart_and_inside, t_others_stay, t_signs_beside_the_seals, t_lit_once, t_the_click_finds_the_picture, t_town_or_seal, t_dark_behind_the_hologram, t_own_is_marked,
              t_a_row_is_whole, t_the_shaders_are_whole, t_over_and_under, t_ships_on_and_switches,
              t_the_hide_button_places_again)
    bad = [(c.__name__, w) for c in checks for w in c(f)] + [("t_dll_built_from_source", w) for w in t_dll_built_from_source()]
    if not bad:
        for check, name, old, new in MUTANTS:
            if old not in f[name]:
                bad.append(("mutants", "%s: %r is not in the file: update the fault" % (name, old)))
            elif not check(dict(f, **{name: f[name].replace(old, new)})):
                bad.append(("mutants", "%s stays green with a fault in %s (%r)" % (check.__name__, name, old)))
    for n, w in bad:
        print("FAIL %s: %s" % (n, w))
    print("RESULT: %s (%d checks, %d planted faults)" % ("FAIL" if bad else "PASS", len(checks) + 1, len(MUTANTS)))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
