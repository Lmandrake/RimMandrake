"""validation.py -- modcheck suite for RimMandrake: the Rust Cathedral (mandrake.rm.rustcathedral).

First north-star script (RUST_CATHEDRAL_FIRST_SCRIPT_1). Walk: design/validation_walks/RimMandrake/RustCathedral.md
(`## must be true`, agent-owned, not hashed). Process: design/RimMandrake/debug_process.md section 2.

The mod: a mechanoid-garrisoned plateau biome (RM_RustCathedral) that absorbed two former kits, the Hum
(attitude value voiced as hum layers, living bolts, coolant-eel fishing consequences, the
deep-drill response) and the Walls (deck plate, dead smartsteel, sacred wall, live pattern metal), plus the
cathedral roaches. Fold-aware: when folded into mandrake.rm.biomes the mod is active under the composed name
'RimMandrake: Baroque Biomes'; every read here is by def name / Harmony id / settings type, never by mod name.

CHAINS
  defs_resolve        every def under Defs/ (parsed from the XML) resolves live; a control reads notFound; the one
                      namespaced def class (the attitude def) is read separately and says UNMEASURED if the tool
                      cannot take its type name.
  settings_roundtrip  every `public static` scalar of the THREE settings classes (own / Hum / Walls), found by regex.
  biome_wiring        animalDensity > 0, roster rows, fishTypes and forceRockTypes land, wildPlants stays EMPTY
                      (ruled zero, never a gap), the wall scatter steps are on MapCommonBase.
  hum_attitude        the attitude def targets this biome and carries the five-band thresholds.
  harmony_gates       the Walls deep-scan gate and the Hum watched-bolt / fishing / infestation hooks are installed.
  roach_gate          the roach think tree carries the cleaning toggle node ahead of the eat-cleanable node.
  worn_bit            RUSTCATHEDRAL_WORN_BIT_ARC_1: each criterion a case, read through RM_WornBitProof on the current map.
  map_mechanics       bolt dance and freeze, eel fishing consequence, drill response, wall tiers
                      at mapgen: UNMEASURED, each says what it needs (a generated RM_RustCathedral map, game time).
  base_finish         RUSTCATHEDRAL_BASE_FINISH_BUILD_1 A5, A7, A8, A9: the line-cycle's one-band drop, the edge strays and the
                      canal eels, each with its toggle off. It regenerates the map three times, so it runs only on a
                      map that is already the Cathedral (SITE_COMMAND makes one); elsewhere it reads UNMEASURED.
  commentary_pools    CATHEDRAL_STAGE_COMMENTARY_POOLS_1 A4: droid commentary fires on band transitions per stage key
                      (0 WARY, 1 TOLERATED, 2 VOUCHED, 3 REVEALED), falls back to any-stage when
                      stageKeyedCommentaryEnabled is off (shipped default), stays silent when commentaryEnabled is off,
                      and honours the 12h cooldown. Runs only on a map that is already the Cathedral; elsewhere it reads
                      UNMEASURED.
  stage_hum_bridge    CATHEDRAL_STAGE_HUM_BRIDGE_1 A1 & A2: WARY flattens displayBand to 0 while raw band stays
                      untouched and dark flip returns immediately to WARY-flat; TOLERATED widens displayBand and
                      accelerates irritation recovery; stage baseline survives save and load. Runs only on a map that
                      is already the Cathedral; elsewhere it reads UNMEASURED.

STATIC: `python3 validation.py` -> `STATIC: PASS (0 findings)`; needs no game.
"""
import os
import re
import sys
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
BIOME = "RM_RustCathedral"
SITE_COMMAND = "python.exe src/RimMandrake/Utils/live_site.py --biome " + BIOME
CONTROL_ABSENT = "ThingDef/RM_RustCathedralNoSuchDef_ZZ"
OWN_SETTINGS = "RimMandrake.RustCathedral.RM_RustCathedralSettings"
HUM_SETTINGS = "RimMandrake.RustCathedral.Hum.RustCathedralHumSettings"
WALLS_SETTINGS = "RimMandrake.RustCathedral.Walls.RustCathedralWallsSettings"
SETTINGS_SOURCES = (
    (OWN_SETTINGS, os.path.join("Source", "RustCathedral", "RM_RustCathedralMod.cs"), "RM_RustCathedralSettings"),
    (HUM_SETTINGS, os.path.join("Source", "Hum", "RustCathedralHumSettings.cs"), "RustCathedralHumSettings"),
    (WALLS_SETTINGS, os.path.join("Source", "Walls", "RustCathedralWallsSettings.cs"), "RustCathedralWallsSettings"),
)
# a real field line: `public static T name = value;` -- not `const`, not the `=>` computed properties
_FIELD = re.compile(r"public\s+static\s+(bool|int|float|string)\s+(\w+)\s*=(?!>)\s*([^;]+);")
# (typeName, methodName, expected harmony owner, what it gates)
HARMONY = (
    ("CompDeepScanner", "ChooseLumpThingDef", "mandrake.rut.rustcathedralwalls", "live pattern metal only from the cathedral's deep scans"),
    ("Pawn", "Kill", "mandrake.rut.rustcathedralhum", "killing a living bolt irritates the hum"),
    ("WaterBodyTracker", "Notify_Fished", "mandrake.rut.rustcathedralhum", "coolant eel catch consequences"),
    ("IncidentWorker_DeepDrillInfestation", "CanFireNowSub", "mandrake.rut.rustcathedralhum", "vanilla infestation replaced by the cathedral response"),
    ("Corpse", "ButcherProducts", "mandrake.rut.rustcathedralhum", "butchering a living coolant eel counts as a catch"),
)


def _read(rel):
    with open(os.path.join(HERE, rel), encoding="utf-8") as fh:
        return fh.read()


def _nocomment(src):
    return re.sub(r"//[^\n]*", "", re.sub(r"/\*.*?\*/", "", src, flags=re.S))


def settings_fields():
    """{(typeName, field): (cs type, default text)} read from the three C# settings classes."""
    out = {}
    for typ, rel, cls in SETTINGS_SOURCES:
        src = _nocomment(_read(rel))
        body = src.split("class " + cls, 1)[1]
        body = body.split("ExposeData", 1)[0] if cls == "RM_RustCathedralSettings" else body
        for m in _FIELD.finditer(body):
            out[(typ, m.group(2))] = (m.group(1), m.group(3).strip())
    return out


def shipped_defs():
    """[(DefTypeTag, defName)] for every non-abstract top-level def under Defs/, from the XML."""
    out = []
    for dp, _d, files in os.walk(os.path.join(HERE, "Defs")):
        for fn in sorted(files):
            if fn.endswith(".xml"):
                for el in ET.parse(os.path.join(dp, fn)).getroot():
                    nm = el.find("defName") if isinstance(el.tag, str) else None
                    if nm is not None and nm.text and el.get("Abstract", "").lower() != "true":
                        out.append((el.tag, nm.text.strip()))
    return sorted(set(out))


SHIPPED = shipped_defs()
PLAIN = [(t, n) for t, n in SHIPPED if "." not in t]
NAMESPACED = [(t, n) for t, n in SHIPPED if "." in t]


def _biome():
    return ET.parse(os.path.join(HERE, "Defs", "BiomeDefs", "RM_RustCathedral_Biome.xml")).getroot().find("BiomeDef")


def static_checks():
    bad = []
    if len(SHIPPED) < 20:
        return ["only %d defs parsed from Defs/ (sanity probe failed)" % len(SHIPPED)]
    fields = settings_fields()
    if len(fields) < 14:
        return ["settings probe found %d scalar fields, floor 14 (sanity probe failed)" % len(fields)]
    own_src = _read(os.path.join("Source", "RustCathedral", "RM_RustCathedralMod.cs"))
    for (typ, name), _v in sorted(fields.items()):
        if typ == OWN_SETTINGS:
            if '"%s"' % name not in own_src:
                bad.append("own settings field %s is not Scribed" % name)
        else:
            prefix = "hum_" if typ == HUM_SETTINGS else "walls_"
            if '"%s%s"' % (prefix, name) not in own_src:
                bad.append("absorbed field %s.%s is not Scribed by RM_RustCathedralSettings (it would never persist)" % (typ.rsplit(".", 1)[1], name))
    for sub in ("RustCathedral", "Hum", "Walls"):
        d = os.path.join(HERE, "Source", sub)
        projs = [f for f in os.listdir(d) if f.endswith(".csproj")]
        proj = _read(os.path.join("Source", sub, projs[0]))
        for fn in sorted(os.listdir(d)):
            if fn.endswith(".cs") and 'Compile Include="%s"' % fn not in proj:
                bad.append("%s/%s is not in the csproj (compiles into nothing)" % (sub, fn))
    b = _biome()
    if b is None or b.findtext("defName") != BIOME:
        bad.append("BiomeDef %s not parsed" % BIOME)
    else:
        if not float(b.findtext("animalDensity") or 0) > 0:
            bad.append("animalDensity is 0: the roster is dead content")
        # floor 2: roach + living bolt; GR_Mecharat was cut by the owner on the 2026-10-05 sheet
        if len(list(b.find("wildAnimals"))) < 2:
            bad.append("wildAnimals roster has fewer than 2 rows")
        if b.find("wildPlants") is not None and len(list(b.find("wildPlants"))):
            bad.append("wildPlants is no longer empty: ruled zero (frozen sheet ban 7), a deliberate edit must update this check")
    for need in ("BiomeDef", "ThingDef", "PawnKindDef", "GenStepDef", "ThinkTreeDef", "HediffDef", "IncidentDef", "TerrainDef", "SoundDef"):
        if need not in set(t for t, _n in SHIPPED):
            bad.append("no %s parsed" % need)
    for cls in ("RM_BiomeWorker_RustCathedral", "GenStep_ScatterCathedralWallTiers", "GenStep_ScatterSacredWalls",
                "RM_ThinkNode_ConditionalRoachCleaningEnabled"):
        found = any(("class %s" % cls) in _read(os.path.join("Source", d, f))
                    for d in ("RustCathedral", "Hum", "Walls") for f in os.listdir(os.path.join(HERE, "Source", d)) if f.endswith(".cs"))
        if not found:
            bad.append("class %s not found in Source/" % cls)
    walls_src = _read(os.path.join("Source", "Walls", "HarmonyPatch_GateLivePatternMetal.cs"))
    if "ChooseLumpThingDef" not in walls_src:
        bad.append("the deep-scan gate no longer patches CompDeepScanner.ChooseLumpThingDef")
    if not os.path.isfile(os.path.join(HERE, "..", "..", "..", "design", "validation_walks", "RimMandrake", "RustCathedral.md")):
        bad.append("walk missing")
    bad.extend(borehulk_problems()[0])
    bad.extend(basefinish_problems()[0])
    bad.extend(hullbolts_problems())
    bad.extend(commentary_problems())
    bad.extend(stage_hum_problems()[0])
    bad.extend(wornbit_problems()[0])
    return bad


def commentary_problems(mod_root=None):
    """CATHEDRAL_STAGE_COMMENTARY_POOLS_1: every band x stage droid-commentary pool is filled and every line passes the
    arc's bans gate (cathedral_arc_lint.py: no place name, no Kindled, no mercy/drill/§GM, no agency before stage 3)."""
    import importlib.util
    spec = importlib.util.spec_from_file_location("rc_arc_lint", os.path.join(HERE, "cathedral_arc_lint.py"))
    lint = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(lint)
    return lint.pool_problems(mod_root or HERE)


STAGE_HUM_BRIDGE_TOOL = os.path.join(
    os.path.abspath(os.path.join(HERE, "..", "..")),
    "RimMandrake", "bridgetools", "JawaBench.BridgeTools", "JawaBenchCathedralAttitudeTools.cs",
)


def _brace_body(text, signature):
    """Brace-balanced body of the first method whose header contains `signature`, or None."""
    i = text.find(signature)
    if i < 0:
        return None
    j = text.find("{", i)
    if j < 0:
        return None
    depth = 0
    for k in range(j, len(text)):
        if text[k] == "{":
            depth += 1
        elif text[k] == "}":
            depth -= 1
            if depth == 0:
                return text[j + 1:k]
    return None


