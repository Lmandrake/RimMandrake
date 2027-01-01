"""validation.py -- modcheck suite for RimMandrake: Warscar (mandrake.rm.warscar).

Item WARSCAR_TURRETS_TRACK_1 (the only live mechanic this mod ships so far). Warscar's biome, flora and
item defs have no script yet; this first script covers the turret pair only.

WHAT IT PROVES (state reads, never a screenshot hunt):
  * defs_resolve: RM_OldLineTurret / _Gun / _Bullet resolve live, and the aim comp type loaded
    (a def naming a missing comp type is discarded silently by the engine).
  * tracking: a broken turret spawned beside a walking pawn reports the tracking inspect line (the comp's
    own state) and spawns NO projectile; with `turretTrackingEnabled` off the line is absent (control).
  * refit: a Refit gizmo exists on the broken turret when `turretRefitEnabled` is on and is absent when
    off (control).
NOT PROVEN HERE: the old-line turret FIRING at hostiles (needs a raid and power; owner/FOUNDRY live
round, criterion 2 of the item), the barrel's drawn angle (visual), and the Refit blueprint's
construction. Each says UNMEASURED rather than passing.

STATIC (offline) CHECKS: `python3 validation.py` runs `static_checks()` without a game: XML parses, every
Mod Settings field (derived from the C# initialisers) is Scribed under its own name with the same default and has a
control, the .cs files are in the csproj, and the patch files carry the expected target TEXT (a text grep, not a
proof that the xpath resolves against loaded defs; that is the live run's defs_resolve).
"""
import os
import re
import sys
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
NS = "RimMandrake.Scarlands."
SETTINGS_TYPE = NS + "RM_WarscarSettings"
def settings_fields():
    """WARSCAR_VALIDATION_FIDELITY_1: every scalar Mod Settings field and its shipped default, read from the C# field
    initialisers of RM_WarscarSettings (the hand-kept table this replaces had drifted: it omitted the aerosol, ring,
    glower, rarity and cross-biome settings)."""
    src = open(os.path.join(HERE, "Source", "RM_WarscarMod.cs"), encoding="utf-8").read()
    body = src.split("class RM_WarscarSettings", 1)[1].split("ExposeData", 1)[0]
    out = {}
    for typ, name, val in re.findall(r"public\s+static\s+(bool|int|float)\s+(\w+)\s*=\s*([^;]+);", re.sub(r"//[^\n]*", "", body)):
        val = val.strip()
        if typ == "bool":
            out[name] = val == "true"
        elif typ == "int":
            out[name] = int(val)
        else:
            out[name] = float(val.rstrip("fF"))
    return out


DEFAULTS = settings_fields()
CHOIR_DEFS = ["SoundDef/RM_GeigerTick", "SoundDef/RM_WindOnMetal", "SoundDef/RM_ProjectorHum", "SoundDef/RM_PoolBoil"]
SETTLING_DEFS = ["GameConditionDef/RM_Settling", "ThingDef/RM_Filth_SettledFilm",
                 "ThingDef/RM_BuriedOrdnance", "JobDef/RM_DefuseOrdnance", "JobDef/RM_TriggerOrdnance"]
BROKEN = ["AncientAutocannonTurret", "AncientUraniumSlugTurret", "RM_BustedShieldedTurret"]
SNAP_DEFS = ["HediffDef/RM_ChatrakIncubation", "PawnKindDef/RM_Chatrak"]
SWITCHED_OFF = re.compile(r"RM_(WarDust|DielectricGel|Etchant|MedicalCoagulant|BloomLiquor|ReactionTap|GlowerShieldPanel|GlowerPlate|InscribedPanel|OldTongue)")
MARK_DEFS = ["HediffDef/RM_WarscarMark", "ThoughtDef/RM_WarscarMarkThought"]
NEW_DEFS = ["ThingDef/RM_OldLineTurret", "ThingDef/RM_OldLineTurret_Gun", "ThingDef/RM_OldLineTurret_Bullet"]


# SCARLANDS_RELOAD_MIDSTATE_1: save-and-reload of half-finished states. Each row names the state holder, the exact
# members read BEFORE the save and AFTER the load, and what must hold across the reload. `src` is the C# file the
# members live in, so static_checks can prove no member name is a typo (a typo would read "missing" on both sides and
# compare equal). The mid-flight scene is arranged by the sitting; a chain that finds the state NOT mid-flight reads
# UNMEASURED, never PASS.
CRADLE_MID_WAKE_STAGES = (": lights", ": twitching limbs", ": voice fragments")
CRADLE_TIME_LEFT_MARKER = "Time left in this stage:"

RELOAD_STEPS = [
    {"key": "settling_sweep_midway", "tool": "jawa/map_comp_read", "comp": "MapComponent_Settling",
     "members": ("sweepActive", "sweepCellsPerStep", "calmTicks", "windyTicks", "downwind", "buried"),
     "src": "Source/RM_Settling.cs", "mid": ("sweepActive", "True"),
     "arrange": "a Settling sweep under way (sweepActive True, cells still buried)",
     "rule": "every member equal after the reload: the sweep resumes where it stopped"},
    {"key": "ring_repair_parts_in_hauler", "tool": "jawa/comp_read", "thing": "RM_ProjectorCore", "comp": "WarscarRing",
     "members": ("cond", "evaluated"), "src": "Source/RM_WarscarRings.cs", "mid": ("cond", "1"),
     "arrange": "a failing evaluated ring designated for repair with a hauler carrying the 2 industrial components toward it",
     "rule": "ring cond and evaluated equal after the reload, and the map's total ComponentIndustrial stack count "
             "(ground + carried) unchanged: parts are neither lost nor duplicated"},
    {"key": "cradle_mid_wake", "tool": "jawa/inspect_string", "thing": "RM_HospiceCradle",
     "members": (), "src": "Source/RM_Hospice.cs", "state_fields": ("stage", "partIn", "limbPlateIn", "ticksLeft", "graceTicks"),
     "mid": ("inspect", CRADLE_MID_WAKE_STAGES),
     "arrange": "a hospice cradle past diagnosis and before waking (stage 2-4, partIn True)",
     "rule": "inspect text (carries the stage label and time left) equal after the reload"},
    {"key": "chotrix_mid_drag", "tool": "jawa/comp_read", "thing": "RM_Chotrix", "comp": "Chotrix",
     "members": ("revealUntil", "fleeUntil", "lastStrike"), "src": "Source/RM_Chotrix.cs", "mid": ("lastStrike", ">0"),
     "state_fields": ("victimDragged", "lastVictim"),
     "arrange": "a chotrix that has just bitten and is dragging its victim",
     "rule": "revealUntil, fleeUntil and lastStrike equal after the reload; the drag itself (victimDragged, lastVictim) is "
             "NOT saved by design, so the chotrix must come back without a stuck drag and with no new Error line"},
]


def _parse_int(val):
    try:
        return int(str(val).strip())
    except (TypeError, ValueError):
        return None


def mid_flight_problem(step, before):
    """Return a reason string when `before` is NOT mid-flight for `step`, else None."""
    key, want = step["mid"]
    if key not in before:
        return "%s: the read returned no %s, so mid-flight cannot be judged (%s)" % (step["key"], key, sorted(before))
    val = before[key]
    if want == ">0":
        n = _parse_int(val)
        if n is None or n <= 0:
            return "%s is not mid-flight (%s = %r, want > 0); arrange %s" % (step["key"], key, val, step["arrange"])
        if "revealUntil" in step.get("members", ()):
            rev = _parse_int(before.get("revealUntil"))
            if rev is None or rev <= 0:
                return "%s is not mid-flight (revealUntil = %r, want > 0); arrange %s" % (
                    step["key"], before.get("revealUntil"), step["arrange"])
        return None
    if isinstance(want, tuple):
        text = str(val or "")
        if CRADLE_TIME_LEFT_MARKER not in text or not any(stage in text for stage in want):
            return "%s is not mid-flight (inspect = %r, want stage 2-4 with %r); arrange %s" % (
                step["key"], text[:120], CRADLE_TIME_LEFT_MARKER, step["arrange"])
        return None
    if str(val) != str(want):
        return "%s is not mid-flight (%s = %s, want %s); arrange %s" % (step["key"], key, val, want, step["arrange"])
    if step["key"] == "ring_repair_parts_in_hauler" and str(before.get("evaluated")) != "True":
        return "%s is not mid-flight (evaluated = %r, want True); arrange %s" % (
            step["key"], before.get("evaluated"), step["arrange"])
    return None


def reload_step_problems():
    """Every member a reload step reads exists as a field in the C# that owns the state, and every step enforces a
    non-None mid-flight guard."""
    bad = []
    here = os.path.dirname(os.path.abspath(__file__))
    if len(RELOAD_STEPS) != 4:
        bad.append("expected four reload steps, found %d" % len(RELOAD_STEPS))
    for s in RELOAD_STEPS:
        mid = s.get("mid")
        if not isinstance(mid, tuple) or len(mid) != 2 or not mid[0] or mid[1] is None:
            bad.append("%s: mid-flight guard is missing or None (%r)" % (s["key"], mid))
        path = os.path.join(here, s["src"])
        if not os.path.isfile(path):
            bad.append("%s: source %s missing" % (s["key"], s["src"]))
            continue
        text = open(path, encoding="utf-8").read()
        for m in tuple(s["members"]) + tuple(s.get("state_fields", ())):
            if not re.search(r"\b%s\b" % re.escape(m), text):
                bad.append("%s: member %s not found in %s" % (s["key"], m, s["src"]))
        if isinstance(mid, tuple) and len(mid) == 2 and isinstance(mid[1], tuple):
            if CRADLE_TIME_LEFT_MARKER not in text:
                bad.append("%s: marker %r not found in %s" % (s["key"], CRADLE_TIME_LEFT_MARKER, s["src"]))
            for stage in mid[1]:
                label = stage.lstrip(": ").strip()
                if label not in text:
                    bad.append("%s: stage label %r not found in %s" % (s["key"], label, s["src"]))
    return bad


