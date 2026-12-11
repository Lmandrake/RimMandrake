#!/usr/bin/env python3
"""T_CONDITIONS_NOT_BIOME_OFFLINE (Pyrelands 0.2.0, bar mechanics_switch_plain_no_biome).

The bar (vision.md 0.2.0): "Each mechanic works by its conditions, never by the biome (his cards of 2026-11-21). Mod Settings
holds a plain on/off for each mechanic, default on, with no biome in it."

A static read of the shipped source (C# comments are provenance and are stripped before any read):
  gates     every file of the conversion list's Pyrelands rows code 2 to code 12 (read from conversion_list.md, not typed
            here): no mechanic gate reads a biome defName list or a biome defName compare (Biome.defName == / != "...",
            Array.IndexOf over a biome-name list) or a cross-biome setting; and nowhere in Source do the biome-list symbols
            survive (MapComponent_BurnLine.IsPyrelandsMap, PyrelandsTuning.PyrelandsBiomeDefNames, FireEcologyBiomeGate,
            AppliesToBiome, any crossBiome* name), nor the shell's per-biome Enabled(key) (RM_BiomesSettings, ShellOn)
  settings  RM_PyrelandsSettings has no crossBiome field and no "Enable outside" text is in Source or Languages
  switches  each mechanic of the rows has its own switch: declared `public static bool <s> = true;`, Scribe'd with default
            true, drawn on the screen (CheckboxLabeled ... ref <s>), and read by the mechanic's own file
  data      the biome data rows read the biome's def or its extension: the no-ordinary-rain postfix, the foreign-arrival
            postfixes, the standing burn and the native spawn of the fire plants (the fire's scorch-fruit roll, yesterday's
            fire's sprouts and pods: a plant spawns by itself only in its own biome, owner 2026-12-05) read
            RM_PyrelandsBiomeTraits; the patch that gives RM_Pyrelands its traits
            sets every trait true; the ash field's weather table reads the BiomeDef's own weather list
Every planted fault (in memory, on a copy of the read texts) must go red and the clean copy stay green.

Range: the static text of the shipped source only. Left out: what the game does on a live map (the live scenes own that).
Run: python3 <this file>      exit 0 = PASS, 1 = FAIL
"""
import os
import re
import sys
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
SOURCE = os.path.join(HERE, "Source")
LANG = os.path.join(HERE, "Languages")
CONVERSION = os.path.join(REPO, "design", "specs", "2026-11-21-guiding-principles", "conversion_list.md")
TRAITS_PATCH = os.path.join(HERE, "Patches", "RM_Pyrelands_BiomeTraits.xml")
SETTINGS = "RM_PyrelandsMod.cs"
TRAITS = "RM_PyrelandsBiomeTraits"

