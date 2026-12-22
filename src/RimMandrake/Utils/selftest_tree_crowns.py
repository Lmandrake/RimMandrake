#!/usr/bin/env python3
"""Tree crowns cast Direct Sun shade by the sun's geometry: the defs and source half (offline, seconds).

Items: TREE_SHADE_BUILD_CROWNS_ON_STILTS, TREE_SHADE_SELFTEST_PROVE_FOREST_IS_SHADE. Design:
design/RimMandrake/tree_shade_model_2026-10-19.md §4, §6. Page: design/specs/2026-11-26-tree-crowns/boundary.md.
The geometry (T1, T2 offline, T4, T5, T6 of design §6) is the C# half: `python3 src/RimMandrake/Utils/selftest_sun_heat.py`,
cases named "tree crowns: ...". This file reads defs and source:

  no_biome_field   no BiomeDef under src/, and no patch value aimed at a BiomeDef, carries an element whose name holds
                   a crown or canopy joined to a shade number (WORD), nor RM_TreeCrownExtension (XML parsed as
                   elements): a tree shades the same in every biome.
  giants           Patches/RM_TreeCrowns_Giants.xml gives each of the six day-side giants the crown factors measured
                   from its art (src/RimMandrake/HugeThings/tree_crowns_measured.json, rounded to 0.01), aimed at a
                   ThingDef that exists under src/ with a <plant> node; nothing else.
  default_crown    inv_tree_crowns' "radius 0.8 x drawn/2" for every tree without its own measured factor (blind look
                   LOOK-DirectSun-blind_round-1-9c9562): RM_TreeCrown.RadiusFactorDefault is 0.8f, and both ways an
                   ordinary tree reads its factor (RM_TreeCrownExtension's field initialiser and RadiusFactorOf's
                   no-extension fallback) read that constant. 0.8 is written here, from the bar, not read from the code.
  plant_only       every RM_TreeCrownExtension in XML under src/ sits on a ThingDef (a def or a patch xpath on ThingDef).
  settings         Creature Behaviors has the canopy rows of design §4.6: treeCanopyShadeEnabled (on),
                   canopyShadeStrength (1), shadeOverlayButton (on), canopyGroundTint (on), renderedCrownShadows (on),
                   each saved with that default and named in the Direct Sun group; no per-biome canopy switch.
  drawn_shadow     RIMMANDRAKE_TRY_RENDERED_CROWN_SHADOW_ON_ONE_GIANT_TREE: the greatbole, and no other species, carries
                   renderedShadow true; the grid records its drawn shadow from the same footprint it shades
                   (CrownShadowQuad behind DrawsCrownShadow, with the sun vector), the drawer stamps the grid's list
                   into one layer by max (StampCrownShadow), and the ground tint skips the cells a drawn shadow owns.
  wiring           the shade grid casts each tree's crown in Recompute through RM_SunHeatMath.CastCrown (growth-aware
                   drawn size), folds it into the cast layer, and a shade tree's DeSpawn asks for a recompute; the
                   readout, the sun-load line and the overlay read the grid's cause and exposure.

Then each check is shown to fire on a planted fault in a temp copy (--no-mutate skips that).

    python3 src/RimMandrake/Utils/selftest_tree_crowns.py [--only giants,...] [--no-mutate]
Exit 0: all chosen checks pass. 1: a check failed (named). 2: could not look (a file it needs is missing).
"""
import argparse
import glob
import json
import os
import re
import shutil
import sys
import tempfile
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.normpath(os.path.join(HERE, "..", "..", ".."))
EXT = "RimMandrake.CreatureBehaviors.RM_TreeCrownExtension"
GIANTS = ("RM_Greatbole", "RM_Nogtyl", "RSW_Plant_HydenockTree_Wild", "RM_CorriskTree", "RM_Veluthar", "RM_Kaddrath")
CB = "src/RimMandrake/CreatureBehaviors"
GIANTS_XML = CB + "/Patches/RM_TreeCrowns_Giants.xml"
CROWNS_JSON = "src/RimMandrake/HugeThings/tree_crowns_measured.json"
SETTINGS = {"treeCanopyShadeEnabled": "true", "canopyShadeStrength": "1f", "shadeOverlayButton": "true",
            "canopyGroundTint": "true", "renderedCrownShadows": "true"}