def stage_hum_problems(mod_root=None, tool_path=None):
    """(problems, unmeasured) for CATHEDRAL_STAGE_HUM_BRIDGE_1 static contract:
    1. RM_RustCathedralAttitude.xml defines <stageParams> in data (stage 0 WARY ceiling=0 / decay=1,
       stages 1 TOLERATED and 2 VOUCHED unrestricted ceiling / decay > 1, no duplicate stage keys).
    2. RM_MapComponent_BiomeAttitude.cs exposes SetStage/GetStage/GetBand/GetRawBand, scribes stage and displayBand
       in ExposeData, applies stage decay multiplier in DecayIrritation, and leaves ComputeBand stage-blind.
    3. JawaBenchCathedralAttitudeTools.cs exposes jawa/cathedral_attitude_set_stage via ResolveLiveType inside
       ctx.OnMain(..., cancellationToken) and checks getStageMethod (< 0 -> present=false) BEFORE calling SetStage
       so non-Cathedral maps never mutate comp.stage or report present=true with stage=-1."""
    mod_root = mod_root or HERE
    tool_path = STAGE_HUM_BRIDGE_TOOL if tool_path is None else tool_path
    bad, unmeasured = [], []

    xml_path = os.path.join(mod_root, "Defs", "RM_BiomeAttitudeDefs", "RM_RustCathedralAttitude.xml")
    if not os.path.isfile(xml_path):
        bad.append("stage_hum: RM_RustCathedralAttitude.xml missing")
    else:
        att_el = None
        for el in ET.parse(xml_path).getroot():
            if el.tag == "RimMandrake.RustCathedral.Hum.RM_BiomeAttitudeDef" and (el.findtext("defName") or "").strip() == "RM_RustCathedralAttitude":
                att_el = el
                break
        if att_el is None:
            bad.append("stage_hum: RM_RustCathedralAttitude def not found in XML")
        else:
            params = {}
            for li in att_el.findall("stageParams/li"):
                st_txt = (li.findtext("stage") or "").strip()
                try:
                    st = int(st_txt)
                except ValueError:
                    bad.append("stage_hum: non-integer stageParams stage %r" % st_txt)
                    continue
                if st in params:
                    bad.append("stage_hum: duplicate stageParams entry for stage %d" % st)
                    continue
                ceil_txt = li.findtext("bandCeiling")
                ceil = int(ceil_txt.strip()) if (ceil_txt is not None and ceil_txt.strip()) else None
                mult_txt = li.findtext("decayRateMultiplier")
                mult = float(mult_txt.strip()) if (mult_txt is not None and mult_txt.strip()) else 1.0
                params[st] = (ceil, mult)
            if 0 not in params:
                bad.append("stage_hum: stageParams lacks stage 0 (WARY)")
            else:
                c0, m0 = params[0]
                if c0 != 0:
                    bad.append("stage_hum: stage 0 (WARY) bandCeiling is %r, expected 0 (flat dull drone)" % (c0,))
                if abs(m0 - 1.0) > 1e-4:
                    bad.append("stage_hum: stage 0 (WARY) decayRateMultiplier is %r, expected 1.0" % (m0,))
            for st, label in ((1, "TOLERATED"), (2, "VOUCHED")):
                if st not in params:
                    bad.append("stage_hum: stageParams lacks stage %d (%s)" % (st, label))
                else:
                    cs, ms = params[st]
                    if cs is not None and cs < 4:
                        bad.append("stage_hum: stage %d (%s) bandCeiling %r restricts hum range below 4" % (st, label, cs))
                    if ms <= 1.0:
                        bad.append("stage_hum: stage %d (%s) decayRateMultiplier %r is not > 1.0 (faster recovery)" % (st, label, ms))

    comp_path = os.path.join(mod_root, "Source", "Hum", "RM_MapComponent_BiomeAttitude.cs")
    if not os.path.isfile(comp_path):
        bad.append("stage_hum: RM_MapComponent_BiomeAttitude.cs missing")
    else:
        csrc = _nocomment(open(comp_path, encoding="utf-8").read())
        for sig in ("public static void SetStage(Map map, int stage)",
                    "public static int GetStage(Map map)",
                    "public static int GetBand(Map map)",
                    "public static int GetRawBand(Map map)"):
            if sig not in csrc:
                bad.append("stage_hum: RM_MapComponent_BiomeAttitude.cs lacks %s" % sig)
        expose = _brace_body(csrc, "override void ExposeData(")
        if expose is None:
            bad.append("stage_hum: ExposeData not found in RM_MapComponent_BiomeAttitude.cs")
        else:
            if not re.search(r'Scribe_Values\.Look\(\s*ref\s+stage\s*,\s*"stage"', expose):
                bad.append("stage_hum: ExposeData does not scribe stage (save/load drops baseline)")
            if not re.search(r'Scribe_Values\.Look\(\s*ref\s+displayBand\s*,\s*"displayBand"', expose):
                bad.append("stage_hum: ExposeData does not scribe displayBand")
        decay = _brace_body(csrc, "void DecayIrritation(")
        if decay is None or "GetStageParams(stage)" not in decay or "decayRateMultiplier" not in decay:
            bad.append("stage_hum: DecayIrritation does not read stageParams decayRateMultiplier")
        comp_band = _brace_body(csrc, "int ComputeBand(")
        if comp_band is None:
            bad.append("stage_hum: ComputeBand not found in RM_MapComponent_BiomeAttitude.cs")
        elif re.search(r"\bstage\b|\bstageParams\b", comp_band):
            bad.append("stage_hum: ComputeBand references stage (raw irritation/hysteresis math must stay stage-blind)")

    if not os.path.isfile(tool_path):
        unmeasured.append("stage_hum bridge tool source not found at %s" % tool_path)
    else:
        tsrc = _nocomment(open(tool_path, encoding="utf-8").read())
        if '"jawa/cathedral_attitude_set_stage"' not in tsrc:
            bad.append("stage_hum: JawaBenchCathedralAttitudeTools.cs does not expose jawa/cathedral_attitude_set_stage")
        if 'ResolveLiveType("RimMandrake.RustCathedral.Hum.RM_MapComponent_BiomeAttitude"' not in tsrc:
            bad.append("stage_hum: JawaBenchCathedralAttitudeTools.cs does not resolve live RM_MapComponent_BiomeAttitude")
        if "ctx.OnMain(" not in tsrc or "cancellationToken)" not in tsrc:
            bad.append("stage_hum: JawaBenchCathedralAttitudeTools.cs does not run via ctx.OnMain(..., cancellationToken)")
        body = _brace_body(tsrc, "CathedralAttitudeSetStage(")
        if body is None:
            bad.append("stage_hum: CathedralAttitudeSetStage method not found")
        else:
            set_pos = body.find("setStageMethod.Invoke(")
            get_pos = body.find("getStageMethod.Invoke(")
            if set_pos < 0 or get_pos < 0:
                bad.append("stage_hum: CathedralAttitudeSetStage lacks GetStage/SetStage reflection invokes")
            else:
                before_set = body[:set_pos]
                if not re.search(r"if\s*\(\s*stage\s*<\s*0\s*\)", before_set):
                    bad.append("stage_hum: CathedralAttitudeSetStage must refuse stage < 0 before SetStage (negative stages collide with GetStage's -1 sentinel)")
                m_var = re.search(r"int\s+(\w+)\s*=[^;]*getStageMethod\.Invoke\(", before_set)
                if not m_var or not re.search(r"\b" + re.escape(m_var.group(1)) + r"\s*<\s*0", before_set[m_var.end():]) or "present = false" not in before_set[m_var.end():]:
                    bad.append("stage_hum: CathedralAttitudeSetStage must check GetStage(map) < 0 and return present=false BEFORE calling SetStage (non-Cathedral maps carry the component via FillComponents)")
    return bad, unmeasured


def commentary_pools_map(mod_root=None):
    """{(band, stage): [line, ...]} parsed from RM_RustCathedralAttitude.xml (stage -1 = any-stage)."""
    path = os.path.join(mod_root or HERE, "Defs", "RM_BiomeAttitudeDefs", "RM_RustCathedralAttitude.xml")
    pools = {}
    for el in ET.parse(path).getroot():
        if el.tag == "RimMandrake.RustCathedral.Hum.RM_BiomeAttitudeDef" and (el.findtext("defName") or "").strip() == "RM_RustCathedralAttitude":
            for entry in el.findall("commentary/li"):
                band = int((entry.findtext("band") or "-99").strip())
                stage = int((entry.findtext("stage") or "-1").strip())
                pools[(band, stage)] = [(li.text or "").strip() for li in entry.findall("lines/li") if (li.text or "").strip()]
            break
    return pools


def _commentary_new_lines(before, after):
    """Newly added message lines in `after` relative to `before` (multiset difference, preserving order)."""
    counts = {}
    for s in before:
        counts[s] = counts.get(s, 0) + 1
    out = []
    for s in after:
        if counts.get(s, 0) > 0:
            counts[s] -= 1
        else:
            out.append(s)
    return out


# ---- the borehulk (RUSTCATHEDRAL_BOREHULK_GIANT_BUILD_1), L0 half of its criteria -------------------------------
BOREHULK_DEFS = (("ThingDef", "RM_Borehulk"), ("PawnKindDef", "RM_Borehulk"), ("ThinkTreeDef", "RM_ThinkTree_Borehulk"),
                 ("GenStepDef", "RM_BorehulkPlacement"), ("SoundDef", "RM_BorehulkGrind"))
# a think-tree node class carrying any of these is a fight branch; the borehulk must have none
_FIGHT_WORDS = ("Fight", "Attack", "Melee", "Manhunter", "Hunt", "Berserk", "Retaliat", "AIDefend", "AIGoto")
VANILLA_DATA = "/mnt/c/Program Files (x86)/Steam/steamapps/common/RimWorld/Data"
SRC_ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))


def _xml_files(root):
    for dp, dirs, files in os.walk(root):
        dirs[:] = [d for d in dirs if d not in ("__pycache__", "Textures", "Assemblies", "obj", "bin")]
        for fn in files:
            if fn.endswith(".xml"):
                yield os.path.join(dp, fn)


def _vanilla_mech_armour(data_root):
    """{defName: (sharp, blunt)} for every non-abstract vanilla mechanoid race, ParentName chains resolved across
    every Races_Mechanoid*.xml of every installed expansion. None when the install is unreachable (the Mac)."""
    files = [os.path.join(data_root, d, "Defs", "ThingDefs_Races", f)
             for d in (os.listdir(data_root) if os.path.isdir(data_root) else ())
             if os.path.isdir(os.path.join(data_root, d, "Defs", "ThingDefs_Races"))
             for f in os.listdir(os.path.join(data_root, d, "Defs", "ThingDefs_Races")) if f.startswith("Races_Mechanoid")]
    if not files:
        return None
    by_name, races = {}, []
    for f in files:
        for el in ET.parse(f).getroot():
            if el.tag != "ThingDef":
                continue
            if el.get("Name"):
                by_name[el.get("Name")] = el
            if el.findtext("defName") and el.get("Abstract", "").lower() != "true" and el.find("race") is not None:
                races.append(el)

    def stat(el, key):
        seen = 0
        while el is not None and seen < 20:
            v = el.findtext("statBases/" + key)
            if v is not None:
                return float(v)
            el, seen = by_name.get(el.get("ParentName")), seen + 1
        return 0.0
    return {el.findtext("defName"): (stat(el, "ArmorRating_Sharp"), stat(el, "ArmorRating_Blunt")) for el in races}


def borehulk_problems(mod_root=None, src_root=None, vanilla_data=None):
    """(problems, unmeasured). Static reads of the five defs, the ruled numbers, the roster ban, the fight-free think
    tree, the gated GenStep and the armour floor against vanilla. Arguments exist so the selftest can plant breaks in a
    temp copy; every default reads the shipped files."""
    mod_root = mod_root or HERE
    src_root = src_root or SRC_ROOT
    vanilla_data = VANILLA_DATA if vanilla_data is None else vanilla_data
    bad, unmeasured = [], []
    defs = {}
    for f in _xml_files(os.path.join(mod_root, "Defs")):
        for el in ET.parse(f).getroot():
            if isinstance(el.tag, str) and el.findtext("defName"):
                defs[(el.tag, el.findtext("defName").strip())] = el
    for key in BOREHULK_DEFS:
        if key not in defs:
            bad.append("borehulk: %s/%s not defined under Defs/" % key)
    thing = defs.get(("ThingDef", "RM_Borehulk"))
    if thing is not None:
        race = thing.find("race")
        size = float(race.findtext("baseBodySize") or 0) if race is not None else 0
        if size < 5:
            bad.append("borehulk: baseBodySize %s < 5 (item: about 6)" % size)
        if race is None or race.findtext("manhunterOnDamageChance", "").strip() not in ("0", "0.0"):
            bad.append("borehulk: manhunterOnDamageChance is not 0 (it must never retaliate)")
        if race is None or race.findtext("thinkTreeMain") != "RM_ThinkTree_Borehulk":
            bad.append("borehulk: thinkTreeMain is not RM_ThinkTree_Borehulk")
        if race is None or race.findtext("intelligence") != "Animal":
            bad.append("borehulk: intelligence is not Animal (item: dim)")
        comps = [li.get("Class", "") for li in thing.findall("comps/li")]
        if not any(c.endswith("RM_CompProperties_BorehulkDrill") for c in comps):
            bad.append("borehulk: RM_CompProperties_BorehulkDrill is not on the ThingDef")
        sharp = float(thing.findtext("statBases/ArmorRating_Sharp") or 0)
        blunt = float(thing.findtext("statBases/ArmorRating_Blunt") or 0)
        vanilla = _vanilla_mech_armour(vanilla_data)
        if vanilla is None:
            unmeasured.append("borehulk armour vs vanilla mechanoids: no Races_Mechanoid*.xml under %s" % vanilla_data)
        elif len(vanilla) < 10:
            unmeasured.append("borehulk armour: only %d vanilla mechanoid races parsed (sanity floor 10)" % len(vanilla))
        else:
            ms = max(vanilla.items(), key=lambda kv: kv[1][0])
            mb = max(vanilla.items(), key=lambda kv: kv[1][1])
            if sharp <= ms[1][0]:
                bad.append("borehulk: ArmorRating_Sharp %.2f does not exceed vanilla %s %.2f" % (sharp, ms[0], ms[1][0]))
            if blunt <= mb[1][1]:
                bad.append("borehulk: ArmorRating_Blunt %.2f does not exceed vanilla %s %.2f" % (blunt, mb[0], mb[1][1]))
    tree = defs.get(("ThinkTreeDef", "RM_ThinkTree_Borehulk"))
    if tree is not None:
        classes = [n.get("Class", "") for n in tree.iter() if n.get("Class")]
        subtrees = [n.findtext("treeDef") or "" for n in tree.iter() if n.get("Class") == "ThinkNode_Subtree"]
        fights = [c for c in classes + subtrees if any(w in c for w in _FIGHT_WORDS)]
        if fights:
            bad.append("borehulk: think tree carries a fight branch %s (it must never attack)" % fights)
        for need in ("RM_JobGiver_BorehulkBackAway", "RM_ThinkNode_ConditionalAttitudeBand"):
            if not any(c.endswith(need) for c in classes):
                bad.append("borehulk: think tree lost %s" % need)
    step = defs.get(("GenStepDef", "RM_BorehulkPlacement"))
    if step is not None and step.findtext("genStep/pawnKind") != "RM_Borehulk":
        bad.append("borehulk: RM_BorehulkPlacement does not place RM_Borehulk")
    patched = False
    for f in _xml_files(os.path.join(mod_root, "Patches")):
        for op in ET.parse(f).getroot():
            if "MapCommonBase" in (op.findtext("xpath") or "") and any(
                    (li.text or "").strip() == "RM_BorehulkPlacement" for li in op.iter("li")):
                patched = True
    if not patched:
        bad.append("borehulk: RM_BorehulkPlacement is not added to MapCommonBase by any patch (it never runs)")
    gen = os.path.join(mod_root, "Source", "RustCathedral", "RM_GenStep_BorehulkPlacement.cs")
    gsrc = _nocomment(open(gen, encoding="utf-8").read()) if os.path.isfile(gen) else ""
    gate = re.search(r'map\.Biome\.defName\s*!=\s*(CathedralBiomeDefName|"RM_RustCathedral")', gsrc)
    if not gate or (gate.group(1) == "CathedralBiomeDefName" and
                    not re.search(r'CathedralBiomeDefName\s*=\s*"RM_RustCathedral"', gsrc)):
        bad.append("borehulk: the GenStep no longer self-gates on RM_RustCathedral (it would place on every biome)")
    if "borehulkEnabled" not in gsrc:
        bad.append("borehulk: the GenStep ignores the borehulkEnabled toggle")
    # roster ban: a wildAnimals row is an ELEMENT NAMED for the kind, never an <li>; probe with a kind that IS rostered
    hits, probe = [], 0
    for f in _xml_files(src_root):
        try:
            root = ET.parse(f).getroot()
        except ET.ParseError:
            continue
        for el in root.iter():
            if el.tag == "RM_CathedralRoach":
                probe += 1
            elif el.tag == "RM_Borehulk":
                hits.append(os.path.relpath(f, src_root))
    if probe == 0:
        unmeasured.append("borehulk roster ban: the probe RM_CathedralRoach roster row was not found under %s" % src_root)
    elif hits:
        bad.append("borehulk: rostered as a wild animal in %s (it must never respawn)" % sorted(set(hits)))
    return bad, unmeasured