# Each kept Pyrelands mechanic of rows code 2-12 -> (its file, its own switch).
# In 0.3.0, wind-carried fire, loose ash dusting/accumulation, fire sense and meal-before-fire-duty moved to Ignition.
SWITCHES = [
    ("ashwallow dive from fire (code 2)", "RM_JobGiver_BurrowOnFire.cs", "burrowOnFireEnabled"),
    ("the burn line (code 3)", "MapComponent_BurnLine.cs", "burnLineEnabled"),
    ("fire ecology: scorch-fruit (code 4)", "FireEcologyHook.cs", "scorchFruitEnabled"),
    ("herd thirst (code 7)", "PyrelandsHerdThirst.cs", "herdThirstEnabled"),
    ("the mod (code 10)", "PyrelandsMechanicsGate.cs", "pyrelandsEnabled"),
    # The rest of the bar's own list (record.json mechanics_switch_plain_no_biome, 0.3.0): "fire clock and Burn, standing burn,
    # scorch-fruit, the three weathers, ambient ash, watered fertility, fresh-burn bonus, animal behaviours, sand shovel, scorched
    # ruins". Blind cycle 1 of 0.3.0: the list above held five of them, so a missing switch for the three weathers stayed green.
    ("fire clock and Burn (bar list)", "PyrelandsFireFront.cs", "fireClockEnabled"),
    ("the three weathers: ash fall, cinderfall, black rain (bar list)", "PyrelandsAshField.cs", "threeSkiesEnabled"),
    ("ambient ash (bar list)", "PyrelandsAshField.cs", "ambientAshEnabled"),
    ("watered fertility (bar list)", "PyrelandsAshField.cs", "ashWaterFertilityEnabled"),
    ("fresh-burn bonus (bar list)", "FireEcologyHook.cs", "freshBurnBonusEnabled"),
    ("fire-hawk ember carrying (animal behaviours)", "JobGiver_RUT_FireHawkCarryEmber.cs", "fireHawkSpreadEnabled"),
    ("furnace-beast thermal circuit (animal behaviours)", "CompFurnaceWarmthAura.cs", "furnaceThermalEnabled"),
    ("ullai herds (animal behaviours)", "RM_PyrelandsGiants.cs", "ullaiEnabled"),
    ("sand shovel (bar list)", "RM_TerrainDig.cs", "sandShovelEnabled"),
    ("scorched ruins (bar list)", "FireEcologyHook.cs", "scorchedRuinsEnabled"),
]
# Files listed in the 2026-11-21 conversion list that were retired in Pyrelands 0.3.0 when their mechanics moved to Ignition.
RETIRED_TO_IGNITION = {
    "PyrelandsAshSand.cs",
    "PyrelandsFireSense.cs",
    "ThinkNode_ConditionalPyrelandsColonist.cs",
}
# Biome data rows: the file and the trait it must read off RM_PyrelandsBiomeTraits.
DATA = [
    ("ordinary rain falls black (code 6, weather data)", "PyrelandsNoOrdinaryRain.cs", "ordinaryRainFallsBlack"),
    ("no foreign arrivals (code 13, roster data)", "PyrelandsForeignArrivals.cs", "onlyOwnAnimalsArrive"),
    ("the standing burn (code 3, standing burn odds)", "MapComponent_BurnLine.cs", "standingBurn"),
    ("scorch-fruit spawns natively (code 4, plant data, owner 2026-12-05)", "FireEcologyHook.cs", "nativeFirePlants"),
    ("yesterday's fire sprouts natively (plant data, owner 2026-12-05)", "PyrelandsFireFront.cs", "nativeFirePlants"),
]
SYMBOLS = re.compile(r"\b(IsPyrelandsMap|PyrelandsBiomeDefNames|FireEcologyBiomeGate|AppliesToBiome|RM_BiomesSettings|ShellOn)\b"
                     r"|crossBiome", re.I)
# A switch label that names a biome: our biome by name, or the word biome itself.
BIOME_WORDS = re.compile(r"\bPyrelands?\b|\bbiomes?\b", re.I)
COMPARES = [
    re.compile(r"Biome\??\.defName\s*[!=]="),
    re.compile(r"[!=]=\s*[\w.?]*Biome\??\.defName"),
    re.compile(r"\.defName\s*[!=]=\s*\"RM_Pyrelands\""),
    re.compile(r"\"RM_Pyrelands\"\s*[!=]="),
    re.compile(r"Array\.IndexOf\([^;]*BiomeDefNames"),
    re.compile(r"NativeBiomeDefName\s*[!=]=|[!=]=\s*NativeBiomeDefName"),
]


def strip_comments(cs):
    cs = re.sub(r"/\*.*?\*/", "", cs, flags=re.S)
    return re.sub(r"//[^\n]*", "", cs)


def row_files(conv_text):
    """The Source files of the Pyrelands section's rows code 2 to code 12."""
    sec = conv_text.split("## Pyrelands\n", 1)[1].split("\n## ", 1)[0]
    files = []
    for line in sec.splitlines():
        m = re.match(r"\|\s*code (\d+)\s*\|(.*?)\|", line)
        if m and 2 <= int(m.group(1)) <= 12:
            for f in re.findall(r"Pyrelands/Source/([\w/]+\.cs)", m.group(2)):
                if f not in files:
                    files.append(f)
    return files