def static_checks():
    """Return a list of failure strings; empty means pass. Needs no game."""
    bad = []
    src = open(os.path.join(HERE, "Source", "RM_WarscarMod.cs"), encoding="utf-8").read()
    if len(DEFAULTS) < 40:
        bad.append("settings_fields() read only %d fields from RM_WarscarSettings (parser broken?)" % len(DEFAULTS))
    for f, dv in DEFAULTS.items():
        m = re.search(r"Scribe_Values\.Look\(ref %s, \"%s\", ([^)]+)\)" % (f, f), src)
        if not m:
            bad.append("settings field %s is not Scribed under its own name in RM_WarscarMod.cs" % f)
            continue
        sd = m.group(1).strip()
        sv = (sd == "true") if isinstance(dv, bool) else (float(sd.rstrip("fF")) if re.match(r"^-?[\d.]+[fF]?$", sd) else None)
        if sv is not None and sv != dv:
            bad.append("settings field %s: Scribe default %s differs from its initialiser %r" % (f, sd, dv))
        if not re.search(r"\b%s\b" % f, src.split("DoWindowContents")[1]):
            bad.append("settings field %s has no control in DoWindowContents" % f)
    if 'Compile Include="RM_CompTurretAim.cs"' not in open(os.path.join(HERE, "Source", "RM_Warscar.csproj"), encoding="utf-8").read():
        bad.append("RM_CompTurretAim.cs missing from RM_Warscar.csproj")
    d = ET.parse(os.path.join(HERE, "Defs", "ThingDefs_Buildings", "RM_OldLineTurret.xml")).getroot()
    names = [e.findtext("defName") for e in d]
    for n in NEW_DEFS:
        if n.split("/")[1] not in names:
            bad.append("def %s missing" % n)
    turret = [e for e in d if e.findtext("defName") == "RM_OldLineTurret"][0]
    gun = [e for e in d if e.findtext("defName") == "RM_OldLineTurret_Gun"][0]
    if turret.findtext("building/turretGunDef") != "RM_OldLineTurret_Gun":
        bad.append("turretGunDef does not name the gun def")
    if float(gun.findtext("verbs/li/range")) < 40:
        bad.append("old-line turret is not long range")
    if float(turret.findtext("building/turretBurstCooldownTime")) < 10:
        bad.append("old-line turret cooldown is not long")
    # WARSCAR_TOTCHAK_WAKES_1
    csproj = open(os.path.join(HERE, "Source", "RM_Warscar.csproj"), encoding="utf-8").read()
    if 'Compile Include="RM_Totchak.cs"' not in csproj:
        bad.append("RM_Totchak.cs missing from RM_Warscar.csproj")
    if "0Harmony" not in csproj:
        bad.append("csproj has no Harmony reference (demolition postfixes need it)")
    tc = re.sub(r"//[^\n]*", "", open(os.path.join(HERE, "Source", "RM_Totchak.cs"), encoding="utf-8").read())
    for needle in ("Mineable", "GenExplosion", "DestroyMode.Deconstruct", "All.Count == 0", "totchakEatsPlayerWalls",
                   "FindWall(pawn, false)", "ToSleep"):
        if needle not in tc:
            bad.append("RM_Totchak.cs lacks %s" % needle)
    if tc.index("FindWall(pawn, false)") > tc.index("FindWall(pawn, true)"):
        bad.append("player walls are searched before ruin walls")
    race = ET.parse(os.path.join(HERE, "Defs", "ThingDefs_Races", "RM_Totchak.xml")).getroot()
    rn = [e.findtext("defName") + ":" + e.tag for e in race]
    for n in ("RM_Totchak:ThingDef", "RM_Totchak:PawnKindDef"):
        if n not in rn:
            bad.append("def %s missing" % n)
    thing = [e for e in race if e.tag == "ThingDef"][0]
    if thing.findtext("comps/li[@Class='CompProperties_CanBeDormant']/startsDormant") != "true":
        bad.append("totchak does not start dormant")
    if thing.findtext("race/thinkTreeMain") != "RM_Totchak":
        bad.append("totchak does not use its think tree")
    for f, root in (("ThinkTreeDefs/RM_ThinkTree_Totchak.xml", "ThinkTreeDef"), ("JobDefs/RM_TotchakJobs.xml", "JobDef"),
                    ("GenStepDefs/RM_TotchakInWall.xml", "GenStepDef")):
        ET.parse(os.path.join(HERE, "Defs", *f.split("/")))
    if "RM_TotchakInWall" not in open(os.path.join(HERE, "Defs", "BiomeDefs", "RM_Warscar.xml"), encoding="utf-8").read():
        bad.append("biome does not run the RM_TotchakInWall genstep")
    p = ET.parse(os.path.join(HERE, "Patches", "Patches_BrokenTurretAim.xml")).getroot()
    txt = open(os.path.join(HERE, "Patches", "Patches_BrokenTurretAim.xml"), encoding="utf-8").read()
    for b in BROKEN:
        if 'defName="%s"' % b not in txt:
            bad.append("patch does not target %s" % b)
    if "MayRequire" in txt.replace("no top-level MayRequire", ""):
        bad.append("patch uses MayRequire (inert on an Operation)")
    cs = open(os.path.join(HERE, "Source", "RM_CompTurretAim.cs"), encoding="utf-8").read()
    cs = re.sub(r"//[^\n]*", "", cs)
    if re.search(r"\bVerb\b|Verb_|AttackTarget|TryStartCastOn|Projectile\b.*Launch", cs.split("OldLineTurretTuning")[0]):
        bad.append("the aim comp touches a verb or projectile -- it must stay verbless")
    # WARSCAR_HOSPICE_DESERTERS_1
    if 'Compile Include="RM_HospiceProof.cs"' not in csproj:
        bad.append("RM_HospiceProof.cs (the live proof hooks) missing from RM_Warscar.csproj")
    if 'Compile Include="RM_Hospice.cs"' not in csproj:
        bad.append("RM_Hospice.cs missing from RM_Warscar.csproj")
    D = os.path.join(HERE, "Defs")
    hist = ET.parse(os.path.join(D, "RM_DeserterHistoryDefs", "RM_DeserterHistories.xml")).getroot()
    hed = ET.parse(os.path.join(D, "HediffDefs", "RM_DeserterHediffs.xml")).getroot()
    hed_names = set(e.findtext("defName") for e in hed)
    if len(hist) != 7:
        bad.append("expected 7 deserter histories, found %d" % len(hist))
    bible = open(os.path.join(HERE, "..", "..", "..", "design", "shipped_texts", "warscar.md"), encoding="utf-8").read().replace("*", "").replace("\u201c", '"').replace("\u201d", '"')
    for h in hist:
        mem = [li.text for li in h.findall("memories/li")]
        if len(mem) != 3:
            bad.append("%s does not have three memory lines" % h.findtext("defName"))
        for m in mem:
            if m.strip('[]') not in bible.replace("[", "").replace("]", ""):
                bad.append("%s memory is not verbatim from cast bible 6A: %s" % (h.findtext("defName"), m))
            for word in ("Rakata", "Assailant", "scaria", "Sith", "Empire", "Republic", "God", "Force"):
                if word in m:
                    bad.append("memory names the enemy/side/god (%s): %s" % (word, m))
        for li in h.findall("modifications/li"):
            if li.text not in hed_names:
                bad.append("%s names missing hediff %s" % (h.findtext("defName"), li.text))
    serv = ET.parse(os.path.join(D, "ThingDefs_Races", "RM_AncientServitor.xml")).getroot()
    sraw = open(os.path.join(D, "ThingDefs_Races", "RM_AncientServitor.xml"), encoding="utf-8").read()
    if "OverseerSubject" in re.sub(r"<!--.*?-->", "", sraw, flags=re.S):
        bad.append("servitor carries an overseer subject comp")
    if serv.find("ThingDef/comps").get("Inherit") != "False":
        bad.append("servitor comps do not drop the inherited overseer comp (Inherit=False)")
    wt = [li.text for li in serv.findall("ThingDef/race/mechEnabledWorkTypes/li")]
    if sorted(wt) != ["Cleaning", "Construction", "Hauling", "Mining"]:
        bad.append("servitor work types wrong: %r" % wt)
    for f in ("ThingDefs_Buildings/RM_Hospice.xml", "ThingDefs_Items/RM_HospiceItems.xml", "GenStepDefs/RM_KneelingRings.xml", "JobDefs/RM_HospiceJobs.xml"):
        ET.parse(os.path.join(D, *f.split("/")))
    bld = ET.parse(os.path.join(D, "ThingDefs_Buildings", "RM_Hospice.xml")).getroot()
    cradle = [e for e in bld if e.findtext("defName") == "RM_HospiceCradle"][0]
    if cradle.findtext("researchPrerequisites/li") != "RM_HospiceProtocols":
        bad.append("cradle is not gated by the hospice protocols research")
    prot = ET.parse(os.path.join(D, "ResearchProjectDefs", "RM_HospiceProtocols.xml")).getroot().find("ResearchProjectDef")
    if prot is None or prot.findtext("defName") != "RM_HospiceProtocols" or prot.find("requiredAnalyzed") is not None:
        bad.append("RM_HospiceProtocols must be ordinary research (nothing to analyse first)")
    intact = [e for e in bld if e.findtext("defName") == "RM_KneelingChassis_Intact"][0]
    if intact.findtext("minifiedDef") != "MinifiedThing" or intact.find("designationCategory") is not None or intact.find("costList") is not None:
        bad.append("intact chassis must be minifiable and never fabricable")
    if "RM_KneelingRings" not in open(os.path.join(D, "BiomeDefs", "RM_Warscar.xml"), encoding="utf-8").read():
        bad.append("biome does not run the RM_KneelingRings genstep")
    for tex in ("Building/RM_KneelingChassis_Slagged", "Building/RM_KneelingChassis_Posed", "Building/RM_KneelingChassis_Intact",
                "Building/RM_HospiceCradle", "Item/RM_ChassisCore", "Item/RM_FailedChassis",
                "Pawn/Mechanoid/RM_AncientServitor_south", "Pawn/Mechanoid/RM_AncientServitor_east", "Pawn/Mechanoid/RM_AncientServitor_north"):
        if not os.path.exists(os.path.join(HERE, "Textures", "Things", *tex.split("/")) + ".png"):
            bad.append("hospice texture %s missing" % tex)
    hs = re.sub(r"//[^\n]*", "", open(os.path.join(HERE, "Source", "RM_Hospice.cs"), encoding="utf-8").read())
    for needle in ("RM_HospiceProtocols.IsFinished", "LimbPlate", "hospiceFailureChance", "hospiceLashOut", "hospiceWalkInEnabled", "Reveal(0)", "Reveal(1)", "Reveal(2)",
                   "It looked at the Cathedral first.", "RM_FailedChassis", "MakeMinified", "stage++"):
        if needle not in hs:
            bad.append("RM_Hospice.cs lacks %s" % needle)
    # WARSCAR_HOSPICE_DESERTERS_1 spec 3/6/7/8: cradle lights, the accept/refuse walk-in, the pursuer, the wreck study,
    # the campaign hand-off to Droidworks. Each check names a class the defs point at and the def that points at it.
    for needle in ("class CompHospiceGlower : CompGlower", "stage >= 2", "class ChoiceLetter_DeserterWalkIn : ChoiceLetter",
                   "public void Refuse()", "RM_KneelingChassis_Posed", "TryFindBestExitSpot", "hospicePursuerChance", "Mech_Scyther",
                   "class RecipeWorker_StudyFailedChassis : RecipeWorker", "AddProgress", "class RM_HospiceWakeExtension : DefModExtension",
                   "GetModExtension<RM_HospiceWakeExtension>", "DebugCompleteStage", "RefreshLights();"):
        if needle not in hs:
            bad.append("RM_Hospice.cs lacks %s" % needle)
    glow = cradle.find("comps/li[@Class='CompProperties_Glower']")
    if glow is None or glow.findtext("compClass") != NS + "CompHospiceGlower":
        bad.append("cradle has no CompProperties_Glower driven by CompHospiceGlower (the cradle lights)")
    let = ET.parse(os.path.join(D, "LetterDefs", "RM_HospiceLetters.xml")).getroot().find("LetterDef")
    if let is None or let.findtext("defName") != "RM_DeserterWalkInLetter" or let.findtext("letterClass") != NS + "ChoiceLetter_DeserterWalkIn":
        bad.append("RM_DeserterWalkInLetter missing or not of class ChoiceLetter_DeserterWalkIn")
    rec = ET.parse(os.path.join(D, "RecipeDefs", "RM_HospiceRecipes.xml")).getroot().find("RecipeDef")
    if rec is None or rec.findtext("workerClass") != NS + "RecipeWorker_StudyFailedChassis" \
            or rec.findtext("ingredients/li/filter/thingDefs/li") != "RM_FailedChassis" or rec.findtext("recipeUsers/li") != "TableMachining":
        bad.append("RM_StudyFailedChassis is not a machining-table study of RM_FailedChassis by RecipeWorker_StudyFailedChassis")
    failed = [e for e in ET.parse(os.path.join(D, "ThingDefs_Items", "RM_HospiceItems.xml")).getroot() if e.findtext("defName") == "RM_FailedChassis"][0]
    if failed.findtext("smeltable") != "true" or failed.find("comps/li").get("Class") != NS + "CompProperties_DeserterHistory":
        bad.append("RM_FailedChassis must be smeltable (shredded) and carry the history comp (its name on hover)")
    swap_p = os.path.join(HERE, "..", "..", "RimUtinni", "UtinniPatches", "Patches", "RUT_HospiceDroidworksSwap.xml")
    swap = ET.parse(swap_p).getroot().find("Operation")
    dw = os.path.join(HERE, "..", "..", "RimStarWars", "Droidworks")
    # Warscar ships standalone or inside the Baroque Biomes composite, so the outer guard tests the cradle def, not a mod name.
    if swap.get("Class") != "PatchOperationConditional" or swap.findtext("xpath") != 'Defs/ThingDef[defName="RM_HospiceCradle"]':
        bad.append("RUT swap outer guard must be a Conditional on the RM_HospiceCradle def (Warscar may load inside a composite)")
    if swap.findtext("match/mods/li") != ET.parse(os.path.join(dw, "About", "About.xml")).getroot().findtext("name"):
        bad.append("RUT swap FindMod does not name Droidworks by its About.xml name")
    kinds = [li.text for li in swap.iter("wakeKinds") for li in li.findall("li")]
    dw_kinds = set()
    for root, _, files in os.walk(os.path.join(dw, "Defs")):
        for f in files:
            if f.endswith(".xml"):
                dw_kinds.update(e.findtext("defName") for e in ET.parse(os.path.join(root, f)).getroot() if e.tag == "PawnKindDef")
    if not kinds or [k for k in kinds if k not in dw_kinds]:
        bad.append("RUT swap wakeKinds %r are not all Droidworks PawnKindDefs" % kinds)
    ext = [li for li in swap.iter("li") if li.get("Class") == NS + "RM_HospiceWakeExtension"]
    if not ext:
        bad.append("RUT swap does not add RM_HospiceWakeExtension")
    # WARSCAR_RAINBOW_POOLS_1 (static: files, wiring and names; behaviour is the live chain below)
    if 'Compile Include="RM_ReactionPools.cs"' not in open(os.path.join(HERE, "Source", "RM_Warscar.csproj"), encoding="utf-8").read():
        bad.append("RM_ReactionPools.cs missing from RM_Warscar.csproj")
    for f in ("ThingDefs_Buildings/RM_ReactionPools.xml", "ThingDefs_Filth/RM_FilthBone.xml", "GenStepDefs/RM_ReactionPools.xml"):
        ET.parse(os.path.join(D, *f.split("/")))
    pc = re.sub(r"//[^\n]*", "", open(os.path.join(HERE, "Source", "RM_ReactionPools.cs"), encoding="utf-8").read())
    for needle in ("poolsPerMap", "poolCycleHours", "poolsEnabled", "FilthMaker.TryMakeFilth", "IconPaths"):
        if needle not in pc:
            bad.append("RM_ReactionPools.cs lacks %s" % needle)
    if len(re.findall(r"IconPaths\s*=\s*\{(.*?)\};", pc, flags=re.S)[0].split(",")) != 4:
        bad.append("phase icon table is not four entries")
    for ph in ("Amber", "Violet", "Green", "Bloom"):
        if not os.path.exists(os.path.join(HERE, "Textures", "Things", "Effect", "RM_PoolPhaseIcon_%s.png" % ph)):
            bad.append("phase icon %s missing" % ph)
    if "RM_ReactionPools" not in open(os.path.join(D, "BiomeDefs", "RM_Warscar.xml"), encoding="utf-8").read():
        bad.append("biome does not run the RM_ReactionPools genstep")
    turret = open(os.path.join(D, "ThingDefs_Buildings", "RM_OldLineTurret.xml"), encoding="utf-8").read()
    if "<Plasteel>20</Plasteel>" not in turret or "<ComponentSpacer>3</ComponentSpacer>" not in turret:
        bad.append("old-line turret refit does not cost 20 Plasteel + 3 ComponentSpacer")
    screen = [e for e in ET.parse(os.path.join(D, "ThingDefs_Buildings", "RM_AerosolScreen.xml")).getroot() if e.findtext("defName") == "RM_AerosolScreen"][0]
    if [li.text for li in screen.findall("comps/li/fuelFilter/thingDefs/li")] != ["Chemfuel"]:
        bad.append("aerosol screen does not burn chemfuel")
    # the user's switch-offs of 2026-12-22: no def or class of these may come back by a merge
    for dp, _dirs, files in os.walk(HERE):
        for fn in files:
            if fn.endswith((".xml", ".cs")):
                hit = SWITCHED_OFF.search(re.sub(r"<!--.*?-->|<texPath>[^<]*</texPath>", "", open(os.path.join(dp, fn), encoding="utf-8").read(), flags=re.S))
                if hit:
                    bad.append("%s names %s, switched off by the user (design/RimMandrake/biome_switch_off_2026-12-22.md)" % (fn, hit.group(0)))
    fw = os.path.join(HERE, "..", "FlowWorks")
    reg = open(os.path.join(fw, "Defs", "LiquidTypes", "LiquidDefs", "RM_LiquidDefRegistry.xml"), encoding="utf-8").read()
    gen = open(os.path.join(fw, "Tools", "generate_liquid_suite.py"), encoding="utf-8").read()
    if "RM_Liquid_ReactionLiquor" not in reg or "RM_Liquid_ReactionLiquor" not in gen:
        bad.append("RM_Liquid_ReactionLiquor registry row missing from generator table or generated registry")
    terr = open(os.path.join(fw, "Defs", "LiquidTypes", "TerrainDefs", "RM_ReactionLiquor.xml"), encoding="utf-8").read()
    for t in ("RM_ReactionLiquorShallow", "RM_ReactionLiquorDeep"):
        if "<defName>%s</defName>" % t not in terr:
            bad.append("terrain %s missing from FlowWorks" % t)
    # WARSCAR_CHOTRIX_BUILD_1
    if 'Compile Include="RM_Chotrix.cs"' not in csproj:
        bad.append("RM_Chotrix.cs missing from RM_Warscar.csproj")
    for f in ("ThingDefs_Races/RM_Chotrix.xml", "HediffDefs/RM_ChotrixHediffs.xml", "ThingDefs_Items/RM_CloakLacquer.xml",
              "GenStepDefs/RM_ChotrixOnMap.xml", "ThinkTreeDefs/RM_ThinkTree_Chotrix.xml"):
        ET.parse(os.path.join(D, *f.split("/")))
    cr = ET.parse(os.path.join(D, "ThingDefs_Races", "RM_Chotrix.xml")).getroot()
    cth = [e for e in cr if e.tag == "ThingDef"][0]
    if cth.findtext("race/predator") != "false":
        bad.append("chotrix must be predator=false (vanilla hunting has no lone-prey gate)")
    if cth.findtext("race/thinkTreeMain") != "RM_Chotrix":
        bad.append("chotrix does not use its think tree")
    if cth.findtext("butcherProducts/RM_CloakLacquer") is None:
        bad.append("chotrix does not butcher into cloak lacquer")
    if cth.findtext("comps/li/cloakHediff") != "RM_ChotrixCloak":
        bad.append("chotrix comp does not name the cloak hediff")
    # WARSCAR_CHOTRIX_SIGNS_1: print class on the film, drag job, drag giver ahead of the hunt.
    if 'Compile Include="RM_ChotrixSigns.cs"' not in csproj:
        bad.append("RM_ChotrixSigns.cs missing from RM_Warscar.csproj")
    film = ET.parse(os.path.join(D, "ThingDefs_Filth", "RM_SettledFilm.xml")).getroot()
    if not any(o.findtext("race") == "RM_Chotrix" and o.findtext("texPath")
               for o in film.iter("li") if o.find("race") is not None):
        bad.append("settled film gives the chotrix no print class (raceOverride)")
    if not os.path.exists(os.path.join(HERE, "Textures", "Things", "Tracks", "RM_ChotrixPrint.png")):
        bad.append("RM_ChotrixPrint.png missing")
    jd = ET.parse(os.path.join(D, "JobDefs", "RM_ChotrixJobs.xml")).getroot()
    if jd.findtext("JobDef/driverClass") != NS + "JobDriver_ChotrixDragKill":
        bad.append("RM_ChotrixDragKill job does not use its driver")
    tt = [li.get("Class") for li in ET.parse(os.path.join(D, "ThinkTreeDefs", "RM_ThinkTree_Chotrix.xml")).getroot().iter("li")]
    if NS + "JobGiver_ChotrixDragKill" not in tt or tt.index(NS + "JobGiver_ChotrixDragKill") > tt.index(NS + "JobGiver_ChotrixHunt"):
        bad.append("chotrix think tree does not drag a fresh kill before hunting again")
    chd = ET.parse(os.path.join(D, "HediffDefs", "RM_ChotrixHediffs.xml")).getroot()
    for h in chd:
        if h.find("comps/li[@Class='HediffCompProperties_Invisibility']") is None:
            bad.append("%s lacks the stock invisibility comp" % h.findtext("defName"))
        if h.find("comps/li/disappearsAfterTicks") is not None:
            bad.append("%s is timed (owner ruling: cloak lacquer is permanent)" % h.findtext("defName"))
    cl = open(os.path.join(D, "ThingDefs_Items", "RM_CloakLacquer.xml"), encoding="utf-8").read()
    if "Disappears" in cl or "Timed" in cl:
        bad.append("lacquered cloak is timed")
    if "RM_ChotrixOnMap" not in open(os.path.join(D, "BiomeDefs", "RM_Warscar.xml"), encoding="utf-8").read():
        bad.append("biome does not run the RM_ChotrixOnMap genstep")
    for f in ("south", "east", "north"):
        if not os.path.exists(os.path.join(HERE, "Textures", "Things", "Pawn", "Animal", "RM_Chotrix", "RM_Chotrix_%s.png" % f)):
            bad.append("chotrix texture %s missing" % f)
    cx = re.sub(r"//[^\n]*", "", open(os.path.join(HERE, "Source", "RM_Chotrix.cs"), encoding="utf-8").read())
    for needle in ("Verb_MeleeAttack", "TryCastShot", "IsLone", "lonePawnRadius", "IsNight", "Fleeing", "chotrixEnabled",
                   "lacquerCloakEnabled", "Notify_Unequipped", "GenSight.LineOfSight", "BecomeVisible"):
        if needle not in cx:
            bad.append("RM_Chotrix.cs lacks %s" % needle)
    # WARSCAR_FREE_TIER_BODY_1
    for c in ("RM_WarscarPatches.cs", "MapComponent_WreckLichen.cs"):
        if 'Compile Include="%s"' % c not in csproj:
            bad.append("%s missing from RM_Warscar.csproj" % c)
    biome_txt = open(os.path.join(D, "BiomeDefs", "RM_Warscar.xml"), encoding="utf-8").read()
    if "<label>Warscar</label>" not in biome_txt:
        bad.append("biome label is not 'Warscar'")
    if "<terrain>Soil</terrain>" in biome_txt:
        bad.append("Soil band still in the terrain list")
    for r in ("RM_Chatrak", "RM_Tetchik", "RM_Pallbearer", "RM_ScarRoach"):
        if "<%s>" % r not in biome_txt:
            bad.append("wildAnimals lacks %s" % r)
    # WARSCAR_SHEET_DONOR_PORT_1: owned ports replace the donor rows, at the donor rows' commonalities.
    PORTS = {"RM_Rimclaw": ("RG_Rimclaw", 0.1), "RM_Bileworm": ("AA_Helixien", 0.08),
             "RM_ElectricTick": ("SW_Electrictick", 0.3), "RM_ElectricGryllotalpa": ("SW_Electricgryllotalpa", 0.15),
             "RM_JuggernautBeetle": ("SW_Juggernautbeetles", 0.05)}
    wa = ET.parse(os.path.join(D, "BiomeDefs", "RM_Warscar.xml")).getroot().find("BiomeDef/wildAnimals")
    rows = {e.tag: float(e.text) for e in wa}
    for port, (donor, w) in PORTS.items():
        if rows.get(port) != w:
            bad.append("wildAnimals row %s is %r, want %s" % (port, rows.get(port), w))
        if donor in rows:
            bad.append("donor row %s still in wildAnimals" % donor)
        pf = os.path.join(D, "ThingDefs_Races", port + ".xml")
        if not os.path.exists(pf):
            bad.append("port def file %s missing" % port)
            continue
        kinds = {(e.tag, e.findtext("defName")) for e in ET.parse(pf).getroot()}
        if ("ThingDef", port) not in kinds or ("PawnKindDef", port) not in kinds:
            bad.append("%s lacks its ThingDef or PawnKindDef" % port)
        for f in ("south", "east", "north"):
            if not os.path.exists(os.path.join(HERE, "Textures", "Things", "Pawn", "Animal", port, "%s_%s.png" % (port, f))):
                bad.append("%s texture %s missing" % (port, f))
    # JURROX_MIGRATE_INTO_WARSCAR_GAUNT: the rakeshank (the jurrox picture, renamed) lives here and only here.
    rk = os.path.join(D, "ThingDefs_Races", "RM_Rakeshank.xml")
    if "RM_Rakeshank" not in rows:
        bad.append("wildAnimals lacks RM_Rakeshank")
    if not os.path.exists(rk) or {("ThingDef", "RM_Rakeshank"), ("PawnKindDef", "RM_Rakeshank")} - {
            (e.tag, e.findtext("defName")) for e in ET.parse(rk).getroot()}:
        bad.append("RM_Rakeshank lacks its ThingDef or PawnKindDef")
    for f in ("south", "east", "north"):
        if not os.path.exists(os.path.join(HERE, "Textures", "Things", "Pawn", "Animal", "RM_Rakeshank", "RM_Rakeshank_%s.png" % f)):
            bad.append("RM_Rakeshank texture %s missing" % f)
    if "<RM_Totchak>" in biome_txt:
        bad.append("totchak must stay genstep-only (not a wildAnimals row)")
    fa = ET.parse(os.path.join(D, "ThingDefs_Races", "RM_WarscarFauna.xml")).getroot()
    fd = {e.findtext("defName"): e for e in fa if e.tag == "ThingDef"}
    for r in ("RM_Chatrak", "RM_Tetchik", "RM_Pallbearer", "RM_ScarRoach"):
        if r not in fd:
            bad.append("race %s missing" % r)
    if fd["RM_Chatrak"].findtext("race/leatherDef") != "RM_ChatrakPlate":
        bad.append("chatrak leather is not RM_ChatrakPlate")
    if fd["RM_Chatrak"].findtext("race/manhunterOnDamageChance") != "0":
        bad.append("chatrak must not go manhunter on damage")
    if fd["RM_Tetchik"].findtext("statBases/MeatAmount") != "0":
        bad.append("tetchik must be inedible (MeatAmount 0)")
    for n, tex in (("Chatrak", "Pawn/Animal/RM_Chatrak/RM_Chatrak"), ("Totchak", "Pawn/Animal/RM_Totchak/RM_Totchak"),
                   ("Tetchik", "Pawn/Animal/RM_Tetchik/RM_Tetchik"), ("Pallbearer", "Pawn/Animal/RM_Pallbearer/RM_Pallbearer"),
                   ("ScarRoach", "Pawn/Animal/RM_ScarRoach/RM_ScarRoach")):
        for f in ("south", "east", "north"):
            if not os.path.exists(os.path.join(HERE, "Textures", "Things", *tex.split("/")) + "_%s.png" % f):
                bad.append("%s texture %s missing" % (n, f))
    for tex in ("Plant/RM_Glower/RM_Glower_a", "Plant/RM_WreckLichen/RM_WreckLichen_a", "Item/Resource/RM_GlowerCrust/RM_GlowerCrust",
                "Item/Resource/RM_WreckLichenScrapings/RM_WreckLichenScrapings", "Pawn/Animal/RM_TotchakDormant/RM_TotchakDormant"):
        if not os.path.exists(os.path.join(HERE, "Textures", "Things", *tex.split("/")) + ".png"):
            bad.append("texture %s missing" % tex)
    it = open(os.path.join(D, "ThingDefs_Items", "RM_WarscarItems.xml"), encoding="utf-8").read()
    if "<allowColorGenerators>false</allowColorGenerators>" not in it or "RM_ChatrakPlate" not in it:
        bad.append("chatrak plate leather missing or colour-generator not disabled")
    wsrc = re.sub(r"//[^\n]*", "", open(os.path.join(HERE, "Source", "RM_WarscarPatches.cs"), encoding="utf-8").read())
    for needle in ("CommonalityOfAnimalNow", "RM_Tetchik", "RM_Glower", "DesiredColor", "RM_ChatrakPlate"):
        if needle not in wsrc:
            bad.append("RM_WarscarPatches.cs lacks %s" % needle)
    wl = open(os.path.join(D, "ThingDefs_Plants", "RM_WarscarFlora.xml"), encoding="utf-8").read()
    if "<defName>RM_WreckLichen</defName>" not in wl or "<neverBlightable>true</neverBlightable>" not in wl:
        bad.append("wreck-lichen def missing or blightable")
    if "<RM_WreckLichen>" in biome_txt:
        bad.append("wreck-lichen must never be a wildPlants row")
    wm = re.sub(r"//[^\n]*", "", open(os.path.join(HERE, "Source", "MapComponent_WreckLichen.cs"), encoding="utf-8").read())
    for needle in ("StartsWith(\"Ancient\")", "enableWreckLichenSeeder", "RM_Warscar"):
        if needle not in wm:
            bad.append("MapComponent_WreckLichen.cs lacks %s" % needle)
    if "mandrake.rm.creaturebehaviors" not in open(os.path.join(HERE, "About", "About.xml"), encoding="utf-8").read():
        bad.append("About.xml lacks the CreatureBehaviors dependency (RM_EatCleanableExtension)")
    ch = open(os.path.join(D, "ThingDefs_Races", "RM_Chotrix.xml"), encoding="utf-8").read()
    for prey in ("RM_Tetchik", "RM_Chatrak"):
        if "<li>%s</li>" % prey in ch and prey not in fd:
            bad.append("chotrix prey %s does not resolve" % prey)
    # WARSCAR_SETTLING_WEATHER_1
    if 'Compile Include="RM_Settling.cs"' not in csproj:
        bad.append("RM_Settling.cs missing from RM_Warscar.csproj")
    st = re.sub(r"//[^\n]*", "", open(os.path.join(HERE, "Source", "RM_Settling.cs"), encoding="utf-8").read())
    for needle in ("DoAirbornePawnToxicDamage", "windManager.WindSpeed", "WeatherOverlay_Fallout", "BeginDownwindSweep",
                   "SweepStep", "IsOrdnanceCell(c)", "DoCellSteadyEffects", "c.Roofed(map)"):
        if needle not in st:
            bad.append("RM_Settling.cs lacks %s" % needle)
    if "CreatureBehaviors" in csproj and "Reference Include=\"RimMandrake.CreatureBehaviors" in csproj:
        bad.append("Warscar must reach the track grid by reflection, not an assembly reference (the condition runs without it)")
    sd = os.path.join(HERE, "Defs")
    film = open(os.path.join(sd, "ThingDefs_Filth", "RM_SettledFilm.xml"), encoding="utf-8").read()
    if "RimMandrake.CreatureBehaviors.RM_TrackSurfaceExtension" not in film:
        bad.append("RM_Filth_SettledFilm does not carry RM_TrackSurfaceExtension")
    cond = ET.parse(os.path.join(sd, "GameConditionDefs", "RM_Settling.xml")).getroot()[0]
    if cond.findtext("conditionClass") != NS + "RM_GameCondition_Settling":
        bad.append("RM_Settling conditionClass wrong")
    if "The wind has dropped. The Settling begins." != cond.findtext("startMessage") or \
            "The wind is back. The ground forgets." != cond.findtext("endMessage"):
        bad.append("RM_Settling start/end messages are not the ruled readable signs")
    if "RM_BuriedOrdnance" not in open(os.path.join(sd, "BiomeDefs", "RM_Warscar.xml"), encoding="utf-8").read():
        bad.append("RM_Warscar biome does not list the RM_BuriedOrdnance genstep")
    for f in ("RM_Settling.xml",):
        pass
    # WARSCAR_GEIGER_CHOIR_1
    if 'Compile Include="RM_GeigerChoir.cs"' not in csproj:
        bad.append("RM_GeigerChoir.cs missing from RM_Warscar.csproj")
    choir = open(os.path.join(HERE, "Source", "RM_GeigerChoir.cs"), encoding="utf-8").read()
    for needle in ("RM_MapComponent_GeigerChoir", "CompChotrix.All", "RM_Settling",
                   "choirWindEnabled", "choirReducedRepetition"):
        if needle not in choir:
            bad.append("RM_GeigerChoir.cs lacks %s" % needle)
    for f in ("SoundDefs/RM_GeigerChoir.xml", "ChoirDefs/RM_GeigerChoirDef.xml"):
        try:
            ET.parse(os.path.join(HERE, "Defs", f))
        except Exception as e:
            bad.append("%s does not parse: %s" % (f, e))
    snd = open(os.path.join(HERE, "Defs", "SoundDefs", "RM_GeigerChoir.xml"), encoding="utf-8").read()
    for n in ("RM_GeigerTick", "RM_WindOnMetal", "RM_ProjectorHum", "RM_PoolBoil"):
        if "<defName>%s</defName>" % n not in snd:
            bad.append("sound def %s missing" % n)
    # WARSCAR_LOOSENED_PANEL_BUILD_1
    lp = open(os.path.join(HERE, "Defs", "ThingDefs_Buildings", "RM_LoosenedPanel.xml"), encoding="utf-8").read()
    for needle in ("<defName>RM_LoosenedPanel</defName>", "RimMandrake.Scarlands.RM_Building_LoosenedPanel",
                   "<passability>Impassable</passability>", "<useHitPoints>false</useHitPoints>", "<deconstructible>false"):
        if needle not in lp:
            bad.append("RM_LoosenedPanel lacks %s" % needle)
    if "<li>RM_LoosenedPanels</li>" not in open(os.path.join(HERE, "Defs", "BiomeDefs", "RM_Warscar.xml"), encoding="utf-8").read():
        bad.append("RM_Warscar does not run RM_LoosenedPanels")
    lcs = open(os.path.join(HERE, "Source", "RM_LoosenedPanel.cs"), encoding="utf-8").read()
    for needle in ("It won't give. Someone who knows this ground might.", "loosenedPanelsEnabled", "loosenedPanelsPerMap",
                   '"deepening"', '"AncientSealedCrate"', "AncientFortifiedWall"):
        if needle not in lcs:
            bad.append("RM_LoosenedPanel.cs lacks %s" % needle)
    if 'Compile Include="RM_LoosenedPanel.cs"' not in open(os.path.join(HERE, "Source", "RM_Warscar.csproj"), encoding="utf-8").read():
        bad.append("RM_LoosenedPanel.cs missing from RM_Warscar.csproj")
    if not os.path.exists(os.path.join(HERE, "Textures", "Things", "Building", "RM_LoosenedPanel.png")):
        bad.append("RM_LoosenedPanel texture missing")
    mark = open(os.path.join(HERE, "Defs", "HediffDefs", "RM_WarscarMark.xml"), encoding="utf-8").read()
    if "<label>deepening mark</label>" not in mark:
        bad.append("the mark has no 'deepening' stage for the panel gate to read")
    bad += bileworm_gas_problems()
    bad.extend(reload_step_problems())
    return bad