# ---- the base finish (RUSTCATHEDRAL_BASE_FINISH_BUILD_1), L0 half of its criteria -------------------------------
BASEFINISH_DEFS = (("IncidentDef", "RM_LineCycle"), ("SoundDef", "RM_LineCycleRoll"), ("JobDef", "RM_Job_LineCycleStill"),
                   ("ThoughtDef", "RM_FeltTheGroundTurn"),
                   ("ThingDef", "RM_CoolantEel"), ("PawnKindDef", "RM_CoolantEel"), ("GenStepDef", "RM_CathedralStrays"),
                   ("GenStepDef", "RM_CoolantEelSpawn"), ("ThinkTreeDef", "RM_ThinkTree_CoolantEel"))
UTINNI_PATCHES = os.path.join(SRC_ROOT, "RimUtinni", "UtinniPatches", "Patches")
BESTIARY_NAME = "RimMandrake: SW \u2014 Bestiary"


def _cs_all(mod_root):
    out = {}
    for sub in ("RustCathedral", "Hum", "Walls"):
        d = os.path.join(mod_root, "Source", sub)
        for fn in (sorted(os.listdir(d)) if os.path.isdir(d) else ()):
            if fn.endswith(".cs"):
                with open(os.path.join(d, fn), encoding="utf-8") as fh:
                    out[sub + "/" + fn] = _nocomment(fh.read())
    return out


def _class_body(srcs, cls):
    """Source text of `class cls` up to the next top-level class declaration, or ''."""
    for s in srcs.values():
        m = re.search(r"\bclass\s+%s\b" % re.escape(cls), s)
        if m:
            rest = s[m.end():]
            nxt = re.search(r"\n\t?(public|internal)\s+(static\s+)?class\s", rest)
            return rest[:nxt.start()] if nxt else rest
    return ""


def basefinish_problems(mod_root=None, utinni_patches=None):
    """(problems, unmeasured). Static reads of the base-finish build: the defs, the line-cycle's gates, the
    canal-locked eel and its placement, the sun kind,
    the strays' gate, and the campaign mynock patch's guard. Arguments exist so the
    selftest can plant breaks in a temp copy."""
    mod_root = mod_root or HERE
    utinni_patches = utinni_patches or UTINNI_PATCHES
    bad, unmeasured = [], []
    defs = {}
    for f in _xml_files(os.path.join(mod_root, "Defs")):
        for el in ET.parse(f).getroot():
            if isinstance(el.tag, str) and el.findtext("defName"):
                defs[(el.tag, el.findtext("defName").strip())] = el
    for key in BASEFINISH_DEFS:
        if key not in defs:
            bad.append("basefinish: %s/%s not defined under Defs/" % key)
    inc = defs.get(("IncidentDef", "RM_LineCycle"))
    if inc is not None:
        if inc.findtext("category") != "Misc":
            bad.append("basefinish: RM_LineCycle category is not Misc (it must never be a threat)")
        if float(inc.findtext("baseChance") or 1) != 0:
            bad.append("basefinish: RM_LineCycle baseChance is not 0 (the storyteller would fire it besides the MTB roll)")
        if not (inc.findtext("workerClass") or "").endswith("RM_IncidentWorker_LineCycle"):
            bad.append("basefinish: RM_LineCycle does not use RM_IncidentWorker_LineCycle")
    eel = defs.get(("ThingDef", "RM_CoolantEel"))
    if eel is not None:
        race = eel.find("race")
        get = (lambda k: race.findtext(k) if race is not None else None)
        if get("trainability") != "None":
            bad.append("basefinish: RM_CoolantEel trainability is not None (it must never be tamed)")
        if (eel.findtext("statBases/Wildness") or "").strip() not in ("1", "1.0"):
            bad.append("basefinish: RM_CoolantEel Wildness is not 1")
        if get("specificMeatDef") != "RM_CoolantEelCatch":
            bad.append("basefinish: butchering RM_CoolantEel does not yield RM_CoolantEelCatch")
        if get("thinkTreeMain") != "RM_ThinkTree_CoolantEel":
            bad.append("basefinish: RM_CoolantEel does not run RM_ThinkTree_CoolantEel")
        if not any((li.get("Class") or "").endswith("CompProperties_WaterLocked") for li in eel.findall("comps/li")):
            bad.append("basefinish: RM_CoolantEel lost the RM_CompWaterLocked backstop")
        if eel.find("tools") is not None:
            bad.append("basefinish: RM_CoolantEel has tools (it never hunts or fights)")
    tree = defs.get(("ThinkTreeDef", "RM_ThinkTree_CoolantEel"))
    if tree is not None:
        classes = [n.get("Class", "") for n in tree.iter() if n.get("Class")]
        if not any(c.endswith("RM_JobGiver_WaterWander") for c in classes):
            bad.append("basefinish: the eel's think tree lost RM_JobGiver_WaterWander")
        fights = [c for c in classes if any(w in c for w in _FIGHT_WORDS)]
        if fights:
            bad.append("basefinish: the eel's think tree carries a fight branch %s" % fights)
    biome = defs.get(("BiomeDef", BIOME))
    if biome is not None:
        wild = biome.find("wildAnimals")
        if wild is not None and wild.find("RM_CoolantEel") is not None:
            bad.append("basefinish: RM_CoolantEel is in wildAnimals (the vanilla spawner would strand it on the plate)")
        # DIRECT_SUN_UNIFY_GEOMETRY_ALONE_DECIDES: the deck plate's sun is the planet's one Direct Sun (its high steady sun
        # is strong and its wall shadows short, by geometry alone); the biome carries no sun number of its own.
        sun = [c.tag for li in biome.findall("modExtensions/li") if (li.get("Class") or "").endswith("RM_SunHeatExtension")
               for c in li if c.tag in ("heatKind", "heatOffsetC", "heatScalesWithElevation", "minScaledHeatOffsetC",
                                        "overheadAboveElevationDegrees", "minElevationDegrees", "maxElevationDegrees")]
        if sun:
            bad.append("basefinish: %s carries a per-biome Direct Sun field %s (the sun is the planet's)" % (BIOME, sun))
    patched = set()
    for f in _xml_files(os.path.join(mod_root, "Patches")):
        for op in ET.parse(f).getroot():
            if "MapCommonBase" in (op.findtext("xpath") or ""):
                patched.update((li.text or "").strip() for li in op.iter("li"))
    for step in ("RM_CoolantEelSpawn", "RM_CathedralStrays"):
        if step not in patched:
            bad.append("basefinish: %s is not added to MapCommonBase by any patch (it never runs)" % step)
    srcs = _cs_all(mod_root)
    gates = {
        "RM_GenStep_CoolantEels": ("coolantEelsEnabled", "CathedralBiomeDefName"),
        "RM_GenStep_CathedralStrays": ("straysEnabled", "CathedralBiomeDefName"),
        "RM_IncidentWorker_LineCycle": ("lineCycleEnabled", "TargetBiomeDefName"),
    }
    for cls, (toggle, gate) in gates.items():
        body = _class_body(srcs, cls)
        if not body:
            bad.append("basefinish: class %s not found in Source/" % cls)
            continue
        if toggle not in body:
            bad.append("basefinish: %s ignores its toggle %s" % (cls, toggle))
        if not re.search(r"defName\s*!=\s*%s" % gate, body):
            bad.append("basefinish: %s no longer self-gates to %s" % (cls, BIOME))
    stops = _class_body(srcs, "RM_MapComponent_LineCycle")
    if stops and ("IsColonist" not in stops or "IsMechanoid" not in stops):
        bad.append("basefinish: the line-cycle no longer exempts colonists and hostile mechanoids")
    allsrc = "\n".join(srcs.values())
    for needle, why in (("nameof(Corpse.ButcherProducts)", "the butchered-eel catch"),
                        ("SetLineCycleDrop", "the hum's one-band drop")):
        if needle not in allsrc:
            bad.append("basefinish: %s is gone (%s)" % (needle, why))
    mp = os.path.join(utinni_patches, "WildAnimals_RustCathedral.xml")
    if not os.path.isdir(utinni_patches):
        unmeasured.append("basefinish mynocks: %s not found" % utinni_patches)
    elif not os.path.isfile(mp):
        bad.append("basefinish: WildAnimals_RustCathedral.xml is missing (no mynocks on the campaign tier)")
    else:
        ops = list(ET.parse(mp).getroot())
        ok = False
        for op in ops:
            if op.get("MayRequire"):
                bad.append("basefinish: the mynock patch guards an <Operation> with MayRequire, which the engine ignores")
            if (op.get("Class") == "PatchOperationFindMod"
                    and any((li.text or "").strip() == BESTIARY_NAME for li in op.findall("mods/li"))
                    and any(n.tag == "RSW_Mynock" for n in op.iter())
                    and any('defName="%s"' % BIOME in (x.text or "") for x in op.iter("xpath"))):
                ok = True
        if not ok:
            bad.append("basefinish: the mynock patch no longer adds RSW_Mynock to %s under a FindMod on the bestiary" % BIOME)
        warscar = os.path.join(utinni_patches, "WildAnimals_Warscar.xml")
        if os.path.isfile(warscar) and "WildAnimals_RustCathedral.xml" not in open(warscar, encoding="utf-8").read():
            bad.append("basefinish: WildAnimals_Warscar.xml lost its multi-homing note for the mynock")
    return bad, unmeasured


try:
    _UTILS = os.path.join(HERE, "..", "Utils")
    if os.path.isdir(_UTILS) and _UTILS not in sys.path:
        sys.path.insert(0, _UTILS)
    from modcheck import Suite, ExpectationFailed, RowDone
except ImportError:
    Suite = None


# ---- hull bolts (RUSTCATHEDRAL_HULL_BOLTS_BUILD_1), L0 half of its criteria ---------------------------------------
HULLBOLT_DEFS = (("ThingDef", "RM_HullBolt"), ("PawnKindDef", "RM_HullBolt"), ("ThinkTreeDef", "RM_ThinkTree_HullBolt"),
                 ("JobDef", "RM_HullBoltTell"), ("JobDef", "RM_PryHullBolt"), ("ThoughtDef", "RM_HullBoltsSeen"),
                 ("LetterDef", "RM_HullBoltsDilemma"))
WITNESS_TAG = "RimMandrake.RustCathedral.Hum.RM_CathedralWitnessDef"
HULLBOLT_TOGGLES = ("hullBoltsEnabled", "hullBoltBoardMin", "hullBoltBoardMax", "hullBoltNoneChance", "hullBoltEdgePull",
                    "hullBoltWitnessEnabled", "hullBoltWeightScale", "hullBoltIrritationCap", "hullBoltRealiseDays",
                    "hullBoltRevealDays", "hullBoltPetMemoryEnabled")
# the sheet's ban 1: free-tier player text never names the Cathedral as a listener or explains the mind
_BANNED_WORDS = ("cathedral", "spy", "spies", "listen", "ears", "hears", "watching you")


def hullbolts_problems(mod_root=None):
    """Static reads of the hull bolts: defs present, the resistances the item names, no fight branch, the dance on the
    hull, every witnessed Sell act names its things, the hooks that board/hear/tell exist, every setting is saved and
    read, and no player-facing string names the listener."""
    mod_root = mod_root or HERE
    bad = []
    defs = {}
    witness = []
    for f in _xml_files(os.path.join(mod_root, "Defs")):
        for el in ET.parse(f).getroot():
            if not isinstance(el.tag, str) or not el.findtext("defName"):
                continue
            defs[(el.tag, el.findtext("defName").strip())] = el
            if el.tag == WITNESS_TAG:
                witness.append(el)
    for key in HULLBOLT_DEFS:
        if key not in defs:
            bad.append("hullbolts: %s/%s not defined under Defs/" % key)
    hb = defs.get(("ThingDef", "RM_HullBolt"))
    if hb is not None:
        mult = {li.findtext("damageDef"): float(li.findtext("multiplier") or 1) for li in hb.findall("damageMultipliers/li")}
        for dd in ("Flame", "Burn", "Frostbite", "EMP", "ToxGas"):
            if mult.get(dd, 1.0) > 0.1:
                bad.append("hullbolts: RM_HullBolt damage factor for %s is not <= 0.1" % dd)
        if (hb.findtext("statBases/VacuumResistance") or "").strip() not in ("1", "1.0"):
            bad.append("hullbolts: RM_HullBolt VacuumResistance is not 1 (it would not survive space)")
        if hb.findtext("race/thinkTreeMain") != "RM_ThinkTree_HullBolt":
            bad.append("hullbolts: RM_HullBolt does not run RM_ThinkTree_HullBolt")
        if not any((li.get("Class") or "").endswith("CompProperties_HullBound") for li in hb.findall("comps/li")):
            bad.append("hullbolts: RM_HullBolt lost CompProperties_HullBound (nothing keeps it on the hull)")
        if any((li.get("Class") or "") == "CompProperties_Spawner" for li in hb.findall("comps/li")):
            bad.append("hullbolts: RM_HullBolt spawns things (it would litter the ship)")
    tree = defs.get(("ThinkTreeDef", "RM_ThinkTree_HullBolt"))
    if tree is not None:
        classes = [n.get("Class", "") for n in tree.iter() if n.get("Class")]
        if not any(c.endswith("RM_JobGiver_HullDance") for c in classes):
            bad.append("hullbolts: the hull bolt's think tree lost RM_JobGiver_HullDance")
        if any("Wander" in c for c in classes):
            bad.append("hullbolts: the hull bolt's think tree wanders (it would leave the hull)")
        fights = [c for c in classes if any(w in c for w in _FIGHT_WORDS)]
        if fights:
            bad.append("hullbolts: the hull bolt's think tree carries a fight branch %s" % fights)
    if not witness:
        bad.append("hullbolts: no RM_CathedralWitnessDef (nothing is ever heard)")
    kinds = set()
    for w in witness:
        kind = (w.findtext("kind") or "").strip()
        kinds.add(kind)
        if kind == "Sell" and not w.findall("things/li"):
            bad.append("hullbolts: witness %s is a Sell with no <things> (it would hear every sale)" % w.findtext("defName"))
    for k in ("Sell", "Butcher", "DestroyHullBolt", "PryHullBolt"):
        if k not in kinds:
            bad.append("hullbolts: no witness def of kind %s" % k)
    th = defs.get(("ThoughtDef", "RM_HullBoltsSeen"))
    if th is not None and float(th.findtext("stages/li/baseMoodEffect") or 0) <= 0:
        bad.append("hullbolts: RM_HullBoltsSeen is not a positive memory")
    srcs = _cs_all(mod_root)
    allsrc = "\n".join(srcs.values())
    for needle, why in (("nameof(GravshipUtility.GenerateGravship)", "boarding at liftoff"),
                        ("nameof(Tradeable.ResolveTrade)", "hearing a sale"),
                        ("RM_WitnessKind.Butcher", "hearing a bolt broken down"),
                        ("RM_WitnessKind.DestroyHullBolt", "hearing a hull bolt destroyed"),
                        ("RM_HullBolts.ShipEdgeAnchor", "the plateau bolts drifting to the ship's edge"),
                        ("AddIrritation(m, applied)", "the ledger applied on landing")):
        if needle not in allsrc:
            bad.append("hullbolts: %s is gone (%s)" % (needle, why))
    if not re.search(r"void Witness\([^)]*\)\s*\{[^}]*hullBoltWitnessEnabled", allsrc):
        bad.append("hullbolts: RM_HullBolts.Witness ignores hullBoltWitnessEnabled")
    for cls, toggle in (("RM_HullBolts", "HullBoltsActive"),
                        ("RM_GameComponent_HullBoltWitness", "hullBoltPetMemoryEnabled"),
                        ("RM_GameComponent_HullBoltWitness", "hullBoltIrritationCap"),
                        ("RM_GameComponent_HullBoltWitness", "hullBoltRevealDays"),
                        ("RM_CompHullBound", "hullBoltRealiseDays")):
        body = _class_body(srcs, cls)
        if not body:
            bad.append("hullbolts: class %s not found in Source/" % cls)
        elif toggle not in body:
            bad.append("hullbolts: %s ignores %s" % (cls, toggle))
    modsrc = srcs.get("RustCathedral/RM_RustCathedralMod.cs", "")
    setsrc = srcs.get("Hum/RustCathedralHumSettings.cs", "")
    for t in HULLBOLT_TOGGLES:
        if '"hum_%s"' % t not in modsrc:
            bad.append("hullbolts: setting %s is not saved by the mod's settings" % t)
        if "ref %s" % t not in setsrc.split("DoWindowContents")[-1] and "%s = " % t not in setsrc.split("DoWindowContents")[-1]:
            bad.append("hullbolts: setting %s has no control on the settings screen" % t)
    proj = os.path.join(mod_root, "Source", "Hum", "RimMandrake.RustCathedral.Hum.csproj")
    if os.path.isfile(proj) and 'Include="RM_HullBolts.cs"' not in open(proj, encoding="utf-8").read():
        bad.append("hullbolts: RM_HullBolts.cs is not in the Hum csproj (it compiles into nothing)")
    texts = []
    for key in (("ThingDef", "RM_HullBolt"), ("ThoughtDef", "RM_HullBoltsSeen")):
        el = defs.get(key)
        if el is not None:
            texts += [(t.text or "") for t in el.iter() if t.tag in ("description", "label")]
    raw = ""
    hp = os.path.join(mod_root, "Source", "Hum", "RM_HullBolts.cs")
    if os.path.isfile(hp):
        raw = _nocomment(open(hp, encoding="utf-8").read())
    texts += [m for m in re.findall(r'"((?:[^"\\]|\\.)*)"', raw) if " " in m]
    for t in texts:
        low = t.lower()
        for w in _BANNED_WORDS:
            if re.search(r"\b%s\b" % re.escape(w), low):
                bad.append("hullbolts: player text names the listener (%r in %r)" % (w, t[:60]))
    return bad