def read_all():
    texts = {}
    for root, _, names in os.walk(SOURCE):
        if os.sep + "obj" in root or os.sep + "bin" in root:
            continue
        for n in names:
            if n.endswith(".cs"):
                p = os.path.join(root, n)
                with open(p, encoding="utf-8-sig") as f:
                    texts[os.path.relpath(p, SOURCE).replace(os.sep, "/")] = f.read()
    lang = {}
    for root, _, names in os.walk(LANG):
        for n in names:
            if n.endswith(".xml"):
                p = os.path.join(root, n)
                with open(p, encoding="utf-8-sig") as f:
                    lang[os.path.relpath(p, LANG)] = f.read()
    patch = open(TRAITS_PATCH, encoding="utf-8-sig").read() if os.path.exists(TRAITS_PATCH) else None
    with open(CONVERSION, encoding="utf-8") as f:
        conv = f.read()
    return {"cs": texts, "lang": lang, "patch": patch, "conv": conv}


def check(d):
    """-> (errors, cases read)."""
    errs, cases = [], 0
    cs = {k: strip_comments(v) for k, v in d["cs"].items()}
    rows = row_files(d["conv"])
    if len(rows) < 9:
        errs.append("conversion list rows code 2-12 name %d Source files, expected the 11 of 2026-11-21" % len(rows))
    for f in rows:
        cases += 1
        if f in RETIRED_TO_IGNITION:
            if f in cs:
                errs.append("gates: retired handoff file %s is still in Source" % f)
            continue
        if f not in cs:
            errs.append("gates: row file %s is not in Source" % f)
            continue
        for rx in COMPARES:
            m = rx.search(cs[f])
            if m:
                errs.append("gates: %s compares a biome defName: %r" % (f, m.group(0)))
    for f, text in sorted(cs.items()):
        if f.startswith("SelfTest/"):
            continue
        cases += 1
        m = SYMBOLS.search(text)
        if m:
            errs.append("gates: %s still reads the biome-list / cross-biome / shell symbol %r" % (f, m.group(0)))
    settings = cs.get(SETTINGS, "")
    raw_settings = d["cs"].get(SETTINGS, "")
    cases += 1
    if re.search(r"crossBiome", raw_settings, re.I):
        errs.append("settings: RM_PyrelandsSettings still names a crossBiome field")
    for f, text in list(d["cs"].items()) + list(d["lang"].items()):
        if "Enable outside" in text:
            errs.append("settings: %s carries 'Enable outside' text" % f)
    for what, f, s in SWITCHES:
        cases += 1
        if not re.search(r"public\s+static\s+bool\s+%s\s*=\s*true\s*;" % s, settings):
            errs.append("switches: %s: %s is not declared default true" % (what, s))
        if not re.search(r"Scribe_Values\.Look\(\s*ref\s+%s\s*,\s*\"%s\"\s*,\s*true\s*\)" % (s, s), settings):
            errs.append("switches: %s: %s is not Scribe'd with default true" % (what, s))
        if not re.search(r"CheckboxLabeled\([^;]*ref\s+%s\b" % s, settings):
            errs.append("switches: %s: %s is not drawn on the settings screen" % (what, s))
        # the bar's words: "No switch names a biome". The label the player reads (the checkbox text and the kit's .Name) of a
        # mechanic's own switch names no biome (blind cycle 1 of 0.2.0: a label "... in the Pyrelands" stayed green before).
        for lab in re.findall(r'CheckboxLabeled\(\s*"([^"]*)"\s*,\s*ref\s+%s\b' % s, settings) + \
                re.findall(r'\.Name\(\s*"%s"\s*,\s*"([^"]*)"\s*\)' % s, settings):
            if BIOME_WORDS.search(lab):
                errs.append("switches: %s: the label %r of %s names a biome" % (what, lab, s))
        if not re.search(r"RM_PyrelandsSettings\.%s\b" % s, cs.get(f, "")):
            errs.append("switches: %s: %s never reads RM_PyrelandsSettings.%s" % (what, f, s))
    for what, f, trait in DATA:
        cases += 1
        # The trait read off the biome: RM_PyrelandsBiomeTraits.StandingBurn(...) (the accessor is the trait's PascalCase name)
        # or RM_PyrelandsBiomeTraits.Of(...).standingBurn.
        if TRAITS not in cs.get(f, ""):
            errs.append("data: %s: %s does not read %s" % (what, f, TRAITS))
        elif not re.search(r"%s\.(?:Of\([^;]*?\)\??\.)?%s\b" % (TRAITS, trait), cs.get(f, ""), re.I):
            errs.append("data: %s: %s does not read trait %s" % (what, f, trait))
    cases += 1
    hook = cs.get("FireEcologyHook.cs", "")
    # The trait may enter the fire tick through the fruit gate only. A second
    # read in the ash branch would turn dusting off on otherwise valid ground.
    fruit_gate = re.compile(r"\bbool\s+\w+\s*=\s*RM_FireEcoKernel\.NativePlantSpawn\("
                            r"\s*RM_PyrelandsSettings\.scorchFruitEnabled\s*,\s*usable\s*&&\s*"
                            r"RM_PyrelandsBiomeTraits\.NativeFirePlants\(\s*map\.Biome\s*\)\s*\)\s*;")
    if re.search(r"\bNativeFirePlants\b|\bnativeFirePlants\b", fruit_gate.sub("", hook, count=1)):
        errs.append("gates: FireEcologyHook.cs reads the native plant trait outside the fruit gate")
    cases += 1
    tdef = next((v for k, v in cs.items() if re.search(r"class\s+%s\s*:\s*DefModExtension" % TRAITS, v)), None)
    if tdef is None:
        errs.append("data: no %s : DefModExtension in Source" % TRAITS)
    if d["patch"] is None:
        errs.append("data: %s is missing" % os.path.relpath(TRAITS_PATCH, REPO))
    else:
        p = re.sub(r"<!--.*?-->", "", d["patch"], flags=re.S)
        if 'defName="RM_Pyrelands"' not in p or TRAITS not in p:
            errs.append("data: the traits patch does not give BiomeDef RM_Pyrelands its %s" % TRAITS)
        for _, _, trait in DATA:
            if not re.search(r"<%s>\s*true\s*</%s>" % (trait, trait), p):
                errs.append("data: the traits patch does not set %s true on RM_Pyrelands" % trait)
        extensions = ET.fromstring(p).findall(
            "./Operation[xpath='Defs/BiomeDef[defName=\"RM_Pyrelands\"]']/value/li"
        )
        if not any(e.get("Class") == "RimMandrake.Pyrelands." + TRAITS
                   and (e.findtext("burnMakesRain") or "").strip() == "true" for e in extensions):
            errs.append("data: the RM_Pyrelands extension does not set burnMakesRain true")
    cases += 1
    if not re.search(r"\.weatherCommonalities|baseWeatherCommonalities", cs.get("PyrelandsAshField.cs", "")):
        errs.append("data: PyrelandsAshField.cs no longer reads the BiomeDef's own weather table")
    return errs, cases


