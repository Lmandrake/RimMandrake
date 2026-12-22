#!/usr/bin/env python3
"""Offline lint of Webwork (mandrake.rm.webwork): the generic mod lint (lint_mod_defs.py) plus data checks the generic lint cannot see:

  ww-urraveth-layout  the seven-piece skeleton: every Layout def exists, each footprint (XML <size>) sits inside the 15 x 9 site, no two
                      overlap, the body is connected, and every piece is a plain Building that never ticks (scenery and shelter)
  ww-webfall          webfall is there to look at: it changes nobody's aim
  ww-settings         every slider's shipped default lies inside the slider range; the ranges cannot drive the kernel out of domain
                      (relay multiplier above the kernel floor, chance 0..1)
  ww-lance            the traction lance's tether ladder cloth < devilstrand < thrixweave on range / strength / reel and the reverse on snap,
                      the rigging fuel filter equals the fabrics the ladder names, stuff categories, the research that unlocks it (an
                      ordinary bench project), and the extension fields exist on the CreatureBehaviors class
  ww-nest             nest GenStep constants name defs that exist, the relay comp sits on the wall with the ruled 20~30 day range and a mother
                      race that exists, the GenStepDefs order the nest (324) before the skeleton (325) and both are added to the map generator
  ww-economy          the thrixweave neighbours: this mod relabels Hyperweave and no other mod relabels it a second time, and no def outside
                      the known owners adds Hyperweave to a trader's stock
  ww-kernel-pure      the kernel imports no Verse / RimWorld / UnityEngine and is listed in the csproj; an unattached emergent comp is WARNed

    python3 src/RimMandrake/Utils/lint_webwork_defs.py [--quiet] [--mod-dir D] [--plant-check]
"""
import contextlib
import glob
import io
import os
import re
import sys
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import lint_mod_defs  # noqa: E402

REPO = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
SRC = os.path.join(REPO, "src")
DEFAULT_MOD = os.path.join(SRC, "RimMandrake", "Webwork")


def read(p):
    with open(p, encoding="utf-8-sig") as fh:
        return fh.read()


def adjacent(a, b):
    """The kernel's rule: b has a cell inside a expanded by one. Rects are (minX, minZ, maxX, maxZ)."""
    return b[0] <= a[2] + 1 and b[2] >= a[0] - 1 and b[1] <= a[3] + 1 and b[3] >= a[1] - 1


def xml_root(p):
    return ET.fromstring(read(p).encode("utf-8"))


