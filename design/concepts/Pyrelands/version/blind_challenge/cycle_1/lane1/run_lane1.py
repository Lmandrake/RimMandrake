#!/usr/bin/env python3
"""Run blind lane 1 (Pyrelands 0.2.0, cycle 1) against the shipped kernels, or a substitute for one kernel file.

    python3 run_lane1.py [--kernel <path to a substitute for one of Source/Kernel/*.cs or Source/FurnaceWarmthMath.cs>]
                         [--src <Pyrelands dir>] [--out <rows.jsonl>]

C# rows (BlindLane1.cs) compile against every Verse-free kernel file (Source/Kernel/*.cs, Source/FurnaceWarmthMath.cs); --kernel
replaces the file of the same name. Shipped settings defaults, slider ends and tuning constants reach the test as PY_* variables
read from RM_PyrelandsMod.cs, PyrelandsTuning.cs and the defs by regex (WSLENV carries them to dotnet.exe). Python rows read the
settings file, the defs and the source for the offline bars (settings, switches, cut features, text, art). One not_kernel row per
bar whose experience is game-side. Stage: /mnt/d/ClaudeWork/rimmandrake/scratch/pyrelands_blind_c1_lane1/ (dotnet.exe cannot build
from a WSL path; WINBUILD_ROOT-style override: PYRE_LANE1_STAGE).
Exit 0 = no FAIL row; 1 = a FAIL row; 2 = build or run failure (no rows written)."""
import argparse, glob, json, os, re, shutil, struct, subprocess, sys, zlib
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, *[".."] * 7))
MOD = os.path.join(REPO, "src/RimMandrake/Pyrelands")
CONCEPT = os.path.join(REPO, "design/concepts/Pyrelands")
STAGE = os.environ.get("PYRE_LANE1_STAGE", "/mnt/d/ClaudeWork/rimmandrake/scratch/pyrelands_blind_c1_lane1")
CSPROJ = """<Project Sdk="Microsoft.NET.Sdk"><PropertyGroup><OutputType>Exe</OutputType><TargetFramework>net8.0</TargetFramework>
<LangVersion>latest</LangVersion><Nullable>disable</Nullable><ImplicitUsings>disable</ImplicitUsings><NoWarn>CS0162;CS0168;CS0219;CS8321</NoWarn></PropertyGroup></Project>"""
OFFLINE = ["ash_fertility_probe", "biome_text_says_engineered", "inv_firebreak_firefoam", "inv_lightning_breaker", "inv_settings_gate",
           "inv_art_and_text", "mechanics_switch_plain_no_biome", "crestfeather_has_its_own_look"]
FIELD_RX = re.compile(r"public static (bool|float|int) (\w+) = ([^;]+);")
CONST_RX = re.compile(r"public const (?:float|int|double) (\w+) = ([^;]+);")


def row(rows, id_, bars, kind, verdict, cases, detail):
    rows.append({"id": id_, "bars": bars, "kind": kind, "verdict": verdict, "cases": cases, "detail": detail})


def strip_comments(t):
    t = re.sub(r"/\*.*?\*/", "", t, flags=re.S)
    return re.sub(r"//[^\n]*", "", t)


def num(expr, consts):
    e = expr.strip().rstrip("fFdD")
    if re.fullmatch(r"-?\d+(\.\d+)?", e):
        return float(e)
    m = re.fullmatch(r"(\w+(?:\.\w+)?)\s*\*\s*([\d.]+)f?", expr.strip())
    if m and m.group(1).split(".")[-1] in consts:
        return consts[m.group(1).split(".")[-1]] * float(m.group(2))
    k = e.split(".")[-1]
    if k in consts:
        return consts[k]
    if e in ("true", "false"):
        return e
    return None


def settings(src):
    text = open(os.path.join(src, "Source/RM_PyrelandsMod.cs"), encoding="utf-8").read()
    code = strip_comments(text)
    cls = code[code.index("class RM_PyrelandsSettings"):code.index("public override void ExposeData()")]
    consts = {n: num(v, {}) for n, v in CONST_RX.findall(cls)}
    for f in ("Source/PyrelandsTuning.cs", "Source/Kernel/RM_BurnKernel.cs", "Source/Kernel/RM_FireEcoKernel.cs", "Source/RM_PyrelandsDensityEnforcer.cs"):
        p = os.path.join(src, f)
        if os.path.exists(p):
            for n, v in CONST_RX.findall(strip_comments(open(p, encoding="utf-8").read())):
                consts.setdefault(n, num(v, consts))
    fields = {n: (t, v.strip()) for t, n, v in FIELD_RX.findall(cls)}
    sliders = {}
    for m in re.finditer(r"(\w+)\s*=\s*(?:\(int\)|Mathf\.RoundToInt\()?\s*list\.Slider\(\s*(\w+)\s*,\s*([^,]+),\s*([^)]+)\)", code):
        sliders[m.group(2)] = (num(m.group(3), consts), num(m.group(4), consts))
    return text, code, fields, consts, sliders