# A crown or canopy SHADE field (a field name, not a plant's defName used as a roster key, and not a def reference such as
# the Leaning Scrub's venomvine crownDef): crown/canopy joined to a shade number, either way round.
WORD = re.compile(r"(canopy|crown)\w*(shade|radius|height|opacity|factor|strength)|shade\w*(canopy|crown)", re.I)


class CouldNotLook(Exception):
    pass


def _p(root, *a):
    return os.path.join(root, *a)


def _read(root, rel):
    path = _p(root, rel)
    if not os.path.isfile(path):
        raise CouldNotLook("missing %s" % rel)
    with open(path, encoding="utf-8") as f:
        return f.read()


def xml_files(root):
    for path in glob.glob(_p(root, "src", "**", "*.xml"), recursive=True):
        if os.sep + "About" + os.sep in path or os.sep + "Languages" + os.sep in path:
            continue
        yield path


def parse(path):
    try:
        return ET.parse(path).getroot()
    except ET.ParseError:
        return None   # a broken XML file is another test's finding; it carries no def we can read


def _rel(root, path):
    return os.path.relpath(path, root)


def _patch_values(r):
    """-> [(xpath, value element)] for every operation under a <Patch> root, nested ones included."""
    out = []
    for op in r.iter():
        xp = op.find("xpath")
        val = op.find("value")
        if xp is not None and val is not None and xp.text:
            out.append((xp.text.strip(), val))
    return out


def check_no_biome_field(root, rows, fails):
    n = 0
    for path in xml_files(root):
        r = parse(path)
        if r is None:
            continue
        if r.tag == "Defs":
            for b in r.iter("BiomeDef"):
                n += 1
                for el in b.iter():
                    if WORD.search(el.tag) or el.get("Class") == EXT:
                        fails.append("no_biome_field: %s BiomeDef %s carries <%s>" % (
                            _rel(root, path), b.findtext("defName"), el.tag))
        elif r.tag == "Patch":
            for xp, val in _patch_values(r):
                if "BiomeDef" not in xp:
                    continue
                for el in val.iter():
                    if WORD.search(el.tag) or el.get("Class") == EXT:
                        fails.append("no_biome_field: %s patches <%s> onto %s" % (_rel(root, path), el.tag, xp))
    if n == 0:
        raise CouldNotLook("no BiomeDef found under src/ (the instrument is blind)")
    if not any(f.startswith("no_biome_field") for f in fails):
        rows.append("PASS no_biome_field: %d BiomeDefs and every BiomeDef patch carry no crown or canopy field" % n)


def _thingdefs(root):
    out = {}
    for path in xml_files(root):
        r = parse(path)
        if r is None or r.tag != "Defs":
            continue
        for t in r.iter("ThingDef"):
            name = t.findtext("defName")
            if name:
                out.setdefault(name, t)
    return out


def check_giants(root, rows, fails):
    try:
        measured = json.loads(_read(root, CROWNS_JSON))["plants"]
    except (ValueError, KeyError) as e:
        raise CouldNotLook("%s unreadable: %s" % (CROWNS_JSON, e))
    r = parse(_p(root, GIANTS_XML)) if os.path.isfile(_p(root, GIANTS_XML)) else None
    if r is None:
        fails.append("giants: %s is missing or not XML" % GIANTS_XML)
        return
    defs = _thingdefs(root)
    seen = {}
    for xp, val in _patch_values(r):
        m = re.fullmatch(r'Defs/ThingDef\[defName="([^"]+)"\]', xp)
        li = val.find("li")
        if m is None or li is None or li.get("Class") != EXT:
            continue
        seen[m.group(1)] = li
    for name in GIANTS:
        li = seen.get(name)
        if li is None:
            fails.append("giants: %s has no crown override in %s" % (name, GIANTS_XML))
            continue
        if name not in measured:
            fails.append("giants: %s is not measured in %s" % (name, CROWNS_JSON))
            continue
        for field in ("crownRadiusFactor", "crownHeightFactor"):
            want = round(measured[name][field], 2)
            got = li.findtext(field)
            if got is None or abs(float(got) - want) > 1e-6:
                fails.append("giants: %s %s is %s, measured %s" % (name, field, got, want))
        d = defs.get(name)
        if d is None or d.find("plant") is None:
            fails.append("giants: %s is not a plant ThingDef under src/" % name)
    extra = sorted(set(seen) - set(GIANTS))
    if extra:
        fails.append("giants: %s overrides more than the six giants: %s" % (GIANTS_XML, ", ".join(extra)))
    rows.append("PASS giants: the six giants carry their measured crown factors" if not any(
        f.startswith("giants") for f in fails) else "FAIL giants")