def main(argv):
    quiet = "--quiet" in argv
    mod = argv[argv.index("--mod-dir") + 1] if "--mod-dir" in argv else DEFAULT_MOD
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        rc = lint_mod_defs.run("Webwork", ["--mod-dir", mod])
    gl = buf.getvalue().splitlines()
    if rc == 2:
        print("\n".join(gl))
        return 2
    errs = [l for l in gl if l.startswith("ERROR")]
    warns = [l for l in gl if l.startswith("WARN")]
    E = lambda c, m: errs.append(f"ERROR {c}: {m}")
    W = lambda c, m: warns.append(f"WARN  {c}: {m}")
    src = os.path.join(mod, "Source")
    kernel = read(os.path.join(src, "Kernel", "RM_WebworkKernel.cs"))
    remains = read(os.path.join(src, "RM_UrravethRemains.cs"))
    settings = read(os.path.join(src, "RM_WebworkMod.cs"))
    defs = os.path.join(mod, "Defs")
    n = {"pieces": 0, "sliders": 0, "factors": 0}

    # ---- the skeleton ----
    layout = [(m.group(1), int(m.group(2)), int(m.group(3))) for m in re.finditer(r'\("(RM_Urraveth_\w+)", (\d+), (\d+)\)', remains)]
    sw = re.search(r"SiteWidth = (\d+), SiteHeight = (\d+)", remains)
    root = xml_root(os.path.join(defs, "ThingDefs_Buildings", "RM_Urraveth_Remains.xml"))
    xml = {}
    for td in root.iter("ThingDef"):
        dn = td.findtext("defName")
        if not dn:
            continue
        sz = re.match(r"\((\d+),\s*(\d+)\)", td.findtext("size") or "")
        xml[dn] = (int(sz.group(1)), int(sz.group(2))) if sz else None
        if td.findtext("thingClass") not in (None, "Building") or td.find("comps") is not None or td.find("modExtensions") is not None:
            E("ww-urraveth-layout", f"{dn} is more than a plain Building: the bones are scenery and shelter (the user, 2026-12-22)")
    base = next((td for td in root.iter("ThingDef") if td.get("Name") == "RM_UrravethPieceBase"), None)
    if base is None or base.findtext("thingClass") != "Building" or base.findtext("tickerType") != "Never":
        E("ww-urraveth-layout", "RM_UrravethPieceBase is not a plain Building that never ticks")
    if not layout or not sw:
        print("LINT UNMEASURED: urraveth Layout / site size not parsed from RM_UrravethRemains.cs")
        return 2
    SW, SH = int(sw.group(1)), int(sw.group(2))
    rects, rows = [], []
    for name, x, z in layout:
        size = xml.get(name)
        if size is None:
            E("ww-urraveth-layout", f"Layout names {name} but RM_Urraveth_Remains.xml has no def with a size for it")
            continue
        n["pieces"] += 1
        w, h = size
        if x < 0 or z < 0 or x + w > SW or z + h > SH:
            E("ww-urraveth-layout", f"{name} at ({x},{z}) size {w}x{h} leaves the {SW}x{SH} site")
        rects.append((x, z, x + w - 1, z + h - 1))
        rows.append(name)
    for i in range(len(rects)):
        for j in range(i + 1, len(rects)):
            a, b = rects[i], rects[j]
            if not (b[0] > a[2] or b[2] < a[0] or b[1] > a[3] or b[3] < a[1]):
                E("ww-urraveth-layout", f"{rows[i]}#{i} and {rows[j]}#{j} overlap")
    seen, stack = {0}, [0]
    while stack and rects:
        i = stack.pop()
        for j in range(len(rects)):
            if j not in seen and adjacent(rects[i], rects[j]):
                seen.add(j)
                stack.append(j)
    if rects and len(seen) != len(rects):
        E("ww-urraveth-layout", f"the skeleton is not connected: {len(seen)} of {len(rects)} pieces reachable by adjacency")
    wf = xml_root(os.path.join(defs, "WeatherDefs", "RM_Webfall.xml")).find("WeatherDef")
    if float(wf.findtext("accuracyMultiplier") or 1) != 1:
        E("ww-webfall", "webfall changes shooting accuracy: it is only there to look at (the user, 2026-12-22)")

    # ---- settings ranges ----
    fields = dict((m.group(1), float(m.group(2))) for m in re.finditer(r"public static (?:float|int) (\w+) = ([0-9.]+)f?;", settings))
    sl = {}
    for m in re.finditer(r"(\w+) = (?:Mathf\.RoundToInt\()?list\.Slider\((?:\1, )([0-9.]+)f, ([0-9.]+)f\)", settings):
        sl[m.group(1)] = (float(m.group(2)), float(m.group(3)))
    for nm, (lo, hi) in sl.items():
        n["sliders"] += 1
        if nm in fields and not (lo <= fields[nm] <= hi):
            E("ww-settings", f"{nm} default {fields[nm]} lies outside its slider {lo}..{hi}")
    if not sl:
        print("LINT UNMEASURED: no Mod Settings sliders parsed from RM_WebworkMod.cs")
        return 2
    if "eggRelayIntervalMultiplier" in sl and sl["eggRelayIntervalMultiplier"][0] < 0.01:
        E("ww-settings", "the relay multiplier slider can go below the kernel's 0.01 floor")
    if "urravethSiteChance" in sl and not (sl["urravethSiteChance"][0] >= 0 and sl["urravethSiteChance"][1] <= 1):
        E("ww-settings", "urravethSiteChance slider leaves 0..1")
    ttext = re.search(r"half as likely", settings)
    gate = read(os.path.join(src, "RM_WebworkStartupGate.cs"))
    if not ttext or "commonality = 0.05f" not in gate:
        W("ww-settings", "the thrixweave setting text no longer says 'half as likely' beside the gate's 0.05 commonality")

    # ---- the traction lance ----
    lance = xml_root(os.path.join(defs, "ThingDefs_Buildings", "RM_TractionLance.xml")).find("ThingDef")
    fac = {}
    for li in lance.findall("modExtensions/li/factors/li"):
        fac[li.findtext("stuff")] = tuple(float(li.findtext(k)) for k in ("range", "strength", "reel", "snap"))
    n["factors"] = len(fac)
    ladder = ["Cloth", "DevilstrandCloth", "Hyperweave"]
    if sorted(fac) != sorted(ladder):
        E("ww-lance", f"tether factors name {sorted(fac)}, expected {sorted(ladder)}")
    else:
        for k, nm in ((0, "range"), (1, "strength"), (2, "reel")):
            if not (fac[ladder[0]][k] < fac[ladder[1]][k] < fac[ladder[2]][k]):
                E("ww-lance", f"{nm} is not strictly cloth < devilstrand < thrixweave: {[fac[s][k] for s in ladder]}")
        if not (fac[ladder[0]][3] > fac[ladder[1]][3] > fac[ladder[2]][3]):
            E("ww-lance", f"snap is not strictly cloth > devilstrand > thrixweave: {[fac[s][3] for s in ladder]}")
    fuel = sorted(e.text for e in lance.findall(".//comps/li[@Class='CompProperties_Refuelable']/fuelFilter/thingDefs/li"))
    if fuel != sorted(ladder):
        E("ww-lance", f"the rigging fuel filter {fuel} is not the fabrics the tether ladder names {sorted(ladder)}")
    if [e.text for e in lance.findall("stuffCategories/li")] != ["Fabric"]:
        E("ww-lance", "the lance is no longer stuffed by Fabric alone (the stuff IS the tether)")
    res = [e.text for e in lance.findall("researchPrerequisites/li")]
    rproj = xml_root(os.path.join(defs, "ResearchProjectDefs", "RM_Research_TractionLance.xml")).find("ResearchProjectDef")
    if res != [rproj.findtext("defName")]:
        E("ww-lance", f"researchPrerequisites {res} is not the shipped project {rproj.findtext('defName')}")
    if rproj.find("requiredAnalyzed") is not None or not float(rproj.findtext("baseCost") or 0) > 0:
        E("ww-lance", "the lance's research is not an ordinary bench project (nothing on a Webwork map can be studied for it)")
    cb = os.path.join(SRC, "RimMandrake", "CreatureBehaviors", "Source")
    ext_src = ""
    for p in glob.glob(os.path.join(cb, "**", "*.cs"), recursive=True):
        t = read(p)
        if "class RM_TetherStuffExtension" in t:
            ext_src = t
    if not ext_src:
        print("LINT UNMEASURED: RM_TetherStuffExtension not found in CreatureBehaviors")
        return 2
    for ch in lance.find("modExtensions/li"):
        if ch.tag not in ("factors",) and not re.search(r"public \w+ " + ch.tag + r"\b", ext_src):
            E("ww-lance", f"the lance sets <{ch.tag}> but RM_TetherStuffExtension has no such field")

    # ---- the nest ----
    nestsrc = read(os.path.join(src, "RM_GenStep_WebworkNest.cs"))
    cdef = lambda c: re.search(c + r' = "(\w+)"', nestsrc).group(1)
    nest_xml = xml_root(os.path.join(defs, "ThingDefs_Buildings", "RM_Webwork_Nest.xml"))
    nest_names = {td.findtext("defName") for td in nest_xml.iter("ThingDef")}
    for c in ("NestWallDefName", "EggClutchDefName"):
        if cdef(c) not in nest_names:
            E("ww-nest", f"{c} = {cdef(c)} is not a ThingDef in RM_Webwork_Nest.xml")
    biome_name = cdef("WebworkBiomeDefName")
    if not any(biome_name == b.findtext("defName") for p in glob.glob(os.path.join(defs, "BiomeDefs", "*.xml")) for b in xml_root(p).iter("BiomeDef")):
        E("ww-nest", f"WebworkBiomeDefName {biome_name} is not a BiomeDef of this mod")
    relay = None
    for td in nest_xml.iter("ThingDef"):
        if td.findtext("defName") == cdef("NestWallDefName"):
            relay = td.find(".//comps/li[@Class='RimMandrake.Webwork.RM_CompProperties_EggClutchRelay']")
    if relay is None:
        E("ww-nest", "the nest wall no longer carries RM_CompProperties_EggClutchRelay (no egg economy)")
    else:
        if relay.findtext("relayIntervalDays") != "20~30":
            E("ww-nest", f"relayIntervalDays {relay.findtext('relayIntervalDays')} is not the ruled 20~30")
        mr = relay.findtext("motherRaceDefName")
        races = {td.findtext("defName") for p in glob.glob(os.path.join(defs, "ThingDefs_Races", "*.xml")) for td in xml_root(p).iter("ThingDef")}
        if mr not in races:
            E("ww-nest", f"motherRaceDefName {mr} is not a race this mod defines")
        ec = relay.findtext("eggClutchDefName")
        if ec is not None and ec != cdef("EggClutchDefName"):
            E("ww-nest", f"the relay lays {ec} but the nest gen step places {cdef('EggClutchDefName')}")
    if "20f, 30f" not in read(os.path.join(src, "RM_CompEggClutchRelay.cs")) or "20-30 days" not in settings:
        E("ww-nest", "the relay comp default range or the settings text no longer says 20-30 days")
    steps = {}
    for p in glob.glob(os.path.join(defs, "MapGeneration", "*.xml")):
        for g in xml_root(p).iter("GenStepDef"):
            steps[g.findtext("defName")] = (int(g.findtext("order")), g.find("genStep").get("Class"))
    if steps.get("RM_WebworkNestScatter", (0,))[0] >= steps.get("RM_UrravethRemainsScatter", (0,))[0] > 0:
        E("ww-nest", "the nest does not generate before the skeleton: the skeleton's footprint search could wipe the nest")
    patched = " ".join(read(p) for p in glob.glob(os.path.join(mod, "Patches", "*MapGenPatch.xml")))
    for sname in steps:
        if f"<li>{sname}</li>" not in patched:
            E("ww-nest", f"GenStepDef {sname} is not added to MapCommonBase by any patch (it would never run)")
    nbiome = xml_root(os.path.join(defs, "BiomeDefs", "RM_Webwork_Biome.xml"))
    if not any(b.findtext("workerClass") == "RimMandrake.Webwork.RM_BiomeWorker_Webwork" for b in nbiome.iter("BiomeDef")):
        E("ww-nest", "the Webwork BiomeDef no longer names RM_BiomeWorker_Webwork (it would never generate on a new world)")

    # ---- the thrixweave economy neighbours ----
    rename = read(os.path.join(mod, "Patches", "RM_Thrixweave_Rename.xml"))
    for xp in ("Defs/ThingDef[defName=\"Hyperweave\"]/label", "Defs/ThingDef[defName=\"Hyperweave\"]/description"):
        if xp not in rename:
            E("ww-economy", f"RM_Thrixweave_Rename.xml no longer replaces {xp}")
    # The campaign's "shokkweave" relabel was dropped when mandrake.rut.shokkweaveeconomy was cut (owner, Biome card 5,
    # 2026-10-22): the Webwork's thrixweave rename is the ONLY relabel of Hyperweave. A second one would fight it by
    # load order. Its rare-stock caravans moved to UtinniPatches and stock through a custom generator class, not a
    # <thingDefs> list, so the trader scan below does not see them.
    owners = {"Webwork", "CreatureBehaviors"}
    relabel = re.compile(r'ThingDef\[defName=["\']Hyperweave["\']\]/(label|description)')
    for p in glob.glob(os.path.join(SRC, "*", "*", "**", "*.xml"), recursive=True):
        if os.sep + "Textures" + os.sep in p:
            continue
        parts = os.path.relpath(p, SRC).split(os.sep)
        if parts[1] in owners:
            continue
        try:
            t = read(p)
        except OSError:
            continue
        if "Hyperweave" not in t:
            continue
        if relabel.search(t):
            E("ww-economy", f"{os.path.relpath(p, SRC)} relabels Hyperweave a second time (the Webwork's thrixweave rename is the only one)")
        if re.search(r"stockGenerators|thingDefs|ThingDef\b.*Hyperweave", t) and "TraderKindDef" in t and re.search(r"<thingDefs>.*?Hyperweave", t, flags=re.S):
            E("ww-economy", f"{os.path.relpath(p, SRC)} stocks Hyperweave on a trader outside the sole-source owners")

    # ---- kernel / csproj / emergent comp ----
    if re.search(r"^\s*using\s+(Verse|RimWorld|UnityEngine|HarmonyLib)", kernel, flags=re.M):
        E("ww-kernel-pure", "the kernel imports Verse/RimWorld/UnityEngine/HarmonyLib (the fuzz build would break)")
    proj = read(os.path.join(src, "RM_Webwork.csproj"))
    if 'Compile Include="Kernel\\RM_WebworkKernel.cs"' not in proj:
        E("ww-kernel-pure", "the kernel is not listed in RM_Webwork.csproj (it compiles into nothing, silently)")
    if "SelfTest" in proj:
        E("ww-kernel-pure", "the SelfTest folder is compiled into the mod assembly")
    attached = [p for p in glob.glob(os.path.join(SRC, "*", "*", "Defs", "**", "*.xml"), recursive=True)
                if re.search(r"Class=\"RimMandrake\.Webwork\.RM_CompProperties_EmergentSpawnOnDestroy\"\s*/?>", read(p))]
    if not attached:
        W("ww-kernel-pure", "no def attaches RM_CompProperties_EmergentSpawnOnDestroy: the emergent-spawn settings gate nothing yet (SHOKKWEAVE_SOLE_SOURCE_1)")
    for p in attached:
        for ch in xml_root(p).iter("li"):
            if (ch.get("Class") or "").endswith("RM_CompProperties_EmergentSpawnOnDestroy"):
                sc = float(ch.findtext("spawnChance") or 0.03)
                if not (0 < sc <= 1):
                    E("ww-kernel-pure", f"{os.path.basename(p)} spawnChance {sc} outside (0, 1]")

    if not quiet:
        for l in warns:
            print(l)
    for l in errs:
        print(l)
    print(f"webwork lint (data): {n['pieces']} skeleton pieces, {n['sliders']} slider ranges, "
          f"{n['factors']} tether factors, {len(errs)} ERROR, {len(warns)} WARN")
    return 1 if errs else 0


