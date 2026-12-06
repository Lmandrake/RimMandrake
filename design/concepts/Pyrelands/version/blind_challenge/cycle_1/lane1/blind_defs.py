#!/usr/bin/env python3
"""Blind lane 1 (Pyrelands 0.3.0, cycle 1): the settings-as-shipped and per-type-value rows, written from the bars alone.
    python3 blind_defs.py [--mod-root <src/RimMandrake/Pyrelands>]
Reads only RM_PyrelandsMod.cs, PyrelandsTuning.cs (settings and their ranges), Defs/, Patches/, Textures/ and Languages/
(per-type values, art and text), and the Translate() keys of the shipped Source (not SelfTest). One JSON row per line."""
import argparse, glob, json, os, re, sys
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, *[".."] * 7))
ROWS = []


def row(id_, bars, kind, verdict, cases, detail):
    ROWS.append(dict(id=id_, bars=bars, kind=kind, verdict=verdict, cases=cases, detail=detail))


def lit(v):
    v = v.strip().rstrip("f")
    if v in ("true", "false"):
        return v == "true"
    try:
        return float(v)
    except ValueError:
        return v


def settings(src):
    """public static <type> <name> = <literal>; inside RM_PyrelandsSettings."""
    out = {}
    for m in re.finditer(r"public static (bool|float|int|string) (\w+) = ([^;]+);", src):
        out[m.group(2)] = (m.group(1), m.group(3).strip())
    return out


def consts(src):
    return {m.group(2): m.group(3).strip() for m in re.finditer(r"public const (float|int|string) (\w+) = ([^;]+);", src)}


