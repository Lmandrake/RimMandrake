#!/usr/bin/env python3
"""Blind lane 1 settings/defs rows (GimmeSomeSlack 0.4.0, cycle 1, judge-1796606538): the shipped switch defaults the bars
name, read from AerialSettings.cs (field initializer AND the Scribe default, which a fresh install and an old save use), the
labels the bars quote, and the conductivity patch. One JSON row per line on stdout."""
import argparse, json, os, re

ap = argparse.ArgumentParser()
ap.add_argument("--mod-root", required=True)
a = ap.parse_args()
src = open(os.path.join(a.mod_root, "Source/Aerial/AerialSettings.cs"), encoding="utf-8").read()


def row(id, bars, kind, verdict, cases, detail):
    print(json.dumps(dict(id=id, bars=bars, kind=kind, verdict=verdict, cases=cases, detail=detail)))


def field(name):
    m = re.search(r"public static bool " + name + r"\s*=\s*(true|false)\s*;", src)
    return m.group(1) if m else None


def scribe(name):
    m = re.search(r'Scribe_Values\.Look\(ref ' + name + r',\s*"' + name + r'",\s*(true|false)\)', src)
    return m.group(1) if m else None


def label(name):
    m = re.search(r'CheckboxLabeled\("([^"]+)",\s*ref ' + name + r'\b', src)
    return m.group(1) if m else None


SW = [("wireWorkIsJob", "new_switches_plain_default_on", "colonist job"),
      ("shockFloorsEnabled", "new_switches_plain_default_on", "shock floor"),
      ("electrifiedLiquidEnabled", "new_switches_plain_default_on", "liquid"),
      ("warnSnapAtLaunch", "launch_warning_switch_off", "warn before wires snap at launch")]
for name, bar, words in SW:
    f, s, l = field(name), scribe(name), label(name)
    ok = f == "true" and s == "true" and l is not None and words in l.lower()
    row("L1_SETTING_" + name.upper(), [bar], "fixed", "PASS" if ok else "FAIL", 3,
        "%s: field default %s, saved default %s, label %r (want true, true, a label naming '%s')" % (name, f, s, l, words))

# the warning switch sits under the overhead-lines block (the bar: 'under Overhead lines'): its checkbox comes after the master
# switch and before the sway block, like keepWiresOnGravship
i_master, i_warn, i_sway = src.find('"Aerial power lines (master switch)"'), src.find('CheckboxLabeled("Warn before wires snap at launch", ref warnSnapAtLaunch'), src.find('"Wire sway in the wind"')
row("L1_SETTING_WARN_PLACE", ["launch_warning_switch_off"], "fixed", "PASS" if 0 <= i_master < i_warn < i_sway else "FAIL", 1,
    "warnSnapAtLaunch drawn at offset %d, between the overhead-lines master (%d) and the sway block (%d)" % (i_warn, i_master, i_sway))

# switches have no biome in them (plain on/off): no Biome reference near their declarations or checkboxes
biome_hits = [n for n, _, _ in SW[:3] if re.search(n + r"[^\n]{0,200}[Bb]iome", src)]
row("L1_SETTING_NO_BIOME_GATE", ["new_switches_plain_default_on"], "fixed", "PASS" if not biome_hits else "FAIL", 3,
    "no biome named beside the three new switches" if not biome_hits else "biome named beside %s" % biome_hits)

p = os.path.join(a.mod_root, "Patches/RM_VanillaSeaConductivity.xml")
txt = open(p, encoding="utf-8").read() if os.path.exists(p) else ""
sea = "WaterOceanShallow" in txt and "WaterOceanDeep" in txt and "<conductivity>Strong</conductivity>" in txt
row("L1_DEFS_SEA_CONDUCTS_STRONG", ["liquid_conducts_by_its_nature"], "fixed", "PASS" if sea else "FAIL", 1,
    "Patches/RM_VanillaSeaConductivity.xml gives both vanilla ocean waters Strong (fresh water takes the contract default Water): %s. "
    "Whether Strong reaches farther than Water, and None not at all, is game-side (not_kernel row)" % sea)