WORNBIT_DEFS = (("ThingDef", "RM_WornDrillHead"), ("ThingDef", "RM_RefurbishedDrillHead"), ("JobDef", "RM_Job_UnbitBorehulk"),
                ("JobDef", "RM_Job_RestoreBorehulk"), ("JobDef", "RM_Job_ServiceBorehulk"), ("JobDef", "RM_Job_BorehulkDig"),
                ("QuestScriptDef", "RM_WornBitRefurbishment"), ("WorldObjectDef", "RM_RefurbishYard"),
                ("RimMandrake.RustCathedral.RM_BorehulkRestorationDef", "RM_BorehulkRestoration"),
                ("HistoryEventDef", "RM_WornBitChoiceMade"))
WORNBIT_PARTS = ("RM_RefurbishedDrillHead", "RM_DeadSmartsteel", "ComponentSpacer", "ComponentIndustrial",
                 "RM_CoolantEelCatch", "PowerfocusChip")
WORNBIT_TOGGLES = ("wornBitEnabled", "wornBitMaintenanceEnabled", "wornBitPoliticsEnabled", "wornBitLandingBandEnabled",
                   "wornBitFavoursEnabled", "wornBitFreeBoreEnabled")
RUT_WORNBIT = os.path.join(SRC_ROOT, "RimUtinni", "UtinniPatches", "Patches", "RUT_WornBit_Junkers.xml")
RITES_WORNBIT = os.path.join(SRC_ROOT, "RimUtinni", "Rites", "Source", "Patch_WornBitChoice.cs")
_BUFF_WORDS = ("AddHediff", "health.AddHediff", "HediffMaker", "ApplyThought", "TryGainMemory", "StatOffset")


def wornbit_problems(mod_root=None, rut_patch=None, rites_hook=None):
    """(bad, unmeasured) for the arc's static wiring: defs, masses, parts, tier split, ownership path, tree, toggles."""
    mod_root = mod_root or HERE
    bad, unmeasured = [], []
    defs, roots = {}, []
    for f in _xml_files(os.path.join(mod_root, "Defs")):
        root = ET.parse(f).getroot()
        roots.append(root)
        for el in root:
            n = el.findtext("defName")
            if n:
                defs[(el.tag, n)] = el
    for key in WORNBIT_DEFS:
        if key not in defs:
            bad.append("worn bit: missing %s/%s" % key)
    for name in ("RM_WornDrillHead", "RM_RefurbishedDrillHead"):
        el = defs.get(("ThingDef", name))
        if el is not None:
            try:
                mass = float(el.findtext("statBases/Mass"))
            except (TypeError, ValueError):
                mass = 0
            if mass < 200:
                bad.append("worn bit: %s mass %s is under 200" % (name, mass))
    rest = defs.get(WORNBIT_DEFS[8])
    if rest is not None:
        rows = {c.tag: c.text for c in (rest.find("ingredients") if rest.find("ingredients") is not None else [])}
        if set(rows) != set(WORNBIT_PARTS):
            bad.append("worn bit: restoration parts %s differ from the item's %s" % (sorted(rows), sorted(WORNBIT_PARTS)))
        for k, v in (("RM_DeadSmartsteel", "12"), ("ComponentSpacer", "6"), ("ComponentIndustrial", "3"), ("RM_CoolantEelCatch", "2")):
            if rows.get(k) != v:
                bad.append("worn bit: restoration wants %s of %s, the item says %s" % (rows.get(k), k, v))
    hulk = defs.get(("ThingDef", "RM_Borehulk"))
    if hulk is not None:
        comps = hulk.find("comps")
        if comps is None or comps.get("Inherit") != "False":
            bad.append("worn bit: RM_Borehulk inherits CompOverseerSubject; a kept hulk would demand a mechanitor")
        elif any("Overseer" in (li.get("Class") or "") for li in comps):
            bad.append("worn bit: RM_Borehulk carries an overseer comp")
    tree = defs.get(("ThinkTreeDef", "RM_ThinkTree_Borehulk"))
    tree_classes = [] if tree is None else [e.get("Class") or "" for e in tree.iter("li")]
    if not any(c.endswith("RM_JobGiver_BorehulkWork") for c in tree_classes):
        bad.append("worn bit: the think tree gives no dig job")
    # the free tier's patch, then the campaign's move
    patch = os.path.join(mod_root, "Patches", "RM_WornBit.xml")
    text = open(patch, encoding="utf-8").read() if os.path.isfile(patch) else ""
    for need in ('FactionDef[defName="Pirate"]', "RM_DrillRefurbisherExtension", 'defName="CommsConsole"', "RM_CompProperties_BorehulkFavour",
                 'defName="RM_SacredWall_Conduit"', "RM_SacredCellExtension"):
        if need not in text:
            bad.append("worn bit: Patches/RM_WornBit.xml lacks %s" % need)
    rut_patch = rut_patch or RUT_WORNBIT
    if os.path.isfile(rut_patch):
        text = open(rut_patch, encoding="utf-8").read()
        for need in ('PatchOperationRemove', 'FactionDef[defName="Pirate"]', 'FactionDef[defName="RUT_Jawa_Junkers"]',
                     'FactionDef[defName="RUT_Jawa_FreeDroidEnclaves"]', "RM_NeutralDroidsExtension", "Scraplord"):
            if need not in text:
                bad.append("worn bit: campaign patch lacks %s" % need)
        if re.search(r"<Operation[^>]*MayRequire", text):
            bad.append("worn bit: MayRequire on a top-level Operation is ignored")
    else:
        unmeasured.append("campaign patch not found at %s" % rut_patch)
    rites_hook = rites_hook or RITES_WORNBIT
    if os.path.isfile(rites_hook):
        text = open(rites_hook, encoding="utf-8").read()
        for need in ('"The Worn Bit"', "God.Ohm", "God.MobUnloo", "God.Ozzik", '"Announce"', "Regard would-be"):
            if need not in text:
                bad.append("worn bit: Rites hook lacks %s" % need)
    else:
        unmeasured.append("Rites hook not found at %s" % rites_hook)
    # settings: every toggle has a real read; no buff anywhere in the arc's source
    srcs = _cs_all(mod_root)
    arc = {k: v for k, v in srcs.items() if "RM_WornBit" in os.path.basename(k)} if isinstance(srcs, dict) else {}
    joined = "\n".join(arc.values())
    if not joined:
        bad.append("worn bit: probe found no RM_WornBit source (sanity)")
    for tog in WORNBIT_TOGGLES:
        if ("RM_RustCathedralSettings." + tog) not in _nocomment(joined + _read_opt(mod_root)):
            bad.append("worn bit: toggle %s is read by nothing" % tog)
    for w in _BUFF_WORDS:
        if w in _nocomment(joined):
            bad.append("worn bit: %s in the arc's source; no stage may buff a colonist" % w)
    return bad, unmeasured


# ---- the worn_bit chain's judges: one proof line in, a problem string or None out, so the selftest can feed them bad lines ----

# What each toggle's OFF must remove, and nothing else (ProofToggle's keys).
WORNBIT_TOGGLE_EFFECTS = {
    "wornBitEnabled": ("unbit", "dig", "freeBore"),
    "wornBitMaintenanceEnabled": ("stops", "service"),
    "wornBitPoliticsEnabled": ("politics",),
    "wornBitLandingBandEnabled": ("landing",),
    "wornBitFavoursEnabled": ("favour",),
    "wornBitFreeBoreEnabled": ("freeBore",),
}
FREE_BORE_TICKS = 60000
KEPT_DIG_TICKS = 6000


def wb_kv(line):
    w = line.split()
    return {w[i]: w[i + 1] for i in range(1, len(w) - 1, 2)}


def _wb_float(v, key):
    try:
        return float(v.get(key))
    except (TypeError, ValueError):
        return None


def wb_defs_problem(line):
    v = wb_kv(line)
    if v.get("restorationDefs") != "1":
        return "RM_BorehulkRestorationDef count is not one: " + line
    for k in ("wornMass", "refurbishedMass"):
        if (_wb_float(v, k) or 0) < 200:
            return "%s under 200: %s" % (k, line)
    return None


def wb_stage1_problem(line):
    v = wb_kv(line)
    if not line.startswith("STAGE1") or _wb_float(v, "lone") != 0 or (_wb_float(v, "two") or 0) <= 0:
        return "lone/two gate wrong: " + line
    if v.get("band") != "2" or _wb_float(v, "stopped") != _wb_float(v, "two"):
        return "band 2 did not stop the work: " + line
    if v.get("state") != "Unbitted" or v.get("heads") != "1" or v.get("quests") != "1" or v.get("yards") != "1":
        return "completion reads wrong: " + line
    if v.get("yardCarries") != "True":
        return "the yard's faction carries no RM_DrillRefurbisherExtension: " + line
    want = ("RUT_Jawa_Junkers", "False") if v.get("campaign") == "True" else ("Pirate", "True")
    if (v.get("yardfaction"), v.get("pirateCarries")) != want:
        return "refurbisher should be %s with Pirate carrying=%s: %s" % (want[0], want[1], line)
    return None


def wb_yard_problem(line):
    v = wb_kv(line)
    days = _wb_float(v, "days")
    if days is None or _wb_float(v, "timer") != days * 60000:
        return "the timer is not the setting's days: " + line
    if v.get("staged") != "Refurbishing" or v.get("after") != "Failed" or v.get("yard") != "gone" or v.get("quest") != "EndedFailed":
        return "attacking did not end the quest with the head lost: " + line
    return None


def wb_gate_problem(line):
    rows = line.split(" | ")
    if rows[0] != "GATE all:null order:offered":
        return "with every item present the order is not offered: " + rows[0]
    if len(rows) - 1 != len(WORNBIT_PARTS):
        return "%d item rows, the def has %d: %s" % (len(rows) - 1, len(WORNBIT_PARTS), line)
    for part, row in zip(sorted(WORNBIT_PARTS), sorted(rows[1:])):
        if not row.startswith(part + ":missing") or "order:refused" not in row or "named:True" not in row:
            return "item %s absent should refuse naming it: %s" % (part, row)
    return None


def wb_branch_problem(line, keep, base_irritation, multiplier):
    """The irritation multiple comes from the settings, not from the proof's own arithmetic."""
    v = wb_kv(line)
    if v.get("state") != "Restored":
        return "state: " + line
    want = base_irritation * multiplier
    got = _wb_float(v, "irritationDelta")
    if got is None or abs(got - want) > 1e-3:
        return "irritation moved %s, the settings say %s: %s" % (got, want, line)
    if keep:
        if "Player" not in v.get("faction", ""):
            return "keep faction: " + line
        if v.get("controllable") != "False" or v.get("mayDigAfter5d") != "False" or v.get("hostile") != "False":
            return "kept hulk after 5 days unserviced: " + line
        if v.get("gizmos") != "3" or v.get("floats") != "1":
            return "kept orders: " + line
    elif v.get("faction") != "null" or v.get("gizmos") != "0" or v.get("floats") != "0" or v.get("draftable") != "False":
        return "a freed hulk reads as ordered: " + line
    return None


def wb_goodwill_problem(line, base_goodwill, multiplier):
    v = wb_kv(line)
    want = int(round(base_goodwill * multiplier))
    if v.get("goodwillDelta") != str(want):
        return "goodwill moved %s, the settings say %s: %s" % (v.get("goodwillDelta"), want, line)
    return None


def wb_dig_problem(line, sacrilege):
    v = wb_kv(line)
    if v.get("left") != "0" or v.get("sacred") != "1" or v.get("warned") != "1" or v.get("plateOnly") != "True":
        return line
    if v.get("standingDelta") != str(-sacrilege):
        return "a sacred cell did not cost %s standing: %s" % (sacrilege, line)
    return None


def wb_timed_problem(line, keep):
    v = wb_kv(line)
    mined = _wb_float(v, "mined")
    if mined is None:
        return "no count: " + line
    if keep:
        if v.get("plateLeft") != "0" or mined != 3:
            return "the dig area did not count down to 0: " + line
    elif mined < 1 or v.get("sacredMined") != "0" or v.get("sacredLeft") != "1":
        return "a freed hulk must bore at least one plate and no sacred cell: " + line
    return None