def check_plant_only(root, rows, fails):
    n = 0
    for path in xml_files(root):
        r = parse(path)
        if r is None:
            continue
        if r.tag == "Defs":
            for d in r:
                for el in d.iter("li"):
                    if el.get("Class") == EXT:
                        n += 1
                        if d.tag != "ThingDef":
                            fails.append("plant_only: %s puts the crown extension on a %s" % (_rel(root, path), d.tag))
        elif r.tag == "Patch":
            for xp, val in _patch_values(r):
                for el in val.iter("li"):
                    if el.get("Class") == EXT:
                        n += 1
                        if not xp.startswith("Defs/ThingDef["):
                            fails.append("plant_only: %s aims the crown extension at %s" % (_rel(root, path), xp))
    if n == 0:
        fails.append("plant_only: no RM_TreeCrownExtension found under src/")
    if not any(f.startswith("plant_only") for f in fails):
        rows.append("PASS plant_only: %d crown extensions, each on a ThingDef" % n)


# The bar's number (inv_tree_crowns: "Its shade disc (radius 0.8 x drawn/2)"), written here and never read from the code.
BAR_RADIUS_FACTOR = 0.8


def check_default_crown(root, rows, fails):
    math_src = _read(root, CB + "/Source/RM_SunHeatMath.cs")
    ext_src = _read(root, CB + "/Source/RM_TreeCrownExtension.cs")
    m = re.findall(r"public const float RadiusFactorDefault = ([0-9.]+)f;", math_src)
    if len(m) != 1:
        fails.append("default_crown: RM_SunHeatMath.cs declares RadiusFactorDefault %d times as a float constant, want once"
                     % len(m))
    elif abs(float(m[0]) - BAR_RADIUS_FACTOR) > 1e-6:
        fails.append("default_crown: RadiusFactorDefault is %s, the bar's crown radius factor is %s (every tree but the "
                     "six giants shades a disc of that factor x drawn/2)" % (m[0], BAR_RADIUS_FACTOR))
    if not re.search(r"public float crownRadiusFactor = RM_TreeCrown\.RadiusFactorDefault;", ext_src):
        fails.append("default_crown: RM_TreeCrownExtension.crownRadiusFactor does not start at RM_TreeCrown.RadiusFactorDefault")
    if not re.search(r"return e != null \? e\.crownRadiusFactor : RM_TreeCrown\.RadiusFactorDefault;", ext_src):
        fails.append("default_crown: RadiusFactorOf does not fall back to RM_TreeCrown.RadiusFactorDefault for a tree "
                     "with no extension")
    rows.append("PASS default_crown: an ordinary tree's crown radius factor is the bar's 0.8" if not any(
        f.startswith("default_crown") for f in fails) else "FAIL default_crown")


_CS_TOKEN = re.compile(r'@"(?:""|[^"])*"|"(?:\\.|[^"\\])*"|\'(?:\\.|[^\'\\])*\'|//[^\n]*|/\*[\s\S]*?\*/')


def _strip_comments_cs(src):
    """C# with // and /* */ comments removed, keeping string and char literals intact."""
    return _CS_TOKEN.sub(lambda m: "" if m.group(0).startswith(("//", "/*")) else m.group(0), src)