def mutate(d, f, old, new, kind="cs"):
    m = {"cs": dict(d["cs"]), "lang": dict(d["lang"]), "patch": d["patch"], "conv": d["conv"]}
    if kind == "patch":
        if m["patch"] is None or old not in m["patch"]:
            return None
        m["patch"] = m["patch"].replace(old, new, 1)
        return m
    src = m[kind].get(f)
    if src is None or old not in src:
        return None
    m[kind][f] = src.replace(old, new, 1)
    return m


MUTANTS = [
    ("burn stamp requires the native plant trait", "FireEcologyHook.cs",
     "if (RM_FireEcoKernel.BurnStampMay(PyrelandsMechanicsGate.On, RM_PyrelandsSettings.freshBurnBonusEnabled,",
     "if (RM_PyrelandsBiomeTraits.NativeFirePlants(map.Biome) && RM_FireEcoKernel.BurnStampMay(PyrelandsMechanicsGate.On, RM_PyrelandsSettings.freshBurnBonusEnabled,", "cs"),
    ("an IsPyrelandsMap gate put back in RM_JobGiver_BurrowOnFire", "RM_JobGiver_BurrowOnFire.cs",
     "return FireIsNear(pawn, map, ext.detectionRadius);",
     "if (!burnLine.IsPyrelandsMap) return false;\n            return FireIsNear(pawn, map, ext.detectionRadius);", "cs"),
    ("a biome defName compare in herd thirst", "PyrelandsHerdThirst.cs", "RM_PyrelandsSettings.herdThirstEnabled",
     "RM_PyrelandsSettings.herdThirstEnabled && map.Biome.defName == \"RM_Pyrelands\"", "cs"),
    ("a mechanic switch defaulting false (herd thirst)", SETTINGS, "public static bool herdThirstEnabled = true;",
     "public static bool herdThirstEnabled = false;", "cs"),
    ("a mechanic switch Scribe'd default false (burrow on fire)", SETTINGS,
     "Scribe_Values.Look(ref burrowOnFireEnabled, \"burrowOnFireEnabled\", true)",
     "Scribe_Values.Look(ref burrowOnFireEnabled, \"burrowOnFireEnabled\", false)", "cs"),
    ("the herd-thirst switch never read", "PyrelandsHerdThirst.cs", "RM_PyrelandsSettings.herdThirstEnabled", "true", "cs"),
    ("a crossBiome field put back", SETTINGS, "public static bool herdThirstEnabled = true;",
     "public static bool herdThirstEnabled = true;\n        public static bool crossBiomeEnabled = false;", "cs"),
    ("the shell's per-biome Enabled(key) put back", "PyrelandsMechanicsGate.cs", "On => RM_PyrelandsSettings.pyrelandsEnabled;",
     "On => RM_PyrelandsSettings.pyrelandsEnabled && ShellOn();", "cs"),
    ("the no-ordinary-rain postfix back on a biome-name list", "PyrelandsNoOrdinaryRain.cs",
     "RM_PyrelandsBiomeTraits.OrdinaryRainFallsBlack(___map.Biome)",
     "Array.IndexOf(PyrelandsTuning.PyrelandsBiomeDefNames, ___map.Biome.defName) >= 0", "cs"),
    ("a mechanic switch label names the biome (herd thirst)", SETTINGS,
     'list.CheckboxLabeled("Herds reach the water one at a time", ref herdThirstEnabled,',
     'list.CheckboxLabeled("Pyrelands herds reach the water one at a time", ref herdThirstEnabled,', "cs"),
    ("a mechanic switch's kit name names the biome (herd thirst)", SETTINGS,
     '.Name("herdThirstEnabled", "Herds reach the water one at a time")',
     '.Name("herdThirstEnabled", "Pyrelands herds reach the water one at a time")', "cs"),
    ("the traits patch drops the Burn's rain", None, "<burnMakesRain>true</burnMakesRain>", "", "patch"),
    ("the traits patch drops the standing burn", None, "<standingBurn>true</standingBurn>",
     "<standingBurn>false</standingBurn>", "patch"),
    ("the traits patch drops the native fire plants", None, "<nativeFirePlants>true</nativeFirePlants>", "", "patch"),
    ("no switch for the three weathers (blind cycle 1 of 0.3.0)", SETTINGS, "public static bool threeSkiesEnabled = true;",
     "", "cs"),
    ("the three weathers' switch never read", "PyrelandsAshField.cs", "RM_PyrelandsSettings.threeSkiesEnabled", "true", "cs"),
    ("the fire clock's label names the biome", SETTINGS, 'list.CheckboxLabeled("Fire clock (fire fronts,',
     'list.CheckboxLabeled("Fire clock (the biome\'s fire fronts,', "cs"),
    ("the fire's fruit roll no longer reads the biome's plant data", "FireEcologyHook.cs",
     "usable && RM_PyrelandsBiomeTraits.NativeFirePlants(map.Biome)", "usable", "cs"),
]


def main():
    d = read_all()
    errs, cases = check(d)
    for e in errs:
        print("FAIL " + e)
    red = 0
    for what, f, old, new, kind in MUTANTS:
        m = mutate(d, f, old, new, kind)
        if m is None:
            print("FAIL mutant %r: its anchor %r is not in %s (the mutant cannot be planted)" % (what, old[:60], f or kind))
            errs.append("mutant not planted")
            continue
        merrs, _ = check(m)
        if merrs:
            red += 1
        else:
            print("FAIL mutant %r stayed green" % what)
            errs.append("mutant green")
    worst = len(errs)
    print("T_CONDITIONS_NOT_BIOME_OFFLINE: worst %d failure(s), limit 0; %d cases read; %d of %d mutants red"
          % (worst, cases, red, len(MUTANTS)))
    if errs:
        print("FAIL")
        return 1
    print("PASS: every mechanic gate reads its conditions, not the biome; each has its own default-on switch; "
          "biome data reads the biome's traits; %d of %d mutants red, the clean copy green" % (red, len(MUTANTS)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