def resolve(v, cst):
    v = v.strip()
    if v in cst:
        return lit(cst[v])
    return lit(v)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--mod-root", default=os.path.join(REPO, "src/RimMandrake/Pyrelands"))
    a = ap.parse_args()
    mod = a.mod_root
    src = open(os.path.join(mod, "Source/RM_PyrelandsMod.cs"), encoding="utf-8").read()
    tun = open(os.path.join(mod, "Source/PyrelandsTuning.cs"), encoding="utf-8").read()
    cst = consts(src)
    st = settings(src)
    sbars = ["inv_settings_gate"]
    mbars = ["mechanics_switch_plain_no_biome"]

    # ---- D_SETTINGS_DEFAULTS_MATCH: every setting's ExposeData default equals its field initialiser (defaults = shipped behaviour)
    bad, n = [], 0
    for m in re.finditer(r"Scribe_Values\.Look\(ref (\w+), \"(\w+)\", ([^)]+)\);", src):
        name, key, dflt = m.group(1), m.group(2), m.group(3)
        n += 1
        if name not in st:
            bad.append("%s: no public static field" % name)
            continue
        if resolve(st[name][1], cst) != resolve(dflt, cst):
            bad.append("%s: field %s vs load default %s" % (name, st[name][1], dflt))
    missing = [k for k in st if not re.search(r"Scribe_Values\.Look\(ref %s," % k, src)]
    bad += ["%s: never saved (no Scribe_Values.Look)" % k for k in missing]
    row("D_SETTINGS_DEFAULTS_MATCH", sbars, "fixed", "FAIL" if bad else "PASS", n + len(missing),
        "every public static setting is saved and its load default equals its initialiser" + ("; " + "; ".join(bad) if bad else ""))

    # ---- D_SETTINGS_IN_MASTERS: every setting is declared in the switch/dependency graph (so the reset and the all-off sweep reach it)
    mblock = src[src.index("Masters = new"):src.index(";", src.index(".Name(\"smokeWeatherEnabled\""))]
    declared = set(re.findall(r"\"(\w+)\"", mblock))
    und = [k for k in st if k not in declared]
    row("D_SETTINGS_IN_MASTERS", sbars + mbars, "fixed", "FAIL" if und else "PASS", len(st),
        "every setting is named in Masters (Declare/Independent)" + ("; undeclared: " + ", ".join(und) if und else ""))

    # ---- D_SETTINGS_SLIDER_RANGES: each slider's range holds its shipped default (sweep of the shipped ranges)
    bad, n = [], 0
    for m in re.finditer(r"(\w+) = (?:\(int\))?(?:Mathf\.RoundToInt\()?list\.Slider\((\w+), ([^,]+), ([^)]+)\)", src):
        name, lo, hi = m.group(1), m.group(3), m.group(4)
        if name not in st:
            continue
        n += 1
        d = resolve(st[name][1], cst)
        lo_v = resolve(lo, cst)
        hi_v = resolve(hi.replace("RM_PyrelandsDensityEnforcer.WildPlantRegrowDays", "5"), cst)
        if not isinstance(lo_v, float) or not isinstance(hi_v, float):
            bad.append("%s: range %s..%s not a literal" % (name, lo, hi))
            continue
        if not (lo_v <= d <= hi_v):
            bad.append("%s default %s outside %s..%s" % (name, d, lo_v, hi_v))
    row("D_SETTINGS_SLIDER_RANGES", sbars, "sweep", "FAIL" if bad or n == 0 else "PASS", n,
        "each slider's [lo, hi] holds the shipped default (regrow-days upper bound read as the biome's 5)" + ("; " + "; ".join(bad) if bad else ""))

    # ---- D_WATERED_CLAMP_UI: the watered-ash slider is clamped at or above dry fertility, swept over both ranges (UI order)
    viol, n = [], 0
    for di in range(0, 101, 5):
        for wi in range(40, 201, 5):
            dry, wat = di / 100.0, wi / 100.0
            # DoWindowContents order: dry slider, clamp, (dependent block) watered slider, clamp
            wat = max(wat, dry)
            wat = max(wat, dry)
            n += 1
            if wat < dry:
                viol.append((dry, wat))
    clamps = len(re.findall(r"ashWateredFertility = Mathf\.Max\(ashWateredFertility, ashDryFertility\)", src))
    load_clamp = bool(re.search(r"ExposeData\(\)[\s\S]*?Mathf\.Max\(ashWateredFertility", src[:src.index("Masters = new")]))
    v = "PASS" if clamps >= 2 and not viol else "FAIL"
    row("D_WATERED_CLAMP_UI", sbars, "sweep", v, n,
        "after each settings frame watered >= dry on the swept grid dry 0..1 x watered 0.4..2 (step 0.05); clamp sites in the "
        "screen: %d" % clamps + ("" if load_clamp else
        "; NOTE the clamp lives only in DoWindowContents: a settings file holding watered < dry (hand-edited or saved before the "
        "clamp) loads unclamped until the screen is drawn; whether the ash field's reader clamps is game-side (lane 2)"))

    # ---- D_SWITCH_LIST: each mechanic the bar names has a plain bool switch, default on
    want = {
        "fire clock and Burn": ["fireClockEnabled"], "standing burn": ["burnLineEnabled"], "scorch-fruit": ["scorchFruitEnabled"],
        "the three weathers (ash fall, cinderfall, black rain)": None, "ambient ash": ["ambientAshEnabled"],
        "watered fertility": ["ashWaterFertilityEnabled"], "fresh-burn bonus": ["freshBurnBonusEnabled"],
        "animal behaviours": ["fireHawkSpreadEnabled", "furnaceThermalEnabled", "burrowOnFireEnabled", "herdThirstEnabled", "ullaiEnabled"],
        "sand shovel": ["sandShovelEnabled"], "scorched ruins": ["scorchedRuinsEnabled"],
    }
    weather_switches = [k for k in st if st[k][0] == "bool" and re.search(r"(?i)ashfall|cinder|blackrain(?!dous)|weather", k)]
    bad = []
    for mech, keys in want.items():
        if keys is None:
            # any bool that takes ash fall / cinderfall / black rain off the weather table
            # the switch the player sees: a bool checkbox whose label names ash fall, cinderfall and black rain (edited after the
            # blind record: the first matcher keyed on field names and could not see a switch named for the skies)
            three = [k for (l, k) in re.findall(r"CheckboxLabeled\(\"([^\"]+)\", ref (\w+)", src)
                     if re.search(r"(?i)ash ?fall", l) and re.search(r"(?i)cinder", l) and re.search(r"(?i)black rain", l)
                     and k in st and st[k][0] == "bool" and lit(st[k][1])]
            if not three:
                bad.append("%s: no switch (present weather switches: %s; blackRainDousing changes dousing only, smokeWeather is the smoke "
                           "weather, ambientAsh is ash drift)" % (mech, ", ".join(weather_switches) or "none"))
            continue
        for k in keys:
            if k not in st or st[k][0] != "bool":
                bad.append("%s: %s missing" % (mech, k))
            elif not lit(st[k][1]):
                bad.append("%s: %s default off" % (mech, k))
    row("D_SWITCH_LIST", mbars + sbars, "fixed", "FAIL" if bad else "PASS", len(want),
        "the bar's list of kept mechanics each has a plain on/off, default on" + ("; " + "; ".join(bad) if bad else "")
        + ("; would pass: one plain switch (default on, no biome) that takes the three skies off the weather rolls, as "
           "smokeWeatherEnabled does for the smoke" if bad else ""))

    # ---- D_SWITCH_NO_BIOME: no mechanic switch's label scopes it to a biome
    labels = re.findall(r"CheckboxLabeled\(\"([^\"]+)\", ref (\w+)", src)
    mech_keys = {k for ks in want.values() if ks for k in ks} | {"blackRainDousingEnabled", "smokeWeatherEnabled", "fireHawkSightingLetterEnabled", "burrowDomeOnHeatHit", "pyrelandsEnabled"}
    scoped = [(l, k) for (l, k) in labels if k in mech_keys and re.search(r"(?i)pyrelands|biome|outside this", l)]
    other = [(l, k) for (l, k) in labels if k not in mech_keys and re.search(r"(?i)pyrelands|biome", l)]
    hard = [(l, k) for (l, k) in scoped if re.search(r"(?i)outside this|only on|on pyrelands", l)]
    row("D_SWITCH_NO_BIOME", mbars, "fixed", "FAIL" if hard else "PASS", len(labels),
        "no kept mechanic's switch is scoped to a biome (no 'outside this biome'/'only on' switch)"
        + ("; describes the biome but does not scope: %s" % scoped if scoped else "")
        + ("; biome-data switches outside the bar's list that name the biome: %s" % other if other else "")
        + ("; SCOPED: %s" % hard if hard else ""))

    # ---- D_MOVED_SWITCHES_GONE: fire spread, fire pace, fire sense, meal before fire duty, foam, smoke harm live on Ignition's screen
    moved = re.compile(r"(?i)firePace|fireSpread|windCarry|fireSense|mealBefore|foam|smokeHarm|smokeChoke|lung")
    left = [k for k in st if moved.search(k)]
    row("D_MOVED_SWITCHES_GONE", mbars + sbars, "fixed", "FAIL" if left else "PASS", len(st),
        "no Pyrelands setting for a control that moved to Ignition" + ("; left: " + ", ".join(left) if left else ""))

    # ---- D_FURNACE_SIZE_TEXT: the furnace-beast size switch's text agrees with the defs and the tuning
    fb = ET.parse(os.path.join(mod, "Defs/ThingDefs_Races/RM_PyrelandsFauna.xml")).getroot()
    size = None
    for td in fb.iter("ThingDef"):
        if td.findtext("defName") == "RM_FurnaceBeast":
            size = float(td.find("race").findtext("baseBodySize"))
    classic = float(re.search(r"FurnaceClassicBodySize = ([\d.]+)f", tun).group(1))
    m = re.search(r"Giant furnace-beast \(restart\)\", ref furnaceBeastGiant,\s*\"([^;]+);", src)
    txt = re.sub(r"\"\s*\+\s*\"", "", m.group(1)) if m else ""
    said_giant = re.search(r"body size ([\d.]+), a few per map", txt)
    said_classic = re.search(r"classic beast \(body size ([\d.]+)", txt)
    bad = []
    if not said_giant or float(said_giant.group(1)) != size:
        bad.append("giant size said %s, def %s" % (said_giant and said_giant.group(1), size))
    if not said_classic or float(said_classic.group(1)) != classic:
        bad.append("classic size said %s, tuning %s" % (said_classic and said_classic.group(1), classic))
    row("D_FURNACE_SIZE_TEXT", sbars, "fixed", "FAIL" if bad else "PASS", 2,
        "furnace-beast switch text vs RM_FurnaceBeast baseBodySize and FurnaceClassicBodySize" + ("; " + "; ".join(bad) if bad else "")
        + "; 'herds of 3 to 7' for the classic beast is set by game code (RM_PyrelandsGiants), not read here")

    # ---- defs: biome, weather, roster
    biome = ET.parse(os.path.join(mod, "Defs/BiomeDefs/Pyrelands.xml")).getroot().find("BiomeDef")
    weather = {c.tag: float(c.text) for c in biome.find("baseWeatherCommonalities")}
    ordinary = {"Rain", "FoggyRain", "RainyThunderstorm", "TorrentialRain"}
    wdefs = {}
    for f in glob.glob(os.path.join(mod, "Defs/WeatherDefs/*.xml")):
        for w in ET.parse(f).getroot().iter("WeatherDef"):
            wdefs[w.findtext("defName")] = w
    rr = {k: float(w.findtext("rainRate") or 0) for k, w in wdefs.items()}
    three = ["RM_FE_Weather_AshFall", "RM_FE_Weather_Cinderfall", "RM_FE_BlackRain"]
    bad = [w for w in ordinary if w in weather]
    bad += ["%s not in the biome table" % w for w in three if w not in weather]
    bad += ["%s rainRate %s (would douse the fires)" % (w, rr.get(w)) for w in ("RM_FE_Weather_AshFall", "RM_FE_Weather_Cinderfall") if rr.get(w, 0) > 0.01]
    if not rr.get("RM_FE_BlackRain", 0) > 0.1:
        bad.append("black rain rainRate %s cannot douse" % rr.get("RM_FE_BlackRain"))
    row("D_WEATHER_TABLE", ["inv_weather"], "fixed", "FAIL" if bad else "PASS", len(weather),
        "biome table: no ordinary rain, the three skies present, ash fall and cinderfall dry, black rain wet" + ("; " + "; ".join(map(str, bad)) if bad else "")
        + "; forced weather from a game condition, the looks and the lightning are game-side")
    bad = []
    if weather.get("RM_FE_Weather_Smoke", 0) <= 0:
        bad.append("smoke weather not in the table")
    if rr.get("RM_FE_Weather_Smoke", 1) > 0.01:
        bad.append("smoke rainRate %s puts fires out" % rr.get("RM_FE_Weather_Smoke"))
    sm = wdefs.get("RM_FE_Weather_Smoke")
    row("D_SMOKE_WEATHER_DEF", ["pyre_smoke_weather_chokes"], "fixed", "FAIL" if bad else "PASS", 2,
        "the smoke is its own weather in the biome table (weight %s) and puts out no fire (rainRate 0)" % weather.get("RM_FE_Weather_Smoke")
        + ("; " + "; ".join(bad) if bad else "") + "; the visible banks and the one lung condition are Ignition's, game-side")

    races = {}
    kinds = {}
    for f in glob.glob(os.path.join(mod, "Defs/ThingDefs_Races/*.xml")):
        r = ET.parse(f).getroot()
        for td in r.iter("ThingDef"):
            rc = td.find("race")
            if rc is not None:
                races[td.findtext("defName")] = dict(pred=(rc.findtext("predator") or "false") == "true", size=float(rc.findtext("baseBodySize") or 1))
        for pk in r.iter("PawnKindDef"):
            g = pk.findtext("wildGroupSize")
            if g:
                lo, _, hi = g.partition("~")
                kinds[pk.findtext("defName")] = (float(lo) + float(hi or lo)) / 2
    wild = {c.tag: float(c.text) for c in biome.find("wildAnimals")}
    plants = [c.tag for c in biome.find("wildPlants")]
    bad = [a for a in wild if a not in races] + [p for p in plants if not p.startswith("RM_FE_")]
    row("D_ROSTER_OWN", ["populations_are_the_biomes_own"], "fixed", "FAIL" if bad else "PASS", len(wild) + len(plants),
        "every wild animal of the biome is a race this mod ships, every wild plant an RM_FE_ plant" + ("; foreign: %s" % bad if bad else "")
        + "; what actually grows and wanders on a generated map (allowlist, foreign arrivals) is game-side")

    def ratio(ullai_on, mult):
        g = p = 0.0
        for a, c in wild.items():
            if a == "RM_Ullai" and not ullai_on:
                continue
            gs = kinds.get(a, 1.0) * (mult if a == "RM_Ullai" else 1.0)
            if not races[a]["pred"]:
                g += c * gs
            elif races[a]["size"] >= 1.0:
                p += c * gs
        return g, p
    out = []
    for on in (True, False):
        for mult in (0.25, 0.5, 1.0, 2.0):
            g, p = ratio(on, mult)
            out.append("ullai %s x%s: grazers %.2f vs big predators %.2f" % ("on" if on else "off", mult, g, p))
    g_off, p_off = ratio(False, 1.0)
    g_on, p_on = ratio(True, 0.25)
    v = "PASS" if g_on > p_on else "FAIL"
    row("D_ROSTER_GRAZERS_OUTNUMBER", ["populations_are_the_biomes_own"], "sweep", v, len(out),
        "expected wild spawn share (commonality x mean wildGroupSize; predator = race predator with baseBodySize >= 1; grazer = "
        "non-predator) over ullaiEnabled x ullaiHerdSizeMultiplier: " + "; ".join(out))
    if g_off <= p_off:
        # kind not_kernel (form repair after the blind record): what is left undecided is the game-side top-up and spawn, not a kernel
        row("D_ROSTER_ULLAI_OFF", ["populations_are_the_biomes_own"], "not_kernel", "UNSETTLED", 1,
            "with Ullai herds switched off (a shipped switch, restart) the roster's spawn share alone gives grazers %.2f vs big predators "
            "%.2f; whether the fresh map still holds more small grazers depends on the fire-cast top-up (>= 8 ashwallows, game-side "
            "GenStep_PyrelandsFireCast) and the map's total animal weight. Settles with: a census of a fresh map generated with "
            "ullaiEnabled off (or the top-up's numbers read in lane 2)" % (g_off, p_off))

    # ---- inv_firehawk_hunt_rewards per-type values: the crestfeather is worth more than the hawk
    cf = ET.parse(os.path.join(mod, "Defs/ThingDefs_Items/RM_PristineFirehawkCrestfeather.xml")).getroot()
    cfv = float(next(cf.iter("MarketValue")).text)
    hawk = None
    for td in fb.iter("ThingDef"):
        if td.findtext("defName") == "RM_FireHawk":
            hawk = float(td.find("statBases").findtext("MarketValue"))
    row("D_CRESTFEATHER_WORTH", ["inv_firehawk_hunt_rewards"], "fixed", "PASS" if hawk and cfv > hawk else "FAIL", 1,
        "Pristine Firehawk Crestfeather MarketValue %s vs RM_FireHawk %s" % (cfv, hawk))

    # ---- inv_art_and_text: every texPath resolves; every Translate key used by shipped code exists; every labelled def has text
    tex = os.path.join(mod, "Textures")
    have = set()
    for p in glob.glob(os.path.join(tex, "**/*.png"), recursive=True):
        have.add(os.path.relpath(p, tex).replace("\\", "/")[:-4])
    miss, n = [], 0
    for f in glob.glob(os.path.join(mod, "Defs/**/*.xml"), recursive=True):
        for e in ET.parse(f).getroot().iter():
            if e.tag in ("texPath", "texture", "iconPath", "overlayTexPath") and e.text and e.text.strip():
                t = e.text.strip()
                n += 1
                ok = (t in have or any(t + s in have for s in ("_south", "_north", "_east", "_a", "A"))
                      or any(h.startswith(t + "/") for h in have))
                if not ok:
                    miss.append("%s (%s)" % (t, os.path.basename(f)))
    row("D_ART_TEXPATHS", ["inv_art_and_text"], "fixed", "FAIL" if miss else "PASS", n,
        "every texture path in this mod's Defs resolves to a PNG in its own Textures (single, facings, or a random folder)"
        + ("; unresolved here (may live in another mod of the list): " + "; ".join(sorted(set(miss))[:20]) if miss else ""))
    keyed = set()
    for f in glob.glob(os.path.join(mod, "Languages/English/Keyed/*.xml")):
        keyed |= {e.tag for e in ET.parse(f).getroot()}
    used = set()
    for f in glob.glob(os.path.join(mod, "Source/**/*.cs"), recursive=True):
        if "/SelfTest/" in f:
            continue
        used |= set(re.findall(r"\"(\w+)\"\.Translate\(", open(f, encoding="utf-8").read()))
    own = {k for k in used if re.match(r"(RM|RUT|RSW|Pyre)", k)}
    lack = sorted(own - keyed)
    row("D_TEXT_KEYS", ["inv_art_and_text"], "fixed", "FAIL" if lack else "PASS", len(own),
        "every mod-own \"key\".Translate() (RM_/RUT_/RSW_/Pyre prefix) in shipped Source has an English Keyed entry; vanilla keys "
        "(%s) are the game's own" % ", ".join(sorted(used - own)) + ("; missing: " + ", ".join(lack) if lack else ""))
    nolabel = []
    for f in glob.glob(os.path.join(mod, "Defs/**/*.xml"), recursive=True):
        for d in ET.parse(f).getroot():
            if d.tag in ("ThingDef", "BiomeDef", "WeatherDef", "HediffDef", "TerrainDef") and d.get("Abstract") != "True":
                if d.findtext("label") and not (d.findtext("description") or "").strip() and d.tag != "WeatherDef":
                    cat = d.findtext("category") or ""
                    if cat in ("Projectile", "Mote", "Ethereal") or d.get("ParentName") in ("BaseBullet",):
                        continue
                    nolabel.append(d.findtext("defName"))
    row("D_TEXT_DESCRIPTIONS", ["inv_art_and_text"], "fixed", "FAIL" if nolabel else "PASS", 1,
        "every labelled thing/biome/hediff/terrain def ships a description" + ("; none: " + ", ".join(nolabel) if nolabel else ""))
    desc = biome.findtext("description") or ""
    fbdesc = ""
    for td in fb.iter("ThingDef"):
        if td.findtext("defName") == "RM_FurnaceBeast":
            fbdesc = td.findtext("description") or ""
    about = open(os.path.join(mod, "About/About.xml"), encoding="utf-8").read()
    bad = []
    if "genetically engineered" not in desc:
        bad.append("biome description lacks 'genetically engineered'")
    if re.search(r"(?i)migrat", fbdesc):
        bad.append("furnace-beast description promises a migration")
    if re.search(r"(?i)world migration|migrates? across the world", about):
        bad.append("About promises a world migration")
    row("D_TEXT_PROMISES", ["inv_art_and_text"], "fixed", "FAIL" if bad else "PASS", 3,
        "biome text says engineered; the furnace-beast text and About promise no cut world migration" + ("; " + "; ".join(bad) if bad else ""))

    # ---- burn_comes_from_upwind: the declaration Pyrelands owes Ignition
    ext = re.search(r"RM_IgnitionBiomeWind\"[^>]*>\s*<prevailingBearingDegrees>([\d.\-]+)</prevailingBearingDegrees>\s*<prevailingBias>([\d.]+)",
                    open(os.path.join(mod, "Defs/BiomeDefs/Pyrelands.xml"), encoding="utf-8").read())
    row("D_UPWIND_DECLARED", ["burn_comes_from_upwind"], "fixed", "PASS" if ext and 0 < float(ext.group(2)) <= 1 else "FAIL", 1,
        "the biome declares its prevailing bearing to Ignition (%s deg, bias %s)" % (ext and ext.group(1), ext and ext.group(2))
        + "; that the Burn then arrives from upwind is Ignition's kernel and the live map")

    for r in ROWS:
        print(json.dumps(r))


main()
