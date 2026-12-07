#!/usr/bin/env python3
"""FlowWorks 0.2.0 blind challenge cycle 2, lane 1, the Python half (judge-1796608921).
    python3 BlindLane1.py [--mod-root <dir>]
Static reads of what the player sees named and switched: About.xml, every Mod subclass's settings title, the committed
assembly's string heap, the shipped switches' defaults and labels, and the pump defs that the C# half's numbers come from.
One JSON row per line on stdout."""
import argparse, glob, json, os, re, sys
import xml.etree.ElementTree as ET

NAME = "FlowWorks: Earth & Water"
BIOME_WORDS = ["biome", "desert", "tundra", "jungle", "swamp", "pyrelands", "stillsand", "arid", "boreal",
               "temperate forest", "ice sheet", "sea ice", "cracked", "ashkarr"]


def row(id, bars, kind, ok, cases, detail):
    v = "INFO" if ok is None else ("PASS" if ok else "FAIL")
    print(json.dumps({"id": id, "bars": bars, "kind": kind, "verdict": v, "cases": cases, "detail": detail}))


def main():
    ap = argparse.ArgumentParser()
    here = os.path.dirname(os.path.abspath(__file__))
    repo = os.path.abspath(os.path.join(here, *[".."] * 7))
    ap.add_argument("--mod-root", default=os.path.join(repo, "src/RimMandrake/FlowWorks"))
    a = ap.parse_args()
    mod = a.mod_root
    bar = ["mod_named_earth_and_water"]

    # N_ABOUT_NAME: the mod list shows About.xml <name>.
    name = ET.parse(os.path.join(mod, "About/About.xml")).getroot().findtext("name")
    row("N_ABOUT_NAME", bar, "fixed", name == NAME, 1, "About.xml name %r" % name)

    # N_SETTINGS_HEAD: the main Mod subclass (the one whose window holds the FlowWorks switches) titles its settings NAME.
    src = os.path.join(mod, "Source")
    titles = {}
    for p in glob.glob(os.path.join(src, "**/*.cs"), recursive=True):
        if "/SelfTest" in p:
            continue
        t = open(p, encoding="utf-8", errors="replace").read()
        for m in re.finditer(r"class\s+(\w+)\s*:\s*Mod\b(.*?)(?=\n\s*(?:public\s+)?(?:sealed\s+)?class\s|\Z)", t, re.S):
            body = m.group(2)
            sc = re.search(r"SettingsCategory\(\)\s*\{(?:\s*//[^\n]*)*\s*return\s+\"([^\"]*)\"", body)
            titles[m.group(1)] = (os.path.relpath(p, mod), sc.group(1) if sc else None)
    main_mod = titles.get("RimMandrakeFlowWorksMod")
    row("N_SETTINGS_HEAD", bar, "fixed", bool(main_mod) and main_mod[1] == NAME, len(titles),
        "Mod subclasses and their settings titles: %s" % json.dumps(titles))
    others = {k: v for k, v in titles.items() if k != "RimMandrakeFlowWorksMod"}
    row("N_OTHER_SETTINGS_ENTRIES", bar, "info", None, len(others),
        "other Mod subclasses in the assembly each make one more Mod Settings entry: %s" % json.dumps(others))

    # N_DLL_CARRIES_NAME: the committed assembly (what deploys) holds the title in its user-string heap (UTF-16LE).
    dll = os.path.join(mod, "Assemblies/RimMandrakeFlowWorks.dll")
    blob = open(dll, "rb").read() if os.path.exists(dll) else b""
    row("N_DLL_CARRIES_NAME", bar, "fixed", NAME.encode("utf-16-le") in blob, 1,
        "%s: %d bytes, title %s" % (os.path.relpath(dll, mod), len(blob), "present" if NAME.encode("utf-16-le") in blob else "absent"))

    # S_SWITCHES_DEFAULT_ON: each 0.2.0 major feature has a plain switch, default on.
    sw = {"pipeFollowsPitEnabled": "Machinery/RM_MachinerySettings.cs", "buriedPipeEnabled": "Machinery/RM_MachinerySettings.cs",
          "poolIntakeEnabled": "Machinery/RM_MachinerySettings.cs", "tankGaugeEnabled": "Machinery/RM_MachinerySettings.cs",
          "liquidPickerEnabled": "Machinery/RM_MachinerySettings.cs", "networkMonitorEnabled": "Machinery/RM_MachinerySettings.cs",
          "fountainEnabled": "Machinery/RM_MachinerySettings.cs", "fountainMotionEnabled": "Machinery/RM_MachinerySettings.cs",
          "canalFilmEnabled": "Sheet/RM_SheetSettings.cs", "rainCollectionEnabled": "Sheet/RM_SheetSettings.cs",
          "swaleEnabled": "RimMandrakeFlowWorksMod.cs"}
    bad = []
    for k, f in sw.items():
        t = open(os.path.join(src, f), encoding="utf-8").read()
        if not re.search(r"public static bool %s\s*=\s*true\s*;" % k, t):
            bad.append("%s not default true in %s" % (k, f))
        if not re.search(r"Scribe_Values\.Look\(ref %s,\s*\"\w+\",\s*true\)" % k, t):
            bad.append("%s not saved with default true" % k)
        if not re.search(r"Checkbox\w*\([^;]*ref %s\b" % k, t, re.S):
            bad.append("%s has no checkbox in %s" % (k, f))
    row("S_SWITCHES_DEFAULT_ON", ["feature_switches_plain_by_conditions"], "sweep", not bad, len(sw),
        "; ".join(bad) or "11 switches of the 0.2.0 features: default true, saved with default true, each a checkbox")

    # S_NO_BIOME_IN_LABELS: no checkbox label names a biome.
    hits = []
    n = 0
    for p in glob.glob(os.path.join(src, "**/*.cs"), recursive=True):
        if "/SelfTest" in p:
            continue
        t = open(p, encoding="utf-8", errors="replace").read()
        for m in re.finditer(r"CheckboxLabeled\(\s*\"([^\"]*)\"", t):
            n += 1
            lab = m.group(1).lower()
            for w in BIOME_WORDS:
                if w in lab or ("Scald" in m.group(1)):
                    hits.append("%s: %r" % (os.path.relpath(p, mod), m.group(1)))
    row("S_NO_BIOME_IN_LABELS", ["feature_switches_plain_by_conditions"], "sweep", not hits, n,
        "; ".join(hits) or "%d checkbox labels, none names a biome" % n)

    # B_DEF_VALUES: the numbers the C# half takes for the pumps.
    vals = {}
    for p in glob.glob(os.path.join(mod, "Defs/**/*.xml"), recursive=True):
        try:
            root = ET.parse(p).getroot()
        except ET.ParseError:
            continue
        for td in root.iter("ThingDef"):
            dn = td.findtext("defName")
            for ext in td.iter("li"):
                if (ext.get("Class") or "").endswith("RM_PumpExtension"):
                    vals[dn] = (ext.findtext("levelsPerCycle"), ext.findtext("liftMetres"))
    ok = vals.get("RM_PumpingStation_Repaired") == ("16", "20") and vals.get("RM_LiquidPump") in (None, ("1", None), (None, None))
    row("B_DEF_VALUES", ["bigger_pump_serves_more"], "fixed", ok, len(vals),
        "RM_PumpExtension per def (levelsPerCycle, liftMetres; None = class default 1 / 8 m): %s" % json.dumps(vals))
    ref = [d for d in vals if "Repaired" in d or "Refurb" in d]
    row("B_REFURBISHED_IS_BIGGER", ["bigger_pump_serves_more"], "fixed",
        bool(ref) and all(int(vals[d][0] or 1) > 1 and float(vals[d][1] or 8) > 8 for d in ref), len(ref),
        "refurbished station(s) %s rate and lift above the small pump's 1 / 8 m" % ref)


main()