PLANTS = [
    ("forelegs lie apart from the body", "Source/RM_UrravethRemains.cs", '("RM_Urraveth_LimbPile", 9, 1)', '("RM_Urraveth_LimbPile", 13, 0)'),
    ("piece off the site", "Source/RM_UrravethRemains.cs", '("RM_Urraveth_Skull", 12, 4)', '("RM_Urraveth_Skull", 14, 4)'),
    ("two pieces overlap", "Source/RM_UrravethRemains.cs", '("RM_Urraveth_RibSection", 6, 3)', '("RM_Urraveth_RibSection", 5, 3)'),
    ("the bones tick again", "Defs/ThingDefs_Buildings/RM_Urraveth_Remains.xml", "<tickerType>Never</tickerType>", "<tickerType>Rare</tickerType>"),
    ("webfall spoils aim again", "Defs/WeatherDefs/RM_Webfall.xml", "<windSpeedFactor>", "<accuracyMultiplier>0.85</accuracyMultiplier>\n    <windSpeedFactor>"),
    ("slider default outside its range", "Source/RM_WebworkMod.cs", "siegeMaxDays = list.Slider(siegeMaxDays, 0.5f, 10f)", "siegeMaxDays = list.Slider(siegeMaxDays, 4f, 10f)"),
    ("tether ladder inverted", "Defs/ThingDefs_Buildings/RM_TractionLance.xml", "<strength>1.6</strength>", "<strength>0.5</strength>"),
    ("rigging accepts a fabric the ladder lacks", "Defs/ThingDefs_Buildings/RM_TractionLance.xml", "<li>DevilstrandCloth</li>\n            <li>Hyperweave</li>", "<li>DevilstrandCloth</li>\n            <li>Hyperweave</li>\n            <li>Synthread</li>"),
    ("the lance's research locked behind a study", "Defs/ResearchProjectDefs/RM_Research_TractionLance.xml", "<techLevel>", "<requiredAnalyzed><li>RM_OllathrixEgg</li></requiredAnalyzed>\n    <techLevel>"),
    ("relay range drifts", "Defs/ThingDefs_Buildings/RM_Webwork_Nest.xml", "<relayIntervalDays>20~30</relayIntervalDays>", "<relayIntervalDays>2~3</relayIntervalDays>"),
    ("skeleton generates before the nest", "Defs/MapGeneration/RM_UrravethRemains.xml", "<order>325</order>", "<order>300</order>"),
    ("skeleton step unpatched", "Patches/RM_UrravethRemains_MapGenPatch.xml", "<li>RM_UrravethRemainsScatter</li>", "<li>RM_UrravethRemainsScatterX</li>"),
    ("kernel imports Verse", "Source/Kernel/RM_WebworkKernel.cs", "using System;", "using System;\nusing Verse;"),
    ("kernel missing from csproj", "Source/RM_Webwork.csproj", '<Compile Include="Kernel\\RM_WebworkKernel.cs" />', ""),
]