def py_env(src):
    text, code, fields, consts, sliders = settings(src)
    env = {}
    for n, (t, v) in fields.items():
        x = num(v, consts)
        if isinstance(x, float):
            env["PY_" + n] = repr(x)
    for n, (lo, hi) in sliders.items():
        if isinstance(lo, float) and isinstance(hi, float):
            env["PY_%s_min" % n], env["PY_%s_max" % n] = repr(lo), repr(hi)
    for k in ("FurnaceWarmthMaxC", "FurnaceAuraRadius", "FurnaceRoomFloorC", "FurnaceRoomAboveOutdoorC", "FurnaceChargeAmbientC",
              "FurnaceChargeAmbientSpanC", "FurnaceChargePerCheckAtFullHeat", "FurnaceBleedAmbientC", "FurnaceBleedAmbientSpanC",
              "FurnaceBleedPerCheckAtFullCold", "FurnaceChargePerCheckNearFire", "FireHawkScanRadius", "FertilityCap"):
        if isinstance(consts.get(k), float):
            env["PY_" + k] = repr(consts[k])
    af = strip_comments(open(os.path.join(src, "Source/PyrelandsAshField.cs"), encoding="utf-8").read())
    m = re.search(r"FertilityCap\s*=\s*([\d.]+)f", af)
    if m:
        env["PY_FertilityCap"] = m.group(1)
    # the plants' own witherTicks (defs) and the trophy chance (the race's extension)
    wt = set(re.findall(r"<witherTicks>(\d+)</witherTicks>", "".join(open(p, encoding="utf-8").read() for p in glob.glob(os.path.join(src, "Defs/**/*.xml"), recursive=True))))
    cw = re.search(r"public int witherTicks = (\d+);", open(os.path.join(src, "Source/CompWithersUnderRoof.cs"), encoding="utf-8").read())
    wts = sorted(wt | ({cw.group(1)} if cw else set()))
    if len(wts) == 1:
        env["PY_witherTicks"] = wts[0]
    fauna = open(os.path.join(src, "Defs/ThingDefs_Races/RM_PyrelandsFauna.xml"), encoding="utf-8").read()
    m = re.search(r"RM_ButcherTrophyExtension\">\s*<thingDef>RM_PristineFirehawkCrestfeather</thingDef>\s*<chance>([\d.]+)</chance>", fauna)
    if m:
        env["PY_TrophyChance"] = m.group(1)
    return env, wts


def defs(src):
    out = []
    for p in sorted(glob.glob(os.path.join(src, "Defs/**/*.xml"), recursive=True)):
        try:
            root = ET.parse(p).getroot()
        except ET.ParseError as e:
            out.append((p, None, str(e)))
            continue
        for d in root:
            out.append((p, d, None))
    return out


def png_info(path):
    b = open(path, "rb").read()
    if b[:8] != b"\x89PNG\r\n\x1a\n":
        return None
    w, h, depth, ctype = struct.unpack(">IIBB", b[16:26])
    return w, h, depth, ctype