def _do_window_contents(raw):
    """-> DoWindowContents body with comments stripped (string literals intact), or ''."""
    masked = _CS_TOKEN.sub(lambda m: " " * len(m.group(0)), raw)
    m = re.search(r"\bpublic\s+void\s+DoWindowContents\s*\([^;{}]*\)\s*\{", masked)
    if not m:
        return ""
    depth, k = 0, m.end() - 1
    while k < len(masked):
        if masked[k] == "{":
            depth += 1
        elif masked[k] == "}":
            depth -= 1
            if depth == 0:
                return _strip_comments_cs(raw[m.end() - 1:k + 1])
        k += 1
    return ""


def check_settings(root, rows, fails):
    raw = _read(root, CB + "/Source/RM_CreatureBehaviorsMod.cs")
    src = _strip_comments_cs(raw)
    dw = _do_window_contents(raw)
    group = re.search(r'Group\(list,\s*"Direct Sun",\s*new\[\]\s*\{([^}]*)\}', dw)
    names = group.group(1) if group else ""
    for name, default in SETTINGS.items():
        typ = "float" if default.endswith("f") else "bool"
        if not re.search(r"public static %s %s = %s;" % (typ, name, re.escape(default)), src):
            fails.append("settings: %s does not default to %s" % (name, default))
        scribe_default = default.rstrip("f") + ("f" if typ == "float" else "")
        if not re.search(r'Scribe_Values\.Look\(ref %s, "%s", %s\);' % (name, name, re.escape(scribe_default)), src):
            fails.append("settings: %s is not saved with its default %s" % (name, scribe_default))
        if '"%s"' % name not in names:
            fails.append("settings: %s is not named in the Direct Sun group" % name)
        if typ == "bool":
            if not re.search(r"\blist\.CheckboxLabeled\([^;]*\bref\s+%s\b" % name, dw):
                fails.append("settings: %s has no CheckboxLabeled row in DoWindowContents" % name)
        else:
            if not re.search(r"\b%s\s*=\s*[^;]*\blist\.Slider\(\s*%s\b" % (name, name), dw):
                fails.append("settings: %s has no Slider row in DoWindowContents" % name)
    if re.search(r"canopy\w*biome|biome\w*canopy", src, re.I):
        fails.append("settings: a per-biome canopy switch exists")
    rows.append("PASS settings: the canopy rows match design §4.6" if not any(
        f.startswith("settings") for f in fails) else "FAIL settings")


WIRING = [
    ("RM_MapComponent_ShadeGrid.cs", r"CastCrownOf\(tree, width, height\)", "Recompute casts each tree's crown"),
    ("RM_MapComponent_ShadeGrid.cs",
     r"private void StepSpreadRecompute\(\)[\s\S]*?CastCrownInto\(tree, width, height, workCanopyShade, workCanopyOwner, workCanopyTrees, workRenderedCrowns\);",
     "the periodic sweep casts crowns and their owners into the staging buffers"),
    ("RM_MapComponent_ShadeGrid.cs",
     r"if \(plantRecomputeRequested && now - lastRecomputeTick >= PlantRecomputeMinTicks\)\s*\{\s*Recompute\(\);\s*\}\s*else if \(spreadActive\)",
     "a due plant request publishes immediately, even during a periodic sweep"),
    ("RM_MapComponent_ShadeGrid.cs", r"RM_SunHeatMath\.CastCrown\(canopyShade,", "the crown goes through RM_SunHeatMath.CastCrown"),
    ("RM_MapComponent_ShadeGrid.cs", r"if \(canopyShade\[k\] > castShade\[k\]\)", "the crowns fold into the cast layer"),
    ("RM_MapComponent_ShadeGrid.cs", r"DrawnSize\(drawX, p\.visualSizeRange\.min, p\.visualSizeRange\.max, plant\.Growth\)",
     "the drawn size is growth-aware"),
    ("RM_TreeCrownPatches.cs", r"h\.Patch\(AccessTools\.Method\(typeof\(Plant\),\s*nameof\(Plant\.DeSpawn\)\),\s*"
     r"prefix:\s*new HarmonyMethod\(typeof\(RM_TreeCrownPatches\),\s*nameof\(Prefix_PlantDeSpawn\)\)\)",
     "Plant.DeSpawn is patched with Prefix_PlantDeSpawn"),
    ("RM_TreeCrownPatches.cs", r"RequestPlantRecompute\(\)", "a shade tree's despawn asks for a recompute"),
    ("RM_TreeCrownPatches.cs", r"grid\.ShadeCauseAt\(c\)", "the readout names the cause"),
    ("RM_Gizmo_SunLoad.cs", r"grid\.ShadeCauseAt\(pawn\.Position\)", "the sun-load line names the cause"),
    ("RM_ShadeOverlay.cs", r"grid\.OverlayShade\(i\)", "the overlay reads the grid"),
    ("RM_MapComponent_ShadeGrid.cs", r"return 1f - exposure\[i\];", "the overlay is the exposure ExposureAt reads"),
]