def wb_nobuff_problem(line):
    v = wb_kv(line)
    if v.get("changed") != "0" or (_wb_float(v, "colonists") or 0) < 1 or v.get("stages") != "6":
        return line
    return None


def wb_toggle_problem(base, line, toggle):
    base_v, off = wb_kv(base), wb_kv(line)
    if not base_v or any(x != "1" for x in base_v.values()):
        return "the baseline does not show every effect: " + base
    lost = sorted(k for k in base_v if off.get(k) != "1")
    want = sorted(WORNBIT_TOGGLE_EFFECTS[toggle])
    if lost != want:
        return "%s off removed %s, it owns %s: %s" % (toggle, lost, want, line)
    return None


def _read_opt(mod_root):
    p = os.path.join(mod_root, "Source", "RustCathedral", "RM_CompBorehulkDrill.cs")
    return open(p, encoding="utf-8").read() if os.path.isfile(p) else ""


# ---- base finish, live half (RUSTCATHEDRAL_BASE_FINISH_BUILD_1 A5, A7, A8, A9) --------------------------------------
# (composite the row sets, the band RM_RustCathedralAttitude's thresholds 10/30/55/80 give it, the band shown during a roll)
LINE_CYCLE_BANDS = ((20.0, 1, 0), (42.0, 2, 1), (67.0, 3, 2), (95.0, 4, 4))
STRAY_EDGE_BAND = 8
EEL_TICKS, EEL_LOOKS = 5000, 10
REGEN_WAIT_S = 300.0


def bf_line_cycle(line):
    """RM_MapComponent_LineCycle.ProofState's line -> (active, band shown), or None when it is not that line."""
    m = re.match(r"LINECYCLE active (True|False) \| .*\| band (-?\d+)$", line or "")
    return (m.group(1) == "True", int(m.group(2))) if m else None


def bf_scaria(pawns, dead):
    """The pawns the stray GenStep made (it is the only step that gives an animal scaria), corpses or living."""
    return [p for p in pawns if bool(p.get("dead")) == dead
            and any(h.get("def") == "Scaria" for h in ((p.get("health") or {}).get("hediffs") or []))]


def bf_at_edge(p, size):
    return min(p["x"], p["z"], size[0] - 1 - p["x"], size[1] - 1 - p["z"]) < STRAY_EDGE_BAND