def py_rows(src, rows, wts):
    text, code, fields, consts, sliders = settings(src)
    all_defs = defs(src)
    parse_errs = [os.path.relpath(p, REPO) + ": " + e for p, d, e in all_defs if e]

    # ── inv_settings_gate: one record per setting ──
    exp = code[code.index("public override void ExposeData()"):]
    exp = exp[:exp.index("}") + 1]
    scribes = re.findall(r'Scribe_Values\.Look\(ref (\w+), "(\w+)", ([^)]+)\);', exp)
    by_field = {}
    for f, key, dv in scribes:
        by_field.setdefault(f, []).append((key, dv))
    bad, notes = [], []
    for n, (t, v) in fields.items():
        s = by_field.get(n, [])
        if len(s) != 1:
            bad.append("%s scribed %d times" % (n, len(s)))
            continue
        key, dv = s[0]
        if key != n:
            notes.append("%s saved as '%s'" % (n, key))
        a, b = num(v, consts), num(dv, consts)
        if a is None or b is None or a != b:
            bad.append("%s: initializer %s, Scribe default %s" % (n, v, dv))
    extra = sorted(set(by_field) - set(fields))
    if extra:
        bad.append("scribed with no field: " + ",".join(extra))
    row(rows, "L1_FIXED_SETTINGS_SCRIBE_DEFAULTS", ["inv_settings_gate"], "fixed", "FAIL" if bad else "PASS", len(fields),
        "; ".join(bad) if bad else "%d settings: each saved once, its Scribe default equal to its initializer (a fresh install and a missing key both give the shipped value)%s" % (
            len(fields), ("; renamed keys: " + "; ".join(notes)) if notes else ""))

    # sliders hold the shipped default
    bad = []
    for n, (lo, hi) in sliders.items():
        v = num(fields.get(n, ("", "None"))[1], consts)
        if not isinstance(lo, float) or not isinstance(hi, float):
            bad.append("%s: slider end not read (%r..%r)" % (n, lo, hi))
        elif not isinstance(v, float):
            bad.append("%s: slider for no numeric field" % n)
        elif not (lo <= v <= hi):
            bad.append("%s: default %g outside its slider %g..%g" % (n, v, lo, hi))
    numeric = [n for n, (t, _) in fields.items() if t in ("float", "int")]
    noslider = [n for n in numeric if n not in sliders]
    row(rows, "L1_SWEEP_SLIDERS_HOLD_DEFAULTS", ["inv_settings_gate"], "sweep", "FAIL" if bad else "PASS", len(sliders),
        "; ".join(bad) if bad else "%d sliders, each range holding the shipped default%s" % (len(sliders), ("; numeric settings with no slider: " + ",".join(noslider)) if noslider else ""))

    # every setting is declared under a master or as independent, and the names are real
    decl = code[code.index("new RimMandrake.Shared.SettingDependencies()"):]
    decl = decl[:decl.index(";")]
    declared = set()
    bad = []
    for m in re.finditer(r"\.(Declare|Independent)\(([^)]*)\)", decl):
        names = re.findall(r'"(\w+)"', m.group(2))
        for x in names:
            if x not in fields:
                bad.append("%s names '%s', no such setting" % (m.group(1), x))
            declared.add(x)
    masters = {}
    for m in re.finditer(r"\.Declare\(\"(\w+)\",([^)]*)\)", decl):
        for x in re.findall(r'"(\w+)"', m.group(2)):
            masters.setdefault(x, []).append(m.group(1))
    undeclared = sorted(set(fields) - declared)
    if undeclared:
        bad.append("in no master and not independent: " + ",".join(undeclared))
    row(rows, "L1_FIXED_SETTINGS_MASTERS_COVER", ["inv_settings_gate"], "fixed", "FAIL" if bad else "PASS", len(fields),
        "; ".join(bad) if bad else "every one of %d settings is a master, a dependent of one, or declared independent; every declared name is a real setting" % len(fields))

    # every setting is read by its mechanic outside the settings file; a switch under the master sits where the gate is read
    srcs = {p: strip_comments(open(p, encoding="utf-8").read()) for p in glob.glob(os.path.join(src, "Source/**/*.cs"), recursive=True)
            if "/SelfTest/" not in p and not p.endswith("RM_PyrelandsMod.cs")}
    unread, ungated = [], []
    for n in fields:
        readers = [p for p, t in srcs.items() if re.search(r"RM_PyrelandsSettings\.%s\b" % n, t)]
        if not readers:
            unread.append(n)
            continue
        if "pyrelandsEnabled" in masters.get(n, []) and n != "pyrelandsEnabled":
            if not any(("PyrelandsMechanicsGate.On" in srcs[p] or "pyrelandsEnabled" in srcs[p] or "Gate" in srcs[p]) for p in readers):
                ungated.append("%s (%s)" % (n, ",".join(os.path.basename(p) for p in readers)))
    bad = (["read nowhere outside the settings file: " + ",".join(unread)] if unread else []) + (["under the master but no reader file consults the gate: " + "; ".join(ungated)] if ungated else [])
    row(rows, "L1_FIXED_SETTINGS_READ_BY_MECHANIC", ["inv_settings_gate", "mechanics_switch_plain_no_biome"], "fixed", "FAIL" if bad else "PASS", len(fields),
        "; ".join(bad) if bad else "every setting is read outside the settings file, and every switch under 'Mod enabled' is read in a file that consults the gate (a static read: the in-game stop is the scenes')")

    # world placement ships off and labelled unsupported; a toggle that acts on new maps says so
    bad = []
    if fields.get("biomeGenerationEnabled", ("", ""))[1] != "false":
        bad.append("biomeGenerationEnabled ships " + fields.get("biomeGenerationEnabled", ("", "missing"))[1])
    m = re.search(r'CheckboxLabeled\("([^"]*)",\s*ref biomeGenerationEnabled', code)
    if not m or "unsupported" not in m.group(1).lower():
        bad.append("its label does not say unsupported: %r" % (m.group(1) if m else None))
    for g in ("Biome placement", "Scorched ruins"):
        gm = re.search(r'Group\(list, "%s[^"]*", RimMandrake\.Shared\.SettingScope\.(\w+)' % g, code)
        if not gm or gm.group(1) != "NewMapsOnly":
            bad.append("the %s section is not tagged new-maps-only" % g)
    row(rows, "L1_FIXED_WORLD_SWITCH_OFF_UNSUPPORTED", ["inv_settings_gate"], "fixed", "FAIL" if bad else "PASS", 4,
        "; ".join(bad) if bad else "the new-world placement switch ships off with 'unsupported' in its label; biome placement and scorched ruins are tagged as acting on newly generated maps only")
    row(rows, "L1_INFO_ALL_SWITCHES_OFF_RUNS", ["inv_settings_gate"], "info", "INFO", 0,
        "'a game that still works when every switch is off' is a runtime fact no offline read decides: lane 1 checks the switches' shape (rows above); the in-game stop of each switch is its scene's control (scenes.json coverage_rest settings_map)")

    # ── mechanics_switch_plain_no_biome ──
    bad = []
    for n in fields:
        if re.search(r"crossbiome|outside|anybiome|allbiome", n, re.I):
            bad.append("setting %s" % n)
    labels = re.findall(r'CheckboxLabeled\("([^"]*)",\s*ref (\w+)', code)
    for lab, f in labels:
        if re.search(r"outside", lab, re.I):
            bad.append("label '%s'" % lab)
    off_by_default = [n for n, (t, v) in fields.items() if t == "bool" and v == "false"]
    off_mech = [n for n in off_by_default if n not in ("biomeGenerationEnabled", "ambientAshHeavy")]
    if off_mech:
        bad.append("mechanic switches off by default: " + ",".join(off_mech))
    named = [(lab, f) for lab, f in labels if re.search(r"Pyrelands|biome", lab, re.I)]
    data_named = {"wildPlantAllowlistEnabled": "the wild-plant roster (biome data)", "biomeGenerationEnabled": "world placement (biome data, ships off)",
                  "pyrelandsEnabled": "the mod's master",
                  "fireClockEnabled": "the biome's standing burn (biome data: RM_PyrelandsBiomeTraits.standingBurn), named as 'the biome's', no biome by name"}
    mech_named = [(lab, f) for lab, f in named if f not in data_named]
    if mech_named:
        bad.append("a mechanic switch names a biome: " + "; ".join("'%s' (%s)" % x for x in mech_named))
    row(rows, "L1_FIXED_SWITCHES_PLAIN_NO_BIOME", ["mechanics_switch_plain_no_biome"], "fixed", "FAIL" if bad else "PASS", len(labels),
        "; ".join(bad) if bad else "%d switches: no 'Enable outside' choice and no cross-biome setting remain; every mechanic switch ships on (off by default: %s, neither a mechanic); the switches whose label names a biome are biome data, not mechanics: %s" % (
            len(labels), ",".join(off_by_default), "; ".join("'%s' = %s" % (lab, data_named[f]) for lab, f in named)))

    # code shape: no mechanic gates on the biome's name; the biome's traits are data on the BiomeDef
    hits = []
    for p, t in srcs.items():
        for i, line in enumerate(t.splitlines(), 1):
            if re.search(r'"RM_Pyrelands"|PyrelandsDefName|IsPyrelandsMap|PyrelandsBiomeDefNames|\.Biome\.defName|Biome ==(?! null)', line):
                hits.append((os.path.basename(p), i, line.strip()))
    data_files = {"RM_PyrelandsDensityEnforcer.cs": "writes the biome's plant density and regrowth (biome data)",
                  "RM_PyrelandsGiants.cs": "writes the roster's def sizes at startup (biome data)",
                  "PyrelandsAshField.cs": "writes the biome's weather table and reads it for the harness (biome data)",
                  "WildPlantAllowlist.cs": "the wild-plant roster filter on the biome's own map (biome data: its roster)"}
    gates = [h for h in hits if h[0] not in data_files]
    traits = all(k in open(os.path.join(src, "Patches/RM_Pyrelands_BiomeTraits.xml"), encoding="utf-8").read() for k in ("standingBurn", "ordinaryRainFallsBlack", "onlyOwnAnimalsArrive")) \
        if os.path.exists(os.path.join(src, "Patches/RM_Pyrelands_BiomeTraits.xml")) else False
    gate_text = strip_comments(open(os.path.join(src, "Source/PyrelandsMechanicsGate.cs"), encoding="utf-8").read())
    gate_ok = re.search(r"public static bool On\s*=>\s*RM_PyrelandsSettings\.pyrelandsEnabled\s*;", gate_text) is not None
    bad = (["biome-name reads outside biome-data files: " + "; ".join("%s:%d %s" % h for h in gates)] if gates else []) + \
          ([] if traits else ["the biome's three traits are not given by Patches/RM_Pyrelands_BiomeTraits.xml"]) + \
          ([] if gate_ok else ["PyrelandsMechanicsGate.On reads more than the plain master"])
    row(rows, "L1_FIXED_GATES_READ_CONDITIONS_NOT_BIOME", ["mechanics_switch_plain_no_biome"], "fixed", "FAIL" if bad else "PASS", len(srcs),
        "; ".join(bad) if bad else "PyrelandsMechanicsGate.On is the plain master alone; the biome's standing burn, black rain and own-animals traits are data patched onto its BiomeDef; the %d reads of the biome's name are biome data: %s (a static read of the source: the conditions themselves are the scenes')" % (
            len(hits), "; ".join("%s %s" % (f, w) for f, w in data_files.items() if any(h[0] == f for h in hits))))

    # ── biome_text_says_engineered ──
    biome = [d for p, d, e in all_defs if d is not None and d.tag == "BiomeDef" and d.findtext("defName") == "RM_Pyrelands"]
    desc = biome[0].findtext("description") if biome else None
    about = open(os.path.join(src, "About/About.xml"), encoding="utf-8").read()
    beast = [d for p, d, e in all_defs if d is not None and d.findtext("defName") == "RM_FurnaceBeast" and d.tag in ("ThingDef", "PawnKindDef")]
    beast_desc = " ".join((d.findtext("description") or "") for d in beast)
    bad = []
    if not desc:
        bad.append("no RM_Pyrelands description")
    elif "genetically engineered" not in desc:
        bad.append("the description never says genetically engineered: " + desc[:160])
    for where, t in (("About.xml description", ET.fromstring(about).findtext("description") or ""), ("furnace-beast description", beast_desc)):
        if re.search(r"migrat|across the world|world map", t, re.I):
            bad.append(where + " still promises the cut world migration")
    if not beast:
        bad.append("no RM_FurnaceBeast def read")
    row(rows, "L1_FIXED_BIOME_TEXT_ENGINEERED", ["biome_text_says_engineered", "inv_art_and_text"], "fixed", "FAIL" if bad else "PASS", 3,
        "; ".join(bad) if bad else "RM_Pyrelands' description says the savanna was 'genetically engineered' and has burned for millennia; About.xml and the furnace-beast's description promise no world migration")

    # ── inv_firebreak_firefoam / inv_lightning_breaker: the cut stays cut, the sprayer stays ──
    names = [(os.path.relpath(p, src), d.tag, d.findtext("defName") or d.get("Name") or "") for p, d, e in all_defs if d is not None]
    fb = [x for x in names if re.search(r"firebreak", x[2], re.I)]
    fb_files = [os.path.relpath(p, src) for p in glob.glob(os.path.join(src, "**/*"), recursive=True) if re.search(r"firebreak", os.path.basename(p), re.I)]
    fb_code = [os.path.basename(p) for p, t in srcs.items() if re.search(r"FirebreakDefName|\"RM_\w*Firebreak", t)]
    settings_fb = [lab for lab, f in labels if re.search(r"firebreak", lab, re.I)] + [n for n in fields if re.search("firebreak", n, re.I)]
    about_fb = re.search(r"firebreak", ET.fromstring(about).findtext("description") or "", re.I)
    sprayer = [x for x in names if x[1] == "ThingDef" and x[2] == "RM_FE_FirefoamSprayer"]
    bad = (["firebreak defs: " + ",".join(x[2] for x in fb)] if fb else []) + (["firebreak files: " + ",".join(fb_files)] if fb_files else []) + \
          (["firebreak code: " + ",".join(fb_code)] if fb_code else []) + (["firebreak setting: " + ",".join(settings_fb)] if settings_fb else []) + \
          (["About.xml still names the firebreak"] if about_fb else []) + ([] if sprayer else ["the firefoam sprayer ThingDef is gone"])
    row(rows, "L1_FIXED_FIREBREAK_CUT_SPRAYER_STAYS", ["inv_firebreak_firefoam"], "fixed", "FAIL" if bad else "PASS", len(names),
        "; ".join(bad) if bad else "%d defs: no firebreak terrain, file, code path, setting or About line remains; RM_FE_FirefoamSprayer stays (his root ending names it)" % len(names))
    lb = [x for x in names if re.search(r"breaker|fulgurite", x[2], re.I)]
    lb_files = [os.path.relpath(p, src) for p in glob.glob(os.path.join(src, "**/*"), recursive=True) if re.search(r"breaker|fulgurite", os.path.basename(p), re.I)]
    lb_text = [os.path.relpath(p, src) for p in glob.glob(os.path.join(src, "Defs/**/*.xml"), recursive=True) + glob.glob(os.path.join(src, "Patches/*.xml"))
               if re.search(r"<defName>[^<]*(breaker|fulgurite)", open(p, encoding="utf-8").read(), re.I)]
    bad = (["defs: " + ",".join(x[2] for x in lb)] if lb else []) + (["files: " + ",".join(lb_files)] if lb_files else []) + (["patched defs: " + ",".join(lb_text)] if lb_text else [])
    row(rows, "L1_FIXED_LIGHTNING_BREAKER_CUT", ["inv_lightning_breaker"], "fixed", "FAIL" if bad else "PASS", len(names),
        "; ".join(bad) if bad else "no lightning breaker or fulgurite def, recipe, patch or file remains in the mod (his 'Drop both')")

    # ── inv_art_and_text: every texture path a def names resolves; every def a player sees has text ──
    tex_root = os.path.join(src, "Textures")
    def resolves(tp):
        base = os.path.join(tex_root, tp)
        return os.path.exists(base + ".png") or any(os.path.exists(base + s + ".png") for s in ("_south", "_north", "_east", "_a", "A")) \
            or (os.path.isdir(base) and glob.glob(os.path.join(base, "*.png")))
    paths = set()
    for p in glob.glob(os.path.join(src, "Defs/**/*.xml"), recursive=True) + glob.glob(os.path.join(src, "Patches/*.xml")):
        t = re.sub(r"<!--.*?-->", "", open(p, encoding="utf-8").read(), flags=re.S)
        for tag in ("texPath", "texturePath", "iconPath", "leaflessGraphicPath", "immatureGraphicPath", "dessicatedTexPath", "texPathAgeTwo", "maskPath", "overlayPath"):
            for v in re.findall(r"<%s>([^<]+)</%s>" % (tag, tag), t):
                paths.add((tag, v.strip(), os.path.relpath(p, src)))
    ours = [x for x in paths if resolves(x[1])]
    outside = sorted({x[1] for x in paths if not resolves(x[1])})
    known_vanilla = re.compile(r"^(Things/(Mote|Filth|Item/Resource/Ash|Building/Linked|Gas)|Terrain/Surfaces|Weather/|UI/|Things/Projectile/Bullet|Things/Pawn/Animal/(Boomrat|Boomalope)|Things/Mote/)", re.I)
    unknown = [o for o in outside if not known_vanilla.search(o)]
    seen = [d for p, d, e in all_defs if d is not None and d.tag in ("ThingDef", "PawnKindDef", "TerrainDef", "WeatherDef", "HediffDef", "BiomeDef")
            and d.get("Abstract") != "True" and (d.findtext("label") or "")]
    nodesc = [d.findtext("defName") for d in seen if d.tag in ("ThingDef", "TerrainDef", "HediffDef", "BiomeDef") and not (d.findtext("description") or "").strip()
              and (d.findtext("category") or "") not in ("Mote", "Projectile", "Filth", "Gas", "Ethereal") and "Bullet" not in (d.findtext("defName") or "")]
    bad = (["def files that do not parse: " + "; ".join(parse_errs)] if parse_errs else []) + (["texture paths that are neither ours nor a known vanilla folder: " + ", ".join(unknown)] if unknown else [])
    row(rows, "L1_FIXED_ART_PATHS_RESOLVE", ["inv_art_and_text"], "fixed", "FAIL" if bad else "PASS", len(paths),
        "; ".join(bad) if bad else "%d texture paths in the defs and patches: %d resolve to a picture in the mod's own Textures; the %d others are vanilla folders (%s)" % (
            len(paths), len(ours), len(outside), ", ".join(outside[:8])))
    row(rows, "L1_INFO_DEFS_WITHOUT_DESCRIPTION", ["inv_art_and_text"], "info", "INFO", len(seen),
        ("%d labelled defs a player can open; these have no description: %s" % (len(seen), ", ".join(sorted(set(nodesc))))) if nodesc else "every labelled ThingDef, TerrainDef, HediffDef and BiomeDef a player can open carries a description")

    # ── crestfeather_has_its_own_look ──
    cf = [d for p, d, e in all_defs if d is not None and d.findtext("defName") == "RM_PristineFirehawkCrestfeather" and d.tag == "ThingDef"]
    bad = []
    want = "Things/Item/Special/RM_PristineFirehawkCrestfeather/RM_PristineFirehawkCrestfeather"
    if not cf:
        bad.append("no RM_PristineFirehawkCrestfeather ThingDef")
    else:
        g = cf[0].find("graphicData")
        tp = g.findtext("texPath") if g is not None else None
        gc = g.findtext("graphicClass") if g is not None else None
        if tp is None or "ThrumboHorn" in tp or tp.startswith("Things/Item/Special/ThrumboHorn"):
            bad.append("texPath borrows a horn: %r" % tp)
        elif not tp.startswith("Things/Item/Special/RM_PristineFirehawkCrestfeather"):
            bad.append("texPath is not the feather's own folder: " + tp)
        if g is not None and (g.find("color") is not None or g.find("colorTwo") is not None):
            bad.append("a colour line still tints the picture")
        if tp:
            f = os.path.join(tex_root, tp + ".png")
            if gc == "Graphic_Single" or gc is None:
                if not os.path.exists(f):
                    bad.append("no picture at Textures/%s.png" % tp)
                else:
                    info = png_info(f)
                    if not info:
                        bad.append("the picture is not a PNG")
                    else:
                        w, h, depth, ctype = info
                        if ctype not in (4, 6):
                            bad.append("the picture has no alpha (colour type %d)" % ctype)
                        if not (32 <= w <= 1024 and 32 <= h <= 1024):
                            bad.append("picture size %dx%d" % (w, h))
                        try:
                            from PIL import Image
                            im = Image.open(f).convert("RGBA")
                            px = list(im.get_flattened_data()) if hasattr(im, 'get_flattened_data') else list(im.getdata())
                            opaque = [p for p in px if p[3] > 128]
                            colours = len(set((p[0] // 16, p[1] // 16, p[2] // 16) for p in opaque))
                            share = len(opaque) / len(px)
                            if not (0.03 < share < 0.9):
                                bad.append("opaque share %.2f: not an item on a clear ground" % share)
                            if colours < 12:
                                bad.append("only %d colours: a flat placeholder" % colours)
                            warm = sum(1 for p in opaque if p[0] > p[2] + 30)
                            if warm < 0.1 * max(1, len(opaque)):
                                bad.append("no ember colours (%d warm of %d opaque)" % (warm, len(opaque)))
                        except ImportError:
                            bad.append("PIL missing: the picture's content was not read")
            else:
                if not glob.glob(os.path.join(tex_root, tp + "*.png")) and not glob.glob(os.path.join(tex_root, tp, "*.png")):
                    bad.append("no picture for " + tp)
    row(rows, "L1_FIXED_CRESTFEATHER_OWN_PICTURE", ["crestfeather_has_its_own_look"], "fixed", "FAIL" if bad else "PASS", 6,
        "; ".join(bad) if bad else "the crestfeather's texPath is its own folder (%s), the PNG there has alpha, many colours with ember tones on a clear ground, and no colour line tints it; no horn is borrowed" % want)
    others = [os.path.relpath(p, src) for p in glob.glob(os.path.join(src, "Defs/**/*.xml"), recursive=True)
              if "RM_ButcherTrophyExtension" in re.sub(r"<!--.*?-->", "", open(p, encoding="utf-8").read(), flags=re.S)]
    trophy_races = []
    for p, d, e in all_defs:
        if d is not None and d.tag == "ThingDef":
            for li in d.iter("li"):
                if (li.get("Class") or "").endswith("RM_ButcherTrophyExtension"):
                    trophy_races.append(d.findtext("defName"))
    row(rows, "L1_FIXED_ONLY_THE_HAWK_DROPS_THE_FEATHER", ["inv_firehawk_hunt_rewards", "crestfeather_has_its_own_look"], "fixed",
        "PASS" if trophy_races == ["RM_FireHawk"] else "FAIL", len(trophy_races),
        "only RM_FireHawk carries the butcher trophy extension (butchering anything else never gives the crestfeather)" if trophy_races == ["RM_FireHawk"]
        else "races carrying the trophy extension: %r (files %s)" % (trophy_races, others))
    if len(wts) != 1:
        row(rows, "L1_INFO_WITHER_TICKS_SPLIT", ["roofed_grass_declines_visibly"], "info", "INFO", len(wts), "the plants' witherTicks differ: %s; lane 1 used the kernel test's 60000" % wts)


NOT_KERNEL_HALF = {
    "fire_catches_and_runs": "L1_SWEEP_FIRE_PACE, L1_RANDOM_CARRY_PLAN_CONSERVES",
    "burn_line_walks": "L1_RANDOM_WIND_PROBES_DOWNWIND, L1_RANDOM_CARRY_PLAN_CONSERVES",
    "fire_walks_with_wind": "L1_RANDOM_WIND_PROBES_DOWNWIND, L1_RANDOM_CARRY_PLAN_CONSERVES",
    "ash_fertile_when_watered": "L1_FIXED_ASH_FOUR_CELLS, L1_SWEEP_ASH_SETTINGS",
    "fresh_burn_compounds_with_black_rain": "L1_FIXED_ASH_FOUR_CELLS, L1_FIXED_BURN_BONUS_CLOCK, L1_RANDOM_BURN_BONUS_MONOTONE, L1_FIXED_BLACK_RAIN_WATERS",
    "roofed_grass_declines_visibly": "L1_RANDOM_ROOF_WITHER_CONSERVES, L1_FIXED_ROOF_WITHER_SWITCH_AND_SKY",
    "grass_carpets_and_regreens": "L1_RANDOM_ROOF_WITHER_CONSERVES",
    "firefoam_sprayer_reaches_the_fruit": "L1_RANDOM_FOAM_PATH_TARGET",
    "furnacebeast_warms": "L1_FIXED_FURNACE_WARMTH, L1_RANDOM_FURNACE_CHARGE",
    "inv_furnacebeast": "L1_FIXED_FURNACE_WARMTH, L1_RANDOM_FURNACE_CHARGE",
    "inv_firehawk_hunt_rewards": "L1_FIXED_HAWK_LETTER_AND_TROPHY, L1_FIXED_ONLY_THE_HAWK_DROPS_THE_FEATHER",
    "firehawk_lights_ahead": "L1_FIXED_HAWK_DROP_RULES",
    "inv_firehawk_ember": "L1_FIXED_HAWK_DROP_RULES",
    "inv_ash_field": "L1_FIXED_ASH_FOUR_CELLS, L1_SWEEP_ASH_SETTINGS",
    "inv_burn_line_fire_clock": "L1_SWEEP_FIRE_PACE, L1_RANDOM_WIND_PROBES_DOWNWIND",
    "inv_firefoam_sprayer": "L1_RANDOM_FOAM_PATH_TARGET",
    "inv_embergrass_regrow": "L1_RANDOM_ROOF_WITHER_CONSERVES",
}


def not_kernel_rows(rows):
    ids = json.load(open(os.path.join(CONCEPT, "version/locked_bars.json")))["ids"]
    for b in ids:
        if b in OFFLINE:
            continue
        k = NOT_KERNEL_HALF.get(b)
        row(rows, "L1_NOT_KERNEL_" + b.upper(), [b], "not_kernel", "UNSETTLED", 0,
            "game-side: what the player sees is decided by the bar's in-game scene (Stage 6 or the walk), not by a kernel. "
            + ("Its kernel half is tested in " + k + "." if k else "No kernel function carries its logic.")
            + " Settled by: that scene's run on a game, on this build.")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--kernel", default=None)
    ap.add_argument("--src", default=MOD)
    ap.add_argument("--out", default=os.path.join(HERE, "lane1_rows.jsonl"))
    a = ap.parse_args()
    os.makedirs(STAGE, exist_ok=True)
    for f in glob.glob(os.path.join(STAGE, "*.cs")):
        os.remove(f)
    kfiles = sorted(glob.glob(os.path.join(a.src, "Source/Kernel/*.cs"))) + [os.path.join(a.src, "Source/FurnaceWarmthMath.cs")]
    for f in kfiles:
        shutil.copy(f, os.path.join(STAGE, os.path.basename(f)))
    if a.kernel:
        shutil.copy(a.kernel, os.path.join(STAGE, os.path.basename(a.kernel)))
    shutil.copy(os.path.join(HERE, "BlindLane1.cs"), STAGE)
    open(os.path.join(STAGE, "BlindLane1.csproj"), "w").write(CSPROJ)
    dn = sorted(glob.glob("/mnt/c/Users/*/.dotnet/dotnet.exe"))[0]
    win = subprocess.run(["wslpath", "-w", STAGE], capture_output=True, text=True, check=True).stdout.strip()
    b = subprocess.run([dn, "build", win + "\\BlindLane1.csproj", "-c", "Release", "--nologo", "-v", "q"], capture_output=True, text=True,
                       encoding="utf-8", errors="replace", timeout=500)  # a hang guard: one build measured well under a minute
    if b.returncode:
        print("BUILD FAILED\n" + b.stdout[-3000:] + b.stderr[-2000:])
        sys.exit(2)
    senv, wts = py_env(a.src)
    env = dict(os.environ, **senv)
    env["WSLENV"] = ":".join(filter(None, [os.environ.get("WSLENV", "")] + list(senv)))
    r = subprocess.run([dn, win + "\\bin\\Release\\net8.0\\BlindLane1.dll"], capture_output=True, text=True, encoding="utf-8",
                       errors="replace", env=env, timeout=500)  # a hang guard: a run measured seconds
    rows = [json.loads(l) for l in r.stdout.splitlines() if l.startswith("{")]
    if r.returncode not in (0, 1) or not rows:
        print("RUN FAILED rc %s\n%s\n%s" % (r.returncode, r.stdout[-1500:], r.stderr[-2000:]))
        sys.exit(2)
    py_rows(a.src, rows, wts)
    not_kernel_rows(rows)
    with open(a.out, "w") as f:
        for row_ in rows:
            f.write(json.dumps(row_) + "\n")
    c = {}
    for row_ in rows:
        c[row_["verdict"]] = c.get(row_["verdict"], 0) + 1
    print("LANE1", json.dumps(c), "rows", len(rows), "->", a.out)
    for row_ in rows:
        if row_["verdict"] in ("FAIL", "INFO"):
            print(row_["verdict"], row_["id"], row_["detail"][:700])
    sys.exit(1 if c.get("FAIL") else 0)


main()