DRAWN = [
    ("RM_MapComponent_ShadeGrid.cs", r"RM_SunHeatMath\.DrawsCrownShadow\([^;]*directional,\s*RM_TreeCrownExtension\.RenderedShadowOf\(tree\.def\), o\)",
     "the grid draws a shadow only with a sun vector, for a flagged species"),
    ("RM_MapComponent_ShadeGrid.cs", r"RM_SunHeatMath\.CrownShadowQuad\(tree\.Position\.x, tree\.Position\.z, r, hc, sunShadowDir\.x, sunShadowDir\.y,\s*cot, MaxCastCells",
     "the drawn shadow uses the footprint the grid casts"),
    ("RM_ShadeOverlay.cs", r"grid\.RenderedCrowns", "the drawer draws the grid's list"),
    ("RM_ShadeOverlay.cs", r"RM_SunHeatMath\.StampCrownShadow\(shadowAlpha,", "overlapping shadows join by max into one layer"),
    ("RM_ShadeOverlay.cs", r"renderedCrownShadows && grid\.RenderedCrownOwnsIndex\(ci\)", "the tint skips a drawn shadow's cells"),
]


def check_drawn_shadow(root, rows, fails):
    flagged = []
    for dirpath, _dirs, files in os.walk(_p(root, "src")):
        for fn in files:
            if not fn.endswith(".xml"):
                continue
            path = os.path.join(dirpath, fn)
            try:
                tree = ET.parse(path)
            except ET.ParseError:
                continue
            parent = {c: p for p in tree.iter() for c in p}
            for li in tree.iter("li"):
                if li.get("Class") != EXT:
                    continue
                rs = li.find("renderedShadow")
                if rs is None or (rs.text or "").strip().lower() != "true":
                    continue
                # The def it sits on: the nearest ancestor's defName child (a def), or its xpath's defName (a patch).
                name, node = None, parent.get(li)
                while node is not None and name is None:
                    if node.find("defName") is not None:
                        name = (node.find("defName").text or "").strip()
                    elif node.find("xpath") is not None:
                        m = re.search(r'defName="([^"]+)"', node.find("xpath").text or "")
                        name = m.group(1) if m else None
                    node = parent.get(node)
                flagged.append(name or os.path.relpath(path, _p(root, "")))
    if flagged != ["RM_Greatbole"]:
        fails.append("drawn_shadow: renderedShadow true sits on %r, want ['RM_Greatbole'] only" % flagged)
    for f, pat, what in DRAWN:
        rel = CB + "/Source/" + f
        if not re.search(pat, _read(root, rel)):
            fails.append("drawn_shadow: %s (%s lacks /%s/)" % (what, f, pat))
    rows.append("PASS drawn_shadow: the greatbole only, %d links" % len(DRAWN) if not any(
        f.startswith("drawn_shadow") for f in fails) else "FAIL drawn_shadow")


def check_wiring(root, rows, fails):
    for f, pat, what in WIRING:
        rel = CB + "/Source/" + f
        if not os.path.isfile(_p(root, rel)):
            fails.append("wiring: %s (%s is missing)" % (what, f))
            continue
        source = re.sub(r"//[^\n]*|/\*.*?\*/", "", _read(root, rel), flags=re.S)
        if not re.search(pat, source):
            fails.append("wiring: %s (%s lacks /%s/)" % (what, f, pat))
    rows.append("PASS wiring: %d links" % len(WIRING) if not any(f.startswith("wiring") for f in fails) else "FAIL wiring")