def _build_suite():
    suite = Suite("RustCathedral")
    suite.toggles = sorted(n for (_t, n), (ty, _v) in settings_fields().items() if ty == "bool")

    def _live(t):
        return t.session is not None and not t.upstream_failed

    def _unmeasured(t, why):
        t.upstream_reason = "UNMEASURED: " + why
        t.upstream_failed = True

    def _raw(t, typ, action, field, value=None):
        if value is not None:
            r = t.session.call("jawa/mod_settings_field", typeName=typ, action=action, field=field, value=str(value))
        else:
            r = t.session.call("jawa/mod_settings_field", typeName=typ, action=action, field=field)
        return r if isinstance(r, dict) else {}

    def _same(ty, a, b):
        if ty == "bool":
            return str(a).lower() == str(b).lower()
        if ty == "string":
            return str(a) == str(b)
        try:
            return abs(float(a) - float(b)) <= 1e-4 * max(1.0, abs(float(b)))
        except (TypeError, ValueError):
            return False

    def _flat(o):
        if isinstance(o, dict):
            for k, v in o.items():
                yield str(k)
                for x in _flat(v):
                    yield x
        elif isinstance(o, (list, tuple)):
            for v in o:
                for x in _flat(v):
                    yield x
        elif o is not None:
            yield str(o)

    @suite.chain("defs_resolve")
    def defs_resolve(t):
        with t.component("control_probe_can_say_absent", beyond_toggle=True):
            r = t.bridge_call("jawa/get_defs", defs=CONTROL_ABSENT, fields="defName", limit=2)
            if _live(t):
                if not isinstance(r, dict) or r.get("success") is False:
                    raise ExpectationFailed("get_defs failed outright on the control: %r" % r)
                if int(r.get("foundCount", 0)) != 0 or not r.get("notFound"):
                    raise ExpectationFailed("control def reads as present: %r" % r)
        with t.component("every_shipped_def_resolves", beyond_toggle=True):
            names = ["%s/%s" % p for p in PLAIN]
            missing, ok = [], 0
            for i in range(0, len(names), 40):
                r = t.bridge_call("jawa/get_defs", defs=";".join(names[i:i + 40]), fields="defName", limit=60)
                if not _live(t):
                    continue
                if not isinstance(r, dict) or r.get("success") is False:
                    raise ExpectationFailed("get_defs failed: %r" % r)
                missing.extend(r.get("notFound") or [])
                ok += int(r.get("foundCount", 0))
            if _live(t) and (missing or ok != len(names)):
                raise ExpectationFailed("%d of %d defs resolved; notFound=%r" % (ok, len(names), missing[:8]))
        with t.component("namespaced_attitude_def_resolves", beyond_toggle=True):
            for ty, nm in NAMESPACED:
                short = ty.rsplit(".", 1)[1]
                # LIVE 2026-10-03: a custom def type resolves only by its FULL namespaced name (the short one is notFound
                # though the def is loaded: get_def "RimMandrake.RustCathedral.Hum.RM_BiomeAttitudeDef" finds it).
                r = t.bridge_call("jawa/get_defs", defs="%s/%s" % (ty, nm), fields="defName", limit=2)
                if not _live(t):
                    continue
                if not isinstance(r, dict) or r.get("success") is False:
                    _unmeasured(t, "get_defs cannot take the custom def type %s: %s" % (short, str(r)[:140]))
                    return
                if int(r.get("foundCount", 0)) != 1:
                    raise ExpectationFailed("%s/%s did not resolve: %r" % (short, nm, r))

    @suite.chain("settings_roundtrip")
    def settings_roundtrip(t):
        fields = settings_fields()
        with t.component("settings_probe_finds_fields_in_all_three_classes", beyond_toggle=True):
            if len(fields) < 14 or len(set(k[0] for k in fields)) != 3:
                raise ExpectationFailed("settings probe found %d fields in %d classes (blind regex)" % (len(fields), len(set(k[0] for k in fields))))
        for (typ, field), (ty, _dv) in sorted(fields.items()):
            with t.component("%s_%s_round_trips" % (typ.rsplit(".", 1)[1].replace("RustCathedral", "")[:8] or "own", field),
                             toggle=(field if ty == "bool" else None), beyond_toggle=(ty != "bool")):
                if not _live(t):
                    continue
                old = raw_old = _raw(t, typ, "get", field).get("value")
                if old is None and ty == "string":
                    # LIVE 2026-10-08: crossBiomeBiomeList defaults to "" and the bridge reports an empty string as
                    # no value. The set/read-back below still proves the field is registered; a missing field fails there.
                    old = ""
                if old is None:
                    raise ExpectationFailed("%s.%s: get returned no value" % (typ, field))
                if ty == "bool":
                    new = "False" if str(old).lower() == "true" else "True"
                elif ty == "string":
                    new = "zz_probe"
                elif ty == "int":
                    new = str(int(float(old)) + 1)       # an Int32 field refuses "25.0" (LIVE 2026-10-03)
                else:
                    new = str(float(old) + 1.0)
                try:
                    if not _raw(t, typ, "set", field, new).get("success"):
                        raise ExpectationFailed("%s.%s: set failed" % (typ, field))
                    back = _raw(t, typ, "get", field).get("value")
                    if not _same(ty, back, new):
                        raise ExpectationFailed("%s.%s: wrote %s, read %r" % (typ, field, new, back))
                finally:
                    _raw(t, typ, "set", field, old)
                back = _raw(t, typ, "get", field).get("value")
                # LIVE 2026-11-03: restoring "" reads back None, the same no-value reading the default gave before the
                # write (the bridge reports "" as no value). Restored means "reads exactly as it read before the probe".
                if not (back == raw_old or _same(ty, back, old)):
                    raise ExpectationFailed("%s.%s did not restore to %r (read %r)" % (typ, field, old, back))

    @suite.chain("biome_wiring")
    def biome_wiring(t):
        b = _biome()
        want_animals = [c.tag for c in b.find("wildAnimals")]
        want_fish = [c.tag for ft in b.find("fishTypes") for c in ft]
        want_rock = [li.text.strip() for li in b.find("forceRockTypes")]
        with t.component("animal_density_positive_and_deep_read_succeeds", beyond_toggle=True):
            r = t.bridge_call("jawa/get_defs", defs="BiomeDef/" + BIOME, fields="animalDensity,plantDensity,maxFishPopulation,workerClass", deep=True, limit=2)
            if _live(t):
                rows = (r or {}).get("defs") or []
                if not isinstance(r, dict) or r.get("success") is False or not rows:
                    raise ExpectationFailed("could not read %s: %r" % (BIOME, r))
                f = rows[0].get("fields") or {}
                try:
                    ad = float(f.get("animalDensity"))
                except (TypeError, ValueError):
                    _unmeasured(t, "get_defs did not return a numeric animalDensity: %r" % (f,))
                    raise RowDone
                if not ad > 0:
                    raise ExpectationFailed("animalDensity %s: the whole roster would never spawn" % ad)
        with t.component("roster_fish_and_rock_rows_present", beyond_toggle=True):
            r = t.bridge_call("jawa/get_defs", defs="BiomeDef/" + BIOME, fields="wildAnimals,fishTypes,forceRockTypes,wildPlants", deep=True, limit=2)
            if _live(t):
                rows = (r or {}).get("defs") or []
                if not isinstance(r, dict) or r.get("success") is False or not rows:
                    raise ExpectationFailed("could not read %s: %r" % (BIOME, r))
                f = rows[0].get("fields") or {}
                blob = "|".join(_flat({k: f.get(k) for k in ("wildAnimals", "fishTypes", "forceRockTypes")}))
                if not f or all(f.get(k) in (None, "") for k in ("wildAnimals", "fishTypes", "forceRockTypes")):
                    _unmeasured(t, "get_defs did not serialise the roster fields: %r" % (list(f)[:6],))
                    raise RowDone
                # LIVE 2026-10-03: get_defs renders a BiomeAnimalRecord without the animal's name (3 shipped animals read
                # "missing"); the animals come from jawa/biome_probe, fish and rock rows still from the blob.
                pr = t.bridge_call("jawa/biome_probe", biomes=BIOME, animals=True, limit=100)
                brows = (((pr or {}).get("biomes") or [{}])[0].get("animals") or []) if isinstance(pr, dict) else []
                names = set(a.get("defName") for a in brows)
                if not names:
                    _unmeasured(t, "biome_probe returned no roster for %s: %s" % (BIOME, str(pr)[:140]))
                    raise RowDone
                missing = [n for n in want_animals if n not in names] + [n for n in want_fish + want_rock if n not in blob]
                if missing:
                    raise ExpectationFailed("biome lacks rows the XML ships: %s" % missing)
        with t.component("wild_plants_stay_empty_ruled_zero", beyond_toggle=True):
            r = t.bridge_call("jawa/biome_probe", biomes=BIOME)
            if _live(t):
                if not isinstance(r, dict) or r.get("success") is False:
                    _unmeasured(t, "biome_probe could not be asked: %s" % str(r)[:140])
                    raise RowDone
                rows = r.get("biomes") or []
                row = next((x for x in rows if x.get("defName") == BIOME or x.get("biome") == BIOME), rows[0] if len(rows) == 1 else None)
                if row is None or "plants" not in row:
                    _unmeasured(t, "biome_probe returned no plants list for %s: %s" % (BIOME, str(r)[:140]))
                    raise RowDone
                if row.get("plants"):
                    raise ExpectationFailed("%s now lists wild plants %r: ruled zero (frozen sheet ban 7)" % (BIOME, row.get("plants")))
        with t.component("wall_scatter_steps_on_map_common_base", beyond_toggle=True):
            steps = [n for ty, n in SHIPPED if ty == "GenStepDef"]
            r = t.bridge_call("jawa/get_defs", defs="MapGeneratorDef/MapCommonBase", fields="genSteps", deep=True, limit=2)
            if _live(t):
                rows = (r or {}).get("defs") or []
                if not isinstance(r, dict) or r.get("success") is False or not rows or "genSteps" not in (rows[0].get("fields") or {}):
                    _unmeasured(t, "get_defs did not serialise MapCommonBase.genSteps (the patch is a plain PatchOperationAdd): %s" % str(r)[:140])
                    return
                blob = "|".join(_flat(rows[0]["fields"]["genSteps"]))
                miss = [s for s in steps if s not in blob]
                if miss:
                    raise ExpectationFailed("MapCommonBase.genSteps lacks %s: the wall patch did not apply" % miss)

    @suite.chain("hum_attitude")
    def hum_attitude(t):
        with t.component("attitude_def_targets_this_biome", beyond_toggle=True):
            r = t.bridge_call("jawa/get_defs", defs="RimMandrake.RustCathedral.Hum.RM_BiomeAttitudeDef/RM_RustCathedralAttitude", fields="targetBiome,bandThresholds", deep=True, limit=2)
            if _live(t):
                rows = (r or {}).get("defs") or []
                if not isinstance(r, dict) or r.get("success") is False or not rows:
                    _unmeasured(t, "get_defs cannot read the custom attitude def: %s" % str(r)[:140])
                    return
                f = rows[0].get("fields") or {}
                if BIOME not in "|".join(_flat(f.get("targetBiome"))):
                    raise ExpectationFailed("attitude def targetBiome is %r, not %s" % (f.get("targetBiome"), BIOME))
                bands = [x for x in _flat(f.get("bandThresholds")) if re.fullmatch(r"-?\d+(\.\d+)?", x)]
                if len(bands) != 4:
                    raise ExpectationFailed("attitude def should carry four band thresholds (five bands), read %r" % bands)

    @suite.chain("harmony_gates")
    def harmony_gates(t):
        for typ, meth, owner, why in HARMONY:
            with t.component("%s_%s_patched_by_%s" % (typ, meth, owner.rsplit(".", 1)[1]), beyond_toggle=True):
                r = t.bridge_call("jawa/harmony_patches", typeName=typ, methodName=meth)
                if _live(t):
                    if not isinstance(r, dict) or r.get("success") is not True or r.get("harmonyError"):
                        _unmeasured(t, "harmony_patches could not be asked: %s" % str(r)[:160])
                        raise RowDone
                    owners = []
                    for m in (r.get("methods") or []):
                        for kind in ("prefixes", "postfixes", "transpilers", "finalizers"):
                            owners.extend(p.get("owner") for p in (m.get(kind) or []))
                    if owner not in owners:
                        raise ExpectationFailed("%s.%s carries no patch from %s (%s); owners: %s"
                                                % (typ, meth, owner, why, sorted(set(o for o in owners if o))[:8]))

    @suite.chain("roach_gate")
    def roach_gate(t):
        with t.component("think_tree_carries_cleaning_toggle_node", toggle="roachCleaningEnabled"):
            r = t.bridge_call("jawa/get_defs", defs="ThinkTreeDef/RM_ThinkTree_CathedralRoach", fields="thinkRoot", deep=True, limit=2)
            if _live(t):
                rows = (r or {}).get("defs") or []
                if not isinstance(r, dict) or r.get("success") is False or not rows or "thinkRoot" not in (rows[0].get("fields") or {}):
                    _unmeasured(t, "get_defs did not serialise the think tree: %s" % str(r)[:140])
                    return
                blob = "|".join(_flat(rows[0]["fields"]["thinkRoot"]))
                if "depth limit reached" in blob and "RM_ThinkNode_ConditionalRoachCleaningEnabled" not in blob:
                    # LIVE 2026-10-03: get_defs stops at ~3 nodes deep, the toggle node sits below that; not a verdict.
                    _unmeasured(t, "get_defs cannot read the think tree past its depth limit; the toggle node is below it")
                    return
                if "RM_ThinkNode_ConditionalRoachCleaningEnabled" not in blob:
                    raise ExpectationFailed("the roach tree no longer carries the cleaning toggle node (the toggle gates nothing)")

    def _hum(t, method, args):
        kw = dict(type="RimMandrake.RustCathedral.Hum.RM_RustCathedralHumProof", method=method)
        if args is not None:
            kw["args"] = args
        r = t.bridge_call("jawa/static_call", **kw)
        return str((r or {}).get("result", "")) if isinstance(r, dict) else ""

    def _wb(t, method, args=None):
        """The proof's line; a game that cannot answer, or a proof that refuses, is UNMEASURED and names why."""
        kw = dict(type="RimMandrake.RustCathedral.RM_WornBitProof", method=method)
        if args is not None:
            kw["args"] = args
        r = t.bridge_call("jawa/static_call", **kw)
        if not _live(t):
            return ""
        line = str((r or {}).get("result", "")) if isinstance(r, dict) else ""
        if not line or "refused:" in line:
            _unmeasured(t, "%s(%s) gave no reading: %s" % (method, args or "", (line or str(r))[:160]))
        return line

    def _wb_set(t, field):
        """A setting's live value, read through the settings tool rather than from the proof that uses it."""
        if not _live(t):
            return 0.0
        got = _raw(t, OWN_SETTINGS, "get", field).get("value")
        try:
            return float(got)
        except (TypeError, ValueError):
            _unmeasured(t, "mod_settings_field gave no number for %s: %r" % (field, got))
            return 0.0

    def _judged(t, problem):
        if _live(t) and problem:
            raise ExpectationFailed(problem)

    @suite.chain("worn_bit", tick_cap=FREE_BORE_TICKS + KEPT_DIG_TICKS + 2000)
    def worn_bit(t):
        """Every row runs on a loaded map with a colonist who can craft. With no session the first row says so and the rest
        record UNMEASURED naming it; the campaign's own rows live in src/RimUtinni/Rites/validation.py (worn_bit_gods)."""
        with t.component("live_game_present", beyond_toggle=True):
            if t.session is None:
                _unmeasured(t, "worn_bit needs a live game: a loaded map with a colonist who can craft, mandrake.rm.rustcathedral deployed, "
                               "jawa/static_call and jawa/mod_settings_field on the bridge; game time for the two timed rows "
                               "(WORN_BIT_LIVE_PROVE_UNMET_GAME)")
        with t.component("defs_resolve_and_heads_heavy", beyond_toggle=True):
            r = t.bridge_call("jawa/get_defs", defs=";".join("%s/%s" % k for k in WORNBIT_DEFS if "." not in k[0]), fields="defName", limit=20)
            if _live(t) and isinstance(r, dict) and r.get("notFound"):
                raise ExpectationFailed("worn bit defs absent: %s" % r.get("notFound"))
            line = _wb(t, "ProofDefs")
            _judged(t, _live(t) and wb_defs_problem(line))
        with t.component("stage1_lone_worker_two_workers_band_stop_quest_yard", beyond_toggle=True):
            line = _wb(t, "ProofStage1")
            _judged(t, _live(t) and wb_stage1_problem(line))
        with t.component("yard_timer_and_attack_ends_quest", beyond_toggle=True):
            line = _wb(t, "ProofYard")
            _judged(t, _live(t) and wb_yard_problem(line))
        with t.component("restoration_offered_and_refuses_naming_the_missing_item", beyond_toggle=True):
            line = _wb(t, "ProofRestoreGate")
            _judged(t, _live(t) and wb_gate_problem(line))
        keep_line = free_line = ""
        with t.component("keep_branch", beyond_toggle=True):
            keep_line = _wb(t, "ProofBranch", args="true")
            base, mult = _wb_set(t, "wornBitKeepIrritation"), _wb_set(t, "wornBitPoliticalMultiplier")
            _judged(t, _live(t) and wb_branch_problem(keep_line, True, base, mult))
        with t.component("kept_dig_counts_down_and_sacred_cell_recorded_free_bore_plate_only", beyond_toggle=True):
            line = _wb(t, "ProofDig")
            sacrilege = int(_wb_set(t, "wornBitSacrilegeStanding"))
            _judged(t, _live(t) and wb_dig_problem(line, sacrilege))
        with t.component("kept_dig_area_empties_over_game_time", beyond_toggle=True):
            _wb(t, "ProofTimedBegin", args="true")
            if _live(t):
                t.wait_ticks(KEPT_DIG_TICKS)
            line = _wb(t, "ProofTimedEnd")
            _judged(t, _live(t) and wb_timed_problem(line, True))
        with t.component("free_branch", beyond_toggle=True):
            free_line = _wb(t, "ProofBranch", args="false")
            base, mult = _wb_set(t, "wornBitFreeIrritation"), _wb_set(t, "wornBitPoliticalMultiplier")
            _judged(t, _live(t) and wb_branch_problem(free_line, False, base, mult))
        with t.component("free_bores_plate_never_sacred_over_60000_ticks", beyond_toggle=True):
            _wb(t, "ProofTimedBegin", args="false")
            if _live(t):
                t.wait_ticks(FREE_BORE_TICKS)
            line = _wb(t, "ProofTimedEnd")
            _judged(t, _live(t) and wb_timed_problem(line, False))
        with t.component("no_stage_buffs_a_colonist", beyond_toggle=True):
            line = _wb(t, "ProofNoBuff")
            _judged(t, _live(t) and wb_nobuff_problem(line))
        base_line = ""
        with t.component("toggles_baseline_shows_every_effect", beyond_toggle=True):
            base_line = _wb(t, "ProofToggle", args="none")
            kv = wb_kv(base_line)
            _judged(t, _live(t) and (not kv or any(x != "1" for x in kv.values())) and "baseline: " + base_line)
        for toggle in WORNBIT_TOGGLES:
            with t.component("toggle_off_removes_exactly_its_effect_" + toggle, toggle=toggle):
                line = _wb(t, "ProofToggle", args=toggle)
                _judged(t, _live(t) and wb_toggle_problem(base_line, line, toggle))
        # Last, because the free tier stops here: no faction carries RM_NeutralDroidsExtension without the campaign patch.
        with t.component("droid_goodwill_moved_by_the_multiple", beyond_toggle=True):
            if _live(t):
                if wb_kv(keep_line).get("droids") == "none":
                    _unmeasured(t, "needs the campaign list: RUT_Jawa_FreeDroidEnclaves in the world carrying RM_NeutralDroidsExtension; "
                                   "the free tier has no such faction, so no goodwill line applies")
                else:
                    mult = _wb_set(t, "wornBitPoliticalMultiplier")
                    keep_gw, free_gw = _wb_set(t, "wornBitKeepGoodwill"), _wb_set(t, "wornBitFreeGoodwill")
                    _judged(t, _live(t) and (wb_goodwill_problem(keep_line, keep_gw, mult) or wb_goodwill_problem(free_line, free_gw, mult)))

    @suite.chain("map_mechanics")
    def map_mechanics(t):
        for name, toggle, why in (
            ("bolts_dance_and_freeze_with_the_hum", "boltDanceEnabled",
             "the bolt dance and the freeze at the worst band read the attitude value per tick on a living bolt; needs a generated "
             "RM_RustCathedral map (or a spawned bolt plus an attitude read tool) and game time"),
            ("eel_fishing_consequence", "fishingPricingEnabled",
             "a catch consequence needs a fishing job on a river of a generated Cathedral map"),
            ("deep_drill_response_replaces_infestation", "drillResponseEnabled",
             "the response incident fires from a deep drill on the Cathedral; fire_incident dry-run reports success=False with "
             "canFireNow=False, so no honest read exists"),
            ("wall_tiers_laid_at_mapgen", "wallTiersEnabled",
             "no row reads the wall scatter yet: deck plate, dead smartsteel and sacred walls exist only on a map GENERATED as "
             "RM_RustCathedral, which `%s` makes" % SITE_COMMAND),
            ("hum_commentary_and_goodwill_drain", "goodwillDrainEnabled",
             "the timed drain (-1 standing per 4 hours at the worst band) needs hours of game time; one drain step is proved in calm_bands_reachable"),
        ):
            was_failed = t.upstream_failed
            with t.component(name, toggle=toggle):
                if _live(t):
                    _unmeasured(t, why)
            if not was_failed:
                t.upstream_failed = False  # independent unmeasured placeholder; must not blank later rows or real proofs
        with t.component("watched_pricing_and_kill_irritation", toggle="boltWatchedPricingEnabled"):
            text = _hum(t, "ProofWatched", "true")
            if _live(t):
                if not text.startswith("WATCHED"):
                    _unmeasured(t, "ProofWatched gave no answer: %r" % text[:160]); raise RowDone
                if "kill +15.0" not in text:
                    raise ExpectationFailed("kill +15 expected (RM_WatchedBolts): %s" % text)
            off = _hum(t, "ProofWatched", "false")
            if _live(t) and "kill +0.0" not in off:
                raise ExpectationFailed("boltWatchedPricingEnabled off still raised irritation: %s" % off)
        with t.component("hum_value_ladder_and_hysteresis", beyond_toggle=True):
            text = _hum(t, "ProofLadder", None)
            if _live(t):
                if not text.startswith("LADDER"):
                    _unmeasured(t, "ProofLadder gave no answer: %r" % text[:160]); raise RowDone
                g = float(text.split("standing ")[1].split(" |")[0])
                w = float(text.split("weight ")[1].split(" |")[0])
                th, margin, layers = [10.0, 30.0, 55.0, 80.0], 6.0, 3
                floor = max(0.0, min(100.0, -g * w))
                expect, prev = [], 0
                for c in (0, 10, 30, 55, 80, 77, 73, 52, 48):
                    comp = max(floor, float(c))
                    raw = sum(1 for x in th if comp >= x)
                    if raw < prev and prev - 1 < len(th) and comp >= th[prev - 1] - margin:
                        raw = prev
                    prev = raw
                    expect.append("%d:%d/%d" % (c, raw, 0 if raw >= len(th) else min(raw + 1, layers)))
                got = text.split("up ")[1].split(" |")[0].split(",") + text.split("down ")[1].split(",")
                if got != expect:
                    raise ExpectationFailed("band/layer ladder %s != the def's thresholds/hysteresis %s (%s)" % (got, expect, text))
        with t.component("calm_bands_reachable", beyond_toggle=True):
            # LIVE question, not a tautology: the composite subtracts the attitude component's own standing x
            # weight (RUSTCATHEDRAL_GOODWILL_FLOOR_1 -- it used to read the permanentEnemy Mechanoid faction's
            # goodwill, which cannot move). A standing low enough to floor the composite at >= 10 makes bands
            # 0-1 unreachable, and the worst-band drain must actually move the value the composite reads.
            text = _hum(t, "ProofLadder", None)
            if _live(t):
                if not text.startswith("LADDER"):
                    _unmeasured(t, "ProofLadder gave no answer: %r" % text[:160]); raise RowDone
                g = float(text.split("standing ")[1].split(" |")[0])
                w = float(text.split("weight ")[1].split(" |")[0])
                if -g * w >= 10.0:
                    raise ExpectationFailed("standing %d x weight %.2f puts the composite floor at %.0f: the calm bands (0-1) "
                                            "are unreachable (RUSTCATHEDRAL_GOODWILL_FLOOR_1)" % (g, w, -g * w))
            drain = _hum(t, "ProofDrain", None)
            if _live(t):
                if not drain.startswith("DRAIN"):
                    _unmeasured(t, "ProofDrain gave no answer: %r" % drain[:160]); raise RowDone
                a, b = (int(x) for x in drain.split("standing ")[1].split(" |")[0].split(" -> "))
                d = int(drain.split("expected ")[1])
                if b - a != max(d, -100 - a):
                    raise ExpectationFailed("one worst-band drain step moved standing %d -> %d, expected %+d: the drain does "
                                            "not move the value the composite reads (RUSTCATHEDRAL_GOODWILL_FLOOR_1)" % (a, b, d))
        with t.component("roach_eats_filth", toggle="roachCleaningEnabled"):
            if _live(t):
                _unmeasured(t, "a roach seeking filth needs a spawned roach, filth and a ticked map; the think-tree wiring is read in roach_gate")

    def _reply(t, tool, **kw):
        """The tool's reply; a game that cannot answer is UNMEASURED and names the tool."""
        r = t.bridge_call(tool, **kw)
        if not isinstance(r, dict) or r.get("success") is False:
            _unmeasured(t, "%s could not be asked: %s" % (tool, str(r)[:200]))
            raise RowDone
        return r

    def _toggle(t, typ, field, on):
        if not _raw(t, typ, "set", field, on).get("success"):       # the chain wrapper writes the player's value back
            _unmeasured(t, "%s.%s could not be set to %s" % (typ, field, on))
            raise RowDone

    def _line_cycle(t):
        line = str(_reply(t, "jawa/static_call", type="RimMandrake.RustCathedral.Hum.RM_MapComponent_LineCycle",
                          method="ProofState").get("result", ""))
        got = bf_line_cycle(line)
        if got is None:
            _unmeasured(t, "RM_MapComponent_LineCycle.ProofState gave no state: %r" % line[:160])
            raise RowDone
        return got

    def _can_roll(t):
        r = t.bridge_call("jawa/fire_incident", incidentDef="RM_LineCycle", forced=True, dryRun=True)
        if not isinstance(r, dict) or "canFireNow" not in r:         # success=False is this tool's plain "cannot fire"
            _unmeasured(t, "fire_incident did not answer for RM_LineCycle: %s" % str(r)[:160])
            raise RowDone
        return bool(r["canFireNow"])

    def _seat_band(t, composite, band):
        """Puts the hum's composite at `composite` and lets the component's own check (every 250 ticks) compute the band."""
        standing = int(_reply(t, "jawa/map_comp_read", comp="BiomeAttitude", members="standing")["values"]["standing"])
        _reply(t, "jawa/map_comp_set", comp="BiomeAttitude", member="irritation", value=str(composite + 0.5 * standing))
        t.wait_ticks(260)
        raw = int(_reply(t, "jawa/map_comp_read", comp="BiomeAttitude", members="currentBand")["values"]["currentBand"])
        if raw != band:
            _unmeasured(t, "composite %s seated raw band %s, not %s: the attitude def's thresholds or weight moved" % (composite, raw, band))
            raise RowDone

    def _pawns(t):
        r = _reply(t, "jawa/list_pawns", includeCorpses=True, includeHealth=True, limit=2000)
        return r.get("pawns") or []

    def _eels(pawns):
        return [p for p in pawns if p.get("kind") == "RM_CoolantEel" and not p.get("dead")]

    def _dry_terrains(t, rects):
        """(terrains under the rects that are not water, terrains that are), by the game's own test: the Water tag."""
        names = set()
        for rect in rects:
            names.update(_reply(t, "jawa/get_terrain_batch", rects=rect)["distinctTerrains"])
        rows = _reply(t, "jawa/get_defs", defs=";".join("TerrainDef/" + n for n in sorted(names)), fields="tags", limit=500).get("defs") or []
        wet = set(d.get("defName") for d in rows if "Water" in list(_flat((d.get("fields") or {}).get("tags"))))
        return sorted(names - wet), sorted(wet)

    def _regen_cathedral(t, eels, strays):
        """A fresh map of this tile with the two GenStep toggles set; three colonists, because a regen wipes the old ones."""
        _toggle(t, OWN_SETTINGS, "coolantEelsEnabled", eels)
        _toggle(t, OWN_SETTINGS, "straysEnabled", strays)
        old = _reply(t, "jawa/map_info").get("mapId")
        try:
            t.bridge_call("rimworld/execute_debug_action", path="Actions\\Regenerate Current Map")
        except Exception as ex:                                      # noqa: BLE001 - the call can drop while the map builds
            t._record("regen call ended", str(ex)[:200])
        from await_lifecycle import await_lifecycle  # noqa: E402 - Utils is on sys.path wherever modcheck imported
        lc = await_lifecycle(t.bridge_call, "map_ready", deadline_s=REGEN_WAIT_S, poll_s=2, settle=True, new_map_of=old)
        if not lc.ok:
            _unmeasured(t, "no new map after Regenerate Current Map: %s" % lc.reason)
            raise RowDone
        info = _reply(t, "jawa/map_info")
        if info.get("mapBiome") != BIOME:
            _unmeasured(t, "the regenerated map is %s, not %s" % (info.get("mapBiome"), BIOME))
            raise RowDone
        size = (int(info["sizeX"]), int(info["sizeZ"]))
        pawns = _pawns(t)                                            # read before anything else is put on the map
        _reply(t, "jawa/spawn_pawn", kindDef="Colonist", x=size[0] // 2, z=size[1] // 2, faction="player", count=3)
        return size, pawns

    @suite.chain("base_finish", tick_cap=EEL_TICKS + 3000)
    def base_finish(t):
        seen = {}
        with t.component("base_finish_stands_on_a_cathedral_map", beyond_toggle=True):
            if t.session is None:
                _unmeasured(t, "base_finish needs a live %s map: %s" % (BIOME, SITE_COMMAND))
            elif _live(t):
                biome = _reply(t, "jawa/map_info").get("mapBiome")
                if biome != BIOME:
                    _unmeasured(t, "the map is %s and this chain regenerates it as %s, so it runs only where that is already "
                                   "the biome: %s" % (biome, BIOME, SITE_COMMAND))
        try:
            if _live(t):
                r = t.bridge_call("jawa/map_comp_read", comp="BiomeAttitude", members="irritation,stage")
                seen["attitude"] = dict((r or {}).get("values") or {})
            with t.component("line_cycle_off_never_rolls_and_leaves_the_band", toggle="lineCycleEnabled"):
                if _live(t):
                    _toggle(t, HUM_SETTINGS, "humMechanicEnabled", True)
                    _toggle(t, HUM_SETTINGS, "lineCycleEnabled", False)
                    if not _reply(t, "jawa/cathedral_attitude_set_stage", stage=2).get("present"):
                        _unmeasured(t, "the map has no Cathedral attitude to read")
                        raise RowDone
                    _seat_band(t, 42.0, 2)
                    # dryRun: a real fire calls TryExecute past CanFireNow, which is the gate the toggle closes
                    can = _can_roll(t)
                    active, shown = _line_cycle(t)
                    if can or active or shown != 2:
                        raise ExpectationFailed("lineCycleEnabled off: canFireNow=%s, a roll active=%s, band shown %s (2 expected)"
                                                % (can, active, shown))
            with t.component("line_cycle_lowers_bands_one_to_three_by_one_and_leaves_the_worst", toggle="lineCycleEnabled"):
                if _live(t):
                    _toggle(t, HUM_SETTINGS, "lineCycleEnabled", True)
                    if not _can_roll(t):
                        raise ExpectationFailed("RM_LineCycle cannot fire on a Cathedral map with its toggle on")
                    r = t.bridge_call("jawa/fire_incident", incidentDef="RM_LineCycle", forced=True)
                    if not (isinstance(r, dict) and r.get("fired")):
                        raise ExpectationFailed("RM_LineCycle did not fire on a Cathedral map with its toggle on: %s" % str(r)[:200])
                    for composite, band, want in LINE_CYCLE_BANDS:
                        _seat_band(t, composite, band)
                        active, shown = _line_cycle(t)
                        if not active:
                            _unmeasured(t, "the roll ended before band %d was read" % band)
                            raise RowDone
                        if shown != want:
                            raise ExpectationFailed("a roll over band %d shows band %d, not %d" % (band, shown, want))
            with t.component("line_cycle_switched_off_mid_roll_gives_the_band_back", toggle="lineCycleEnabled"):
                if _live(t):
                    _seat_band(t, 42.0, 2)
                    if _line_cycle(t) != (True, 1):
                        _unmeasured(t, "no roll was lowering band 2 to 1 before the switch: %s" % (_line_cycle(t),))
                        raise RowDone
                    _toggle(t, HUM_SETTINGS, "lineCycleEnabled", False)
                    t.wait_ticks(60)
                    if _line_cycle(t) != (False, 2):
                        raise ExpectationFailed("lineCycleEnabled off mid-roll left (active, band) %s, not (False, 2)" % (_line_cycle(t),))
        finally:
            if t.session is not None and seen.get("attitude", {}).get("stage") is not None:
                t.session.call("jawa/map_comp_set", comp="BiomeAttitude", member="irritation", value=seen["attitude"]["irritation"])
                t.session.call("jawa/cathedral_attitude_set_stage", stage=int(seen["attitude"]["stage"]))
        with t.component("strays_off_leaves_no_strays", toggle="straysEnabled", independent=True):
            if _live(t):
                size, pawns = _regen_cathedral(t, eels=True, strays=False)
                strays = bf_scaria(pawns, dead=True)
                if strays:
                    raise ExpectationFailed("straysEnabled off, and the fresh map still holds %d stray corpses" % len(strays))
        with t.component("strays_lie_dried_out_at_the_edge_and_none_lives", toggle="straysEnabled", independent=True):
            if _live(t):
                size, pawns = _regen_cathedral(t, eels=False, strays=True)
                seen["eels_when_off"] = len(_eels(pawns))
                strays, alive = bf_scaria(pawns, dead=True), bf_scaria(pawns, dead=False)
                if not strays or alive:
                    raise ExpectationFailed("a fresh Cathedral map holds %d stray corpses and %d live strays" % (len(strays), len(alive)))
                inland = [(p["kind"], p["x"], p["z"]) for p in strays if not bf_at_edge(p, size)]
                if inland:
                    raise ExpectationFailed("strays lie more than %d cells from the edge: %s" % (STRAY_EDGE_BAND, inland))
                cells = set((p["x"], p["z"]) for p in strays)
                bodies = [c for c in (_reply(t, "jawa/list_things", group="Corpse", limit=2000).get("things") or [])
                          if (c.get("x"), c.get("z")) in cells]
                stages = [(_reply(t, "jawa/comp_read", thing=c["id"], comp="CompRottable", members="Stage").get("values") or {}).get("Stage")
                          for c in bodies]
                if len(stages) < len(cells):
                    _unmeasured(t, "%d stray cells but only %d corpses listed there" % (len(cells), len(stages)))
                    raise RowDone
                if any(s != "Dessicated" for s in stages):
                    raise ExpectationFailed("stray corpses are not all dried out: %s" % stages)
        with t.component("eels_live_in_the_canals_and_stay_on_water", toggle="coolantEelsEnabled", independent=True):
            if _live(t):
                size, pawns = _regen_cathedral(t, eels=True, strays=True)
                eels = _eels(pawns)
                if not eels:
                    whole = ["0,%d,%d,%d" % (z, size[0], min(100, size[1] - z)) for z in range(0, size[1], 100)]
                    _dry, wet = _dry_terrains(t, whole)
                    if not wet:
                        _unmeasured(t, "this tile's map has no water, so it has no canal for an eel: run it on a river or coast tile")
                        raise RowDone
                    raise ExpectationFailed("the map has water (%s) and no coolant eel" % ", ".join(wet))
                for look in range(EEL_LOOKS + 1):
                    if look:
                        t.wait_ticks(EEL_TICKS // EEL_LOOKS)
                        eels = _eels(_pawns(t))
                        if not eels:
                            raise ExpectationFailed("no coolant eel is left alive after %d ticks" % (look * EEL_TICKS // EEL_LOOKS))
                    dry, _wet = _dry_terrains(t, [";".join("%d,%d,1,1" % (p["x"], p["z"]) for p in eels)])
                    if dry:
                        raise ExpectationFailed("after %d ticks a coolant eel stands on %s; eels at %s" % (
                            look * EEL_TICKS // EEL_LOOKS, dry, [(p["x"], p["z"]) for p in eels]))
        with t.component("eels_off_leaves_no_eels", toggle="coolantEelsEnabled"):
            # Read on the strays row's map; the row above is its control: the same tile holds eels with the toggle on.
            if _live(t) and "eels_when_off" not in seen:
                _unmeasured(t, "the strays row never read its map, so no map with the eels off was read")
            elif _live(t) and seen["eels_when_off"]:
                raise ExpectationFailed("coolantEelsEnabled off, and the fresh map still holds %d eels" % seen["eels_when_off"])

    def _msg_list(t):
        r = _reply(t, "rimworld/list_messages", limit=100)
        msgs = r.get("messages")
        if not isinstance(msgs, list):
            _unmeasured(t, "rimworld/list_messages returned no messages list: %s" % str(r)[:160])
            raise RowDone
        out = []
        for m in msgs:
            txt = m.get("text", "") if isinstance(m, dict) else (str(m) if m is not None else "")
            if txt:
                out.append(txt)
        return out

    @suite.chain("commentary_pools", tick_cap=5000)
    def commentary_pools(t):
        """CATHEDRAL_STAGE_COMMENTARY_POOLS_1 A4: droid commentary fires on band transitions per stage key (0..3),
        uses the any-stage pool when stageKeyedCommentaryEnabled is off (shipped default), stays silent when
        commentaryEnabled is off, and honours the 12h cooldown. Runs on a map that is already RM_RustCathedral."""
        pools = commentary_pools_map()
        all_lines = set(ln for lines in pools.values() for ln in lines)
        seen = {}
        with t.component("commentary_pools_stands_on_a_cathedral_map", beyond_toggle=True):
            if t.session is None:
                _unmeasured(t, "commentary_pools needs a live %s map: %s" % (BIOME, SITE_COMMAND))
            elif _live(t):
                info = _reply(t, "jawa/map_info")
                biome = info.get("mapBiome")
                if biome != BIOME:
                    seen["map_reason"] = (
                        "the map is %s and commentary_pools reads the Cathedral's own attitude component, so it runs "
                        "only where that is already the biome: %s" % (biome, SITE_COMMAND)
                    )
                    _unmeasured(t, seen["map_reason"])
                else:
                    missing = [s for s in (-1, 0, 1, 2, 3) if not pools.get((2, s))]
                    if missing:
                        raise ExpectationFailed("RM_RustCathedralAttitude.xml lacks band 2 commentary pools for stages %s" % missing)
                    seen["on_cathedral"] = True
                    seen["size"] = (int(info["sizeX"]), int(info["sizeZ"]))

        def _ready(t):
            if t.session is None:
                return False
            if not seen.get("on_cathedral"):
                _unmeasured(t, seen.get("map_reason") or "commentary_pools needs a live %s map: %s" % (BIOME, SITE_COMMAND))
                return False
            if seen.get("setup_unmeasured"):
                _unmeasured(t, seen["setup_unmeasured"])
                return False
            return _live(t)

        def _probe_transition(stage, commentary_on, stage_keyed_on, reset_cooldown=True,
                              from_comp=20.0, from_band=1, to_comp=42.0, to_band=2):
            _toggle(t, HUM_SETTINGS, "humMechanicEnabled", True)
            if reset_cooldown:
                _toggle(t, HUM_SETTINGS, "commentaryEnabled", False)
                _seat_band(t, from_comp, from_band)
                _reply(t, "jawa/map_comp_set", comp="BiomeAttitude", member="lastCommentaryTick", value="-999999")
            st = _reply(t, "jawa/cathedral_attitude_set_stage", stage=stage)
            if not st.get("present"):
                _unmeasured(t, "the map has no Cathedral attitude to read")
                raise RowDone
            if st.get("stage") is not None and int(st["stage"]) != stage:
                raise ExpectationFailed("jawa/cathedral_attitude_set_stage(%d) read back stage %r" % (stage, st.get("stage")))
            _toggle(t, HUM_SETTINGS, "stageKeyedCommentaryEnabled", stage_keyed_on)
            _toggle(t, HUM_SETTINGS, "commentaryEnabled", commentary_on)
            tb = int(_reply(t, "jawa/map_comp_read", comp="BiomeAttitude", members="lastCommentaryTick")["values"]["lastCommentaryTick"])
            before = _msg_list(t)
            _seat_band(t, to_comp, to_band)
            ta = int(_reply(t, "jawa/map_comp_read", comp="BiomeAttitude", members="lastCommentaryTick")["values"]["lastCommentaryTick"])
            after = _msg_list(t)
            return tb, ta, _commentary_new_lines(before, after)

        try:
            if seen.get("on_cathedral") and t.session is not None:
                r = t.bridge_call("jawa/map_comp_read", comp="BiomeAttitude", members="irritation,stage,lastCommentaryTick,standing")
                if not isinstance(r, dict) or r.get("success") is False or not isinstance(r.get("values"), dict):
                    seen["setup_unmeasured"] = "jawa/map_comp_read failed before commentary setup: %s" % str(r)[:160]
                else:
                    seen["attitude"] = dict(r["values"])
                    seen["settings"] = {
                        f: _raw(t, HUM_SETTINGS, "get", f).get("value")
                        for f in ("humMechanicEnabled", "commentaryEnabled", "stageKeyedCommentaryEnabled")
                    }
                    sp = t.bridge_call("jawa/spawn_pawn", kindDef="Mech_Lifter",
                                       x=seen["size"][0] // 2, z=seen["size"][1] // 2, faction="player", count=1)
                    pawns = (sp or {}).get("pawns") if isinstance(sp, dict) else None
                    if not isinstance(sp, dict) or sp.get("success") is False or not pawns or not isinstance(pawns[0], dict) or not pawns[0].get("id"):
                        seen["setup_unmeasured"] = "jawa/spawn_pawn could not spawn a player Mech_Lifter: %s" % str(sp)[:160]
                    else:
                        seen["droid_id"] = pawns[0]["id"]

            with t.component("commentary_off_stays_silent_on_band_transition", toggle="commentaryEnabled", independent=True):
                if _ready(t):
                    tb, ta, new = _probe_transition(stage=2, commentary_on=False, stage_keyed_on=True)
                    hits = [m for m in new if m in all_lines]
                    if ta != tb or hits:
                        raise ExpectationFailed("commentaryEnabled off still fired commentary (lastCommentaryTick %d -> %d, lines=%r)"
                                                % (tb, ta, hits))

            with t.component("stage_keyed_off_uses_any_stage_pool", toggle="stageKeyedCommentaryEnabled", independent=True):
                if _ready(t):
                    tb, ta, new = _probe_transition(stage=2, commentary_on=True, stage_keyed_on=False)
                    want = set(pools[(2, -1)])
                    hits = [m for m in new if m in all_lines]
                    if ta <= tb:
                        raise ExpectationFailed("stageKeyedCommentaryEnabled off: band 1 -> 2 did not advance lastCommentaryTick (%d -> %d)"
                                                % (tb, ta))
                    if not hits or any(m not in want for m in hits):
                        raise ExpectationFailed("stageKeyedCommentaryEnabled off at stage 2 emitted %r, expected any-stage band 2 pool %r"
                                                % (hits, sorted(want)))

            with t.component("stage_keyed_on_fires_each_stage_pool", toggle="stageKeyedCommentaryEnabled", independent=True):
                if _ready(t):
                    for stage in (0, 1, 2, 3):
                        tb, ta, new = _probe_transition(stage=stage, commentary_on=True, stage_keyed_on=True)
                        want = set(pools[(2, stage)])
                        hits = [m for m in new if m in all_lines]
                        if ta <= tb:
                            raise ExpectationFailed("stageKeyedCommentaryEnabled on at stage %d: band 1 -> 2 did not advance lastCommentaryTick (%d -> %d)"
                                                    % (stage, tb, ta))
                        if not hits or any(m not in want for m in hits):
                            raise ExpectationFailed("stageKeyedCommentaryEnabled on at stage %d emitted %r, expected stage %d band 2 pool"
                                                    % (stage, hits, stage))

            with t.component("commentary_cooldown_suppresses_immediate_repeat", toggle="commentaryEnabled", independent=True):
                if _ready(t):
                    tb1, ta1, new1 = _probe_transition(stage=2, commentary_on=True, stage_keyed_on=False,
                                                       reset_cooldown=True, from_comp=20.0, from_band=1, to_comp=42.0, to_band=2)
                    if ta1 <= tb1 or not any(m in all_lines for m in new1):
                        _unmeasured(t, "baseline band 1 -> 2 did not fire before cooldown check (tick %d -> %d)" % (tb1, ta1))
                        raise RowDone
                    tb2, ta2, new2 = _probe_transition(stage=2, commentary_on=True, stage_keyed_on=False,
                                                       reset_cooldown=False, to_comp=67.0, to_band=3)
                    hits2 = [m for m in new2 if m in all_lines]
                    if ta2 != tb2 or hits2:
                        raise ExpectationFailed("immediate band 2 -> 3 inside 12h cooldown still fired commentary (tick %d -> %d, lines=%r)"
                                                % (tb2, ta2, hits2))
        finally:
            if t.session is not None:
                if seen.get("droid_id"):
                    t.session.call("jawa/pawn_force_incapacitate", pawn=seen["droid_id"], action="vanish")
                att = seen.get("attitude") or {}
                if att.get("irritation") is not None:
                    t.session.call("jawa/map_comp_set", comp="BiomeAttitude", member="irritation", value=str(att["irritation"]))
                if att.get("lastCommentaryTick") is not None:
                    t.session.call("jawa/map_comp_set", comp="BiomeAttitude", member="lastCommentaryTick", value=str(att["lastCommentaryTick"]))
                if att.get("stage") is not None:
                    t.session.call("jawa/cathedral_attitude_set_stage", stage=int(att["stage"]))
                for field, old in (seen.get("settings") or {}).items():
                    if old is not None:
                        t.session.call("jawa/mod_settings_field", typeName=HUM_SETTINGS, action="set", field=field, value=str(old))

    @suite.chain("stage_hum_bridge", tick_cap=8000)
    def stage_hum_bridge(t):
        """CATHEDRAL_STAGE_HUM_BRIDGE_1 A1 & A2: stage 0 (WARY) flattens displayBand to 0 while raw band stays
        untouched and dark flip immediately returns baseline to WARY-flat; stage 1 (TOLERATED) widens displayBand
        and accelerates irritation recovery; baseline hum state persists across save and load. Runs only on a map
        that is already RM_RustCathedral."""
        SAVE_NAME = "rc_stage_hum_bridge_probe"
        seen = {}
        with t.component("stage_hum_bridge_stands_on_a_cathedral_map", beyond_toggle=True):
            if t.session is None:
                _unmeasured(t, "stage_hum_bridge needs a live %s map: %s" % (BIOME, SITE_COMMAND))
            elif _live(t):
                info = _reply(t, "jawa/map_info")
                biome = info.get("mapBiome")
                if biome != BIOME:
                    seen["map_reason"] = (
                        "the map is %s and stage_hum_bridge reads the Cathedral's own attitude component, so it runs "
                        "only where that is already the biome: %s" % (biome, SITE_COMMAND)
                    )
                    _unmeasured(t, seen["map_reason"])
                else:
                    seen["on_cathedral"] = True

        def _ready(t):
            if t.session is None:
                return False
            if not seen.get("on_cathedral"):
                _unmeasured(t, seen.get("map_reason") or "stage_hum_bridge needs a live %s map: %s" % (BIOME, SITE_COMMAND))
                return False
            if seen.get("setup_unmeasured"):
                _unmeasured(t, seen["setup_unmeasured"])
                return False
            return _live(t)

        def _set_stage_checked(stage):
            st = _reply(t, "jawa/cathedral_attitude_set_stage", stage=stage)
            if not st.get("present"):
                raise ExpectationFailed("jawa/cathedral_attitude_set_stage(%d) reported present=%r on %s"
                                        % (stage, st.get("present"), BIOME))
            got_stage = st.get("stage")
            if type(got_stage) is not int or got_stage != stage:
                raise ExpectationFailed("jawa/cathedral_attitude_set_stage(%d) read back stage %r" % (stage, got_stage))
            disp = st.get("displayBand")
            raw = st.get("rawBand")
            if type(disp) is not int or type(raw) is not int:
                raise ExpectationFailed("jawa/cathedral_attitude_set_stage(%d) returned non-int displayBand=%r rawBand=%r"
                                        % (stage, disp, raw))
            return disp, raw

        def _drive_composite(composite):
            standing = int(_reply(t, "jawa/map_comp_read", comp="BiomeAttitude", members="standing")["values"]["standing"])
            _reply(t, "jawa/map_comp_set", comp="BiomeAttitude", member="irritation", value=str(composite + 0.5 * standing))
            t.wait_ticks(260)
            vals = _reply(t, "jawa/map_comp_read", comp="BiomeAttitude", members="stage,displayBand,currentBand")["values"]
            return int(vals["stage"]), int(vals["displayBand"]), int(vals["currentBand"])

        try:
            if seen.get("on_cathedral") and t.session is not None:
                r = t.bridge_call("jawa/map_comp_read", comp="BiomeAttitude", members="irritation,stage")
                if not isinstance(r, dict) or r.get("success") is False or not isinstance(r.get("values"), dict):
                    seen["setup_unmeasured"] = "jawa/map_comp_read failed before stage_hum_bridge setup: %s" % str(r)[:160]
                else:
                    seen["attitude"] = dict(r["values"])
                    seen["settings"] = {
                        f: _raw(t, HUM_SETTINGS, "get", f).get("value")
                        for f in ("humMechanicEnabled", "irritationDecayRateMultiplier")
                    }

            with t.component("wary_stage_flattens_display_band_and_dark_flip_returns_to_flat", toggle="humMechanicEnabled", independent=True):
                if _ready(t):
                    _toggle(t, HUM_SETTINGS, "humMechanicEnabled", True)
                    _set_stage_checked(0)
                    for comp_val, want_raw in ((42.0, 2), (95.0, 4)):
                        st, disp, raw = _drive_composite(comp_val)
                        if st != 0:
                            raise ExpectationFailed("WARY stage drifted to %d at composite %.1f" % (st, comp_val))
                        if raw != want_raw:
                            raise ExpectationFailed("WARY stage altered raw band at composite %.1f: got %d, expected %d"
                                                    % (comp_val, raw, want_raw))
                        if disp != 0:
                            raise ExpectationFailed("WARY stage did not flatten displayBand at raw band %d: got %d, expected 0"
                                                    % (want_raw, disp))
                    disp_v, raw_v = _set_stage_checked(2)
                    if raw_v != 4 or disp_v != 4:
                        raise ExpectationFailed("VOUCHED stage at raw band 4 returned displayBand=%d rawBand=%d, expected 4/4"
                                                % (disp_v, raw_v))
                    disp_dark, raw_dark = _set_stage_checked(0)
                    if raw_dark != 4 or disp_dark != 0:
                        raise ExpectationFailed("dark flip to WARY returned displayBand=%d rawBand=%d, expected 0/4"
                                                % (disp_dark, raw_dark))

            with t.component("tolerated_stage_widens_band_range_and_accelerates_recovery", toggle="humMechanicEnabled", independent=True):
                if _ready(t):
                    _toggle(t, HUM_SETTINGS, "humMechanicEnabled", True)
                    _toggle(t, HUM_SETTINGS, "irritationDecayRateMultiplier", "1")
                    _set_stage_checked(1)
                    for comp_val, want_raw in ((42.0, 2), (95.0, 4)):
                        _st, disp, raw = _drive_composite(comp_val)
                        if raw != want_raw or disp != want_raw:
                            raise ExpectationFailed("TOLERATED stage at composite %.1f read displayBand=%d rawBand=%d, expected %d/%d"
                                                    % (comp_val, disp, raw, want_raw, want_raw))
                    _set_stage_checked(0)
                    _reply(t, "jawa/map_comp_set", comp="BiomeAttitude", member="irritation", value="50.0")
                    t.wait_ticks(2500)
                    irr_wary = float(_reply(t, "jawa/map_comp_read", comp="BiomeAttitude", members="irritation")["values"]["irritation"])
                    if irr_wary >= 49.99:
                        _unmeasured(t, "WARY irritation did not decay over 2500 ticks (%.3f from 50.0)" % irr_wary)
                        raise RowDone
                    _set_stage_checked(1)
                    _reply(t, "jawa/map_comp_set", comp="BiomeAttitude", member="irritation", value="50.0")
                    t.wait_ticks(2500)
                    irr_tol = float(_reply(t, "jawa/map_comp_read", comp="BiomeAttitude", members="irritation")["values"]["irritation"])
                    if irr_tol >= irr_wary - 0.1:
                        raise ExpectationFailed("TOLERATED did not recover faster than WARY over 2500 ticks (TOLERATED=%.3f vs WARY=%.3f)"
                                                % (irr_tol, irr_wary))

            with t.component("stage_baseline_survives_save_and_load", beyond_toggle=True, independent=True):
                if _ready(t):
                    _toggle(t, HUM_SETTINGS, "humMechanicEnabled", True)
                    _set_stage_checked(1)
                    st0, disp0, raw0 = _drive_composite(42.0)
                    if (st0, disp0, raw0) != (1, 2, 2):
                        raise ExpectationFailed("pre-save TOLERATED band 2 state was (%d, %d, %d), expected (1, 2, 2)"
                                                % (st0, disp0, raw0))
                    sv = t.bridge_call("rimworld/save_game", saveName=SAVE_NAME)
                    if not isinstance(sv, dict) or sv.get("success") is False:
                        _unmeasured(t, "rimworld/save_game refused %s: %s" % (SAVE_NAME, str(sv)[:160]))
                        raise RowDone
                    ld = t.bridge_call("rimworld/load_game_ready", saveName=SAVE_NAME, timeoutMs=240000)
                    if not isinstance(ld, dict) or ld.get("success") is False:
                        _unmeasured(t, "rimworld/load_game_ready refused %s: %s" % (SAVE_NAME, str(ld)[:160]))
                        raise RowDone
                    vals1 = _reply(t, "jawa/map_comp_read", comp="BiomeAttitude", members="stage,displayBand,currentBand")["values"]
                    got1 = (int(vals1["stage"]), int(vals1["displayBand"]), int(vals1["currentBand"]))
                    if got1 != (1, 2, 2):
                        raise ExpectationFailed("post-load stage/displayBand/currentBand was %r, expected (1, 2, 2)" % (got1,))
                    t.wait_ticks(260)
                    vals2 = _reply(t, "jawa/map_comp_read", comp="BiomeAttitude", members="stage,displayBand,currentBand")["values"]
                    got2 = (int(vals2["stage"]), int(vals2["displayBand"]), int(vals2["currentBand"]))
                    if got2 != (1, 2, 2):
                        raise ExpectationFailed("post-load tick stage/displayBand/currentBand was %r, expected (1, 2, 2)" % (got2,))
        finally:
            if t.session is not None:
                att = seen.get("attitude") or {}
                if att.get("irritation") is not None:
                    t.session.call("jawa/map_comp_set", comp="BiomeAttitude", member="irritation", value=str(att["irritation"]))
                if att.get("stage") is not None:
                    t.session.call("jawa/cathedral_attitude_set_stage", stage=int(att["stage"]))
                for field, old in (seen.get("settings") or {}).items():
                    if old is not None:
                        t.session.call("jawa/mod_settings_field", typeName=HUM_SETTINGS, action="set", field=field, value=str(old))

    return suite


suite = _build_suite() if Suite is not None else None

if __name__ == "__main__":
    problems = static_checks()
    print("STATIC: %s" % ("PASS (0 findings)" if not problems else "FAIL"))
    for p in problems:
        print("  - " + p)
    for u in basefinish_problems()[1]:
        print("  UNMEASURED " + u)
    for u in borehulk_problems()[1]:
        print("  UNMEASURED " + u)
    for u in stage_hum_problems()[1]:
        print("  UNMEASURED " + u)
    for u in wornbit_problems()[1]:
        print("  UNMEASURED " + u)
    sys.exit(1 if problems else 0)