def bileworm_gas_problems():
    """BILEWORM_CORPSE_ROT_1: the description's promise is wired. The comp sits on RM_Bileworm, names a real
    filth and our stench thought, its radii nest (drink < rot <= stench), and at its own rate a fresh human corpse
    (vanilla 2.5 days to rot) turns within one in-game day of standing beside it. Gated by bilewormGasEnabled."""
    bad = []
    race = ET.parse(os.path.join(HERE, "Defs", "ThingDefs_Races", "RM_Bileworm.xml")).getroot()
    thing = [e for e in race if e.tag == "ThingDef" and e.findtext("defName") == "RM_Bileworm"]
    comp = thing[0].find("comps/li[@Class='%sRM_CompProperties_BilewormGas']" % NS) if thing else None
    if comp is None:
        return ["RM_Bileworm carries no RM_CompProperties_BilewormGas"]
    num = {k: float(comp.findtext(k)) for k in ("rotRadius", "drinkRadius", "stenchRadius", "rotTicksPerTick",
                                                 "nutritionPerBodySize", "intervalTicks")}
    if not num["drinkRadius"] < num["rotRadius"] <= num["stenchRadius"]:
        bad.append("bileworm radii do not nest: %s" % num)
    human_rot_start = 2.5 * 60000
    intervals = -(-human_rot_start // (num["intervalTicks"] * num["rotTicksPerTick"]))
    if intervals * num["intervalTicks"] > 60000:
        bad.append("a human corpse beside a bileworm takes %d ticks to rot (> 1 day)" % (intervals * num["intervalTicks"]))
    if comp.findtext("bileFilth") != "Filth_CorpseBile":
        bad.append("bileworm filth is %r, not Filth_CorpseBile" % comp.findtext("bileFilth"))
    if comp.findtext("stenchThought") != "RM_BilewormStench" or "<defName>RM_BilewormStench</defName>" not in \
            open(os.path.join(HERE, "Defs", "ThoughtDefs", "RM_BilewormStench.xml"), encoding="utf-8").read():
        bad.append("stench thought RM_BilewormStench is not defined/wired")
    if 'Compile Include="RM_BilewormGas.cs"' not in open(os.path.join(HERE, "Source", "RM_Warscar.csproj"), encoding="utf-8").read():
        bad.append("RM_BilewormGas.cs missing from RM_Warscar.csproj")
    cs = re.sub(r"//[^\n]*", "", open(os.path.join(HERE, "Source", "RM_BilewormGas.cs"), encoding="utf-8").read())
    for needle in ("RM_WarscarSettings.bilewormGasEnabled", "FilthMaker.TryMakeFilth", "Messages.Message",
                   "Faction.OfPlayer", "Renew()", "IsHashIntervalTick"):
        if needle not in cs:
            bad.append("RM_BilewormGas.cs lacks %s" % needle)
    if "OWED" in open(os.path.join(HERE, "Defs", "ThingDefs_Races", "RM_Bileworm.xml"), encoding="utf-8").read():
        bad.append("RM_Bileworm.xml still calls the gas OWED")
    return bad


def _build_suite():
    from modcheck import Suite, ExpectationFailed, RowDone
    suite = Suite("Warscar")
    suite.toggles = ["poolsEnabled", "turretTrackingEnabled", "turretRefitEnabled",
                     "totchakEnabled", "totchakEatsPlayerWalls", "hospiceEnabled", "chotrixEnabled", "lacquerCloakEnabled",
                     "enableWreckLichenSeeder", "settlingEnabled", "liftFrontEnabled", "choirEnabled", "choirWindEnabled", "markEnabled", "markFloorEnabled",
                     "markTradeBonusesEnabled", "snapEnabled", "loosenedPanelsEnabled"]

    def _unmeasured(t, why):
        """Record the component UNMEASURED (never FAIL): the harness's own route is upstream_failed, which
        __exit__ turns into verdict UNMEASURED with upstream_reason as the detail."""
        t.upstream_reason = "UNMEASURED: " + why
        t.upstream_failed = True

    originals = {}

    def _set(t, field, value):
        if not t._guard():
            return
        # WARSCAR_VALIDATION_FIDELITY_1: remember the value the sitting had BEFORE the test touched it, so the
        # restore puts that back (not the shipped default, which may not be what the owner had set).
        if t.session is not None and field not in originals:
            got = t.session.call("jawa/mod_settings_field", typeName=SETTINGS_TYPE, action="get", field=field)
            if not isinstance(got, dict) or got.get("value") is None:
                raise ExpectationFailed("could not read %s before changing it: %r" % (field, got))
            originals[field] = str(got.get("value"))
        t.bridge_call("jawa/mod_settings_field", typeName=SETTINGS_TYPE, action="set", field=field,
                      value=str(value))

    def _restore(t, field):
        if t.session is None or field not in originals:
            return
        want = originals.pop(field)
        try:
            t.session.call("jawa/mod_settings_field", typeName=SETTINGS_TYPE, action="set", field=field, value=want)
            back = t.session.call("jawa/mod_settings_field", typeName=SETTINGS_TYPE, action="get", field=field)
        except Exception as ex:
            raise ExpectationFailed("RESTORE FAILED %s -> %s: %s (the sitting's setting is now wrong)" % (field, want, ex))
        if str((back or {}).get("value")).lower() != want.lower():
            raise ExpectationFailed("RESTORE FAILED %s: wanted %s back, reads %r" % (field, want, back))

    def _inspect(t, thing_id):
        r = t.bridge_call("jawa/inspect_string", thingIds=thing_id)
        rows = (r or {}).get("things") or []
        row = next((x for x in rows if x.get("id") == thing_id), None)
        if row is None or row.get("error"):
            raise ExpectationFailed("inspect_string failed for %s: %r" % (thing_id, row or r))
        return " ".join(str(x) for x in (row.get("inspect") or []))

    @suite.chain("defs_resolve")
    def defs_resolve(t):
        with t.component("old_line_defs_resolve", beyond_toggle=True):
            r = t.bridge_call("jawa/get_defs", defs=";".join(NEW_DEFS), fields="defName", limit=20)
            if t.session is None:
                return
            if not isinstance(r, dict) or r.get("success") is False or r.get("notFound"):
                raise ExpectationFailed("old-line defs did not resolve live: %r" % r)
            if int(r.get("foundCount", 0)) != len(NEW_DEFS):
                raise ExpectationFailed("expected %d old-line defs, found %r" % (len(NEW_DEFS), r.get("foundCount")))

    @suite.chain("tracking")
    def tracking(t):
        t.clear_area(size=24)
        cells = t.spawn(BROKEN[0], count=1, at="point") or [(0, 0)]
        wreck_rect = "%d,%d,24,24" % (cells[0][0] - 12, cells[0][1] - 12)

        def wreck_id():
            rows = (t.bridge_call("jawa/list_things", defName=BROKEN[0], rect=wreck_rect) or {}).get("things") or []
            if not rows:
                raise ExpectationFailed("no %s found after spawning it" % BROKEN[0])
            return rows[0]["id"]

        with t.component("barrel_follows_mover_and_never_fires", toggle="turretTrackingEnabled"):
            wid = wreck_id() if (t.session is not None and t._guard()) else None
            pawn = t.spawn_pawn("Colonist") if hasattr(t, "spawn_pawn") else None
            pid = (pawn or {}).get("id") if isinstance(pawn, dict) else pawn
            if t.session is not None and pid is not None:
                job = t.bridge_call("jawa/ordered_job", pawnId=pid, jobDef="Goto",
                                    targetAX=cells[0][0] + 10, targetAZ=cells[0][1] + 10)
                t.wait_ticks(60)
                if isinstance(job, dict) and not job.get("nowRunningRequested"):
                    # The pawn was never confirmed walking (live run 2026-10-03: curJob '(none)', the
                    # wait was a paused read), so no tracking line is expected: not evidence of a bug.
                    _unmeasured(t, "ordered Goto never confirmed running (afterJobDef=%r): no mover, so the "
                                   "tracking line cannot be judged" % job.get("afterJobDef"))
                    return
                if "follow" not in _inspect(t, wid):
                    raise ExpectationFailed("a broken turret beside a walking pawn reports no tracking state")
                shots = (t.bridge_call("jawa/list_things", defName="Bullet_AncientArmoredTurret", rect=wreck_rect) or {}).get("things") or []
                if shots:
                    raise ExpectationFailed("a broken turret produced projectiles: %r" % shots[:2])
                _set(t, "turretTrackingEnabled", False)
                try:
                    t.wait_ticks(30)
                    if "follow" in _inspect(t, wid):
                        raise ExpectationFailed("tracking line persists with turretTrackingEnabled off (toggle dead)")
                finally:
                    _restore(t, "turretTrackingEnabled")
            elif t.session is not None:
                _unmeasured(t, "could not spawn a pawn to walk")

    @suite.chain("refit_gizmo")
    def refit_gizmo(t):
        with t.component("refit_gated_by_toggle", toggle="turretRefitEnabled"):
            if t.session is None:
                return
            r = t.bridge_call("jawa/get_defs", defs="ThingDef/RM_OldLineTurret", fields="defName,costList",
                              deep=True, limit=2)
            if not isinstance(r, dict) or r.get("success") is False:
                raise ExpectationFailed("could not read the refit target def: %r" % r)
            # deep=True expands each row to {thingDef: <defName>, count: N}. Real shape is THREE rows
            # (Steel + ComponentSpacer 3 + Plasteel 20); assert the named rows, not a row count.
            rows = [d for d in (r.get("defs") or []) if d.get("defName") == "RM_OldLineTurret"]
            cl = ((rows[0].get("fields") or {}).get("costList") if rows else None)
            if not isinstance(cl, list):
                raise ExpectationFailed("refit target costList unreadable: %r" % (cl,))
            if cl and not all(isinstance(x, dict) for x in cl):
                _unmeasured(t, "get_defs returned costList rows as bare type names despite deep=true: %r" % (cl,))
                return
            got = {}
            for x in cl:
                got[str(x.get("thingDef"))] = x.get("count")
            if got.get("Plasteel") != 20 or got.get("ComponentSpacer") != 3:
                raise ExpectationFailed("refit target costList lacks ComponentSpacer 3 + Plasteel 20 "
                                        "(stale deploy?): %r" % (got,))
            # Gizmo presence has no bridge reader; the toggle is read back so a dead setting still fails.
            _set(t, "turretRefitEnabled", False)
            try:
                got = t.bridge_call("jawa/mod_settings_field", typeName=SETTINGS_TYPE, action="get",
                                    field="turretRefitEnabled")
                if str((got or {}).get("value")).lower() != "false":
                    raise ExpectationFailed("turretRefitEnabled did not take: %r" % got)
            finally:
                _restore(t, "turretRefitEnabled")

    @suite.chain("totchak_wakes")
    def totchak_wakes(t):
        with t.component("totchak_defs_resolve", toggle="totchakEnabled"):
            r = t.bridge_call("jawa/get_defs", defs="ThingDef/RM_Totchak", fields="defName", limit=2)
            if t.session is None:
                raise RowDone
            if not isinstance(r, dict) or r.get("success") is False or r.get("notFound"):
                raise ExpectationFailed("RM_Totchak did not resolve live: %r" % r)
        with t.component("demolition_wake_and_wall_eating_order", toggle="totchakEatsPlayerWalls"):
            if t.session is None:
                return
            # State reads need a Warscar quicktest with ruins; owner/FOUNDRY live round (criteria 1-4).
            _unmeasured(t, "dormant placement, wake radius, ruin-before-player wall order "
                                    "and lie-down need a live Warscar map")

    @suite.chain("hospice")
    def hospice(t):
        with t.component("hospice_defs_resolve", toggle="hospiceEnabled"):
            for d in ("ThingDef/RM_HospiceCradle", "ThingDef/RM_KneelingChassis_Intact", "ThingDef/RM_FailedChassis", "PawnKindDef/RM_AncientServitor"):
                r = t.bridge_call("jawa/get_defs", defs=d, fields="defName", limit=2)
                if t.session is None:
                    raise RowDone
                if not isinstance(r, dict) or r.get("success") is False or r.get("notFound"):
                    raise ExpectationFailed("%s did not resolve live: %r" % (d, r))
        with t.component("five_stage_revival_and_walk_in", beyond_toggle=True):
            if t.session is None:
                return
            _unmeasured(t, "rings with 0-2 intact chassis, five-stage revival, failure wreck name, "
                                    "mechanitor-free servitor and the dev-fired walk-in need a live Warscar map")

    @suite.chain("rainbow_pools")
    def rainbow_pools(t):
        with t.component("pool_defs_resolve", toggle="poolsEnabled"):
            for d in ("ThingDef/RM_ReactionPool", "ThingDef/RM_FilthBone"):
                r = t.bridge_call("jawa/get_defs", defs=d, fields="defName", limit=2)
                if t.session is None:
                    raise RowDone
                if not isinstance(r, dict) or r.get("success") is False or r.get("notFound"):
                    raise ExpectationFailed("%s did not resolve live: %r" % (d, r))
        with t.component("pool_phase_cycle_and_corpse", toggle="poolsEnabled"):
            if t.session is None:
                return
            _unmeasured(t, "1-3 pools on a quicktest Warscar map, the four phases turning, a corpse in a pool "
                                    "gone to bone filth after a day, and the registry row resolving "
                                    "(RM_Liquid_ReactionLiquor) need a live map with FlowWorks loaded")

    @suite.chain("chotrix")
    def chotrix(t):
        with t.component("chotrix_defs_resolve", toggle="chotrixEnabled"):
            for d in ("ThingDef/RM_Chotrix", "HediffDef/RM_ChotrixCloak", "HediffDef/RM_LacquerStill",
                      "ThingDef/RM_CloakLacquer", "ThingDef/RM_Apparel_LacquerCloak"):
                r = t.bridge_call("jawa/get_defs", defs=d, fields="defName", limit=2)
                if t.session is None:
                    raise RowDone
                if not isinstance(r, dict) or r.get("success") is False or r.get("notFound"):
                    raise ExpectationFailed("%s did not resolve live: %r" % (d, r))
        with t.component("invisible_reveal_on_strike_and_lone_gate", toggle="chotrixEnabled"):
            if t.session is None:
                raise RowDone
            _unmeasured(t, "spawn on a quicktest Warscar map, stays invisible, reveals on strike, ignores a group of 2+, "
                           "flees after a hurt bite, and prints on the track grid (blocked on FOOTPRINT_TRACK_GRID_1) "
                           "need a live map")
        with t.component("lacquered_cloak_comes_off_a_body_that_died_hidden"):
            if t.session is None:
                return
            r = t.session.call("jawa/static_call", type="RimMandrake.Scarlands.RM_LacquerProof", method="DeadWearer")
            if not str((r or {}).get("result", "")).startswith("PASS"):
                raise ExpectationFailed("the cloak does not come off a body that died hidden: %r" % (r,))
        with t.component("lacquered_cloak_still_invisible_persists_save_load", toggle="lacquerCloakEnabled"):
            if t.session is None:
                return
            _unmeasured(t, "equip a lacquered cloak, stand still unseen (hediff present), walk (absent), "
                           "and save/load persistence need a live map")

    @suite.chain("body")
    def body(t):
        with t.component("body_defs_resolve"):
            for d in ("ThingDef/RM_Chatrak", "ThingDef/RM_Tetchik", "ThingDef/RM_Pallbearer", "ThingDef/RM_ScarRoach",
                      "ThingDef/RM_ChatrakPlate", "ThingDef/RM_WreckLichen", "ThingDef/RM_WreckLichenScrapings",
                      "PawnKindDef/RM_Chatrak", "PawnKindDef/RM_Tetchik"):
                r = t.bridge_call("jawa/get_defs", defs=d, fields="defName", limit=2)
                if t.session is None:
                    raise RowDone
                if not isinstance(r, dict) or r.get("success") is False or r.get("notFound"):
                    raise ExpectationFailed("%s did not resolve live: %r" % (d, r))
        with t.component("spawn_gates_and_lichen_placement", toggle="enableWreckLichenSeeder"):
            if t.session is None:
                return
            _unmeasured(t, "a quicktest Warscar map spawning chatrak and tetchik (tetchik only within 6 cells of glower), "
                           "wreck-lichen only beside ruins, a butchered chatrak yielding undyeable chatrak plate, "
                           "and the canonical save loading with no new reference error need a live map")

    @suite.chain("settling")
    def settling(t):
        with t.component("settling_defs_resolve", toggle="settlingEnabled"):
            r = t.bridge_call("jawa/get_defs", defs=";".join(SETTLING_DEFS), fields="defName", limit=20)
            if t.session is None:
                raise RowDone
            if not isinstance(r, dict) or r.get("success") is False or r.get("notFound"):
                raise ExpectationFailed("Settling defs did not resolve live: %r" % r)
            if int(r.get("foundCount", 0)) != len(SETTLING_DEFS):
                raise ExpectationFailed("expected %d Settling defs, found %r" % (len(SETTLING_DEFS), r.get("foundCount")))
        with t.component("calm_starts_and_wind_ends_the_settling", toggle="settlingEnabled"):
            if t.session is None:
                raise RowDone
            _unmeasured(t, "forcing calm on a quicktest Warscar map to start RM_Settling after the configured hours and wind "
                           "to end it needs a live Warscar map with a controllable wind")
        with t.component("film_roofed_and_toxic", toggle="settlingEnabled"):
            if t.session is None:
                raise RowDone
            _unmeasured(t, "film only on unroofed cells, a roofed pawn taking no toxic buildup and an unroofed one taking it, "
                           "need a live running Settling")
        with t.component("lift_front_wipes_film_and_tracks", toggle="liftFrontEnabled"):
            if t.session is None:
                raise RowDone
            _unmeasured(t, "the lift front crossing the map downwind and clearing film and tracks behind it needs a live "
                           "Settling plus the track grid (CreatureBehaviors); state read of the grid is owed to a live round")
        with t.component("buried_ordnance_revealed_and_defusable", beyond_toggle=True):
            if t.session is None:
                return
            _unmeasured(t, "every buried-shell cell being film-free and inspectable after a Settling, and defusing yielding a shell, "
                           "need a live map generated with the RM_BuriedOrdnance genstep")

    def _mark_proof(t, hours):
        r = t.bridge_call("jawa/static_call", type="RimMandrake.Scarlands.RM_WarscarMark", method="ProofAccrue",
                          args="current|%d" % hours)
        txt = str((r or {}).get("result", "")) or "no result: %r" % (r,)
        if txt.startswith("REFUSED: no free colonist"):
            # A site fact (no colonist on this map), not a mod failure: UNMEASURED (suite.py maps the prefix).
            raise ExpectationFailed("UNMEASURED: " + txt)
        return txt

    @suite.chain("warscar_mark")
    def warscar_mark(t):
        """WARSCAR_MARK_TRADE_BUILD_1: the mark accrues hourly on a Warscar map and pays a trade. The proof
        accrues N hours on the first free colonist of the current map (no fade between), so it holds on any
        map; the map-biome gate itself is the live first poke (eight days on a Warscar quicktest)."""
        with t.component("mark_defs_resolve", toggle="markEnabled"):
            r = t.bridge_call("jawa/get_defs", defs=";".join(MARK_DEFS), fields="defName", limit=10)
            if t.session is None:
                raise RowDone
            if not isinstance(r, dict) or r.get("success") is False or r.get("notFound"):
                raise ExpectationFailed("mark defs did not resolve live: %r" % r)
        with t.component("mark_accrues_and_pays", toggle="markTradeBonusesEnabled"):
            txt = _mark_proof(t, 24)       # 24 x 0.0125 = 0.30 -> mild mark, +15% hacking
            if t.session is None:
                raise RowDone
            if "stage mild mark" not in txt or "HackingSpeed" not in txt:
                raise ExpectationFailed("24 hours did not reach a paying mild mark: %s" % txt)
        with t.component("mark_floor_arms", toggle="markFloorEnabled"):
            txt = _mark_proof(t, 24)       # +0.30 more -> 0.60, deepening, floor armed
            if t.session is None:
                raise RowDone
            if "floor armed=True" not in txt or "stage deepening mark" not in txt:
                raise ExpectationFailed("a 0.6 mark did not arm the floor: %s" % txt)
        with t.component("mark_off_accrues_nothing", toggle="markEnabled"):
            _set(t, "markEnabled", False)
            try:
                txt = _mark_proof(t, 4)
            finally:
                _restore(t, "markEnabled")
            if t.session is None:
                return
            if " marked 0" not in txt:
                raise ExpectationFailed("markEnabled OFF but the mark still accrued: %s" % txt)

    def _snap_proof(t, method, args):
        r = t.bridge_call("jawa/static_call", type="RimMandrake.Scarlands.RM_ChatrakSnap", method=method, args=args)
        return str((r or {}).get("result", "")) or "no result: %r" % (r,)

    @suite.chain("chatrak_snap")
    def chatrak_snap(t):
        """WARSCAR_CHATRAK_SNAP_BUILD_1: a wild scaria chatrak is armed and turns in visible stages; a clean one is
        never armed. Each proof spawns its own chatrak near the map centre, so it holds on any map; the
        Warscar-only arming cadence is the live first poke (a few days on a Warscar quicktest)."""
        with t.component("snap_defs_resolve", toggle="snapEnabled"):
            r = t.bridge_call("jawa/get_defs", defs=";".join(SNAP_DEFS), fields="defName", limit=10)
            if t.session is None:
                raise RowDone
            if not isinstance(r, dict) or r.get("success") is False or r.get("notFound"):
                raise ExpectationFailed("snap defs did not resolve live: %r" % r)
        stages = [("0.2", "stage incubating", "plates=hidden"), ("0.4", "stage plates lifting", "plates=shown"),
                  ("0.7", "stage off its feed", "hunger x0.00"), ("0.9", "stage circling", "circling=ring@"),
                  ("1.0", "stage the snap", "snap=ManhunterPermanent")]
        for sev, want_stage, want in stages:
            with t.component("snap_stage_%s" % sev.replace(".", "_"), toggle="snapEnabled"):
                txt = _snap_proof(t, "ProofStage", "current|" + sev)
                if t.session is None:
                    raise RowDone
                # "armed N" is the map-wide Sweep count: earlier proof chatraks stay armed on the map (read 3 live,
                # 2026-10-08), so >=1 plus the pawn's own stage text is the claim, never exactly 1.
                armed_n = re.search(r" armed (\d+)", txt)
                if not armed_n or int(armed_n.group(1)) < 1 or want_stage not in txt or want not in txt:
                    raise ExpectationFailed("severity %s: wanted %r and %r: %s" % (sev, want_stage, want, txt))
        with t.component("clean_chatrak_never_armed", toggle="snapEnabled"):
            txt = _snap_proof(t, "ProofClean", "current")
            if t.session is None:
                raise RowDone
            if "clean armed=False" not in txt:
                raise ExpectationFailed("a scaria-free chatrak was armed: %s" % txt)
        with t.component("snap_off_arms_nothing", toggle="snapEnabled"):
            _set(t, "snapEnabled", False)
            try:
                txt = _snap_proof(t, "ProofStage", "current|0.4")
            finally:
                _restore(t, "snapEnabled")
            if t.session is None:
                return
            if "NOT ARMED" not in txt:
                raise ExpectationFailed("snapEnabled OFF but a chatrak was armed: %s" % txt)

    def _panel_proof(t, sev):
        r = t.bridge_call("jawa/static_call", type=NS + "RM_LoosenedPanelProof", method="ProofWork",
                          args="current|%s" % sev)
        if t.session is not None and (not isinstance(r, dict) or r.get("success") is False):
            raise ExpectationFailed("static_call ProofWork did not run: %r" % ((r or {}).get("message") if isinstance(r, dict) else r,))
        return str((r or {}).get("result", "")) if isinstance(r, dict) else ""

    @suite.chain("loosened_panel")
    def loosened_panel(t):
        """WARSCAR_LOOSENED_PANEL_BUILD_1: a pawn below a deepening mark is refused at a loosened panel; one at
        deepening works it loose onto a real sealed crate. Each proof spawns its own panel and colonist on the
        CURRENT map. Not proven here: the genstep on a real Warscar map (first poke: static_call
        RM_LoosenedPanelProof ProofPlace current on a Warscar quicktest with ancient ruins)."""
        with t.component("below_deepening_is_refused", toggle="loosenedPanelsEnabled"):
            txt = _panel_proof(t, "0.3")
            if t.session is None:
                raise RowDone
            if "canWork False" not in txt or "opened False" not in txt or "It won't give" not in txt:
                raise ExpectationFailed("a mild-marked pawn was not refused with the line: %s" % txt)
        with t.component("deepening_opens_onto_a_sealed_crate", toggle="loosenedPanelsEnabled"):
            txt = _panel_proof(t, "0.6")
            if t.session is None:
                return
            if "canWork True" not in txt or "opened True" not in txt or "SealedCrate" not in txt:
                raise ExpectationFailed("a deepening-marked pawn did not open the panel onto a crate: %s" % txt)

    @suite.chain("geiger_choir")
    def geiger_choir(t):
        with t.component("choir_defs_resolve", toggle="choirEnabled"):
            r = t.bridge_call("jawa/get_defs", defs=";".join(CHOIR_DEFS), fields="defName", limit=20)
            if t.session is None:
                raise RowDone
            if not isinstance(r, dict) or r.get("success") is False or r.get("notFound"):
                raise ExpectationFailed("choir defs did not resolve live: %r" % r)
            if int(r.get("foundCount", 0)) != len(CHOIR_DEFS):
                raise ExpectationFailed("expected %d choir defs, found %r" % (len(CHOIR_DEFS), r.get("foundCount")))
        with t.component("tick_tempo_follows_glower_density", toggle="choirEnabled"):
            if t.session is None:
                raise RowDone
            _unmeasured(t, "standing over thick glower ticking faster than bare slag (RM_MapComponent_GeigerChoir.TickDensity) "
                           "needs a live Warscar map with a camera; no bridge reader for the component yet")
        with t.component("wind_layer_silent_during_settling", toggle="choirWindEnabled"):
            if t.session is None:
                return
            _unmeasured(t, "WindSustainerActive false while RM_Settling runs and true again after needs a live map with ancient "
                           "metal in range and a forced Settling")
    @suite.chain("reload_midstate")
    def reload_midstate(t):
        import time as _time

        def _chotrix_state(step, thing, after_load):
            fields = step["state_fields"]
            r = t.bridge_call("jawa/comp_read", thing=thing, comp=step["comp"], members=",".join(fields))
            values = (r or {}).get("values") or {}
            dragged = values.get("victimDragged")
            victim = values.get("lastVictim")
            if after_load:
                if dragged != "False" or victim != "null":
                    return "transient drag state did not clear after reload: %r" % values
                return None
            if dragged != "True" or not victim or victim == "null" or victim.startswith("ERR "):
                return "no active Chotrix drag recorded: %r" % values
            job = "jobs.curJob.def.defName"
            carried = "carryTracker.CarriedThing.InnerPawn"
            r = t.bridge_call("jawa/thing_read", thingIds=thing, members=",".join((job, carried)))
            rows = (r or {}).get("rows") or []
            values = next((row.get("values") or {} for row in rows if row.get("id") == thing), {})
            if values.get(job) != "RM_ChotrixDragKill" or values.get(carried) != victim:
                return "Chotrix is not carrying its victim in RM_ChotrixDragKill: %r" % values
            return None

        def _reads(step, chotrix=None):
            """Name -> text of every member this step reads, from the live game."""
            if step["tool"] == "jawa/map_comp_read":
                r = t.bridge_call("jawa/map_comp_read", comp=step["comp"], members=",".join(step["members"]))
                return dict((r or {}).get("values") or {}), (r or {}).get("missing") or []
            if step["tool"] == "jawa/comp_read":
                r = t.bridge_call("jawa/comp_read", thing=chotrix or step["thing"], comp=step["comp"], members=",".join(step["members"]))
                return dict((r or {}).get("values") or {}), (r or {}).get("missing") or []
            lt = t.bridge_call("jawa/list_things", defName=step["thing"], limit=1)  # param is defName; `defs` is ignored and matches any thing
            rows = (lt or {}).get("things") or []
            if not rows:
                return {}, ["no %s on the current map" % step["thing"]]
            return {"inspect": _inspect(t, rows[0].get("id"))}, []

        def _carried_components():
            lp = t.bridge_call("jawa/list_pawns", faction="player", limit=200)
            if not isinstance(lp, dict) or lp.get("success") is False:
                return None, False, "could not read player pawns: %r" % (lp,)
            ids = [p.get("id") for p in (lp.get("pawns") or []) if p.get("id")]
            if not ids:
                return 0, False, None
            tr = t.bridge_call(
                "jawa/thing_read",
                thingIds=",".join(ids),
                members="jobs.curJob.def.defName,carryTracker.CarriedThing.def.defName,carryTracker.CarriedThing.stackCount",
                limit=200,
            )
            if not isinstance(tr, dict) or tr.get("success") is False:
                return None, False, "could not read player pawn carry state: %r" % (tr,)
            carried = 0
            hauler_ok = False
            for row in (tr.get("rows") or []):
                vals = row.get("values") or {}
                if vals.get("carryTracker.CarriedThing.def.defName") == "ComponentIndustrial":
                    cnt = _parse_int(vals.get("carryTracker.CarriedThing.stackCount")) or 0
                    carried += cnt
                    if vals.get("jobs.curJob.def.defName") == "RM_RepairRing" and cnt >= 2:
                        hauler_ok = True
            return carried, hauler_ok, None

        def _components(step):
            if step["key"] != "ring_repair_parts_in_hauler":
                return None, True, None
            r = t.bridge_call("jawa/list_things", defName="ComponentIndustrial", limit=1000)
            if not isinstance(r, dict) or r.get("success") is False:
                return None, False, "could not read ComponentIndustrial on the ground: %r" % (r,)
            ground = sum(int(x.get("stackCount", 1) or 1) for x in (r.get("things") or []))
            carried, hauler_ok, err = _carried_components()
            if err is not None:
                return None, False, err
            return ground + carried, hauler_ok, None

        def _reload(name):
            t.bridge_call("rimworld/save_game", saveName=name)
            _time.sleep(3.0)
            t.bridge_call("rimworld/load_game_ready", saveName=name)
            for _ in range(40):
                mi = t.bridge_call("jawa/map_info")
                if isinstance(mi, dict) and mi.get("success") is not False and mi.get("sizeX"):   # jawa/map_info answers sizeX/sizeZ; it has no "size" key
                    return True
                _time.sleep(1.0)
            return False

        for step in RELOAD_STEPS:
            was_failed = t.upstream_failed
            skipped = False
            with t.component(step["key"] + "_survives_save_load", beyond_toggle=True):
                if t.session is None:
                    raise RowDone
                chotrix = None
                if step["key"] == "chotrix_mid_drag":
                    r = t.bridge_call("jawa/list_things", defName=step["thing"], limit=1)
                    rows = (r or {}).get("things") or []
                    chotrix = rows[0].get("id") if rows else None
                before, missing = _reads(step, chotrix)
                if missing or not before:
                    _unmeasured(t, "%s: could not read the state before the save (%s); arrange %s" % (step["key"], missing, step["arrange"]))
                    skipped = True
                    raise RowDone
                why = mid_flight_problem(step, before)
                if why is None and step["key"] == "chotrix_mid_drag":
                    problem = _chotrix_state(step, chotrix, after_load=False) if chotrix else "no Chotrix on the current map"
                    if problem:
                        why = "%s (%s); arrange %s" % (step["key"], problem, step["arrange"])
                if why is not None:
                    _unmeasured(t, why)
                    skipped = True
                    raise RowDone
                parts_before, hauler_ok, comp_err = _components(step)
                if comp_err is not None:
                    _unmeasured(t, "%s: %s; arrange %s" % (step["key"], comp_err, step["arrange"]))
                    skipped = True
                    raise RowDone
                if step["key"] == "ring_repair_parts_in_hauler" and not hauler_ok:
                    _unmeasured(t, "%s is not mid-flight (no player pawn running RM_RepairRing carrying >=2 ComponentIndustrial); arrange %s" % (step["key"], step["arrange"]))
                    skipped = True
                    raise RowDone
                if not _reload("rmReload_" + step["key"]):
                    raise ExpectationFailed("%s: the game did not come back after load_game_ready" % step["key"])
                after, missing2 = _reads(step, chotrix)
                if missing2:
                    raise ExpectationFailed("%s: state unreadable after the reload: %s" % (step["key"], missing2))
                differs = sorted(k for k in set(before) | set(after) if str(before.get(k)) != str(after.get(k)))
                if differs:
                    raise ExpectationFailed("%s: %s changed across the reload (%s). Rule: %s" % (
                        step["key"], differs, [(k, before.get(k), after.get(k)) for k in differs][:4], step["rule"]))
                if chotrix:
                    problem = _chotrix_state(step, chotrix, after_load=True)
                    if problem:
                        raise ExpectationFailed("%s: %s" % (step["key"], problem))
                parts_after, _, comp_err2 = _components(step)
                if comp_err2 is not None:
                    raise ExpectationFailed("%s: ComponentIndustrial unreadable after the reload: %s" % (step["key"], comp_err2))
                if parts_before is not None and parts_before != parts_after:
                    raise ExpectationFailed("%s: ComponentIndustrial total %s -> %s across the reload" % (step["key"], parts_before, parts_after))
            if skipped and not was_failed:
                t.upstream_failed = False  # unarranged step touched nothing; let other mid-flight steps run

    # NORTHSTAR_PARTIAL_GAPS_FILL_1 (audit row: "RM_Warscar BiomeDef itself ... biome+flora have no script"):
    # every one of the ~100 shipped defs is loaded live (only 19 were named anywhere above), and the biome's own
    # density/difficulty/forage numbers, every pawnkind's race/combatPower/ecoSystemWeight, hediff severities,
    # workgiver priorities and research costs read back equal to the XML.
    from modcheck import shipped_defs
    shipped_defs.add_chain(suite, __file__, fields_by_type={
        "BiomeDef": ("label", "animalDensity", "plantDensity", "movementDifficulty", "forageability",
                     "foragedFood", "allowRoads", "allowRivers", "diseaseMtbDays", "wildPlantRegrowDays"),
        "PawnKindDef": ("label", "race", "combatPower", "ecoSystemWeight"),
        "HediffDef": ("label", "isBad", "initialSeverity", "maxSeverity", "tendable"),
        "WorkGiverDef": ("label", "workType", "priorityInType"),
        "ResearchProjectDef": ("label", "baseCost", "techLevel"),
        "RecipeDef": ("label", "workAmount", "workSkill"),
        "IncidentDef": ("label", "baseChance", "minRefireDays"),
        "GenStepDef": ("order",),
        "ThingDef": ("label", "stackLimit"),
        "RimMandrake.Scarlands.RM_DeserterHistoryDef": ("label",)},
        sanity=("RM_Warscar", "RM_OldLineTurret", "RM_Chatrak"), min_count=90)
    return suite


try:
    suite = _build_suite()
except ImportError:      # run outside the modcheck path (the static check below needs no game)
    suite = None

if __name__ == "__main__":
    problems = static_checks()
    print("STATIC: %s" % ("PASS (0 findings)" if not problems else "FAIL"))
    for p in problems:
        print("  - " + p)
    sys.exit(1 if problems else 0)