# The promises of design/specs/2026-11-26-tree-crowns/boundary.md (boundary_check.py: a test of each name).
t_no_biome_carries_a_crown_field = check_no_biome_field
t_the_giants_carry_their_measured_crowns = check_giants
t_an_ordinary_tree_has_the_bar_crown_radius = check_default_crown
t_the_extension_sits_on_plant_thingdefs_only = check_plant_only
t_the_canopy_settings_match_the_design = check_settings
t_the_grid_casts_crowns_and_clears_on_despawn = check_wiring
t_the_greatbole_alone_draws_its_shadow_down_sun = check_drawn_shadow

CHECKS = [("no_biome_field", check_no_biome_field), ("giants", check_giants),
          ("default_crown", check_default_crown), ("plant_only", check_plant_only),
          ("settings", check_settings), ("wiring", check_wiring), ("drawn_shadow", check_drawn_shadow)]


def run(root, only):
    rows, fails = [], []
    for name, fn in CHECKS:
        if only and name not in only:
            continue
        fn(root, rows, fails)
    return rows, fails


def _copy(root, tmp):
    shutil.copytree(_p(root, "src"), _p(tmp, "src"), ignore=shutil.ignore_patterns(
        "*.dll", "*.png", "*.jpg", "*.ogg", "*.wav", "Textures", "Sounds", "bin", "obj", "Assemblies", "*.pdb", "*.psd"))


def _edit(path, old, new):
    with open(path, encoding="utf-8") as f:
        s = f.read()
    if old not in s:
        raise CouldNotLook("planted fault: %r not in %s" % (old[:60], path))
    with open(path, "w", encoding="utf-8") as f:
        f.write(s.replace(old, new, 1))


PLANTS = [
    ("no_biome_field", "src/RimMandrake/Pyrelands/Defs/BiomeDefs/Pyrelands.xml", "<defName>RM_Pyrelands</defName>",
     "<defName>RM_Pyrelands</defName>\n    <canopyShadeFactor>0.5</canopyShadeFactor>"),
    ("giants", GIANTS_XML, "<crownRadiusFactor>0.97</crownRadiusFactor>", "<crownRadiusFactor>0.8</crownRadiusFactor>"),
    ("default_crown", CB + "/Source/RM_SunHeatMath.cs", "public const float RadiusFactorDefault = 0.8f;",
     "public const float RadiusFactorDefault = 0.5f;"),
    # One giant's AddModExtension aimed at a BiomeDef (its Conditional still matches the ThingDef).
    ("plant_only", GIANTS_XML, '<match Class="PatchOperationAddModExtension">\n      <xpath>Defs/ThingDef[defName="RM_Kaddrath"]',
     '<match Class="PatchOperationAddModExtension">\n      <xpath>Defs/BiomeDef[defName="RM_Greentide"]'),
    ("settings", CB + "/Source/RM_CreatureBehaviorsMod.cs", "public static bool canopyGroundTint = true;",
     "public static bool canopyGroundTint = false;"),
    ("settings", CB + "/Source/RM_CreatureBehaviorsMod.cs",
     'Scribe_Values.Look(ref canopyGroundTint, "canopyGroundTint", true);',
     '// Scribe_Values.Look(ref canopyGroundTint, "canopyGroundTint", true);'),
    ("settings", CB + "/Source/RM_CreatureBehaviorsMod.cs",
     "canopyShadeStrength = list.Slider(canopyShadeStrength, 0f, 1f);",
     "// canopyShadeStrength = list.Slider(canopyShadeStrength, 0f, 1f);"),
    ("settings", CB + "/Source/RM_CreatureBehaviorsMod.cs",
     'list.CheckboxLabeled("  Draw the greatbole\'s crown shadow (experiment)", ref renderedCrownShadows,',
     'list.CheckboxLabeled("  Draw the greatbole\'s crown shadow (experiment)", ref canopyGroundTint,'),
    ("wiring", CB + "/Source/RM_MapComponent_ShadeGrid.cs", "CastCrownOf(tree, width, height);", "// crowns not cast"),
    ("wiring", CB + "/Source/RM_TreeCrownPatches.cs",
     'Try("tree despawn clears its shade", () => h.Patch(AccessTools.Method(typeof(Plant), nameof(Plant.DeSpawn)),\n'
     '                prefix: new HarmonyMethod(typeof(RM_TreeCrownPatches), nameof(Prefix_PlantDeSpawn))));',
     '// Try("tree despawn clears its shade", () => h.Patch(AccessTools.Method(typeof(Plant), nameof(Plant.DeSpawn)),\n'
     '            //     prefix: new HarmonyMethod(typeof(RM_TreeCrownPatches), nameof(Prefix_PlantDeSpawn))));'),

    ("wiring", CB + "/Source/RM_MapComponent_ShadeGrid.cs",
     "CastCrownInto(tree, width, height, workCanopyShade, workCanopyOwner, workCanopyTrees, workRenderedCrowns);",
     "// periodic crowns not cast"),
    # The veluthar flagged too (a second species draws), and the tint stacking on the drawn shadow.
    ("drawn_shadow", GIANTS_XML, "<crownRadiusFactor>0.95</crownRadiusFactor>\n          <crownHeightFactor>0.78</crownHeightFactor>",
     "<crownRadiusFactor>0.95</crownRadiusFactor>\n          <crownHeightFactor>0.78</crownHeightFactor>\n          <renderedShadow>true</renderedShadow>"),
    ("drawn_shadow", CB + "/Source/RM_ShadeOverlay.cs", "renderedCrownShadows && grid.RenderedCrownOwnsIndex(ci)", "renderedCrownShadows && false"),
]