def _plant_hits(output):
    # The temp copy sits outside src/, so every ../../_Shared csproj include "does not exist": that artefact is not a catch.
    if "Traceback (most recent call last):" in output:
        return []
    shared = "ERROR compile-listed: csproj lists ../../_Shared/"
    return [line for line in output.splitlines()
            if line.startswith("ERROR") and not
            (line.startswith(shared) and line.endswith(" which does not exist"))]


def plant_check():
    import shutil
    import subprocess
    import tempfile
    ignore = shutil.ignore_patterns("__pycache__", "Assemblies", "bin", "obj", "Textures", "art", "Languages", "SelfTest")
    with tempfile.TemporaryDirectory() as td:
        base = os.path.join(td, "Webwork")
        shutil.copytree(DEFAULT_MOD, base, ignore=ignore)
        rb = subprocess.run([sys.executable, os.path.abspath(__file__), "--quiet", "--mod-dir", base], capture_output=True, text=True, timeout=120)
        base_output = rb.stdout + rb.stderr
        base_hits = _plant_hits(base_output)
        if base_hits or rb.returncode not in (0, 1) or "Traceback (most recent call last):" in base_output:
            print("BASELINE TEMP COPY FAILED:", base_hits[0] if base_hits else base_output.strip())
            return 1
    caught = 0
    for name, rel, old, new in PLANTS:
        with tempfile.TemporaryDirectory() as td:
            dst = os.path.join(td, "Webwork")
            shutil.copytree(DEFAULT_MOD, dst, ignore=ignore)
            f = os.path.join(dst, rel)
            with open(f, encoding="utf-8") as fh:
                t = fh.read()
            if old not in t:
                print("PLANT TARGET NOT FOUND:", name)
                continue
            with open(f, "w", encoding="utf-8") as fh:
                fh.write(t.replace(old, new, 1))
            r = subprocess.run([sys.executable, os.path.abspath(__file__), "--quiet", "--mod-dir", dst], capture_output=True, text=True)
            hit = _plant_hits(r.stdout + r.stderr) if r.returncode in (0, 1) else []
            print(("CAUGHT  " if hit else "MISSED  ") + name + ("  " + hit[0] if hit else ""))
            caught += bool(hit)
    print(f"{caught}/{len(PLANTS)} planted defects caught")
    return 0 if caught == len(PLANTS) else 1


if __name__ == "__main__":
    if "--plant-check" in sys.argv:
        sys.exit(plant_check())
    sys.exit(main(sys.argv[1:]))
