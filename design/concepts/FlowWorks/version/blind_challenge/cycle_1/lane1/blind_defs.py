#!/usr/bin/env python3
"""Blind lane 1, FlowWorks 0.2.0 cycle 1 (judge-1796584913): the bars read from the shipped files (About.xml, the settings
title in source and in the built DLL, the defs, the settings source), written from the bars alone. One JSON row per line.
    python3 blind_defs.py [--mod-root <mod dir>] [--data-cs <path>]   (--data-cs writes Lane1Data.cs for BlindLane1.cs)
Exit 0 = no FAIL row."""
import argparse, glob, hashlib, json, os, re, sys
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, *[".."] * 7))
MOD = os.path.join(REPO, "src/RimMandrake/FlowWorks")
NAME = "FlowWorks: Earth & Water"
rows = []


def row(id, bars, kind, verdict, cases, detail):
    rows.append(dict(id=id, bars=bars, kind=kind, verdict=verdict, cases=cases, detail=detail))


def src_files(mod):
    return [p for p in glob.glob(os.path.join(mod, "Source/**/*.cs"), recursive=True) if "/SelfTest" not in p]


def defs(mod):
    """Every def element across Defs/, with its Name/ParentName, as (tag, elem, file)."""
    out = []
    for p in glob.glob(os.path.join(mod, "Defs/**/*.xml"), recursive=True):
        try:
            root = ET.parse(p).getroot()
        except ET.ParseError:
            continue
        for e in root:
            if isinstance(e.tag, str):
                out.append((e.tag, e, p))
    return out