def mutate(root, only):
    out = []
    for name, rel, old, new in PLANTS:
        if only and name not in only:
            continue
        tmp = tempfile.mkdtemp(prefix="tc_mut_")
        try:
            _copy(root, tmp)
            _edit(_p(tmp, rel), old, new)
            try:
                _, fails = run(tmp, {name})
            except CouldNotLook as e:
                fails = [name + ": could not look: %s" % e]
            caught = any(f.startswith(name) for f in fails)
            out.append(("CAUGHT" if caught else "NOT CAUGHT", name, rel))
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--only", default="", help="comma list of checks: " + ",".join(n for n, _ in CHECKS))
    ap.add_argument("--no-mutate", action="store_true", help="skip the planted-fault pass")
    ap.add_argument("--root", default=REPO, help=argparse.SUPPRESS)
    a = ap.parse_args(argv)
    # Every promise's test runs by default; --only narrows a run by hand.
    promised = (t_no_biome_carries_a_crown_field, t_the_giants_carry_their_measured_crowns,
                t_an_ordinary_tree_has_the_bar_crown_radius,
                t_the_extension_sits_on_plant_thingdefs_only, t_the_canopy_settings_match_the_design,
                t_the_grid_casts_crowns_and_clears_on_despawn, t_the_greatbole_alone_draws_its_shadow_down_sun)
    assert all(fn in dict(CHECKS).values() for fn in promised)
    only = {x.strip() for x in a.only.split(",") if x.strip()}
    unknown = only - {n for n, _ in CHECKS}
    if unknown:
        print("COULD NOT LOOK: unknown check(s) %s" % ",".join(sorted(unknown)))
        return 2
    try:
        rows, fails = run(a.root, only)
    except CouldNotLook as e:
        print("COULD NOT LOOK: %s" % e)
        return 2
    for r in rows:
        print(r)
    for f in fails:
        print("FAIL " + f)
    if fails:
        print("%d check(s) failed" % len(fails))
        return 1
    if not a.no_mutate:
        try:
            muts = mutate(a.root, only)
        except CouldNotLook as e:
            print("COULD NOT LOOK: %s" % e)
            return 2
        for verdict, name, rel in muts:
            print("%s planted fault: %s (%s)" % (verdict, name, rel))
        if any(v != "CAUGHT" for v, _, _ in muts):
            print("FAIL a planted fault was not caught")
            return 1
    print("ALL PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