def resolver(alldefs):
    named = {e.get("Name"): e for _, e, _ in alldefs if e.get("Name")}

    def field(e, path, seen=0):
        v = e.find(path)
        if v is not None:
            return v.text
        par = e.get("ParentName")
        if par and par in named and seen < 20:
            return field(named[par], path, seen + 1)
        return None
    return field


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--mod-root", default=MOD)
    ap.add_argument("--data-cs", default=None)
    a = ap.parse_args()
    mod = a.mod_root

    # ---------------------------------------------------------- mod_named_earth_and_water (the offline bar)
    B = ["mod_named_earth_and_water"]
    about = ET.parse(os.path.join(mod, "About/About.xml")).getroot()
    nm = (about.findtext("name") or "").strip()
    row("L1_NAME_ABOUT", B, "fixed", "PASS" if nm == NAME else "FAIL", 1,
        "About.xml <name> reads %r%s" % (nm, "" if nm == NAME else "; would pass: <name>%s</name>" % NAME))
    mods = []  # (file, class, category literal)
    for p in src_files(mod):
        s = open(p, encoding="utf-8", errors="replace").read()
        for m in re.finditer(r"class\s+(\w+)\s*:\s*(?:Verse\.)?Mod\b", s):
            cat = re.search(r"SettingsCategory\(\)\s*\{[^}]*?return\s+(\"(?:[^\"\\]|\\.)*\"|[^;]+);", s[m.end():], re.S)
            mods.append((os.path.relpath(p, mod), m.group(1), cat.group(1) if cat else None))
    main_mod = [x for x in mods if x[1] == "RimMandrakeFlowWorksMod"]
    cats = [x[2] for x in mods]
    ok = bool(main_mod) and main_mod[0][2] == '"%s"' % NAME
    row("L1_NAME_SETTINGS_TITLE", B, "fixed", "PASS" if ok else "FAIL", len(mods),
        "Mod subclasses and their SettingsCategory: %s%s" % (mods, "" if ok else "; would pass: the main mod's SettingsCategory returns \"%s\"" % NAME))
    dlls = glob.glob(os.path.join(mod, "Assemblies/*.dll"))
    found = {d: (NAME.encode("utf-16-le") in open(d, "rb").read()) for d in dlls}
    okd = any(found.values())
    row("L1_NAME_IN_SHIPPED_DLL", B, "fixed", "PASS" if okd else "FAIL", len(dlls),
        "the title %r as a .NET user string in the shipped assembly: %s" % (NAME, {os.path.basename(k): v for k, v in found.items()}))
    # the shipped DLL was built from these sources: its .srchash lines match the files
    sh = glob.glob(os.path.join(mod, "Assemblies/*.srchash"))
    diff, checked = [], 0
    for f in sh:
        for line in open(f):
            if line.startswith("#") or not line.strip():
                continue
            h, rel = line.strip().split(" ", 1)
            cand = glob.glob(os.path.join(mod, "Source/**/", os.path.basename(rel)), recursive=True)
            p = os.path.join(mod, "Source", rel) if os.path.exists(os.path.join(mod, "Source", rel)) else (cand[0] if len(cand) == 1 else None)
            if not p:
                continue
            checked += 1
            if hashlib.sha256(open(p, "rb").read()).hexdigest() != h:
                diff.append(rel)
    row("L1_NAME_DLL_FROM_SOURCE", B, "fixed", "PASS" if checked and not diff else ("UNSETTLED" if not checked else "FAIL"), checked,
        "srchash of the shipped DLL against the sources: %d files checked, %d differ %s" % (checked, len(diff), diff[:5]))
    others = [c for x, c in zip(mods, cats) if x[1] != "RimMandrakeFlowWorksMod"]
    row("L1_NAME_SECOND_SETTINGS_ENTRY", B, "info", "INFO", len(others),
        "the same assembly adds %d more Mod Settings entr%s: %s. The bar's title stands at the head of the mod's own settings; "
        "a second entry is a design matter (one mod, two settings pages in the list), not this bar." % (len(others), "y" if len(others) == 1 else "ies", others))

    # ---------------------------------------------------------- defs facts for BlindLane1.cs, and works footprints
    alld = defs(mod)
    field = resolver(alld)
    things = {e.findtext("defName"): e for t, e, _ in alld if t == "ThingDef" and e.findtext("defName")}
    terrains = {e.findtext("defName") for t, e, _ in alld if t == "TerrainDef" and e.findtext("defName")}
    pump = things.get("RM_LiquidPump")
    ext_small = pump.find(".//li[@Class='RimMandrake.FlowWorks.LiquidTypes.RM_PumpExtension']") if pump is not None else None
    small_levels = int(ext_small.findtext("levelsPerCycle")) if ext_small is not None and ext_small.findtext("levelsPerCycle") else 1
    rep = things.get("RM_PumpingStation_Repaired")
    ext = rep.find(".//li[@Class='RimMandrake.FlowWorks.LiquidTypes.RM_PumpExtension']") if rep is not None else None
    st_levels = int(ext.findtext("levelsPerCycle")) if ext is not None else 0
    st_lift = float(ext.findtext("liftMetres")) if ext is not None and ext.findtext("liftMetres") else 0.0
    bp = things.get("RM_BuriedPipe"); up = things.get("RM_UniversalPipe")
    bp_work = int(float(field(bp, "statBases/WorkToBuild") or 0)) if bp is not None else 0
    up_work = int(float(field(up, "statBases/WorkToBuild") or 0)) if up is not None else 0
    liquids = sorted({e.findtext("defName") for t, e, _ in alld if (e.findtext("defName") or "").startswith("RM_Liquid_")})
    tex = os.path.exists(os.path.join(mod, "Textures/RimMandrake/FlowWorks/UnderLiquid/RM_HiddenBodySign.png"))
    if a.data_cs:
        with open(a.data_cs, "w") as f:
            f.write("static class Lane1Data {\n")
            f.write(" public const int SmallPumpLevels = %d; public const int StationRefurbLevels = %d; public const float StationRefurbLift = %sf;\n" % (small_levels, st_levels, st_lift))
            f.write(" public const int BuriedPipeWork = %d; public const int SurfacePipeWork = %d;\n" % (bp_work, up_work))
            f.write(" public const bool SwaleIsTerrain = %s; public const bool SwaleIsThing = %s; public const bool StillSignTextureExists = %s;\n" % (
                str("RM_Swale" in terrains).lower(), str("RM_Swale" in things).lower(), str(tex).lower()))
            fsrc = open(os.path.join(mod, "Source/Machinery/Building_RM_Fountain.cs"), encoding="utf-8").read()
            f.write(" public const bool FountainUsesFountainFallback = %s; public const bool FountainLookUsesLookSupplyRatio = %s;\n" % (
                str("RM_LiquidPickerMath.FountainFallback(" in fsrc).lower(), str("RM_FountainLoopMath.LookSupplyRatio(loopState.Frozen" in fsrc).lower()))
            f.write(" public static readonly string[] LiquidDefs = { %s };\n}\n" % ", ".join('"%s"' % x for x in liquids))

    B = ["works_on_approved_footprints"]
    approved = {"RM_PumpingStation": ((3, 3), False), "RM_TarRefinery": ((2, 4), True), "RM_DesalPlant": ((4, 3), True), "RM_DetoxWorks": ((3, 3), False)}
    bad, n, seen = [], 0, []
    for base, ((w, h), rot) in approved.items():
        tiers = sorted(d for d in things if d.startswith(base + "_"))
        if len({t.split("_")[-1] for t in tiers} & {"Wrecked", "Kludged", "Repaired", "Refurbished"}) < 3:
            bad.append("%s: tiers %s" % (base, tiers))
        for d in tiers:
            n += 1
            size = (field(things[d], "size") or "(1,1)").strip("() ")
            sw, shh = (int(x) for x in size.split(","))
            r = (field(things[d], "rotatable") or "true").strip().lower() == "true"
            seen.append("%s %dx%d rot=%s" % (d, sw, shh, r))
            if (sw, shh) != (w, h):
                bad.append("%s is %dx%d, approved %dx%d" % (d, sw, shh, w, h))
            if r != rot:
                bad.append("%s rotatable=%s, approved %s" % (d, r, rot))
    row("L1_WORKS_DEF_FOOTPRINTS", B, "sweep", "PASS" if not bad else "FAIL", n,
        ("every tier of the four works ships its approved footprint and facing rule: " + "; ".join(seen)) if not bad else "; ".join(bad))
    # Refurbished wherever the player reads the grade: "repaired" naming the grade of a works (near works, kludged, wrecked,
    # grade, tier or a works' name), in a def's text, a Keyed string, or a C# literal drawn in a label, tooltip or message
    GRADE = re.compile(r"(?:\b(?:works|kludged|wrecked|grade|tier|station|refinery|plant)\b.{0,40}\brepaired\b|\brepaired\b.{0,40}\b(?:works|kludged|wrecked|grade|tier|station|refinery|plant)\b)", re.I | re.S)
    PLAYER = re.compile(r"CheckboxLabeled|\.Label\(|TooltipHandler|Messages\.Message|LetterStack|Translate|label|Label|description|Inspect")
    hits = []
    for t, e, p in alld:
        for tag in ("label", "description", "labelShort", "jobString", "reportString"):
            for el in e.iter(tag):
                if el.text and GRADE.search(el.text):
                    hits.append("%s %s <%s>: %s" % (os.path.basename(p), e.findtext("defName"), tag, GRADE.search(el.text).group(0)))
    for p in glob.glob(os.path.join(mod, "Languages/**/*.xml"), recursive=True):
        try:
            r = ET.parse(p).getroot()
        except ET.ParseError:
            continue
        for el in r.iter():
            if el.text and GRADE.search(el.text):
                hits.append("%s <%s>: %s" % (os.path.basename(p), el.tag, GRADE.search(el.text).group(0)))
    cs_hits = []
    for p in src_files(mod):
        prev = ""
        for i, line in enumerate(open(p, encoding="utf-8", errors="replace"), 1):
            ctx, prev = prev + line, line  # a tooltip literal often sits on the line after its CheckboxLabeled(
            if line.strip().startswith("//") or line.strip().startswith("///"):
                continue
            for lit in re.findall(r"\"((?:[^\"\\]|\\.)*)\"", line):
                if re.search(r"\brepaired\b", lit, re.I) and not re.match(r"^RM_\w+$", lit):
                    (hits if GRADE.search(lit) and PLAYER.search(ctx) else cs_hits).append("%s:%d %r" % (os.path.relpath(p, mod), i, (GRADE.search(lit) or re.search(r".{0,30}repaired.{0,30}", lit, re.I)).group(0)))
    row("L1_WORKS_REFURBISHED_NAME", B, "sweep", "PASS" if not hits else "FAIL", len(alld),
        ("no def label/description or Keyed string calls a grade Repaired" if not hits else "player text still says Repaired: " + " | ".join(hits[:8]))
        + ("; would pass: each reads Refurbished" if hits else ""))
    # lane 2 (after the fixes): read each remaining literal. Proof readouts (Proof*/…Proof.cs), the kernel's own check word, and
    # defName suffixes ("Repaired" in RM_LiquidWorksRuins' lookup of RM_<Works>_Repaired) are not player text.
    NOT_PLAYER = re.compile(r"Proof\.cs:|WorksFootprintMath\.cs:|RM_LiquidWorksRuins\.cs:\d+ 'Repaired'|RM_LadderParity\.cs:")
    cs_hits = [h for h in cs_hits if not NOT_PLAYER.search(h)]
    row("L1_WORKS_REFURBISHED_CODE_STRINGS", B, "info", "PASS" if not cs_hits else "UNSETTLED", len(cs_hits),
        ("no C# string literal says repaired" if not cs_hits else
         "C# string literals that say 'repaired' (player-facing or not is undecided offline; settle by reading each in lane 2): " + " | ".join(cs_hits[:10])))

    # ---------------------------------------------------------- feature_switches_plain_by_conditions
    B = ["feature_switches_plain_by_conditions"]
    allsrc = {p: open(p, encoding="utf-8", errors="replace").read() for p in src_files(mod)}
    big = "\n".join(allsrc.values())
    new_feats = ["buriedPipeEnabled", "pipeFollowsPitEnabled", "poolIntakeEnabled", "pumpRateEnabled", "liquidPickerEnabled",
                 "networkMonitorEnabled", "tankGaugeEnabled", "fountainEnabled", "fountainMotionEnabled", "canalFilmEnabled",
                 "swaleEnabled", "rainCollectionEnabled"]
    bad = []
    for s in new_feats:
        decl = re.findall(r"public static bool %s\s*=\s*(\w+)" % s, big)
        if decl != ["true"]:
            bad.append("%s declared %s" % (s, decl))
        if not re.search(r"CheckboxLabeled\([^;]*ref\s+(?:\w+\.)*%s\b" % s, big, re.S):
            bad.append("%s has no checkbox" % s)
        if not re.search(r"Scribe_Values\.Look\(\s*ref\s+(?:\w+\.)*%s\b" % s, big):
            bad.append("%s is not saved" % s)
    row("L1_SWITCHES_NEW_FEATURES", B, "sweep", "PASS" if not bad else "FAIL", len(new_feats) * 3,
        ("each new 0.2.0 feature (pipes at pits, buried pipe, intake, pump rate, picker, monitor, gauge, fountain and motion, film, swale, rain) "
         "has a plain on/off, default true, drawn as a checkbox and saved") if not bad else "; ".join(bad))
    labels = re.findall(r"CheckboxLabeled\(\s*(\"(?:[^\"\\]|\\.)*\")", big)
    biome_labels = [l for l in labels if re.search(r"biome", l, re.I)]
    row("L1_SWITCHES_NO_BIOME_LABEL", B, "sweep", "PASS" if not biome_labels else "FAIL", len(labels),
        ("%d checkbox labels, none names a biome" % len(labels)) if not biome_labels else "labels naming a biome: %s; would pass: the switch names its mechanic only" % biome_labels[:6])
    gates = []
    for p, s in allsrc.items():
        rel = os.path.relpath(p, mod)
        if "Sprinkler" in rel or "Vfe" in rel or "VFE" in rel:
            for tok in ("map.Biome", "map?.Biome", "BiomeDef", "InOurBiomes", "BiomeInScope"):
                if tok in s:
                    gates.append("%s: %s" % (rel, tok))
    row("L1_SWITCHES_SPRINKLER_BY_CONDITIONS", B, "sweep", "PASS" if not gates else "FAIL", len(allsrc),
        "sprinkler and VFE adapter source read no biome" if not gates else "sprinkler code reads the biome: %s; would pass: the rule reads the head, its liquid, pump and plant" % gates[:6])
    row("L1_SWITCHES_ALL_OFF_OLD_SAVE", B, "not_kernel", "UNSETTLED", 0,
        "with every switch off an old save loads and runs clean: a load of a real save in the game decides it (Stage 6, sc_every_switch_off). No kernel holds it.")

    # ---------------------------------------------------------- bars whose logic lives in the game (Stage 6)
    for bars, why in [
        (["inv_dig_depth", "canal_reads_as_dug", "inv_looks"], "the dug depths read apart by their wall faces at play zoom, and the dig takes hours: a capture and a job timer in a running colony (Stage 6)"),
        (["walk_moat_season"], "a save, reload and master-switch toggle on the flagship map: the owner's walk on the small list"),
        (["pipe_follows_pit_floor_and_wall"], "the drawn route of a pipe down a wall, along the floor and up, and its re-route after a dig: RM_PipeAtPitMath's layout is the kernel, its drawing and connectivity after a dig are game-side; lane 2 reads the layout's deciders"),
        (["canal_film_crops_drink", "pour_spreads_inspect_tells"], "the film's look by depth, crops drinking and the inspect line: RM_FilmMath/RM_PourSpreadMath carry the arithmetic; the look and the crop drink need a running map (Stage 6)"),
        (["dig_fill_repair_in_one_place"], "the one menu with dig, fill and repair and its preview is UI: a running game decides it (Stage 6)"),
        (["pit_depth_reads_beside_pawn"], "walls, shade and the black edge line beside a pawn: a capture decides it (Stage 6)"),
        (["drawbridge_clean_shores_and_looks"], "the drawbridge on the shore floor with the chosen look: a capture decides it (Stage 6)"),
        (["deployed_reel_hides_feed"], "the feed pipe hidden under the deployed reel in every look: a capture decides it (Stage 6)"),
        (["monitor_opens_network_panel"], "the panel opening at the monitor or any connected part is UI: the model is tested in L1_PANEL_FIXED; the window needs the game (Stage 6)"),
        (["raiders_find_their_own_way"], "raider choices in a raid: raid scenes are paused; the bar is UNRUN until the pause lifts (VERSION.json raid_bar)"),
    ]:
        row("L1_GAME_" + bars[0].upper(), bars, "not_kernel", "UNSETTLED", 0, why)

    for r in rows:
        print(json.dumps(r))
    sys.exit(1 if any(r["verdict"] == "FAIL" for r in rows) else 0)


main()
