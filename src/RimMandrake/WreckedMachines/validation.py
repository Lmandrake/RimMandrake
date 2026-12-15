"""validation.py -- modcheck suite for RimMandrake Wrecked Machines
(mandrake.rm.wreckedmachines).

Grounded in this mod's actual Defs. The mod carries C# and a settings class
(`Source/WreckedMachinesMod.cs`, SETTINGS below). Each setting that Apply reads is
driven by its chain setting_<field>_drives_def (set, re-run WreckedMachinesPatcher.Apply,
read what it rewrites, restore); the level shapes (the table's rows, process counts, no
overclock, nothing that can be built, the two studied projects) are also asserted offline
by `static_checks()` (`python3 validation.py`).

WHAT THIS MOD SHIPS (Design Version 0.1.0; src/RimMandrake/WreckedMachines/DESIGN.md is the build's contract): an
onboarding table (Defs/MachineLines, one RM_MachineLineDef for each ancient machine) and, for each line, three level
ThingDefs: Wrecked (inert, a carried form, studied where it stands), Kludged (a part of the donor's processes, studied
again) and Refurbished (all of the donor's processes, slower). Nobody builds a level: a level is reached by a repair
ordered on the machine. The donor's own def (the factory mod's, or the base game's) is the Original and leaves the build
menu while its line is on in Mod Settings.

REAL DEPENDENCY, not a soft-hook: `<modDependencies>` names VanillaExpanded.VFEFactory. The Kludged and Refurbished
comps (`PipeSystem.CompPowerTrader_Overclocked`, `PipeSystem.CompProperties_AdvancedResourceProcessor`) are that mod's
classes. The test environment is `modcheck_env.py` beside this file and the tier `wreckedmachines_solo`.
`petetimessix.researchreinvented` is MayRequire-guarded and is not required for anything this suite exercises.

THE SCENES (item RIMMANDRAKE_SCRIPT_WRECKED_MACHINES_SCENES_EVERY_REPAIR_A_FOIL): one chain scene_<x> per acceptance
and interaction scene of design/concepts/WreckedMachines/scenes.json, each asserting its row's start, then its action and
expect, then its control. They read the mechanisms of the 0.1.0 design (machine lines, the repair on the machine, study,
placement) through the mod's proof type, whose contract is written above the scenes; until the build ships a method, the
scenes that need it fail at their start and name it. selftest_wm_scenes.py checks the start, the control and the acts that
no scene may make after its start, on a fake game. They replace the three spawn-and-inspect chains and the four UNMEASURED
play-time rows of the build before this design.

Still not proven by this suite:
  1. `RM_WM_AnalyseWreckedSmelter` (the ResearchReinvented Analyse opportunity) is not exercised; its file header records
     it as "NOT VERIFIED AT RUNTIME".
"""
import json
import os
import re
import sys
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
SETTINGS_TYPE = "RimMandrake.WreckedMachines.WreckedMachinesSettings"
PATCHER_TYPE = "RimMandrake.WreckedMachines.WreckedMachinesPatcher"
SETTINGS = ("researchCostFactor", "materialCostFactor", "skipRestorationResearch",
            "wreckedRatio", "kludgedRatio", "refurbishedRatio",
            "requireLowerGradeUnderneath", "enableSalvagedEmanators",
            "smeltersFollowSalvageRule", "cremateWithoutStripping",
            "placeInRuins", "placeOnOrdinaryMaps", "ordinaryMapWreckChance")
# The three placement settings are read when a map is generated (RM_WreckPlacer), not by Apply: the placement scenes drive
# them (sc_ruin_holds_wrecks, sc_rare_wreck_ordinary_map), and their components carry the toggle.
# machineLines (one switch for each row of the onboarding table) is a dictionary, driven by the scenes that switch a line.
GRADE_EXT = "RimMandrake.WreckedMachines.WreckedMachineGrade"
BUILD_OVER = "RimMandrake.WreckedMachines.PlaceWorker_BuildOverLowerGrade"


def _tiers():
    root = ET.parse(os.path.join(HERE, "Defs", "ThingDefs_Buildings",
                                 "Buildings_WreckedMachines_AutomatedSmelter.xml")).getroot()
    return {d.findtext("defName"): d for d in root.findall("ThingDef")}


def _mobile():
    root = ET.parse(os.path.join(HERE, "Defs", "ThingDefs_Buildings",
                                 "Buildings_WreckedMachines_Mobile.xml")).getroot()
    return {d.findtext("defName"): d for d in root.findall("ThingDef") if d.findtext("defName")}


LINE_TAG = "RimMandrake.WreckedMachines.RM_MachineLineDef"
STUDY_COMP = "CompProperties_CompAnalyzableUnlockResearch"
MACHINE_COMP = "RimMandrake.WreckedMachines.CompProperties_WreckedMachine"


def _lines():
    """The onboarding table: key -> row element."""
    out = {}
    d = os.path.join(HERE, "Defs", "MachineLines")
    for f in sorted(os.listdir(d)) if os.path.isdir(d) else []:
        if f.endswith(".xml"):
            for row in ET.parse(os.path.join(d, f)).getroot().iter(LINE_TAG):
                out[(row.findtext("key") or "").strip()] = row
    return out


def _level_checks(defs, lines, bad):
    """Every level def names its level and a line of the table; the row names the def back; no level can be built (no
    replaceTags, no build-over place worker, no designationCategory, no research gate on the def: design 0.1.0); every
    level carries the machine comp; Wrecked and Kludged carry the study comp and Refurbished does not."""
    for dn, d in defs.items():
        ext = [li for li in d.findall("modExtensions/li") if li.get("Class") == GRADE_EXT]
        if len(ext) != 1:
            bad.append("%s carries %d WreckedMachineGrade extensions, want 1" % (dn, len(ext)))
            continue
        grade = (ext[0].findtext("grade") or "").strip()
        line = (ext[0].findtext("line") or "").strip()
        if grade not in ("Wrecked", "Kludged", "Refurbished"):
            bad.append("%s has level %r, want Wrecked, Kludged or Refurbished (the Original is the donor's own def)" % (dn, grade))
            continue
        row = lines.get(line)
        if row is None or (row.findtext(grade.lower()) or "").strip() != dn:
            bad.append("%s says it is the %s level of line %r, and the onboarding table does not name it there" % (dn, grade, line))
        for tag in ("replaceTags", "designationCategory", "researchPrerequisites"):
            if d.find(tag) is not None:
                bad.append("%s carries <%s>: a level is reached only by a repair on the machine" % (dn, tag))
        if BUILD_OVER in [li.text for li in d.findall("placeWorkers/li")]:
            bad.append("%s carries the build-over place worker" % dn)
        comps = [li.get("Class") for li in d.findall("comps/li")]
        if comps.count(MACHINE_COMP) != 1:
            bad.append("%s carries %d machine comps, want 1" % (dn, comps.count(MACHINE_COMP)))
        if comps.count(STUDY_COMP) != (0 if grade == "Refurbished" else 1):
            bad.append("%s (%s) carries %d study comps" % (dn, grade, comps.count(STUDY_COMP)))


def _retab_checks(bad):
    """ResearchRetag (a neighbour, rule R_neighbour_names) puts the smelter's second project on its workshop tab."""
    tab = open(os.path.join(HERE, "..", "..", "RimUtinni", "ResearchRetag", "Patches", "RUT_ResearchTabAssign.xml"),
               encoding="utf-8").read()
    for n in ("RM_WM_AutomatedSmelterRestoration",):
        if 'ResearchProjectDef[defName="%s"]/tab' % n not in tab:
            bad.append("%s is not retabbed (RUT_ResearchTabAssign.xml)" % n)


def static_checks():
    """Offline: the grades are the shapes the mod promises, and every setting is wired."""
    bad = []
    _retab_checks(bad)
    tiers = _tiers()
    if len(tiers) != 3:
        return ["the smelter file parsed %d ThingDefs, want 3 (Wrecked, Kludged, Refurbished)" % len(tiers)]
    mobile = _mobile()
    if len(mobile) != 6:
        bad.append("mobile file parsed %d concrete ThingDefs, want 6 (3 power cell + 3 emanator)" % len(mobile))
    lines = _lines()
    if sorted(lines)[:0] or not {"smelter", "powercell", "emanator"} <= set(lines):
        bad.append("the onboarding table lacks a line of smelter, powercell, emanator (has %s)" % sorted(lines))
    _level_checks(tiers, lines, bad)
    _level_checks(mobile, lines, bad)
    w = tiers.get("RM_WM_AutomatedSmelter_Wrecked")
    if w is not None and (w.findtext("building/isInert") != "true" or w.findtext("tickerType") != "Never"
                          or any("Power" in (li.get("Class") or "") + (li.findtext("compClass") or "") for li in w.findall("comps/li"))):
        bad.append("the Wrecked smelter is not inert (isInert true, tickerType Never, no power comp)")
    donor_n = 6     # VFEFactory_AutomatedSmelter's processes, VFE Factory 1.6 Buildings_Factories.xml (read 2026-11-27)
    for dn, nproc in (("RM_WM_AutomatedSmelter_Kludged", 3), ("RM_WM_AutomatedSmelter_Refurbished", donor_n)):
        d = tiers.get(dn)
        if d is None:
            bad.append("%s missing" % dn)
            continue
        proc = [li for li in d.findall("comps/li") if li.get("Class") == "PipeSystem.CompProperties_AdvancedResourceProcessor"]
        if len(proc) != 1:
            bad.append("%s has %d AdvancedResourceProcessor comps, want 1" % (dn, len(proc)))
            continue
        n = len(proc[0].findall("processes/li"))
        if n != nproc:
            bad.append("%s runs %d processes, want %d" % (dn, n, nproc))
        if (proc[0].findtext("canOverclock") or "").strip() != "false":
            bad.append("%s canOverclock is %r, want false (no repaired machine works as well as the Original)" % (dn, proc[0].findtext("canOverclock")))
    row = lines.get("smelter")
    if row is not None:
        kl = [li.text for li in row.findall("kludgedProcesses/li")]
        d = tiers.get("RM_WM_AutomatedSmelter_Kludged")
        got = [li.text for li in d.findall("comps/li/processes/li")] if d is not None else []
        if kl != got:
            bad.append("the smelter row's Kludged part %s is not the Kludged def's list %s" % (kl, got))
    projects = {}       # every project file: a landed line has a file of its own (Source/onboard.py, landing)
    for pf in sorted(os.listdir(os.path.join(HERE, "Defs", "ResearchProjectDefs"))):
        if pf.endswith(".xml"):
            rroot = ET.parse(os.path.join(HERE, "Defs", "ResearchProjectDefs", pf)).getroot()
            projects.update({d.findtext("defName"): d for d in rroot.findall("ResearchProjectDef")})
    for key, row in sorted(lines.items()):
        p1, p2 = (row.findtext("firstProject") or "").strip(), (row.findtext("secondProject") or "").strip()
        for pn, lvl in ((p1, "wrecked"), (p2, "kludged")):
            pd = projects.get(pn)
            if pd is None or [li.text for li in pd.findall("requiredAnalyzed/li")] != [(row.findtext(lvl) or "").strip()]:
                bad.append("%s: project %r is not opened by the study of its %s def" % (key, pn, lvl))
        if p2 in projects and p1 not in [li.text for li in projects[p2].findall("prerequisites/li")]:
            bad.append("%s: the second project does not follow the first" % key)
        if row.find("refurbishCost/RM_WM_AncientComponent") is None:
            bad.append("%s: the last repair costs no RM_WM_AncientComponent" % key)
    src = open(os.path.join(HERE, "Source", "WreckedMachinesMod.cs"), encoding="utf-8").read()
    fields = re.findall(r"public\s+static\s+(?:bool|float)\s+(\w+)\s*=", src)
    if sorted(fields) != sorted(SETTINGS):
        bad.append("settings fields drifted: source has %s, suite drives %s" % (sorted(fields), sorted(SETTINGS)))
    scribed = src.split("void ExposeData", 1)[-1].split("DoWindowContents", 1)[0]
    ui = src.split("void DoWindowContents", 1)[-1].split("class WreckedMachinesMod", 1)[0]
    # A setting is read when code outside the settings class names it (the class itself only declares, saves and draws it).
    settings_class = src.split("class WreckedMachinesSettings", 1)[-1].split("class WreckedMachinesMod", 1)[0]
    readers = src.replace(settings_class, "")
    for f_ in sorted(os.listdir(os.path.join(HERE, "Source"))):
        if f_.endswith(".cs") and f_ != "WreckedMachinesMod.cs":
            readers += open(os.path.join(HERE, "Source", f_), encoding="utf-8").read()
    readers = re.sub(r"//[^\n]*", "", readers)
    for f in fields:
        if '"%s"' % f not in scribed:
            bad.append("%s is not Scribed" % f)
        if not re.search(r"\b%s\b" % f, ui):
            bad.append("%s has no control in DoWindowContents" % f)
        # The three ratios are read through the normalised WreckedMachinesSettings.Ladder property, which is itself built from
        # the raw fields (the settings class), so a read of .Ladder is a read of each.
        via_ladder = (f in ("wreckedRatio", "kludgedRatio", "refurbishedRatio")
                      and re.search(r"Ladder\s*=>[^;]*\b%s\b" % f, src) is not None
                      and "WreckedMachinesSettings.Ladder" in readers)
        if not re.search(r"WreckedMachinesSettings\.%s\b" % f, readers) and not via_ladder:
            bad.append("%s is never read (a dead setting)" % f)
    return bad


try:
    from modcheck import Suite, ExpectationFailed, RowDone
except ImportError:
    _UTILS = os.path.join(HERE, "..", "Utils")
    sys.path.insert(0, _UTILS)
    try:
        from modcheck import Suite, ExpectationFailed, RowDone
    except ImportError:
        Suite = None

if Suite is None:
    if __name__ == "__main__":
        problems = static_checks()
        print("STATIC: %s" % ("PASS (0 findings)" if not problems else "FAIL"))
        for p in problems:
            print("  - " + p)
        sys.exit(1 if problems else 0)
    raise SystemExit("modcheck not importable")

suite = Suite("WreckedMachines")
suite.toggles = list(SETTINGS)

# Every Config-error / load-failure needle this mod's own defNames/namespace
# would show up under if a comp class or texture failed to resolve.
ERROR_NEEDLES = ["WreckedMachines", "RM_WM_", "AutomatedSmelter"]


def _setting(t, action, field, value=None):
    if value is not None:
        r = t.bridge_call("jawa/mod_settings_field", typeName=SETTINGS_TYPE, action=action, field=field, value=str(value))
    else:
        r = t.bridge_call("jawa/mod_settings_field", typeName=SETTINGS_TYPE, action=action, field=field)
    return r if isinstance(r, dict) else {}


def _def_field(t, defpath, field, null_ok=False):
    # deep=True is required for list fields: the default returns each non-scalar list item as its bare type name
    # (MEASURED live 2026-10-07: costList / stages / comps all read ['ThingDefCountClass', ...] before AND after a
    # rewrite, so every list-valued drive failed on a read that could not see values).
    r = t.bridge_call("jawa/get_defs", defs=defpath, fields=field, limit=2, deep=True)
    rows = (r or {}).get("defs") or [] if isinstance(r, dict) else []
    if not isinstance(r, dict) or r.get("success") is False or not rows:
        return None, r
    fields = rows[0].get("fields") or {}
    if null_ok and field not in fields:
        # MEASURED live 2026-10-07: jawa/get_defs OMITS a null field from `fields` (a requested field whose value is
        # null comes back as an empty dict). For a field that is legitimately null (a nulled designationCategory)
        # that means "null", not "unreadable" -- the same reading LuminousPigment `_designation` takes. A def that
        # did not resolve at all (no rows) is still unreadable, handled above.
        return "(null)", r
    return fields.get(field), r


def _apply(t):
    r = t.bridge_call("jawa/static_call", type=PATCHER_TYPE, method="Apply", args="")
    return isinstance(r, dict) and r.get("success") is True


def _unmeasured(t, why):
    t.upstream_reason = "UNMEASURED: " + why
    t.upstream_failed = True


def _num(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


POWERCELL_WRECKED = "RM_WM_PowerCell_Wrecked"


def _costs_read(t):
    """What the smelter's first repair costs now, after the cost slider: the proof type's Costs(line) row of step 1."""
    r = t.bridge_call("jawa/static_call", type=PROOF, method="Costs", args="smelter")
    text = str((r or {}).get("result") or "")
    rows = [_fields(ln) for ln in text.splitlines() if ln.startswith("COST ")]
    first = [x for x in rows if x.get("step") == "1"]
    if not (r or {}).get("success") or not first:
        return None, r
    return first[0].get("materials"), r


def _wreck_order_read(t):
    """Whether the repair order on a staged wrecked power cell is available, and its reason text. The cell needs no floor, and
    its first project is not finished on a fresh map, so research is the one thing in the way."""
    if getattr(t, "_wm_order_cell", None) is None:
        x, z = t.anchor
        t.bridge_call("jawa/build_batch", ops="%s:%d,%d,south" % (POWERCELL_WRECKED, x + 14, z + 14), faction="player")
        rows = (t.bridge_call("jawa/list_things", defName=POWERCELL_WRECKED, rect="%d,%d,5,5" % (x + 12, z + 12)) or {}).get("things") or []
        if not rows:
            return None, "no %s stood after build_batch" % POWERCELL_WRECKED
        t._wm_order_cell = rows[0]["id"]
    present, ok, reason, _ = _repair_order(t, t._wm_order_cell)
    if not present:
        return None, "the staged wreck shows no repair order"
    return "available" if ok else "unavailable: " + reason, None


def _wrecked_ratio_read(t):
    """The Wrecked ratio as the neighbours' ladders read it: WreckedMachineGrade.RatioFor(Wrecked). No machine of this mod's own
    table uses it (a wreck is inert); Cold Storage's and the Cuisine mod's wrecked rungs do."""
    r = t.bridge_call("jawa/static_call", type=GRADE_EXT, method="RatioFor", args="Wrecked")
    if not isinstance(r, dict) or not r.get("success"):
        return None, r
    return r.get("result"), r


# One chain per setting (a failure in one must not taint the others). Each: set the
# setting live, re-run WreckedMachinesPatcher.Apply (what closing the settings window
# runs), read the def it rewrites, restore; the restore read is the off arm.
DRIVES = (
    ("researchCostFactor", 2.0, "ResearchProjectDef/RM_WM_AutomatedSmelterRestoration", "baseCost",
     lambda b, a: None if _num(a) is not None and _num(b) and abs(_num(a) - 2 * _num(b)) < 1 else "baseCost did not double"),
    # The shipped row costs 120 steel (Defs/MachineLines, smelter, kludgeCost): the slider at 2 makes the order ask for 240.
    ("materialCostFactor", 2.0, "the smelter's first repair", "materials",
     lambda b, a: None if a != b and "Steel:240" in str(a) and "Steel:120" in str(b) else "the repair's steel did not double (120 -> 240)", "costs"),
    ("skipRestorationResearch", True, "a wrecked power cell's repair order", "availability",
     lambda b, a: None if str(b).startswith("unavailable") and "research" in str(b).lower() and a == "available"
     else "the order did not go from unavailable for research to available", "order"),
    ("refurbishedRatio", 0.5, "ThoughtDef/RM_WM_SalvagedEmanatorSoothe", "stages",
     lambda b, a: None if str(a) != str(b) else "Refurbished emanator mood did not change"),
    ("kludgedRatio", 0.1, "ThoughtDef/RM_WM_SalvagedEmanatorSoothe", "stages",
     lambda b, a: None if str(a) != str(b) else "Kludged emanator mood did not change"),
    # Default 0.001 -> 0.01: ten times, read as a ratio of two reads.
    ("wreckedRatio", 0.01, "WreckedMachineGrade.RatioFor", "Wrecked",
     lambda b, a: None if _num(b) and _num(a) is not None and abs(_num(a) / _num(b) - 10.0) < 0.5 else "the Wrecked ratio did not rise ten times", "ratio"),
)


def _make_drive(field, new, defpath, defield, check, mode=None):
    def read(t):
        if mode == "costs":
            return _costs_read(t)
        if mode == "order":
            return _wreck_order_read(t)
        if mode == "ratio":
            return _wrecked_ratio_read(t)
        return _def_field(t, defpath, defield, null_ok=(mode == "null_ok"))

    def chain(t):
        if t.session is None:
            with t.component("%s_rewrites_its_def" % field, toggle=field):
                pass
            with t.component("%s_restores_the_shipped_def" % field, toggle=field):
                pass
            return
        with t.component("%s_rewrites_its_def" % field, toggle=field):
            old = _setting(t, "get", field).get("value")
            if old is None:
                _unmeasured(t, "mod_settings_field could not read %s" % field)
                raise RowDone
            before, raw = read(t)
            if before is None:
                _unmeasured(t, "could not read %s %s: %s" % (defpath, defield, str(raw)[:160]))
                raise RowDone
            try:
                if not _setting(t, "set", field, new).get("success") or not _apply(t):
                    raise ExpectationFailed("could not set %s=%s and re-run Apply" % (field, new))
                after, _ = read(t)
                why = check(before, after)
                if why:
                    raise ExpectationFailed("%s=%s: %s (before %r, after %r)" % (field, new, why, before, after))
            finally:
                _setting(t, "set", field, old)
                _apply(t)
        with t.component("%s_restores_the_shipped_def" % field, toggle=field):
            back, _ = read(t)
            if str(back) != str(before):
                raise ExpectationFailed("%s restored but %s %s reads %r, was %r" % (field, defpath, defield, back, before))
    chain.__name__ = "setting_%s" % field
    return chain


for _d in DRIVES:
    suite.chain("setting_%s_drives_def" % _d[0])(_make_drive(*_d))


@suite.chain("tier_shapes_static")
def tier_shapes_static(t):
    """The offline half of the level contract (the table's rows, process counts, no overclock, nothing that can be built, the
    studied projects, the settings wiring), asserted from the shipped XML and C#."""
    with t.component("tiers_have_the_promised_shapes", beyond_toggle=True):
        problems = static_checks()
        if problems:
            raise ExpectationFailed("; ".join(problems))


# =========================================================================== scenes.json entry points
# Item RIMMANDRAKE_SCRIPT_WRECKED_MACHINES_SCENES_EVERY_REPAIR_A_FOIL. One chain per acceptance and interaction scene of
# design/concepts/WreckedMachines/scenes.json, named scene_<id without sc_>. Each follows its row: the first component asserts
# the row's start, the action and the expect are the components that follow, and the control (the foil: a machine that must
# stay unrepaired, locked or refused) runs in the same pass. The bar each scene decides is in tree.json. A reset is the
# harness's job: these chains clean only what they spawned, and leave the map to the runner (the item's words).
#
# THE PROOF CONTRACT. Almost every mechanism the scenes read (machine lines, levels, repair records, placement) is built by
# the mod's 0.1.0 build in the order of plan.md, after this script. The scenes read it through one static type of the mod,
# PROOF below, through jawa/static_call; each method returns text, one entry per line, "VERB word | key value | key value".
# Until the mod ships a method, the scene that needs it fails at its start with "the mod's proof type does not answer
# <method>": an unbuilt bar is red, never skipped. The methods and the line each one returns:
#   Loaded()                 "LOADED version <v> | lines <n>"
#   Machines()               "MACHINE <line> | on <true|false> | wrecked <def> | kludged <def> | refurbished <def> | original <def>"
#                            one per ancient machine, the 18 factory machines, the power cell and the emanator
#   Settings()               "SETTING <field> | value <v> | shipped <v>"   every Mod Settings field
#   Projects()               "PROJECT <defName> | line <line> | step <1|2>"  the two restoration projects of each machine
#   VisibleProjects()        same rows as Projects(), filtered by a fresh research tab
#   Level(<thingId>)         "LEVEL <Wrecked|Kludged|Refurbished|none> | line <line> | def <def>"
#   Repair(<thingId>)        "REPAIR <none|ordered|working> | next <level> | delivered <def>:<n>,... | work <done>/<total>"
#   SignalLog()              "SIGNAL <thingId> | from <level> | to <level> | tick <t>"  every level-changed signal since load
#   Placement()              "PLACE <def> | where <ruin|ordinary>"  what map generation may place, read from the switches now
#   InRuinRoom(<x>,<z>)      "ROOM <true|false>"
#   Speed(<thingId>)         "SPEED <factor>"   the applied work speed of a level (1 = the Original's)
#   Onboarding(<line>)       "ROW <line> | kludged <processDef>,... | refurbished <processDef>,..."  the onboarding table's row
#   Costs(<line>)            "COST <line> | step <1|2> | materials <def>:<n>,... | work <n>"  what each repair asks for now
#   LineLabels()             "LABEL <line> | label <the Mod Settings label text>"
#   TextureIds()             "TEX <def> | hash <hash of the texture loaded>"   the art of the build under test
#   PlantLighterWrecked(<line>)  stages the planted row of sc_three_looks_rows (Kludged drawn as Wrecked, lighter); "PLANTED <def>"
# The repair order is read the way the player reads it: the machine is selected and its gizmos listed (rimworld/
# list_selected_gizmos); REPAIR_GIZMO names the label words of the order.
PROOF = "RimMandrake.WreckedMachines.RM_WreckedMachinesProof"
SCENE_ITEM = "RIMMANDRAKE_SCRIPT_WRECKED_MACHINES_SCENES_EVERY_REPAIR_A_FOIL"
LINES_FIELD = "machineLines"            # the Mod Settings dictionary line -> on (tree.json, inv_mod_settings)
RUIN_SWITCH, ORDINARY_SWITCH = "placeInRuins", "placeOnOrdinaryMaps"    # the two placement switches (plan.md, order step 5)
REPAIR_GIZMO = ("repair", "restore")    # words of the repair order's label, lower case
COMPONENT = "RM_WM_AncientComponent"
FACTORY_FLOOR = "VFEF_FactoryFloor"     # VFE Factory 1.6 Defs/TerrainDefs (read 2026-11-27)
PLAIN_FLOOR = "WoodPlankFloor"
FACTORY_RESEARCH = ("VFE_BasicFactories", "VFE_ComplexFactories")
FACTORY_PARTS = ("VFEFactory_Conveyor", "VFEFactory_FactoryHopper", "VFEFactory_Booster", "VFEFactory_Heatsink")
CONDUIT = "PowerConduit"
HOPPER = "VFEFactory_FactoryHopper"
INSTALL_WAIT_STEPS = 48                 # sc_caravan_wreck_home: hours (2500 ticks) the crew has to install the carried wreck at home
ROWS_PER_BLOCK = 10                     # sc_three_looks_rows: rows of one block (twenty lines -> two blocks)
CONTROL_ROW = -1                        # sc_three_looks_rows: the planted control row, above the second block (cell() places it)
LAMPS_PER_NET = 8                       # "more lamps than the Kludged cell can light" (sc_cell_and_emanator)
TAKE_APART_REPEATS = 3                  # sc_no_handouts: take-aparts of each level, written before the first run
RR_PACKAGE = "petetimessix.researchreinvented"
# The originals, measured: VFE Factory 1.6 ThingDefs_Buildings, and the base game's defs through RimSage (2026-11-27).
ORIGINAL = {"smelter": "VFEFactory_AutomatedSmelter", "autoloom": "VFEFactory_Autoloom", "alloyforge": "VFEFactory_AutomatedAlloyForge",
            "drill": "VFEFactory_AutomatedDrillPlatform", "powercell": "VanometricPowerCell", "emanator": "PsychicEmanator"}
LAMP, WALL, BENCH, RUBBLE, SLAG = "StandingLamp", "Wall", "HiTechResearchBench", "Filth_RubbleBuilding", "ChunkSlagSteel"
# The old names that must leave the game when the forge is onboarded (plan.md, "Leaves the mod when the forge is onboarded").
OLD_FORGE_PROJECTS = ("RM_WM_AlloyForgeRestoration", "RM_WM_PlasteelAlloying")
OLD_FORGE_SETTINGS = ("alloyForgeProgressiveGate", "plasteelAlloyEnabled")
# Counts the row says the tester writes before the first run (scenes.json: "the number is written in the test table before the
# first run"). Not tuning numbers of the mod: how much of the game's own randomness one run looks at.
# The control of sc_no_handouts (the read can see a base-game cell and emanator once their lines are off) passes when one
# pass of GENERATOR_RUNS produces each, X = 1 of Y = CONTROL_PASSES passes (x_of_y_mark: guard). One pass missed the
# VanometricPowerCell after two rehearsals where one pass held it (2026-12-12): the cell is a rare output.
CONTROL_PASSES = 5
# The generator whose output says the power cell's line is off: the ancient complex's security crate lists the base game's
# cell in its "misc high value" option (Ideology ThingSetMakers_MapGen.xml, weight 0.5 of about 6, one def of 23: about
# 1 run in 300). MapGen_AncientComplexRoomLoot_Default, read before, lists no cell at all, so sc_switch_machine_off read
# "no generator produced the base game's cell" with the line off (rehearsal 2026-12-12). CELL_PASSES passes of
# GENERATOR_RUNS make a miss about 1 in 1000 when the line is truly off.
CELL_SET = "MapGen_AncientComplex_SecurityCrate"
CELL_PASSES = 10
GENERATOR_RUNS = 200                    # runs per generator, sc_no_handouts (the hang guard of jawa/thing_set_sample is 2000)
RUIN_MAPS = 6                           # ruin maps, sc_ruin_holds_wrecks
ORDINARY_MAPS, ORDINARY_WANT = 20, 1    # Y ordinary maps and X of them with a wreck, sc_rare_wreck_ordinary_map (kind B)
FLOOD = 12                              # "no map is flooded": more of this mod's things than this on one ruin map
# The bench half of a study scene waits while the project's progress rises, up to BENCH_DAYS_MAX days, and stops when it
# stood still for BENCH_STILL days (nobody researches). Six days did not finish the first project (cost 1000) at a
# researcher's pace in the rehearsal of 2026-12-12, and the fail could not say whether progress rose.
BENCH_DAYS_MAX, BENCH_STILL = 20, 2
STUDY_DAYS = 6                          # days of clock a study scene gives the researcher
# Every word the player must not read (sc_text_names_no_setting); the Star Wars names come from the canon library (_star_wars_names).
SETTING_WORDS = ("ship", "Kolyska", "Rakatan", "Utinni", "Jawa", "clan", "god", "favour", "the crash")

# Acts that a scene may not make after its asserted start (the item's criteria): finish research, finish a study, set a level,
# spawn a machine. The selftest reads every scene's calls against this, with ALLOWED_AFTER_START for the rows that say so.
FORBIDDEN_AFTER_START = ("jawa/research_finish_project", "jawa/research_bulk", "jawa/research_progress")
FORBIDDEN_PROOF_METHODS = ("SetLevel", "FinishStudy", "CompleteRepair")
# The proof type's methods that only read (the contract above the scenes). A journey's control passes a static_call only for
# one of these: a method named nowhere (a new command, PlantLighterWrecked, WreckedMachinesPatcher.Apply) changes state and is flagged.
PROOF_READ_METHODS = ("Loaded", "Machines", "Settings", "Projects", "VisibleProjects", "Level", "Repair", "SignalLog", "Placement",
                      "InRuinRoom", "Speed", "Onboarding", "Costs", "LineLabels", "TextureIds")
ALLOWED_AFTER_START = {
    "sc_menu_and_research": ("jawa/research_bulk",),          # its action: "finish every research project"
    "sc_cannery_tier": ("jawa/research_bulk",),               # its action: "finish every research project"
    "sc_component_gate": ("jawa/research_bulk",),             # its action: "with every research project finished"
    "sc_every_machine_onboarded": ("_finish_first(",),        # its action: "finish that machine's first project by command"
    "sc_levels_do_their_work": ("place",),                  # it places the machines it compares (its start)
}


def START_MARK(t, sid):
    """The point after which a scene acts only by orders, clock and reads; the selftest swaps in a recorder."""
    return None


def _live(t):
    return t.session is not None and t._guard()


def _fields(line):
    """'LEVEL Kludged | line smelter | def X' -> {'_verb': 'LEVEL', '_word': 'Kludged', 'line': 'smelter', 'def': 'X'}."""
    parts = [p.strip() for p in str(line).split("|")]
    head = parts[0].split(None, 1)
    out = {"_verb": head[0] if head else "", "_word": head[1].strip() if len(head) > 1 else ""}
    for p in parts[1:]:
        k, _, v = p.partition(" ")
        if k:
            out[k] = v.strip()
    return out


def _proof(t, method, args=""):
    """The mod's proof type: a list of parsed lines; a refusal fails the component and names the method."""
    r = t.bridge_call("jawa/static_call", type=PROOF, method=method, args=args)
    if not t._guard():
        return []
    text = str((r or {}).get("result") or "")
    if not (r or {}).get("success") or text.startswith("REFUSED") or text.startswith("error="):
        raise ExpectationFailed("the mod's proof type does not answer %s(%s): %s" % (method, args, str(r)[:200]))
    return [_fields(ln) for ln in text.splitlines() if ln.strip()]


def _machines(t):
    return {m["_word"]: m for m in _proof(t, "Machines") if m["_verb"] == "MACHINE"}


def _level(t, tid):
    rows = _proof(t, "Level", tid)
    return rows[0]["_word"] if rows else None


def _start(t, sid, lines_on=True, reset=True):
    """The start every row names first: the proof type answers, every setting at its shipped value, every line on. Returns the
    machines. A scene whose row switches lines off says so (lines_on=False) and asserts its own state after. reset=False keeps
    the research and the study records as they stand: a scene that starts from a save of play reads the save's own (the
    journeys: a reset took the factory research away from the colony that had it)."""
    loaded = _proof(t, "Loaded")
    if not loaded or loaded[0]["_verb"] != "LOADED":
        raise ExpectationFailed("start of %s: the proof type answered %r, not LOADED" % (sid, loaded))
    # No project finished at a start, whatever ran before in this game: three scenes finish every research project as their
    # action, and a scene run after one of them read every order as researched (seen live, 2026-11-27). Each scene then
    # finishes what its own start names (_finish_first). The base game's study records (AnalysisManager) are cleared too: a
    # finished project force-completes the study of each thing it requires, and on the quiet range every run's staging stands
    # in the save before any read (sc_study_opens_first_project read the smelter studied 3 of 3, rehearsal 2026-12-11).
    if reset:
        t.bridge_call("jawa/research_bulk", mode="reset_all")
        cleared = t.bridge_call("jawa/study_record", action="reset_all") or {}
        if _live(t) and cleared.get("success") is not True:
            raise ExpectationFailed("UNMEASURED: start of %s: the study records were not cleared: %s" % (sid, str(cleared)[:160]))
    off_shipped = ["%s=%s (shipped %s)" % (s["_word"], s.get("value"), s.get("shipped"))
                   for s in _proof(t, "Settings") if s["_verb"] == "SETTING" and s.get("value") != s.get("shipped")]
    ms = _machines(t)
    if off_shipped and lines_on:
        raise ExpectationFailed("start of %s: settings not at their shipped values: %s" % (sid, off_shipped))
    if not ms:
        raise ExpectationFailed("start of %s: the proof type lists no ancient machine" % sid)
    off = sorted(k for k, m in ms.items() if m.get("on") != "true")
    if lines_on and off:
        raise ExpectationFailed("start of %s: machine lines off at the start: %s" % (sid, off))
    return ms


def _line(t, ms, key):
    m = ms.get(key)
    if m is None:
        raise ExpectationFailed("the proof type lists no machine line %r (has %s)" % (key, sorted(ms)))
    return m


def _set_line(t, key, on):
    r = t.bridge_call("jawa/mod_settings_field", typeName=SETTINGS_TYPE, action="set", field=LINES_FIELD, key=key,
                      value="true" if on else "false")
    if t._guard() and not ((r or {}).get("success") and _apply(t)):
        raise ExpectationFailed("could not set the %s line %s and apply: %s" % (key, "on" if on else "off", str(r)[:200]))


def _set_switch(t, field, on):
    r = _setting(t, "set", field, "true" if on else "false")
    if t._guard() and not (r.get("success") and _apply(t)):
        raise ExpectationFailed("could not set %s=%s and apply: %s" % (field, on, str(r)[:200]))


def _facing(t, defname, rot):
    """The facing a scene stages DEFNAME at. A def that is not rotatable stands facing north, its default placing rotation
    (BuildableDef.defaultPlacingRot; no def these scenes stage sets another), as the game itself places one (PrefabUtility,
    TileMutatorWorker_AncientStructure, RM_WreckPlacer) and as no player can turn one. Staged facing south, a Graphic_Single
    picture draws turned 180 degrees (Graphic.AngleFromRot adds rot.AsAngle while drawRotated is true): the psychic emanator
    he saw upside down in his early look of 2026-11-30. A def whose `rotatable` cannot be read keeps the asked facing."""
    r = t.bridge_call("jawa/get_defs", defs="ThingDef/" + defname, fields="rotatable", limit=2)
    rows = ((r or {}).get("defs") or []) if isinstance(r, dict) else []
    value = (rows[0].get("fields") or {}).get("rotatable") if rows else None
    return "north" if value is False or str(value).lower() == "false" else rot


def _build(t, defname, x, z, rot="south", faction="player"):
    """Place one finished building (scene staging, before START_MARK) and return its id, read back from the map. The ground
    of the 7 x 7 cells around it is left as it was: build_batch clears natural rock that stands in the way, and the game then
    leaves rough-hewn stone under those cells, which wiped the floor a scene had just laid (seen live on a fresh map,
    2026-11-27: a wreck stood on Limestone_RoughHewn and its repair order was rightly unavailable)."""
    rect = "%d,%d,7,7" % (x - 3, z - 3)
    ground = (t.bridge_call("jawa/get_terrain_batch", rects=rect) or {}).get("ops") if _live(t) else None
    r = t.bridge_call("jawa/build_batch", ops="%s:%d,%d,%s" % (defname, x, z, _facing(t, defname, rot)), faction=faction)
    if not t._guard():
        return None
    built = t.__dict__.setdefault("_wm_built", set())
    lost = [d for d in (r or {}).get("displaced") or [] if (d.get("destroyed"), d.get("x"), d.get("z")) in built]
    if lost:
        raise ExpectationFailed("staging: %s at (%d,%d) destroyed what the scene had placed: %s" % (defname, x, z, lost[:3]))
    built.add((defname, x, z))
    rows = (t.bridge_call("jawa/list_things", defName=defname, rect=rect) or {}).get("things") or []
    if not rows:
        raise ExpectationFailed("staging: %s did not stand at (%d,%d) after build_batch: %s" % (defname, x, z, str(r)[:160]))
    if ground and (t.bridge_call("jawa/get_terrain_batch", rects=rect) or {}).get("ops") != ground:
        for run in ground.split(";"):                       # "<terrain>:x,z,w,h", the reply's own run form
            terr, cells = run.split(":")
            x0, z0, w, h = [int(n) for n in cells.split(",")]
            _floor(t, terr, x0, z0, w, h)
        now = (t.bridge_call("jawa/get_terrain_batch", rects=rect) or {}).get("ops")
        if now != ground:
            raise ExpectationFailed("staging: the ground around %s at (%d,%d) could not be put back after the build: %s, was %s"
                                    % (defname, x, z, str(now)[:200], ground[:200]))
    t.__dict__.setdefault("_wm_pos", {})[rows[0]["id"]] = (x, z)
    return rows[0]["id"]


def _many(t, ops):
    """Staging of plain buildings (walls, conduits, lamps) in one call: [(def, x, z)]."""
    if ops:
        t.bridge_call("jawa/build_batch", ops=";".join("%s:%d,%d" % o for o in ops), faction="player")


def _designate(t, desig, tid, at=None):
    """A player's order on one thing (Uninstall, Deconstruct, Haul): jawa/designate_batch on the thing's cell. Returns the reply:
    `added` 0 with the thing in skippedWrongType is the game refusing the order for that thing."""
    x, z = at or t.__dict__.get("_wm_pos", {}).get(tid, (None, None))
    if x is None:
        raise ExpectationFailed("no known cell for %s to designate %s on" % (tid, desig))
    return t.bridge_call("jawa/designate_batch", action="add", designation=desig, rect="%d,%d,1,1" % (int(x), int(z))) or {}


def _items(t, defname, x, z, count):
    """`count` of `defname` in full stacks down the column from (x, z). One stack over the def's stackLimit is truncated
    to the limit when a save loads (seen on the quiet range, 2026-12-11: Steel 400 read back 75), so a scene that saves
    and loads would lose the materials it laid."""
    limit, _ = _def_field(t, "ThingDef/" + defname, "stackLimit")
    try:
        limit = max(1, int(float(limit)))
    except (TypeError, ValueError):
        limit = count                       # unread: one stack, as before
    ops, left, k = [], count, 0
    while left > 0:
        n = min(left, limit)
        ops.append("%s:%d,%d,%d" % (defname, x, z - k, n))
        left, k = left - n, k + 1
    t.bridge_call("jawa/spawn_batch", ops=";".join(ops))


NO_BUILD_EDGE = 10       # RimWorld refuses to build within 10 cells of the map's edge (GenGrid.InNoBuildEdgeArea)
HOME_GRID_STEP = 6       # the coarse grid of home cells beyond the near ring
HOME_CELLS_ASKED = 800   # cells asked of jawa/reach_edge in one call, nearest first: the near ring is 576 of them


def _home_cells_near(t, at, reach=12):
    """Cells where a crew home at `at` can set its install down: buildable (outside the map's no-build edge) and reaching the
    map's edge (outside every walled bay); the cells 4 to `reach` steps (the larger axis step) from `at` first, then a coarse
    grid over the rest of the map, nearest first, and of two as near the one nearer the map's centre first. A crew home at
    (15, 9) found nothing on the diagonal toward the centre (the first walled bay), and a crew home at (5, 205) nothing in its
    ring: the strip between the bays and the edge lies in the no-build edge (ArchSmall rehearsals 2026-12-14). The cells are
    asked HOME_CELLS_ASKED at a time until an ask holds a reachable one: a crew home at (471, 9) on a range whose bays fill
    the south of the build area found nothing in the first 800, all inside walled bays (ArchBig rehearsal 2026-12-15)."""
    info = t.bridge_call("jawa/map_info") or {}
    if not info.get("sizeX") or not info.get("sizeZ"):
        return []
    w, h = int(info.get("sizeX") or 0), int(info.get("sizeZ") or 0)
    cx, cz = w // 2, h // 2
    lo_x, hi_x, lo_z, hi_z = NO_BUILD_EDGE, w - NO_BUILD_EDGE, NO_BUILD_EDGE, h - NO_BUILD_EDGE
    ring = {(x, z) for x in range(at[0] - reach, at[0] + reach + 1) for z in range(at[1] - reach, at[1] + reach + 1)
            if 4 <= max(abs(x - at[0]), abs(z - at[1]))}
    grid = {(x, z) for x in range(lo_x, hi_x, HOME_GRID_STEP) for z in range(lo_z, hi_z, HOME_GRID_STEP)
            if max(abs(x - at[0]), abs(z - at[1])) > reach}
    every = sorted(((x, z) for x, z in ring | grid if lo_x <= x < hi_x and lo_z <= z < hi_z),
                   key=lambda c: (max(abs(c[0] - at[0]), abs(c[1] - at[1])), abs(c[0] - cx) + abs(c[1] - cz)))
    for first in range(0, len(every), HOME_CELLS_ASKED):
        cells = every[first:first + HOME_CELLS_ASKED]
        r = t.bridge_call("jawa/reach_edge", cells=";".join("%d,%d" % c for c in cells)) or {}
        if not r.get("cells"):
            return []                       # unanswered: could not look, never "no cell"
        ok = {(row["x"], row["z"]) for row in r.get("cells") or []
              if row.get("canReachEdge") is True and row.get("from") == {"x": row.get("x"), "z": row.get("z")}}
        if ok:
            return [c for c in cells if c in ok]
    return []


def _loaded_maps(reply):
    """The loaded maps of a `jawa/set_current_map mapId=-1` listing: the refusal carries them under `details` (read live,
    2026-12-11: {'success': False, 'message': 'No loaded map has uniqueID -1.', 'details': {'loadedMaps': [...]}})."""
    reply = reply or {}
    return reply.get("loadedMaps") or (reply.get("details") or {}).get("loadedMaps") or []


def _hour(t):
    """The map's hour of day, 0-23, or None when unread. jawa/time_clock answers ticks and no hour."""
    r = t.bridge_call("jawa/cond_eval", tree=json.dumps({"cmp": [{"p": "game.hour"}, ">=", 0]})) or {}
    values = r.get("values") or []
    return values[0].get("pv") if values and isinstance(values[0], dict) else None


FLOOR_OPS_MAX = 4096    # jawa/set_terrain_batch refuses more cells in one call ("Too many ops: 10000 > 4096", read live 2026-11-27)


def _floor(t, terrain, x, z, w, h):
    """Lay `terrain` on the w x h cells at (x, z), in calls the bridge accepts; a refused call fails the staging. One call of
    100 x 100 cells was refused whole and silently, and every factory machine then stood on sand (seen live, 2026-11-27)."""
    cells = ["%d,%d" % (x + i, z + j) for i in range(w) for j in range(h)]
    for k in range(0, len(cells), FLOOR_OPS_MAX):
        r = t.bridge_call("jawa/set_terrain_batch", terrainDef=terrain, ops=";".join(cells[k:k + FLOOR_OPS_MAX]))
        if _live(t) and not (r or {}).get("success"):
            raise ExpectationFailed("staging: %s could not be laid at (%d,%d) %dx%d: %s" % (terrain, x, z, w, h, str(r)[:200]))


COLONIST_CONSTRUCTION = 10   # the Construction skill a staged colonist gets (_colonist), as JOURNEY_SKILLS gives it
COLONIST_TRIES = 3     # a colonist unable to take the run's work stands aside drafted and another is made; the danger is
                       # an endless roll: ~1 in 10 colonists cannot construct (3 of 30 staged, 2026-12-11)


def _colonist(t, x, z, research=None, hauling=False):
    """A player colonist at (x, z) who takes the scenes' work: Construction (uninstall, install, repair) and, with
    research=True, Research (research=False switches Research off; None leaves it as the game set it). The game switches
    on only some work types of a new colonist: on the quiet range 12 of 16 staged colonists had Construction off, none
    of them unable to do it, and no wreck was uninstalled or repaired (read live 2026-12-11). A colonist unable to take
    the work is drafted where it stands (the bridge removes no pawn) and another is made; after COLONIST_TRIES the run
    is spoiled (UNMEASURED). hauling=True switches Hauling on: a caravan's carried load is unloaded from its pack animal
    by a colonist's Hauling work (WorkGiver_UnloadCarriers, after CaravanArrivalAction_Enter sets UnloadEverything), and
    only then can the install be done."""
    want = [("Construction", 3)] + ([("Research", 3 if research else 0)] if research is not None else []) + (
        [("Hauling", 3)] if hauling else [])
    refused = None
    for _ in range(COLONIST_TRIES):
        r = t.bridge_call("jawa/spawn_pawn", kindDef="Colonist", faction="player", x=x, z=z)
        pid = (((r or {}).get("pawns") or [{}])[0]).get("id")
        if _live(t) and not pid:
            raise ExpectationFailed("staging: no colonist spawned: %s" % str(r)[:160])
        if not pid:
            return pid
        refused = None
        import scene_cast   # Utils, on sys.path with modcheck: the fixed cast, so no random backstory, trait or age disables
        try:                # the work the scene orders (offline stage check rule cast_random, 2026-12-13)
            scene_cast.fix(lambda tool, **a: t.bridge_call(tool, **a), pid)
        except scene_cast.CastFault as exc:     # a gene or hediff still disables work, or a write was refused: cast another
            if _live(t):
                refused = (pid, "the fixed cast", str(exc)[:160])  # cut-ok: error message of a raised fault
        # a random Construction skill can sit below a floor's or a building's skill prerequisite: sc_repair_needs_ground's
        # colonist stood idle (GotoWander) beside unbuilt factory-floor blueprints in two of three rehearsals (ArchSmall
        # 2026-12-14), and passed in the third. The colonist gets the skill a player would pick for this work, as the
        # journey's colonists do (JOURNEY_SKILLS).
        if refused is None and _live(t):
            sk = t.bridge_call("jawa/set_pawn_skill", pawn=pid, skill="Construction", level=COLONIST_CONSTRUCTION) or {}
            if sk.get("success") is False or sk.get("levelRaw") not in (None, COLONIST_CONSTRUCTION):
                refused = (pid, "Construction skill %d" % COLONIST_CONSTRUCTION, str(sk)[:160])  # cut-ok: error message of a raised fault
        for work, priority in (want if refused is None else ()):
            out = t.bridge_call("jawa/set_work_priority", pawnId=pid, workType=work, priority=priority) or {}
            if _live(t) and priority and out.get("success") is not True:
                refused = (pid, work, str(out)[:160])
                break
        if refused is None:
            return pid
        t.bridge_call("jawa/set_draft", pawnId=pid, drafted=True)
    raise ExpectationFailed("UNMEASURED: staging: %d colonists in a row could not take the work; the last, %s, cannot take %s: %s"
                            % ((COLONIST_TRIES,) + refused))


def _sizes(t, defnames):
    """{defName: (x, z)} footprints read from the game in one call (ThingDef.size, a struct: deep=True)."""
    names = sorted(set(defnames))
    r = t.bridge_call("jawa/get_defs", defs=";".join("ThingDef/" + d for d in names), fields="size", limit=len(names) + 1,
                      deep=True) or {}
    out = {}
    for row in r.get("defs") or []:
        size = (row.get("fields") or {}).get("size")
        if isinstance(size, dict) and isinstance(size.get("x"), int) and isinstance(size.get("z"), int):
            out[row.get("defName")] = (size["x"], size["z"])
    if _live(t) and set(out) != set(names):
        raise ExpectationFailed("UNMEASURED: staging: footprints unread for %s" % sorted(set(names) - set(out)))
    return out


def _shelf(sizes, width, margin=1):
    """Centre offsets (dx, dz) from the corner of a floor `width` cells wide, one for each footprint (x, z) in `sizes`,
    in the same order: rows filled deepest first, each footprint `margin` cells clear of the next (a footprint of even
    length sits one cell off centre). -> (offsets, depth used)."""
    order = sorted(range(len(sizes)), key=lambda i: (-sizes[i][1], i))
    out, x, z, row = [None] * len(sizes), 0, 0, 0
    for i in order:
        w, h = sizes[i][0] + 2 * margin, sizes[i][1] + 2 * margin
        if x and x + w > width:
            x, z, row = 0, z + row, 0
        out[i] = (x + margin + sizes[i][0] // 2, z + margin + sizes[i][1] // 2)
        x, row = x + w, max(row, h)
    return out, z + row


def _job(t, pid):
    """The pawn's current job's def, "" for no job, or "unread: ..." (jawa/cond_eval pawn.job f=def). jawa/pawn_get
    carries no job: read through it, every job list of these scenes held the snapshot's first characters (rehearsal
    2026-12-12)."""
    r = t.bridge_call("jawa/cond_eval", tree=json.dumps({"cmp": [{"p": "pawn.job", "pawn": str(pid), "f": "def"}, "==", ""]})) or {}
    values = r.get("values") or []
    if values and isinstance(values[0], dict) and "pv" in values[0]:
        return str(values[0].get("pv") or "")
    return "unread: %s" % str(r)[:80]


def _pawn_cell(t, pid):
    """(x, z) of the pawn when it stands on the current map, else None (jawa/list_pawns lists the current map's pawns)."""
    rows = (t.bridge_call("jawa/list_pawns", limit=10000) or {}).get("pawns") or []
    row = next((r for r in rows if isinstance(r, dict) and r.get("id") == pid), None)
    return (row["x"], row["z"]) if row and row.get("x") is not None else None


def _count(t, defname, rect=None):
    rows = (t.bridge_call("jawa/list_things", defName=defname, rect=rect or _site(t), limit=2000) or {}).get("things") or []
    return sum(int(r.get("stackCount") or 1) for r in rows)


def _site(t, size=60):
    x, z = t.anchor
    return "%d,%d,%d,%d" % (x - size // 2, z - size // 2, size, size)


def _carried_forms(t):
    """The carried forms (MinifiedThing rows) in this run's own site. On the quiet range every bay of a scene shares one map,
    and the first carried form on the map-wide list was another run's: sc_uninstall_during_repair leaves its carried smelter
    before sc_repair_needs_ground reads, which then installed a wreck its colonist may not reach (ArchBig rehearsal
    2026-12-13: 'the carried wreck did not install on factory floor')."""
    return (t.bridge_call("jawa/list_things", defName="MinifiedThing", rect=_site(t), limit=200) or {}).get("things") or []


def _gizmos(t, tid):
    """The selected thing's gizmos as the player sees them: (label, disabled, reason, id) rows."""
    t.bridge_call("rimworld/clear_selection")
    t.bridge_call("jawa/select_things", ids=tid)
    r = t.bridge_call("rimworld/list_selected_gizmos") or {}
    out = []
    for g in r.get("gizmos") or []:
        out.append((str(g.get("label") or ""), bool(g.get("disabled") or g.get("isDisabled")),
                    str(g.get("disabledReason") or g.get("disabledReasonText") or ""), g.get("gizmoId") or g.get("id")))
    return out


def _repair_order(t, tid):
    """(present, available, reason, gizmo id) of the machine's repair order."""
    for label, disabled, reason, gid in _gizmos(t, tid):
        if any(w in label.lower() for w in REPAIR_GIZMO):
            return True, not disabled, reason, gid
    return False, False, "", None


def _give_repair(t, tid):
    present, ok, reason, gid = _repair_order(t, tid)
    if not present or not ok:
        raise ExpectationFailed("the repair order on %s is %s: %s" % (tid, "missing" if not present else "unavailable", reason))
    r = t.bridge_call("rimworld/execute_gizmo", gizmoId=gid)
    if t._guard() and not (r or {}).get("success", True):
        raise ExpectationFailed("execute_gizmo(repair) refused on %s: %s" % (tid, str(r)[:160]))


def _researched(t, project):
    r = t.bridge_call("jawa/research_availability", project=project) or {}
    return bool((r.get("result") or {}).get("isFinished"))


def _research_row(t, project):
    return t.bridge_call("jawa/research_availability", project=project) or {}


def _projects(t, line):
    return sorted((p.get("step"), p["_word"]) for p in _proof(t, "Projects") if p["_verb"] == "PROJECT" and p.get("line") == line)


def _menu_visible(t, defname):
    """True when the build menu shows the def (jawa/architect_designator_visible), False when it does not, None unread."""
    r = t.bridge_call("jawa/architect_designator_visible", defName=defname) or {}
    if not r.get("success", False):
        return None
    return any(row.get("visible") for row in r.get("rows") or [])


def _wait_days(t, days, step=2500):
    for _ in range(int(days * 60000 // step)):
        t.wait_ticks(step)


def _study(t, defname):
    """jawa/study_record of a kind of thing: status no_study_comp | no_record | partial | complete, and its projects."""
    return t.bridge_call("jawa/study_record", **{"def": defname}) or {}


def _wait_level(t, tid, want, budget_days):
    """Play until the machine reads `want` (or the budget ends); returns the last level read. Each level change swaps the
    machine for the next level's thing (CompWreckedMachine.Swap, the same id number), so one clock run ends on the tick
    the thing standing now is replaced; the level is then read by id number (the proof type's FindThing). Before
    2026-12-15 it stopped the game each quarter day to read, up to 15,000 ticks past the change."""
    lvl = _level(t, tid)
    left = int(budget_days * 60000)
    while lvl != want and lvl not in (None, "none") and left > 0:
        out = _until(t, left, _gone(tid))  # advance-for: the repair's level change, ended on its tick
        if out is None:
            return lvl
        left -= int(out["executed"] or 0)
        lvl = _level(t, tid)
        if not out["hit"]:
            break
    return lvl


# One clock run that stops on the tick its condition comes true, in place of a loop that stopped the game every N ticks to
# read (his order of 2026-12-14 11:14 PM PST: no redundant or wasteful pause; the pattern of the DirectSun herd watch,
# caf1721784). On the quiet range it is one s.run of the scene library; on a direct session one jawa/safe_advance with
# `until` (and `record`): the game tests the condition at the end of every tick and stops on the tick it turns true.
UNTIL_START_MS = 50000      # the start call waits this long inside the SDK window; a longer run is read by status
UNTIL_POLL_S = 2.0          # wait-for: the end of a direct run longer than the start call's window
UNTIL_TRACE_S = 30.0        # wait-for: the game's close record of a recorded direct run


def _gone(tid):
    """True once the thing is no longer in the game: a level change replaces the machine (RM_MachineRepair spawns the
    next level's def and the old thing is destroyed), a take-apart destroys it."""
    return {"cmp": [{"p": "thing.exists", "thing": str(tid)}, "==", False]}


def _spawned(tid, yes=True):
    """A building uninstalled into its carried form is not spawned; installed again, the same thing is spawned."""
    return {"cmp": [{"p": "thing.spawned", "thing": str(tid)}, "==", bool(yes)]}


def _field(tid, path, op, value):
    """A field of a thing compared, true too once the thing is gone (gone_ok), so a machine replaced mid-run ends the run
    instead of making the condition unreadable."""
    of = "thing:%s" % tid
    return {"any": [{"cmp": [{"p": "value.state", "of": of, "path": path}, "==", "gone"]},
                    {"cmp": [{"p": "value", "of": of, "path": path}, op, value]}]}


def _finished(project):
    return {"cmp": [{"p": "value", "of": "def:ResearchProjectDef/%s" % project, "path": "IsFinished"}, "==", True]}


def _appears(defname, rect, before=0):
    """True once a thing of `defname` lies in `rect` ("x,z,w,h") where none lay. The game counts stacks (map.count), so
    with some already there (`before` > 0) it cannot see a stack grow: then the condition is never true and the run plays
    its whole length, the wait it replaces; the caller reads the total after the run either way."""
    if before:
        return {"cmp": [{"p": "game.tick"}, "<", 0]}
    r = [int(v) for v in str(rect).split(",")]
    return {"cmp": [{"p": "map.count", "def": defname, "rect": r}, ">", 0]}


def _laid(terrain, x, z, w, h):
    """True once every cell of the rect is `terrain`."""
    return {"cmp": [{"p": "cell.terrain", "rect": [x, z, w, h], "reduce": "all", "where": ["==", terrain]}, "==", True]}


def _any(*conds):
    return {"any": list(conds)}


def _all(*conds):
    return {"all": list(conds)}


def _trace_rows(path, probes):
    rows = []
    if path and probes and os.path.isfile(path):
        with open(path, encoding="utf-8") as f:
            for line in f:
                r = json.loads(line)
                if r.get("rec") == "track" and r.get("name") in probes and r.get("st", "ok") == "ok":
                    rows.append({"name": r.get("name"), "tick": r.get("tick"), "v": r.get("v")})
    return rows


def _until_range(s, ticks, until, probes):
    import scene_cond
    tracks = [scene_cond.ProbeTrack(n, p) for n, p in sorted((probes or {}).items())]
    res = s.run(until=until, limit=int(ticks), speed="Normal", record=tracks)
    why = res.why if res.why in ("hit", "limit") else "%s%s" % (res.why, (": %s" % res.detail) if res.detail else "")
    return {"hit": res.why == "hit", "executed": (res.tick or 0) - (res.tick_from or 0), "why": why,
            "track": _trace_rows(res.trace, probes)}


def _until_direct(t, ticks, until, probes):
    import time
    args = dict(ticks=int(ticks), budgetTicks=int(ticks), stopOn="default", timeoutMs=UNTIL_START_MS,
                until=json.dumps(until, sort_keys=True))
    if probes:
        args["record"] = json.dumps(probes, sort_keys=True)
    r = t.bridge_call("jawa/safe_advance", **args) or {}
    end = time.time() + max(120.0, ticks / 50.0)       # danger: a run that never ends holds the check; 50 ticks/s is the floor
    while r.get("state") == "running" and time.time() < end:
        time.sleep(UNTIL_POLL_S)  # wait-for: the end of the one clock run (a status read, the game is not paused by it)
        st = t.bridge_call("jawa/safe_advance", action="status") or {}
        r = dict(st.get("advance") or r, scene=r.get("scene"))
    state = r.get("state")
    out = {"hit": state == "hit", "executed": int(r.get("executed") or 0),
           "why": {"hit": "hit", "done": "limit"}.get(state, "%s: %s" % (state, r.get("stopBy") or r.get("refused")
                                                                        or r.get("abortWhy") or str(r)[:160])),
           "track": []}
    sc = r.get("scene") or {}
    if probes and state in ("hit", "done") and sc.get("run"):
        import scene_world
        cache, stop = {}, time.time() + UNTIL_TRACE_S
        while True:
            trace = scene_world.read_trace(sc.get("recordDir"), sc.get("session"), sc["run"], cache)
            if any(x.get("rec") == "close" for x in trace) or time.time() > stop:
                break
            time.sleep(0.2)  # wait-for: the game's close record of the recorded run
        out["track"] = [{"name": x.get("name"), "tick": x.get("tick"), "v": x.get("v")} for x in trace
                        if x.get("rec") == "track" and x.get("name") in probes and x.get("st", "ok") == "ok"]
    return out


def _until(t, ticks, until, probes=None):
    """Play the clock ONCE, at most `ticks`, stopping on the tick `until` (a jawa/cond_eval tree) turns true.
    probes: {name: a conds.PROBES probe} whose values the game records on each tick they change.
    -> {"hit": bool, "executed": ticks played, "why": "hit" | "limit" | <a stop>, "track": [{name, tick, v}]}.
    A run that stopped before its end without its condition (a death, a modal, an unreadable condition) is UNMEASURED.
    The caller still reads the state it decides on after the run: the run only ends the wait. A context or session with
    `advance_until` (the selftests' fake games) answers for the clock."""
    if not t._guard():
        return None
    sess = getattr(t, "session", None)
    hook = getattr(t, "advance_until", None) or getattr(sess, "advance_until", None)
    s = getattr(sess, "s", None)
    if callable(hook):
        out = hook(int(ticks), until, probes)
    elif s is not None and callable(getattr(s, "run", None)):
        out = _until_range(s, ticks, until, probes)
    else:
        out = _until_direct(t, ticks, until, probes)
    t._record("until(%d) -> %s after %s tick(s)" % (ticks, out["why"], out["executed"]), out)
    if not out["hit"] and (out["why"] != "limit" or out["executed"] < int(ticks)):
        raise ExpectationFailed("UNMEASURED: the clock run stopped after %s of %d tick(s): %s"
                                % (out["executed"], ticks, out["why"]))
    return out


UNTIL_GROUP = 20     # things whose ends one clock run waits for: a condition holds at most conds.MAX_NODES (64) nodes


def _until_all_gone(t, tids, ticks):
    """Play until every thing of `tids` is gone (taken apart, or swapped for another level), or `ticks` pass: one clock
    run per group of UNTIL_GROUP, each ended on the tick its last thing goes. -> ticks played."""
    played = 0
    for k in range(0, len(tids), UNTIL_GROUP):
        if played >= ticks:
            break
        # a thing already gone cannot be bound by the game's condition (its id finds nothing): only the standing ones
        left = [tid for tid in tids[k:k + UNTIL_GROUP] if _level(t, tid) not in (None, "none")]
        if not left:
            continue
        out = _until(t, ticks - played, _all(*[_gone(tid) for tid in left]))
        if out is None:
            break
        played += int(out["executed"] or 0)
    return played


def _log_errors_naming_mod(t):
    r = t.bridge_call("jawa/drain_log", limit=500, errorsOnly=True) or {}
    if t._guard() and not r.get("success"):
        raise ExpectationFailed("UNMEASURED: jawa/drain_log did not answer: %r" % (r,))
    return [m.get("text", "") for m in r.get("messages") or [] if any(n.lower() in m.get("text", "").lower() for n in ERROR_NEEDLES)]



def _levels_of(m):
    return [m.get("wrecked"), m.get("kludged"), m.get("refurbished")]


# --------------------------------------------------------------------------- showcase 2: the Factory tab without its machines

@suite.chain("scene_menu_and_research")
def scene_menu_and_research(t):
    """sc_menu_and_research (only_by_repair): no level of any ancient machine is in the build menu before or after every project
    is finished; the factory's parts are; the base game's electric smelter is in its own tab. Control: the autoloom's line off
    puts the autoloom in the menu behind the factory mod's research, and every other machine reads as before."""
    st = {}
    with t.component("start_menu_and_research"):
        if _live(t):
            st["ms"] = _start(t, "sc_menu_and_research")
            done = [p for p in FACTORY_RESEARCH + tuple(p for _, p in _projects(t, "smelter")) if _researched(t, p)]
            if done:
                raise ExpectationFailed("start: research already finished: %s" % done)
            START_MARK(t, "sc_menu_and_research")

    def read(ms):
        return {d: _menu_visible(t, d) for m in ms.values() for d in _levels_of(m) if d}

    with t.component("no_level_in_menu_before_research"):
        if _live(t):
            st["before"] = read(st["ms"])
            shown = sorted(d for d, v in st["before"].items() if v)
            unread = sorted(d for d, v in st["before"].items() if v is None)
            if unread:
                raise ExpectationFailed("UNMEASURED: the build menu could not be read for %s" % unread)
            if shown:
                raise ExpectationFailed("levels of ancient machines in the build menu before research: %s" % shown)
    with t.component("no_level_in_menu_after_all_research"):
        if _live(t):
            t.bridge_call("jawa/research_bulk", mode="finish_all")
            st["after"] = read(st["ms"])
            shown = sorted(d for d, v in st["after"].items() if v)
            if shown:
                raise ExpectationFailed("levels of ancient machines in the build menu after every project: %s" % shown)
    with t.component("factory_parts_and_base_smelter_in_menu"):
        if _live(t):
            # The locked expect names the factory floor with the four parts ("... the heatsink and the factory floor are there").
            missing = [d for d in FACTORY_PARTS + (FACTORY_FLOOR,) if not _menu_visible(t, d)]
            if not _menu_visible(t, "ElectricSmelter"):
                missing.append("ElectricSmelter")
            if missing:
                raise ExpectationFailed("not in the build menu after their research: %s" % missing)
    with t.component("control_autoloom_line_off"):
        if _live(t):
            loom = _line(t, st["ms"], "autoloom")
            try:
                _set_line(t, "autoloom", False)
                if not _menu_visible(t, loom.get("original") or ORIGINAL["autoloom"]):
                    raise ExpectationFailed("autoloom line off: the factory's autoloom is not in the build menu (instrument or tab hidden)")
                again = {d: v for d, v in read(st["ms"]).items() if d not in _levels_of(loom)}
                drift = sorted(d for d, v in again.items() if v != st["after"].get(d))
                if drift:
                    raise ExpectationFailed("the autoloom's line moved other machines in the menu: %s" % drift)
            finally:
                _set_line(t, "autoloom", True)


def _generators(t):
    r = t.bridge_call("jawa/thing_set_sample", kind="list") or {}
    return r.get("thingSetMakers") or [], r.get("traders") or []


# Runs per jawa/thing_set_sample call. Every run holds the game's main thread, and the bridge cuts a call at 60 s (the tool
# declares no longer window): 200 runs of the trader Orbital_Empire did not finish within 60000 ms (ArchSmall 2026-12-12 and
# again 2026-12-13, sc_no_handouts read UNMEASURED). The runs are asked in calls of this many and their rows summed.
GENERATOR_BATCH = 25


def _sample(t, kind, name, runs=GENERATOR_RUNS):
    """{def: row} of `runs` runs of one generator, asked GENERATOR_BATCH runs a call; a row's runsWith, things and count are
    summed over the calls."""
    out = {}
    left, batch = runs, GENERATOR_BATCH
    while left > 0:
        n = min(batch, left)
        r = t.bridge_call("jawa/thing_set_sample", kind=kind, runs=n, **{"def": name}) or {}
        if t._guard() and not r.get("success"):
            # A call that passed the bridge's window is asked again in halves, down to one run (Orbital_Exotic, 25 runs,
            # ArchSmall rehearsal 2026-12-14: the control read UNMEASURED and three bars of the scene unread). The game
            # ran that call to its end: its runs are not counted, so the read stays a whole `runs`.
            if "did not finish within" in str(r) and n > 1:
                batch = max(1, n // 2)
                continue
            raise ExpectationFailed("UNMEASURED: thing_set_sample %s %s: %s" % (kind, name, str(r)[:160]))
        left -= n
        for row in r.get("rows") or []:
            have = out.setdefault(row["def"], {"def": row["def"], "runsWith": 0, "things": 0, "count": 0})
            for k in ("runsWith", "things", "count"):
                have[k] += int(row.get(k) or 0)
    return out


def _cell_from_crate(t, out):
    """Add the base game's power cell to `out` ({def: [generators]}) when CELL_SET gives it in one of CELL_PASSES passes
    (X = 1 of Y = CELL_PASSES, as sc_switch_machine_off reads it). The cell is a rare output of a few generators, none of
    them sure to be in the first 40 sets of the game's list: sc_all_switches_off read only the emanator given (ArchSmall
    rehearsal 2026-12-13). -> out"""
    for _ in range(CELL_PASSES):
        if ORIGINAL["powercell"] in out:
            break
        out.update({d: [CELL_SET] for d in _sample(t, "thingSetMaker", CELL_SET, GENERATOR_RUNS) if d == ORIGINAL["powercell"]})
    return out


def _all_outputs(t, sets, traders):
    seen = {}
    for g in sets:
        for d in _sample(t, "thingSetMaker", g["defName"]):
            seen.setdefault(d, []).append(g["defName"])
    for g in traders:
        for d in _sample(t, "trader", g["defName"]):
            seen.setdefault(d, []).append(g["defName"])
    return seen


@suite.chain("scene_no_handouts")
def scene_no_handouts(t):
    """sc_no_handouts (only_by_repair, last_repair_needs_component): no generator of the game hands out a working ancient
    machine or an Ancient Component, no recipe makes a component, a wreck taken apart leaves no component. Control: with the
    power cell's and the emanator's lines off, the same runs produce the base game's working cell and emanator."""
    st = {}
    with t.component("start_no_handouts"):
        if _live(t):
            st["ms"] = _start(t, "sc_no_handouts")
            sets, traders = _generators(t)
            mods = " ".join(str(g.get("mod")) for g in sets + traders).lower()
            lacking = [m for m in ("ludeon.rimworld", "ludeon.rimworld.ideology", "ludeon.rimworld.odyssey", "ludeon.rimworld.anomaly")
                       if m + " " not in mods + " "]
            if not sets or not traders or lacking:
                raise ExpectationFailed("start: generator list empty or missing %s (%d sets, %d traders)" % (lacking, len(sets), len(traders)))
            st["sets"], st["traders"] = sets, traders
            x, z = t.anchor
            _floor(t, FACTORY_FLOOR, x - 40, z - 44, 80, 88)
            # Each machine apart by its own footprint: three levels two cells apart destroyed 134 of 180 staged machines
            # (build_batch's `displaced`, rehearsal 2026-12-11), so the take-apart read a quarter of what it named.
            sets = [[m[lvl] for _, m in sorted(st["ms"].items()) for lvl in ("wrecked", "kludged", "refurbished")]
                    for _ in range(TAKE_APART_REPEATS)]
            sizes = _sizes(t, [d for one in sets for d in one])
            spots, depth = _shelf([sizes.get(d, (1, 1)) for one in sets for d in one], 80)
            if depth > 84:
                raise ExpectationFailed("staging: the take-apart machines need %d rows of the floor's 84" % depth)
            spots = iter(spots)
            st["parts"] = [[_build(t, d, x - 40 + dx, z - 44 + dz) for d in one for dx, dz in [next(spots)]]
                           for one in sets]
            st["crew"] = [_colonist(t, x + k, z + 42) for k in range(4)]
            START_MARK(t, "sc_no_handouts")
    with t.component("generators_give_no_ancient_machine"):
        if _live(t):
            working = set(d for m in st["ms"].values() for d in (m.get("kludged"), m.get("refurbished")) if d)
            working |= {ORIGINAL["powercell"], ORIGINAL["emanator"], COMPONENT}
            st["out"] = out = _all_outputs(t, st["sets"], st["traders"])
            hits = {d: out[d][:3] for d in working if d in out}
            if hits:
                raise ExpectationFailed("generators produced working ancient machines or the component: %s" % hits)
    # independent: pure read of every RecipeDef's products; reads no staging and no state an earlier row makes or changes
    with t.component("no_recipe_makes_a_component", independent=True):
        if _live(t):
            r = t.bridge_call("jawa/get_defs", defs="RecipeDef/*", fields="products", limit=5000) or {}
            if not r.get("defs"):
                raise ExpectationFailed("UNMEASURED: the recipe list could not be read: %s" % str(r)[:160])
            makers = [d.get("defName") for d in r["defs"] if COMPONENT in str((d.get("fields") or {}).get("products"))]
            if makers:
                raise ExpectationFailed("recipes make %s: %s" % (COMPONENT, makers))
    with t.component("machines_taken_apart_leave_no_component"):
        if _live(t):
            found = []
            for parts in st["parts"]:          # one staged set of every level per repeat, taken apart in turn
                for tid in parts:
                    _designate(t, "Deconstruct", tid)
                _until_all_gone(t, parts, 5 * 60000)   # advance-for: the take-aparts, ended on the tick the last is gone
                standing = [tid for tid in parts if _level(t, tid) not in (None, "none")]
                if standing:       # a wait that ran out says nothing about what a take-apart leaves
                    raise ExpectationFailed("UNMEASURED: %d of %d machines still stand after 5 days of take-apart orders: %s"
                                            % (len(standing), len(parts), standing[:4]))
                found.append(_count(t, COMPONENT))
            t._current.detail = "components after each take-apart: %s" % found
            if any(found):
                raise ExpectationFailed("Ancient Components lie on the map after machines were taken apart: %s" % found)
    with t.component("control_lines_off_give_base_machines"):
        if _live(t):
            try:
                _set_line(t, "powercell", False)
                _set_line(t, "emanator", False)
                miss, passes = [ORIGINAL["powercell"], ORIGINAL["emanator"]], 0
                while miss and passes < CONTROL_PASSES:
                    out = _all_outputs(t, st["sets"], st["traders"])
                    miss, passes = [d for d in miss if d not in out], passes + 1
                t._current.detail = "passes of %d runs each until both were produced: %d" % (GENERATOR_RUNS, passes)
                if miss:
                    raise ExpectationFailed("with their lines off no generator produced %s in %d passes of %d runs each: the "
                                            "read cannot see these machines" % (miss, passes, GENERATOR_RUNS))
            finally:
                _set_line(t, "powercell", True)
                _set_line(t, "emanator", True)


# --------------------------------------------------------------------------- placement

RUINS_MUTATOR = "AncientRuins"   # TileMutatorDef (RimSage, 2026-11-27); AncientRuins_Frozen is its cold twin
TILE_PAGE = 5000                 # jawa/world_mutators_get reads at most this many tiles a call
TILE_WANT = 60                   # tiles of each kind: two scenes of RUIN_MAPS ruin maps and of ORDINARY_MAPS, settleable or not


def _tiles(t, ruin):
    """Settleable world tiles that hold an ancient ruin (or hold none), read from the world as it is: the scene chooses a tile,
    it never paints one (Minimum Force; no worldgen)."""
    cache = getattr(t, "_wm_tiles", None)
    if cache is None:
        # The tool reads at most TILE_PAGE tiles a call. One call over the whole world read its first 4% (5000 of 119904
        # tiles on the quiet range's world, 3 ruin tiles: sc_ruin_holds_wrecks UNMEASURED, 2026-12-12), so the world is read
        # page by page until each kind has TILE_WANT tiles or the world ends.
        ids = {True: [], False: []}
        start = 0
        while min(len(ids[True]), len(ids[False])) < TILE_WANT:
            r = t.bridge_call("jawa/world_mutators_get", range="%d-%d" % (start, start + TILE_PAGE - 1), limit=TILE_PAGE) or {}
            rows = r.get("tiles") or []
            for row in rows:
                tid = row.get("tile", row.get("id"))
                if tid is not None:
                    ids[RUINS_MUTATOR in str(row.get("mutators"))].append(tid)
            start += TILE_PAGE
            if not rows or (r.get("count") or 0) < TILE_PAGE and not r.get("limitHit"):
                break
        cache = {}
        for k, v in ids.items():
            ok = t.bridge_call("jawa/tile_settleable", tiles=",".join(str(i) for i in v[:400])) or {}
            good = [r.get("tile") for r in ok.get("tiles") or [] if r.get("settleable")]
            cache[k] = good or v
        t._wm_tiles = cache
    return list(cache.get(ruin) or [])


NEAR_RINGS = 12                  # rings of world tiles searched around home for a caravan's away tile


def _neighbours(t):
    """{tile: [neighbour tiles]}: the engine's own neighbour list, dumped once by jawa/world_neighbors."""
    cache = getattr(t, "_wm_nbrs", None)
    if cache is None:
        sys.path.insert(0, os.path.join(HERE, "..", "Utils"))
        import rmpaths
        name = "wm_neighbours_%d.csv" % os.getpid()
        win = rmpaths.rm_win("scratch", "world_neighbors", name)
        r = t.bridge_call("jawa/world_neighbors", path=win) or {}
        cache = {}
        if r.get("success"):
            local = win if os.name == "nt" else rmpaths.rm_str("scratch", "world_neighbors", name)
            with open(local, encoding="utf-8") as f:
                next(f)
                for line in f:
                    cells = [int(c) for c in line.strip().split(",") if c]
                    cache[cells[0]] = [c for c in cells[1:] if c >= 0]
            os.remove(local)
        t._wm_nbrs = cache
    return cache


def _near_tiles(t, home, ruin):
    """Settleable land tiles that hold (or lack) an ancient ruin, nearest to `home` first (rings of the world grid, up to
    NEAR_RINGS). A caravan's away map on the first free ruin-free tile in world order lay a world away from the range's
    home: the caravan of sc_caravan_wreck_home had not come home after 10 days (quiet range, 2026-12-12)."""
    nb = _neighbours(t)
    order, seen, ring = [], {home}, [home]
    for _ in range(NEAR_RINGS):
        ring = [n for x in ring for n in nb.get(x, ()) if n not in seen and not seen.add(n)]
        order += ring
    if not order:
        return []
    ids = ",".join(str(x) for x in order)
    land = {r.get("tile") for r in (t.bridge_call("jawa/world_tile_get", tiles=ids, limit=len(order)) or {}).get("tiles") or []
            if not r.get("waterCovered")}
    ruins = {r.get("tile") for r in (t.bridge_call("jawa/world_mutators_get", tiles=ids, onlyWithMutators=True,
                                                   limit=len(order)) or {}).get("tiles") or []
             if RUINS_MUTATOR in str(r.get("mutators"))}
    ok = {r.get("tile") for r in (t.bridge_call("jawa/tile_settleable", tiles=ids) or {}).get("tiles") or []
          if r.get("settleable")}
    return [x for x in order if x in land and x in ok and (x in ruins) == ruin]


def _gen_map(t, ruin, near=None):
    """A new map of the game's own generation on the next unused tile that holds (or lacks) an ancient ruin; with `near`
    (a tile), the nearest such tile to it. The runner discards the maps (a reset is the harness's job)."""
    used = t.__dict__.setdefault("_wm_used", set())
    free = [x for x in (_near_tiles(t, near, ruin) if near is not None else _tiles(t, ruin)) if x not in used]
    if t._guard() and not free:
        raise ExpectationFailed("UNMEASURED: no unused %s tile left in this world" % ("ruin" if ruin else "ruin-free"))
    tile = free[0] if free else -1
    used.add(tile)
    r = t.bridge_call("jawa/world_tile_map_generate", tile=tile)
    if t._guard() and not (r or {}).get("success"):
        raise ExpectationFailed("UNMEASURED: no map generated on tile %s: %s" % (tile, str(r)[:160]))
    _go_to_tile(t, tile)
    return r


def _go_to_tile(t, tile):
    """Make the loaded map on `tile` the current map (jawa/set_current_map takes a Map.uniqueID; its refusal lists the maps)."""
    listing = t.bridge_call("jawa/set_current_map", mapId=-1) or {}
    mid = next((m.get("mapId") for m in _loaded_maps(listing) if m.get("tile") == tile), None)
    if t._guard() and mid is None:
        raise ExpectationFailed("UNMEASURED: no loaded map on tile %s: %s" % (tile, str(listing)[:160]))
    t.bridge_call("jawa/set_current_map", mapId=mid)
    now = (t.bridge_call("jawa/map_info") or {}).get("tile")
    if t._guard() and now != tile:
        raise ExpectationFailed("UNMEASURED: the current map is on tile %s, not %s" % (now, tile))


def _mod_things(t, ms):
    rows = []
    defs = set(m.get("wrecked") for m in ms.values()) | {COMPONENT}
    for d in sorted(x for x in defs if x):
        for th in (t.bridge_call("jawa/list_things", defName=d, limit=500) or {}).get("things") or []:
            room = _proof(t, "InRuinRoom", "%s,%s" % (th.get("x"), th.get("z")))
            rows.append({"def": d, "id": th.get("id"), "x": th.get("x"), "z": th.get("z"),
                         "level": _level(t, th["id"]) if d != COMPONENT else None,
                         "ruin": bool(room and room[0]["_word"] == "true")})
    return rows


@suite.chain("scene_ruin_holds_wrecks")
def scene_ruin_holds_wrecks(t):
    """sc_ruin_holds_wrecks (wreck_is_found, last_repair_needs_component): over RUIN_MAPS ruin maps, wrecks of more than one
    machine lie in ruin rooms at the Wrecked level, at least one Ancient Component lies in a ruin room, none lies outside one, no
    map is flooded. Control: the same maps with ruin placement off hold none of either."""
    st = {}
    with t.component("start_ruin_holds_wrecks"):
        if _live(t):
            st["ms"] = ms = _start(t, "sc_ruin_holds_wrecks")
            if _mod_things(t, ms):
                raise ExpectationFailed("start: this mod's things already stand on the map")
            place = _proof(t, "Placement")
            ruin = {p["_word"] for p in place if p.get("where") == "ruin"}
            want = {m["wrecked"] for m in ms.values() if m.get("on") == "true"} | {COMPONENT}
            if want - ruin:
                raise ExpectationFailed("start: the placement list lacks %s" % sorted(want - ruin))
            START_MARK(t, "sc_ruin_holds_wrecks")
    with t.component("ruins_hold_wrecks_and_a_component"):
        if _live(t):
            maps = []
            for _ in range(RUIN_MAPS):
                _gen_map(t, ruin=True)
                maps.append(_mod_things(t, st["ms"]))
            allrows = [r for m in maps for r in m]
            outside = [r for r in allrows if not r["ruin"]]
            kinds = {r["def"] for r in allrows if r["def"] != COMPONENT}
            bad_level = [r for r in allrows if r["def"] != COMPONENT and r["level"] != "Wrecked"]
            comps = [r for r in allrows if r["def"] == COMPONENT]
            flooded = [len(m) for m in maps if len(m) > FLOOD]
            t._current.detail = "per map %s; kinds %s" % ([len(m) for m in maps], sorted(kinds))
            if outside or len(kinds) < 2 or bad_level or not comps or flooded:
                raise ExpectationFailed("outside rooms %d, kinds %d, not Wrecked %d, components %d, flooded maps %s" % (
                    len(outside), len(kinds), len(bad_level), len(comps), flooded))
    with t.component("control_ruin_placement_off", toggle=RUIN_SWITCH):
        if _live(t):
            try:
                _set_switch(t, RUIN_SWITCH, False)
                found = 0
                for _ in range(RUIN_MAPS):
                    _gen_map(t, ruin=True)
                    found += len(_mod_things(t, st["ms"]))
                if found:
                    raise ExpectationFailed("ruin placement off, still %d of this mod's things on the ruin maps" % found)
            finally:
                _set_switch(t, RUIN_SWITCH, True)


@suite.chain("scene_rare_wreck_ordinary_map")
def scene_rare_wreck_ordinary_map(t):
    """sc_rare_wreck_ordinary_map (wreck_is_found), kind B, X of Y = ORDINARY_WANT of ORDINARY_MAPS written before the first
    run: some ordinary maps hold exactly one wreck among rubble at the Wrecked level, many hold none, none holds several, none
    holds a component. Control: ordinary placement off, no map holds a wreck."""
    st = {}
    with t.component("start_rare_wreck_ordinary_map"):
        if _live(t):
            st["ms"] = _start(t, "sc_rare_wreck_ordinary_map")
            START_MARK(t, "sc_rare_wreck_ordinary_map")
    with t.component("one_wreck_now_and_then", toggle="ordinaryMapWreckChance"):
        if _live(t):
            counts, several, comps, ruined = [], 0, 0, 0
            for _ in range(ORDINARY_MAPS):
                _gen_map(t, ruin=False)
                rows = _mod_things(t, st["ms"])
                if any(r["ruin"] for r in rows):
                    ruined += 1          # the start: a map kind with no ruin room, asserted after generation
                    continue
                wrecks = [r for r in rows if r["def"] != COMPONENT]
                comps += len(rows) - len(wrecks)
                counts.append(len(wrecks))
                if len(wrecks) > 1:
                    several += 1
                for w in wrecks:
                    if w["level"] != "Wrecked" or not _count(t, RUBBLE, "%d,%d,9,9" % (int(w["x"]) - 4, int(w["z"]) - 4)):
                        raise ExpectationFailed("a wreck on an ordinary map is not a Wrecked machine among rubble: %r" % w)
                    reach = ((t.bridge_call("jawa/reach_edge", cells="%s,%s" % (w["x"], w["z"]), mode="PassDoors") or {})
                             .get("cells") or [{}])[0]
                    if reach.get("canReachEdge") is not True:
                        raise ExpectationFailed("a wreck a colonist cannot walk to from the edge without mining: %r %r" % (w, reach))
                    if not any("uninstall" in g[0].lower() and not g[1] for g in _gizmos(t, w["id"])):
                        raise ExpectationFailed("the wreck at (%s,%s) offers no Uninstall order" % (w["x"], w["z"]))
            with_one = counts.count(1)
            t._current.detail = "wrecks per map %s (maps with a ruin room left out: %d)" % (counts, ruined)
            if several or comps:
                raise ExpectationFailed("maps with several wrecks %d, components on ordinary maps %d" % (several, comps))
            if with_one < ORDINARY_WANT or with_one == len(counts):
                raise ExpectationFailed("%d of %d maps held one wreck; want at least %d and not all" % (with_one, len(counts), ORDINARY_WANT))
    with t.component("control_ordinary_placement_off", toggle=ORDINARY_SWITCH):
        if _live(t):
            try:
                _set_switch(t, ORDINARY_SWITCH, False)
                found = 0
                for _ in range(ORDINARY_MAPS):
                    _gen_map(t, ruin=False)
                    found += len([r for r in _mod_things(t, st["ms"]) if not r["ruin"]])
                if found:
                    raise ExpectationFailed("ordinary placement off, still %d wrecks on ordinary maps" % found)
            finally:
                _set_switch(t, ORDINARY_SWITCH, True)


# --------------------------------------------------------------------------- showcase 1: the smelter comes home

@suite.chain("scene_carry_wreck_home")
def scene_carry_wreck_home(t):
    """sc_carry_wreck_home (wreck_comes_home): a colonist uninstalls, hauls and installs a wrecked smelter and a wrecked power cell
    on a plain floor twenty cells away by his own jobs; every wreck def has a carried form; each wreck's mass is recorded, not
    judged. Control: the same Uninstall order on a wall is refused."""
    st = {}
    x, z = t.anchor
    with t.component("start_carry_wreck_home"):
        if _live(t):
            ms = st["ms"] = _start(t, "sc_carry_wreck_home")
            st["wd"] = [_line(t, ms, "smelter")["wrecked"], _line(t, ms, "powercell")["wrecked"]]
            st["w"] = [_build(t, st["wd"][0], x - 6, z, faction="none"),
                       _build(t, st["wd"][1], x - 1, z, faction="none")]
            st["wall"] = _build(t, WALL, x + 3, z)
            _floor(t, PLAIN_FLOOR, x + 14, z - 3, 8, 7)
            st["pid"] = _colonist(t, x, z - 4)
            terr = (t.bridge_call("jawa/get_terrain_batch", rects="%d,%d,1,1" % (x + 16, z)) or {})
            if FACTORY_FLOOR in str(terr):
                raise ExpectationFailed("start: the install cell has factory floor: %s" % str(terr)[:120])
            START_MARK(t, "sc_carry_wreck_home")
    with t.component("colonist_carries_each_wreck_home"):
        if _live(t):
            seen = set()
            for i, wid in enumerate(st["w"]):
                _designate(t, "Uninstall", wid)
                job = {"job": {"p": "pawn.job", "pawn": st["pid"], "f": "def"}}
                # advance-for: the uninstall, ended on the tick the wreck leaves its cell (it was 40 stops of 250 ticks)
                out = _until(t, 10000, _spawned(wid, False), probes=job)
                seen.update(str(r["v"])[:40] for r in (out or {}).get("track") or [] if r.get("v"))
                rows = _carried_forms(t)
                carried = next((r for r in rows if r.get("inner") == wid or str(wid) in str(r)), rows[0] if rows else None)
                if not carried:
                    raise ExpectationFailed("wreck %s was not uninstalled into a carried form (jobs seen %s)" % (wid, sorted(seen)))
                r = t.bridge_call("jawa/install_blueprint", thing=carried["id"], x=x + 15 + 4 * i, z=z,
                                  rot=_facing(t, st["wd"][i], "south"))
                if not (r or {}).get("success"):
                    raise ExpectationFailed("install blueprint refused for %s: %s" % (carried["id"], str(r)[:200]))
                # advance-for: the install, ended on the tick the carried form is used up (it was a fixed half day)
                out = _until(t, 30000, _gone(carried["id"]), probes=job)
                seen.update(str(r["v"])[:40] for r in (out or {}).get("track") or [] if r.get("v"))
                lvl = (t.bridge_call("jawa/list_things", rect="%d,%d,5,5" % (x + 13 + 4 * i, z - 2), limit=20) or {}).get("things") or []
                if not any(_level(t, th["id"]) == "Wrecked" for th in lvl if th.get("id")):
                    raise ExpectationFailed("no Wrecked machine stands at the far cell after the install (jobs %s)" % sorted(seen))
            t._current.detail = "jobs seen: %s" % sorted(seen)
    with t.component("every_wreck_has_a_carried_form"):
        if _live(t):
            no_form, masses = [], {}
            for key, m in sorted(st["ms"].items()):
                v, raw = _def_field(t, "ThingDef/" + m["wrecked"], "minifiedDef")
                if not v or v == "(null)":
                    no_form.append(m["wrecked"])
                mass, _ = _def_field(t, "ThingDef/" + m["wrecked"], "statBases")
                masses[key] = re.findall(r"Mass[^0-9]*([0-9.]+)", str(mass))[:1]
            t._current.detail = "mass of each wreck (recorded, not judged): %s" % masses
            if no_form:
                raise ExpectationFailed("wreck defs with no carried form: %s" % no_form)
    with t.component("control_wall_uninstall_refused"):
        if _live(t):
            _designate(t, "Uninstall", st["wall"])
            r = _designate(t, "Uninstall", st["wall"])
            if r.get("added") or not r.get("skippedWrongType"):
                raise ExpectationFailed("a wall took an Uninstall designation, or the refusal was not seen: %s" % str(r)[:200])


def _staged_wreck(t, key, x, z, rot="south", terrain=None, faction="player"):
    ms = t._wm_ms
    if terrain:
        _floor(t, terrain, x - 3, z - 3, 7, 7)
    return _build(t, _line(t, ms, key)["wrecked"], x, z, rot=rot, faction=faction)


def _factory_researched(t, sid, every=False):
    """Staging: the factory mod's own research finished, as a save of play holds it. The build menu shows a factory
    machine only when its research is done (Designator_Build.Visible), and each start resets research: every line off,
    no factory machine read as in the menu (sc_switch_machine_off, sc_all_switches_off, rehearsal 2026-12-12)."""
    if every:
        # Four originals come from other mods, each behind its own research (biofuelrefinery, cannery, fishfarm,
        # masonrysaw read not in the menu with only the factory mod's research done, rehearsal 2026-12-12).
        t.bridge_call("jawa/research_bulk", mode="finish_all")
    for p in FACTORY_RESEARCH:
        t.bridge_call("jawa/research_finish_project", project=p, doCompletionDialog=False, doCompletionLetter=False)
    left = [p for p in FACTORY_RESEARCH if not _researched(t, p)]
    if _live(t) and left:
        raise ExpectationFailed("start of %s: the factory mod's research %s did not finish" % (sid, left))


def _finish_first(t, key, step="1"):
    """Staging only (before START_MARK): finish the line's project of `step` as a save made by play would hold it."""
    for s, p in _projects(t, key):
        if s == step:
            t.bridge_call("jawa/research_finish_project", project=p, doCompletionDialog=False, doCompletionLetter=False)


def _powered_bench(t, x, z):
    """A research bench at (x, z) on a net fed by the base game's power cell (the rows: "a powered research bench"): a conduit
    row three cells north of the bench and the cell at its east end. WorkGiver_Researcher sends a researcher only to a bench
    that CanBeResearchedAt with its power read (ignoreResearchBenchPowerStatus false), and an unpowered hi-tech bench took no
    researcher: the first project stood unfinished for 6 days (sc_study_opens_first_project, rehearsal 2026-12-12)."""
    _many(t, [(CONDUIT, x + k, z + 3) for k in range(-3, 5)])
    _build(t, ORIGINAL["powercell"], x + 5, z + 3)
    bench = _build(t, BENCH, x, z)
    pn = {}
    for _ in range(3):
        pn = t.bridge_call("jawa/power_net", thing=bench) or {}
        if not _live(t) or _net_feeds(pn):
            return bench
        t.wait_ticks(60)                  # the net is rebuilt on the next tick after a build
    raise ExpectationFailed("staging: the research bench is not on a fed net: %s" % str(pn)[:200])


def _choose_project(t, project):
    """The player's choice of the project to research (the research tab's Start; ResearchManager.SetCurrentProject). Without
    a current project WorkGiver_Researcher gives no work at any bench. A choice that did not take spoils the run."""
    r = t.bridge_call("jawa/research_progress", project=project, action="set_current") or {}
    if _live(t) and r.get("currentProject") != project:
        raise ExpectationFailed("UNMEASURED: the project %s could not be chosen for research: %s" % (project, str(r)[:160]))


def _wait_past_research_letter(t, ticks, project):
    """wait_ticks, through the letter the game opens when a researcher finishes `project` at the bench: a
    Dialog_NodeTree that pauses the game until the player presses OK (ResearchManager.FinishProject with its completion
    dialog). The clock stood still at the finish of the smelter's first project and the run was cancelled (rehearsal
    2026-12-12). When the clock stops with the project finished, the letter is closed (the player's OK) and the wait
    goes on; a stop with the project unfinished stays the run's UNMEASURED."""
    try:
        return t.wait_ticks(ticks)
    except ExpectationFailed as exc:
        if "clock stopped" not in str(exc) or not _researched(t, project):
            raise
        r = t.bridge_call("jawa/window_list_close", action="close", typeName="Dialog_NodeTree", closeAll=True) or {}
        if not r.get("success"):
            raise ExpectationFailed("UNMEASURED: %s finished and its letter could not be closed: %s" % (project, str(r)[:160]))
        t._record("closed the research-finished letter of %s (the player's OK)" % project, r)
        return None


def _study_stage(t, sid):
    """The start of the two first-study scenes: a wrecked smelter at home, a wrecked autoloom whose study is never turned on (the
    control), a second wrecked smelter, a bench, a researcher and a colonist who cannot research; nothing studied or finished."""
    x, z = t.anchor
    st = {}
    t._wm_ms = ms = _start(t, sid)
    sm = _line(t, ms, "smelter")
    st["w"] = _staged_wreck(t, "smelter", x - 8, z)
    st["ctl"] = _staged_wreck(t, "autoloom", x + 8, z)
    st["w2"] = _staged_wreck(t, "smelter", x - 8, z + 12)
    _powered_bench(t, x, z + 6)
    st["r"], st["nr"] = _colonist(t, x, z - 4, research=True), _colonist(t, x + 2, z - 4, research=False)
    p = [pp for s_, pp in _projects(t, "smelter") if s_ == "1"]
    pc = [pp for s_, pp in _projects(t, "autoloom") if s_ == "1"]
    if not p or not pc:
        raise ExpectationFailed("start: no first project for the smelter or the autoloom")
    st["p"], st["pc"] = p[0], pc[0]
    rec = _study(t, sm["wrecked"])
    if _researched(t, st["p"]) or rec.get("status") not in ("no_record", "partial") or (rec.get("timesDone") or 0):
        raise ExpectationFailed("start: project finished or a study recorded: %s" % str(rec)[:200])
    return st


def _study_flow(t, st, second_needs_no_study=True):
    """The action, expect and control of the first-study scenes."""
    with t.component("project_locked_names_the_wreck"):
        if _live(t):
            r = _research_row(t, st["p"])
            if r.get("analyzedThingsRequirementsMet") is not False:
                raise ExpectationFailed("the first project is not locked by the study: %s" % str(r)[:200])
    with t.component("researcher_studies_by_himself"):
        if _live(t):
            study = [g for g in _gizmos(t, st["w"]) if "study" in g[0].lower()]
            if not study:
                raise ExpectationFailed("the wreck shows no study toggle")
            t.bridge_call("rimworld/execute_gizmo", gizmoId=study[0][3])
            jobs, steps, nr_jobs, rec = [], [], [], {}
            for _ in range(STUDY_DAYS * 4):
                t.wait_ticks(15000)
                jobs.append(_job(t, st["r"])[:60])
                nr_jobs.append(_job(t, st["nr"])[:60])
                rec = _study(t, _line(t, t._wm_ms, "smelter")["wrecked"])
                steps.append(rec.get("timesDone"))
                if rec.get("status") == "complete":
                    break
            t._current.detail = "study steps %s" % steps
            if rec.get("status") != "complete":
                raise ExpectationFailed("the study did not complete in %d days: steps %s, jobs %s" % (STUDY_DAYS, steps, jobs[-6:]))
            if any("Study" in j or "Analy" in j for j in nr_jobs):
                raise ExpectationFailed("the colonist who cannot research studied: %s" % nr_jobs)
            if len([s_ for s_ in steps if s_]) < 2 or sorted(s_ or 0 for s_ in steps) != [s_ or 0 for s_ in steps]:
                raise ExpectationFailed("the study did not rise over days: %s" % steps)
    with t.component("project_opens_and_is_finished_at_bench"):
        if _live(t):
            r = _research_row(t, st["p"])
            if not r.get("analyzedThingsRequirementsMet"):
                raise ExpectationFailed("study complete but the project is still locked: %s" % str(r)[:200])
            _choose_project(t, st["p"])
            jobs, prog = [], []
            for _ in range(BENCH_DAYS_MAX * 4):
                _wait_past_research_letter(t, 15000, st["p"])
                jobs.append(_job(t, st["r"])[:60])
                row = (_research_row(t, st["p"]).get("result") or {})
                if row.get("isFinished"):
                    break
                prog.append(row.get("progress"))
                if len(prog) > BENCH_STILL * 4 and prog[-1] == prog[-1 - BENCH_STILL * 4]:
                    break                         # no research done at the bench for BENCH_STILL days
            if not _researched(t, st["p"]):
                raise ExpectationFailed("the researcher did not finish the first project at the bench: progress each quarter day "
                                        "%s of cost %s; the researcher's last jobs %s" % (
                                            prog[-12:], (_research_row(t, st["p"]).get("result") or {}).get("cost"),
                                            sorted(set(jobs[-12:]))))
            if second_needs_no_study:
                present, ok, reason, _ = _repair_order(t, st["w2"])
                if any("study" in g[0].lower() and not g[1] for g in _gizmos(t, st["w2"])) and not ok:
                    raise ExpectationFailed("a second wrecked smelter still asks for study: %s" % reason)
    with t.component("control_study_never_on"):
        if _live(t):
            if _researched(t, st["pc"]) or _research_row(t, st["pc"]).get("analyzedThingsRequirementsMet"):
                raise ExpectationFailed("the autoloom's first project opened with study never turned on (time or bench work alone)")


@suite.chain("scene_study_opens_first_project")
def scene_study_opens_first_project(t):
    """sc_study_opens_first_project (study_opens_research): with study turned on once, a researcher studies the wrecked smelter by
    himself over days, the colonist who cannot research never does, the study's progress rises on the wreck, the first project
    opens and is finished at the bench, and a second wreck needs no study. Control: study never turned on (the autoloom), a
    researcher at the bench for the same days: that project stays locked."""
    st = {}
    with t.component("start_study_opens_first_project"):
        if _live(t):
            st.update(_study_stage(t, "sc_study_opens_first_project"))
            kits = [r for r in (t.bridge_call("jawa/list_things", rect=_site(t, 120), limit=3000) or {}).get("things") or []
                    if re.search(r"FieldResearch|ResearchKit", str(r.get("def") or r.get("defName")))]
            if kits:
                raise ExpectationFailed("start: Research Reinvented's field kit lies on the map: %s" % kits[:3])
            START_MARK(t, "sc_study_opens_first_project")
    _study_flow(t, st)


@suite.chain("scene_second_study")
def scene_second_study(t):
    """sc_second_study (study_opens_research): the second project of the power cell is locked until the Kludged cell is studied,
    and the study's progress survives a save and reload. Control: a wrecked cell beside it, study never on for the Kludged one,
    the same days at the bench: the second project stays locked."""
    st = {}
    x, z = t.anchor
    with t.component("start_second_study"):
        if _live(t):
            t._wm_ms = ms = _start(t, "sc_second_study")
            pc = _line(t, ms, "powercell")
            pr = dict(_projects(t, "powercell"))
            if not pr.get("1") or not pr.get("2"):
                raise ExpectationFailed("start: the power cell has not two projects: %s" % pr)
            st["p1"], st["p2"] = pr["1"], pr["2"]
            # "Its first project finished by play in the starting save": research is never in a bay of the quiet range
            # (each read's start resets it), so the start finishes it, as _finish_first does for every other scene.
            _finish_first(t, "powercell", "1")
            if not _researched(t, st["p1"]) or _researched(t, st["p2"]):
                raise ExpectationFailed("start: want the first project finished and the second not: %s finished %s, %s "
                                        "finished %s" % (st["p1"], _researched(t, st["p1"]), st["p2"], _researched(t, st["p2"])))
            st["k"] = _build(t, pc["kludged"], x - 4, z)
            st["w"] = _build(t, pc["wrecked"], x + 4, z)
            _powered_bench(t, x, z + 6)
            st["r"] = _colonist(t, x, z - 4, research=True)
            if _research_row(t, st["p2"]).get("analyzedThingsRequirementsMet") is not False:
                raise ExpectationFailed("start: the second project is not locked by study")
            START_MARK(t, "sc_second_study")
    with t.component("control_no_study_keeps_second_locked"):
        if _live(t):
            _wait_days(t, 2)
            if _research_row(t, st["p2"]).get("analyzedThingsRequirementsMet") is not False:
                raise ExpectationFailed("the second project opened with no study of the Kludged cell (first study, wreck, time or bench)")
    with t.component("study_survives_reload"):
        if _live(t):
            study = [g for g in _gizmos(t, st["k"]) if "study" in g[0].lower()]
            if not study:
                raise ExpectationFailed("the Kludged cell shows no study toggle")
            t.bridge_call("rimworld/execute_gizmo", gizmoId=study[0][3])
            kdef = _line(t, t._wm_ms, "powercell")["kludged"]
            before = None
            for _ in range(STUDY_DAYS * 4):
                t.wait_ticks(15000)
                before = _study(t, kdef)
                if (before.get("timesDone") or 0) > 0:
                    break
            if not (before or {}).get("timesDone"):
                raise ExpectationFailed("the Kludged cell's study never started: %s" % str(before)[:200])
            name = "wm_second_study_mid"
            t.bridge_call("rimworld/save_game", saveName=name)
            t.bridge_call("rimworld/load_game_ready", saveName=name, timeoutMs=240000)
            after = _study(t, kdef)
            if after.get("timesDone") != before.get("timesDone"):
                raise ExpectationFailed("study progress %s before the reload, %s after" % (before.get("timesDone"), after.get("timesDone")))
    with t.component("second_project_opens_after_study"):
        if _live(t):
            kdef = _line(t, t._wm_ms, "powercell")["kludged"]
            for _ in range(STUDY_DAYS * 4):
                t.wait_ticks(15000)
                if _study(t, kdef).get("status") == "complete":
                    break
            if not _research_row(t, st["p2"]).get("analyzedThingsRequirementsMet"):
                raise ExpectationFailed("the Kludged cell's study did not open the second project")


def _order_floor(t, terrain, x, z, w, h):
    """The player's order to lay `terrain` on the w x h cells at (x, z), for colonists to build: one real blueprint per cell
    (jawa/blueprint_place, GenConstruct.PlaceBlueprintForBuild, the call the architect's floor designator makes). Returns the
    refused cells [(x, z, the engine's reason)]. rimworld/apply_architect_designator takes a menu path, not a defName: given
    the defName it answered "Could not find architect designator" and ordered nothing (sc_repair_needs_ground, rehearsal
    2026-12-12)."""
    refused = []
    for i in range(w):
        for j in range(h):
            r = t.bridge_call("jawa/blueprint_place", x=x + i, z=z + j, **{"def": terrain}) or {}
            if _live(t) and r.get("success") is not True:
                refused.append((x + i, z + j, str(r.get("message") or r)[:120]))
    return refused


def _ground_wreck(t, key, x, z, terrain=FACTORY_FLOOR, rot="south"):
    """A wreck placed on a 7 x 7 patch of TERRAIN, the patch read back. The floor is laid again after the build: build_batch
    clears natural rock that stands in the way, and the game then leaves rough-hewn stone under those cells (seen live on a fresh
    map, 2026-11-27: the first scene's wreck stood on Limestone_RoughHewn and its repair order was rightly unavailable)."""
    _floor(t, terrain, x - 3, z - 3, 7, 7)
    wid = _build(t, _line(t, t._wm_ms, key)["wrecked"], x, z, rot=rot)
    _floor(t, terrain, x - 3, z - 3, 7, 7)
    if _live(t):
        got = (t.bridge_call("jawa/get_terrain_batch", rects="%d,%d,7,7" % (x - 3, z - 3)) or {}).get("distinctTerrains")
        if got != [terrain]:
            raise ExpectationFailed("staging: the ground under the %s wreck at (%d,%d) reads %s, not %s alone" % (key, x, z, got, terrain))
    return wid


@suite.chain("scene_repair_on_machine")
def scene_repair_on_machine(t):
    """sc_repair_on_machine (repair_on_the_machine): the repair is ordered on the wreck, a colonist hauls and works there, the
    wreck stands at its cell at every read, a Kludged smelter facing east stands there at the end, the repair goes on after a
    reload, and the level-changed signal fired once with Wrecked and Kludged. Control: a second wreck with no order stays
    Wrecked; the wrecked autoloom whose project is not finished shows the order unavailable, naming the research."""
    st = {}
    x, z = t.anchor
    with t.component("start_repair_on_machine"):
        if _live(t):
            t._wm_ms = ms = _start(t, "sc_repair_on_machine")
            _finish_first(t, "smelter")
            st["w"] = _ground_wreck(t, "smelter", x - 8, z, rot="east")
            st["w2"] = _ground_wreck(t, "smelter", x, z)
            st["loom"] = _ground_wreck(t, "autoloom", x + 9, z)
            _items(t, "Steel", x - 8, z - 8, 400)
            _items(t, "ComponentIndustrial", x - 6, z - 8, 20)
            st["pid"] = _colonist(t, x, z - 6)
            st["sig0"] = len([s for s in _proof(t, "SignalLog") if s["_verb"] == "SIGNAL"])
            if _level(t, st["w"]) != "Wrecked" or not any(s == "1" and _researched(t, p) for s, p in _projects(t, "smelter")):
                raise ExpectationFailed("start: the first wreck is not Wrecked or its first project is not finished")
            if any(_researched(t, p) for s, p in _projects(t, "autoloom")):
                raise ExpectationFailed("start: the autoloom's project is finished; the foil needs it locked")
            if st["sig0"]:
                raise ExpectationFailed("start: %d level signals already logged" % st["sig0"])
            START_MARK(t, "sc_repair_on_machine")
    with t.component("order_given_on_the_machine"):
        if _live(t):
            smelter = _line(t, t._wm_ms, "smelter")
            if any(_menu_visible(t, d) for d in _levels_of(smelter) if d):
                raise ExpectationFailed("a level of the smelter is in the build menu: the order is not only on the machine")
            _give_repair(t, st["w"])
    with t.component("wreck_stands_while_repaired_and_after_reload"):
        if _live(t):
            # Two clock runs where there were 32 stops of 2,500 ticks: to the tick the repair turns to work (phase Working, 2,
            # RM_WreckedMachinesRepair), a save and a reload there, then to the tick the wreck is swapped for its next level.
            # The game records whether the wreck stands (spawned) on every tick that it changes: a wreck taken off its cell
            # while it is repaired reads False before the swap.
            w, reads, saved, left = st["w"], [], False, 80000
            stands = {"stands": {"p": "thing.spawned", "thing": str(w)}}

            def here_read(i):
                here = (t.bridge_call("jawa/list_things", rect="%d,%d,3,3" % (x - 9, z - 1), limit=10) or {}).get("things") or []
                lvl = _level(t, w)
                reads.append(lvl)
                if lvl not in ("Wrecked", "Kludged") or not here:
                    raise ExpectationFailed("read %d: the machine is not at its cell (level %r, things %d)" % (i, lvl, len(here)))
                return lvl

            # advance-for: the repair's first work, ended on its tick
            out = _until(t, left, _any(_field(w, "comp<CompWreckedMachine>.rec.phase", "==", 2), _gone(w)), probes=stands)
            left -= int(out["executed"] or 0)
            off = [r for r in out["track"] if r.get("v") in (False, "false", "False")]
            if off:
                raise ExpectationFailed("the wreck left its cell while it was repaired: %s" % off[:3])
            if here_read(0) == "Wrecked" and (_proof(t, "Repair", w) or [{}])[0].get("_word") == "working":
                t.bridge_call("rimworld/save_game", saveName="wm_repair_mid")
                t.bridge_call("rimworld/load_game_ready", saveName="wm_repair_mid", timeoutMs=240000)
                saved = True
                here_read(1)
                # advance-for: the rest of the repair, ended on the tick of the level change
                out = _until(t, max(left, 1), _gone(w), probes=stands)
                # the swap destroys this thing, so it reads not spawned on the run's last tick: only an earlier False is a fault
                end = max([int(r.get("tick") or 0) for r in out["track"]] or [0])
                off = [r for r in out["track"] if r.get("v") in (False, "false", "False")
                       and (int(r.get("tick") or 0) < end or not out["hit"])]
                if off:
                    raise ExpectationFailed("the wreck left its cell while it was repaired: %s" % off[:3])
                here_read(2)
            if reads[-1] != "Kludged" or not saved:
                raise ExpectationFailed("the repair did not end Kludged after a reload mid-work: levels %s, reloaded %s" % (reads, saved))
    with t.component("kludged_faces_east_signal_once"):
        if _live(t):
            # the Kludged smelter itself, by its def: the first thing of the rect was a Medicine stack of the quicktest's start
            # lying there on a fresh map (visit 1, 2026-12-13, run 154311Z), read as the machine
            kdef = _line(t, t._wm_ms, "smelter")["kludged"]
            row = next((r_ for r_ in (t.bridge_call("jawa/list_things", rect="%d,%d,3,3" % (x - 9, z - 1), limit=50) or {})
                        .get("things") or [] if str(r_.get("def") or r_.get("defName")) == kdef), {})
            sigs = [s for s in _proof(t, "SignalLog") if s["_verb"] == "SIGNAL"]
            if not row:
                raise ExpectationFailed("no Kludged smelter (%s) at the cell %d,%d" % (kdef, x - 8, z))
            if str(row.get("rot") or row.get("rotation")) not in ("1", "east", "East"):
                raise ExpectationFailed("the Kludged smelter does not face east: %r" % row)
            if len(sigs) != 1 or sigs[0].get("from") != "Wrecked" or sigs[0].get("to") != "Kludged":
                raise ExpectationFailed("level signals: %r, want one Wrecked->Kludged" % sigs)
    with t.component("control_no_order_and_locked_order"):
        if _live(t):
            if _level(t, st["w2"]) != "Wrecked":
                raise ExpectationFailed("the second wreck, never ordered, is %r" % _level(t, st["w2"]))
            present, ok, reason, _ = _repair_order(t, st["loom"])
            if not present or ok or "research" not in reason.lower():
                raise ExpectationFailed("the autoloom's order: present %s, available %s, reason %r (want unavailable, naming research)"
                                        % (present, ok, reason))


@suite.chain("scene_repair_cancelled")
def scene_repair_cancelled(t):
    """sc_repair_cancelled (repair_on_the_machine): three repairs cancelled before delivery, after part of it and during the work
    each leave the wreck at its cell at Wrecked, every material back on the map, and a new order accepted. Control: a fourth
    repair not cancelled ends Kludged and uses its materials."""
    st = {}
    x, z = t.anchor
    with t.component("start_repair_cancelled"):
        if _live(t):
            t._wm_ms = _start(t, "sc_repair_cancelled")
            _finish_first(t, "smelter")
            st["w"] = [_ground_wreck(t, "smelter", x - 15 + 10 * i, z) for i in range(4)]
            _items(t, "Steel", x, z - 9, 800)
            _items(t, "ComponentIndustrial", x + 2, z - 9, 40)
            _colonist(t, x, z - 6)
            st["mat0"] = (_count(t, "Steel"), _count(t, "ComponentIndustrial"))
            if any(_level(t, w) != "Wrecked" for w in st["w"]):
                raise ExpectationFailed("start: not every wreck is Wrecked")
            START_MARK(t, "sc_repair_cancelled")

    def cancel(wid):
        g = [g for g in _gizmos(t, wid) if "cancel" in g[0].lower()]
        if not g:
            raise ExpectationFailed("no cancel order on %s under repair" % wid)
        t.bridge_call("rimworld/execute_gizmo", gizmoId=g[0][3])

    with t.component("cancel_never_loses_the_machine"):
        if _live(t):
            for w in st["w"]:
                _give_repair(t, w)
            cancel(st["w"][0])
            _cancel_at_stages(t, (("delivered", st["w"][1]), ("working", st["w"][2])), cancel)
            t.wait_ticks(500)
            lv = [_level(t, w) for w in st["w"][:3]]
            # A stack in a colonist's hands, on its way to the fourth repair, is on no cell, and list_things does not see
            # it (75 steel unaccounted on the quiet range, 2026-12-12): ending the colonists' jobs drops it before the count.
            for p in (t.bridge_call("jawa/list_pawns", rect=_site(t), limit=50) or {}).get("pawns") or []:
                if isinstance(p, dict) and p.get("id") and not p.get("dead"):
                    t.bridge_call("jawa/stop_job", pawnId=p["id"], mode="stopall")
            mat = (_count(t, "Steel"), _count(t, "ComponentIndustrial"))
            if lv != ["Wrecked"] * 3:
                raise ExpectationFailed("after the cancels the levels are %s" % lv)
            # the fourth repair is under way and holds its delivered share, or it has finished and used its cost: compare what
            # is on the map plus that share, or plus that cost. Watched for up to 60000 ticks, the fourth repair finished
            # before the count and the steel read 120 short with nothing held: the Kludged smelter's cost (ArchSmall
            # rehearsal 2026-12-14).
            held = (_proof(t, "Repair", st["w"][3]) or [{}])[0].get("delivered", "")
            used = ""
            if _level(t, st["w"][3]) == "Kludged":
                used, _ = _costs_read(t)
                if used is None:
                    raise ExpectationFailed("UNMEASURED: the fourth repair finished and its cost could not be read")
            t._current.detail = "materials at start %s, after cancels %s, fourth holds %r, fourth used %r" % (st["mat0"], mat, held, used)
            steel = lambda text: sum(int(n) for d, n in re.findall(r"(Steel):(\d+)", text or ""))
            if mat[0] + steel(held) + steel(used) != st["mat0"][0]:
                raise ExpectationFailed("steel at start %d, after the cancels %d (+%s held by the uncancelled repair, +%s used by it)"
                                        % (st["mat0"][0], mat[0], held, used))
            _give_repair(t, st["w"][0])
    with t.component("control_uncancelled_becomes_kludged"):
        if _live(t):
            lvl = _wait_level(t, st["w"][3], "Kludged", 3)
            if lvl != "Kludged":
                raise ExpectationFailed("the fourth, uncancelled repair ended %r: no repair could complete in this scene" % lvl)


REPAIR_PHASE = {"ordered": 1, "working": 2}     # RM_WreckedMachinesRepair.Ordered, .Working
REPAIR_PATH = "comp<CompWreckedMachine>.rec."


def _stage_reached(want, wid):
    """The game's condition that a repair stands at `want`: 'delivered' (part of its materials in: the first material's
    count above 0) or a phase word. A machine swapped for its next level reads true too (gone_ok): the run ends and the
    read after it names the stage that was missed."""
    if want == "delivered":
        return _field(wid, REPAIR_PATH + "delivered[0]", ">", 0)
    return _field(wid, REPAIR_PATH + "phase", "==", REPAIR_PHASE[want])


def _cancel_at_stages(t, stages, cancel, ticks=60000):  # advance-for: the most a repair may take to reach its stage; ended on it
    """Cancel each repair of `stages` ([(want, wid)]: want 'delivered', part of its materials in, or a phase word such as
    'working') at its stage, watching every one at once. Watched one after the other, the second repair could reach its
    stage while the first was still awaited, and finish: it then read 'REPAIR none' and the run read UNMEASURED (ArchBig
    rehearsal 2026-12-13). A cancel at the wrong stage would pass for the stage the row names, so a stage never seen raises
    UNMEASURED with each such wreck's last repair line and its level. One clock run ends on the tick the first watched
    repair reaches its stage (before 2026-12-15: up to 240 stops of 250 ticks, each a pause and a read of each repair)."""
    left, last, played = list(stages), {}, 0
    while left and played < ticks:
        # advance-for: the first watched repair's stage, ended on its tick
        out = _until(t, ticks - played, _any(*[_stage_reached(want, wid) for want, wid in left]))
        if out is None:
            return
        played += int(out["executed"] or 0)
        before = len(left)
        for want, wid in list(left):
            rec = (_proof(t, "Repair", wid) or [{}])[0]
            last[wid] = rec
            if (want == "delivered" and rec.get("delivered")) or rec.get("_word") == want:
                cancel(wid)
                left.remove((want, wid))
        if not out["hit"] or len(left) == before:     # a hit that matched no stage is a machine swapped past it
            break
    if not left:
        return
    reads, step = 1, ticks
    raise ExpectationFailed("UNMEASURED: %s" % "; ".join(
        "the repair of %s never reached %r in %d reads of %d ticks: last %s, level %s" % (
            wid, want, reads, step, last.get(wid), _level(t, wid)) for want, wid in left))


def _inspect(t, tid):
    """One thing's inspect text, its lines joined by " / "."""
    r = t.bridge_call("jawa/inspect_string", thingIds=tid) or {}
    rows = r.get("things") or r.get("results") or []
    return " / ".join((rows[0].get("inspect") or []) if rows else [])


def _proc_names(t, tid):
    """The processes a machine offers in its tab (jawa/processor_fill `available`, on a reply or on a refusal), not the bills
    already added; [] for a machine with no PipeSystem processor (a wreck), with the reply beside it."""
    r = t.bridge_call("jawa/processor_fill", thing=tid, dryRun=True) or {}
    return r.get("available") or (r.get("details") or {}).get("available") or [], r


@suite.chain("scene_levels_do_their_work")
def scene_levels_do_their_work(t):
    """sc_levels_do_their_work (levels_of_function): Wrecked offers nothing and draws no power; Kludged offers a part of the
    smelter's jobs that is not empty; Refurbished offers every job of the Original and is slower; for the drill, Kludged is slower
    than Refurbished, slower than the Original. Control: the Refurbished machine's second run takes the same time, and the
    Original's def is unchanged."""
    st = {}
    x, z = t.anchor
    with t.component("start_levels_do_their_work"):
        if _live(t):
            t._wm_ms = ms = _start(t, "sc_levels_do_their_work")
            _floor(t, FACTORY_FLOOR, x - 22, z - 14, 44, 28)
            st["ids"] = {}
            for row, key in enumerate(("smelter", "drill")):
                m = _line(t, ms, key)
                for col, lvl in enumerate(("wrecked", "kludged", "refurbished", "original")):
                    d = m.get(lvl) if lvl != "original" else (m.get("original") or ORIGINAL[key])
                    st["ids"][(key, lvl)] = _build(t, d, x - 18 + col * 10, z - 8 + row * 12)
                    if lvl != "wrecked":
                        # a factory process puts its product only into a factory hopper on the machine's interaction cell
                        # (spawnOnInteractionCell, onlyGrabAndOutputToFactoryHoppers; south-facing: offset (0,-2) turns to
                        # z+2), and a new hopper's filter allows nothing; without it a finished run holds at 100% (read live
                        # 2026-11-27: "Output factory hopper absent or not accepting item due to storage configuration")
                        st.setdefault("hop", {})[(key, lvl)] = (x - 18 + col * 10, z - 8 + row * 12 + 2)
                        _build(t, HOPPER, *st["hop"][(key, lvl)])
            # one powered net for all eight: a conduit line between the rows (each machine is 5 cells from it) and four
            # of the base game's cells; one cell (~1000 W) left the six working machines (300-360 W each) unpowered and
            # unconnected, read live 2026-11-27 (jawa/power_net connected false)
            t.bridge_call("jawa/build_batch", faction="player",
                          ops=";".join("%s:%d,%d" % (CONDUIT, cx, z - 2) for cx in range(x - 20, x + 24)))
            for cx, cz in ((x + 20, z), (x + 21, z - 1), (x + 22, z - 1), (x + 23, z - 1)):
                _build(t, "VanometricPowerCell", cx, cz)
            st["origdef"], _ = _def_field(t, "ThingDef/" + ORIGINAL["smelter"], "comps")
            for k, tid in st["ids"].items():
                if k[1] != "wrecked":
                    pn = t.bridge_call("jawa/power_net", thing=tid) or {}
                    net = pn.get("net") or {}
                    if not (pn.get("connected") and net.get("hasPowerSource") and (net.get("currentEnergyGainRate") or 0) > 0):
                        raise ExpectationFailed("start: %s is not on a powered net: %s" % (k, str(pn)[:200]))
                    if "broken down" in _inspect(t, tid).lower():
                        raise ExpectationFailed("start: %s is broken down: %s" % (k, _inspect(t, tid)[:160]))
            START_MARK(t, "sc_levels_do_their_work")
    with t.component("wrecked_offers_nothing_draws_nothing"):
        if _live(t):
            for key in ("smelter", "drill"):
                procs, raw = _proc_names(t, st["ids"][(key, "wrecked")])
                pn = t.bridge_call("jawa/power_net", thing=st["ids"][(key, "wrecked")]) or {}
                if procs or pn.get("isPowerTrader"):
                    raise ExpectationFailed("the Wrecked %s offers %s or takes power (%s)" % (key, procs, str(pn)[:80]))
    with t.component("kludged_part_refurbished_whole"):
        if _live(t):
            k, _ = _proc_names(t, st["ids"][("smelter", "kludged")])
            r, _ = _proc_names(t, st["ids"][("smelter", "refurbished")])
            o, _ = _proc_names(t, st["ids"][("smelter", "original")])
            st["procs"] = (k, r, o)
            if not k or not set(k) < set(o) or set(r) != set(o):
                raise ExpectationFailed("processes: Kludged %s, Refurbished %s, Original %s" % (k, r, o))

    def run_ticks(runs):
        """Make one product on each machine of `runs` {(key, lvl): process} at once, and return {(key, lvl): ticks}: the ticks
        until the product lies in the machine's hopper, to the 250-tick read step (None for a run that did not finish). The end
        is read on the product itself, not on the inputs: the drill's process has no inputs to watch. The ceiling is 400 reads
        (100000 ticks): the Kludged drill at the shipped kludgedRatio 0.2 needs about 70000 ticks (read live 2026-11-27, 86% at
        60000), and all the machines run together so the scene pays one ceiling, not five."""
        cells, done, prods = {}, {}, {}
        for k, proc in runs.items():
            res, _ = _def_field(t, "PipeSystem.ProcessDef/" + proc, "results")
            prod = prods[k] = ((res or [{}])[0] or {}).get("thing")
            if not prod:
                raise ExpectationFailed("the product of %s could not be read: %s" % (proc, str(res)[:120]))
            hx, hz = st["hop"][k]
            cells[k] = "%d,%d,1,1" % (hx, hz)
            hop = (t.bridge_call("jawa/list_things", defName=HOPPER, rect=cells[k]) or {}).get("things") or []
            ss = t.bridge_call("jawa/storage_settings", target=hop[0]["id"], allow=prod) if hop else {}
            if not (ss or {}).get("success"):
                raise ExpectationFailed("the hopper of %s could not be set to take %s: %s" % (k, prod, str(ss)[:160]))
            # runs=1: a process that made its count of 1 stays in the machine's list and does not run again when refilled
            # (the control's second run stood still, live 2026-11-27); the tool sets its target to made + 1 and reads it back
            f = t.bridge_call("jawa/processor_fill", thing=st["ids"][k], process=proc, add=True, runs=1) or {}
            if not f.get("allFull"):
                raise ExpectationFailed("the inputs of %s could not be placed in %s: %s" % (proc, k, str(f)[:200]))
            if f.get("willRun") is not True:
                raise ExpectationFailed("the process %s on %s is not set to run: made %s of %s, repeat mode %s, willRun %s, %s"
                                        % (proc, k, f.get("made"), f.get("target"), f.get("repeatMode"), f.get("willRun"), f.get("runsSkip")))
        base = {k: _count(t, prods[k], cells[k]) for k in runs}
        for i in range(400):              # the clock is counted by the scene's own waits, 250 ticks a read
            t.wait_ticks(250)
            for k in runs:
                if k not in done and _count(t, prods[k], cells[k]) > base[k]:
                    done[k] = (i + 1) * 250
            if len(done) == len(runs):
                break
        left = {"%s %s" % k: _inspect(t, st["ids"][k])[-160:] for k in runs if k not in done}
        if left:
            st.setdefault("left", {}).update(left)
        return {k: done.get(k) for k in runs}

    with t.component("slower_by_level"):
        if _live(t):
            k, r, o = st["procs"]
            shared = [p for p in k if p in o]
            if not shared:
                raise ExpectationFailed("no product the Kludged smelter and the Original share")
            p = shared[0]
            st["p"] = p
            dk, _ = _proc_names(t, st["ids"][("drill", "kludged")])
            dp = dk[0] if dk else None
            runs = {("smelter", lvl): p for lvl in ("refurbished", "original")}
            runs.update({("drill", lvl): dp for lvl in ("kludged", "refurbished", "original")} if dp else {})
            got = run_ticks(runs)
            times = {k[1]: v for k, v in got.items() if k[0] == "smelter"}
            dtimes = {k[1]: v for k, v in got.items() if k[0] == "drill"}
            st["times"] = times
            t._current.detail = "smelter %s %s; drill %s %s" % (p, times, dp, dtimes)
            if None in list(times.values()) + list(dtimes.values()) or not dtimes:
                raise ExpectationFailed("a run did not finish: smelter %s, drill %s; unfinished read %s"
                                        % (times, dtimes, st.get("left")))
            if not times["refurbished"] > times["original"] or not dtimes["kludged"] > dtimes["refurbished"] > dtimes["original"]:
                raise ExpectationFailed("the levels are not slower in order: smelter %s, drill %s" % (times, dtimes))
    with t.component("control_second_run_same_original_unchanged"):
        if _live(t):
            first = st["times"]["refurbished"]
            again = run_ticks({("smelter", "refurbished"): st["p"]})[("smelter", "refurbished")] if first else None
            if again is None or first is None or abs(again - first) > 250:     # "the same time", to the one read step
                raise ExpectationFailed("the Refurbished smelter's two runs: %s and %s ticks; unfinished read %s"
                                        % (first, again, st.get("left")))
            now, _ = _def_field(t, "ThingDef/" + ORIGINAL["smelter"], "comps")
            if str(now) != str(st["origdef"]):
                raise ExpectationFailed("the Original smelter's def changed during the scene")


def _level_reading(t, key, tid):
    """The applied work of one machine: a power cell's output per tick, else its applied work speed (the proof's Speed).
    A machine with no processor at all (the Wrecked smelter: comps CompMachineStudy and CompWreckedMachine only, MEASURED
    live 2026-11-27) can do no work, so it reads 0; the Speed proof answers 1 for any level that is not Kludged or Refurbished.
    A cell's output reaches its CompPowerPlant only on its next tick (MEASURED 2026-11-27: Kludged 0.00333 -> 0.000833 per
    tick five ticks after kludgedRatio 0.2 -> 0.05 and Apply, unchanged before), so the caller ticks before it reads."""
    if key == "powercell":
        pn = t.bridge_call("jawa/power_net", thing=tid) or {}
        return pn.get("energyOutputPerTick")
    f = t.bridge_call("jawa/processor_fill", thing=tid, dryRun=True) or {}
    comps = (f.get("details") or {}).get("comps")
    if isinstance(comps, list) and "CompAdvancedResourceProcessor" not in comps:
        return 0.0
    rows = _proof(t, "Speed", tid)
    return float(rows[0]["_word"]) if rows else None


@suite.chain("scene_levels_under_settings")
def scene_levels_under_settings(t):
    """sc_levels_under_settings (levels_of_function): at the lowest and the highest value of each level setting the order holds
    (Wrecked nothing, Kludged below Refurbished below the Original), and the Kludged and Refurbished readings move below and above
    their shipped readings. Control: the shipped readings read first and again after the settings are put back are equal."""
    st = {}
    x, z = t.anchor
    fields = ("kludgedRatio", "refurbishedRatio")
    with t.component("start_levels_under_settings"):
        if _live(t):
            t._wm_ms = ms = _start(t, "sc_levels_under_settings")
            _floor(t, FACTORY_FLOOR, x - 22, z - 14, 44, 28)
            st["ids"] = {}
            for row, key in enumerate(("smelter", "powercell")):
                m = _line(t, ms, key)
                for col, lvl in enumerate(("wrecked", "kludged", "refurbished", "original")):
                    d = m.get(lvl) if lvl != "original" else (m.get("original") or ORIGINAL[key])
                    st["ids"][(key, lvl)] = _build(t, d, x - 18 + col * 10, z - 8 + row * 12)
            t.wait_ticks(5)
            st["shipped"] = {k: _level_reading(t, k[0], v) for k, v in st["ids"].items()}
            st["old"] = {f: _setting(t, "get", f).get("value") for f in fields}
            START_MARK(t, "sc_levels_under_settings")

    def order_holds(read, key):
        w, k, r, o = (abs(read[(key, lvl)] or 0) for lvl in ("wrecked", "kludged", "refurbished", "original"))
        return w == 0 and k < r < o

    with t.component("order_holds_at_every_value"):
        if _live(t):
            bad = []
            # each setting's own lowest and highest value: its slider bounds (Source/WreckedMachinesMod.cs:246 and :250).
            # A value outside them is not one a player can set (0.01 on refurbishedRatio pulls Kludged down to equal it).
            bounds = {"kludgedRatio": ("0.05", "0.6"), "refurbishedRatio": ("0.3", "0.95")}
            try:
                for f in fields:
                    for v in bounds[f]:
                        _setting(t, "set", f, v)
                        _apply(t)
                        t.wait_ticks(5)
                        read = {k: _level_reading(t, k[0], tid) for k, tid in st["ids"].items()}
                        for key in ("smelter", "powercell"):
                            if not order_holds(read, key):
                                bad.append("%s=%s %s: %s" % (f, v, key, [read[(key, l)] for l in ("wrecked", "kludged", "refurbished", "original")]))
                        lvl = "kludged" if f == "kludgedRatio" else "refurbished"
                        for key in ("smelter", "powercell"):
                            a, s = abs(read[(key, lvl)] or 0), abs(st["shipped"][(key, lvl)] or 0)
                            if (v == bounds[f][0] and not a < s) or (v == bounds[f][1] and not a > s):
                                bad.append("%s=%s: %s %s reads %s against shipped %s" % (f, v, key, lvl, a, s))
                    _setting(t, "set", f, st["old"][f])
                for f, value in zip(fields, ("0.6", "0.3")):
                    if not _setting(t, "set", f, value).get("success"):
                        raise ExpectationFailed("could not set overlapping level ratios")
                if not _apply(t):
                    raise ExpectationFailed("could not apply overlapping level ratios")
                t.wait_ticks(5)
                read = {k: _level_reading(t, k[0], tid) for k, tid in st["ids"].items()}
                for key in ("smelter", "powercell"):
                    if not order_holds(read, key):
                        bad.append("overlapping ratios 0.6/0.3: %s reads %s" %
                                   (key, [read[(key, lvl)] for lvl in ("wrecked", "kludged", "refurbished", "original")]))
            finally:
                for f in fields:
                    _setting(t, "set", f, st["old"][f])
                _apply(t)
                t.wait_ticks(5)
            if bad:
                raise ExpectationFailed("; ".join(bad[:6]))
    with t.component("control_shipped_reads_equal_after_restore"):
        if _live(t):
            back = {k: _level_reading(t, k[0], v) for k, v in st["ids"].items()}
            diff = {str(k): (st["shipped"][k], back[k]) for k in back if back[k] != st["shipped"][k]}
            if diff:
                raise ExpectationFailed("settings put back, readings differ: %s" % diff)


@suite.chain("scene_forge_plasteel")
def scene_forge_plasteel(t):
    """sc_forge_plasteel (levels_of_function): with every project finished, the Kludged forge offers obsidian and no plasteel or
    gravlite; the Refurbished forge offers plasteel and gravlite and makes plasteel; the old forge projects and settings are gone.
    Control: the factory mod's own forge, with the forge's line off, offers plasteel as the factory mod has it.
    It replaces the old chain alloy_forge_gated, which left with the forge's gates (plan.md)."""
    st = {}
    x, z = t.anchor
    with t.component("start_forge_plasteel"):
        if _live(t):
            t._wm_ms = ms = _start(t, "sc_forge_plasteel")
            t.bridge_call("jawa/research_bulk", mode="finish_all")
            m = _line(t, ms, "alloyforge")
            _floor(t, FACTORY_FLOOR, x - 16, z - 6, 32, 12)
            st["ids"] = {lvl: _build(t, m[lvl], x - 12 + 9 * i, z) for i, lvl in enumerate(("wrecked", "kludged", "refurbished"))}
            _build(t, "VanometricPowerCell", x + 16, z)
            # powered (asserted): a lone cell beside the forges connected to nothing (read live 2026-11-27: "Not connected
            # to power", 550 W needed), so a conduit row 2 cells below the 5 x 5 forges and three more cells feed them
            t.bridge_call("jawa/build_batch", faction="player",
                          ops=";".join("%s:%d,%d" % (CONDUIT, cx, z - 4) for cx in range(x - 16, x + 20)))
            for cx in (x + 17, x + 18, x + 19):
                _build(t, "VanometricPowerCell", cx, z - 3)
            # plasteel comes out only into a factory hopper on the forge's interaction cell (VFEFactory_AlloyPlasteel:
            # spawnOnInteractionCell, onlyGrabAndOutputToFactoryHoppers; offset (0,-3) turns to z+3 facing south)
            st["hop"] = (x - 12 + 9 * 2, z + 3)
            _build(t, HOPPER, *st["hop"])
            for lvl in ("kludged", "refurbished"):
                pn = t.bridge_call("jawa/power_net", thing=st["ids"][lvl]) or {}
                net = pn.get("net") or {}
                if not (pn.get("connected") and net.get("hasPowerSource") and (net.get("currentEnergyGainRate") or 0) > 0):
                    raise ExpectationFailed("start: the %s forge is not on a powered net: %s" % (lvl, str(pn)[:200]))
            if not all(_researched(t, p) for p in FACTORY_RESEARCH):
                raise ExpectationFailed("start: not every project finished")
            START_MARK(t, "sc_forge_plasteel")
    with t.component("kludged_forge_no_plasteel"):
        if _live(t):
            k, _ = _proc_names(t, st["ids"]["kludged"])
            st["k"] = k
            if not any("Obsidian" in p for p in k) or any("Plasteel" in p or "Gravlite" in p for p in k):
                raise ExpectationFailed("Kludged forge processes: %s" % k)
    with t.component("refurbished_forge_makes_plasteel"):
        if _live(t):
            r, _ = _proc_names(t, st["ids"]["refurbished"])
            pl = [p for p in r if "Plasteel" in p]
            if not pl or not any("Gravlite" in p for p in r):
                raise ExpectationFailed("Refurbished forge processes: %s" % r)
            cell = "%d,%d,1,1" % st["hop"]
            hop = (t.bridge_call("jawa/list_things", defName=HOPPER, rect=cell) or {}).get("things") or []
            ss = t.bridge_call("jawa/storage_settings", target=hop[0]["id"], allow="Plasteel") if hop else {}
            if not (ss or {}).get("success"):
                raise ExpectationFailed("the forge's hopper could not be set to take plasteel: %s" % str(ss)[:160])
            before = _count(t, "Plasteel", cell)
            f = t.bridge_call("jawa/processor_fill", thing=st["ids"]["refurbished"], process=pl[0], add=True) or {}
            if not f.get("allFull"):
                raise ExpectationFailed("plasteel's inputs could not be placed: %s" % str(f)[:200])
            # 20000 ticks at refurbishedRatio 0.75 and "Not in factory: 50% work speed" is ~53000 ticks, inside a day (60000;
            # the smelter ran 5% over its own reckoning in sc_levels_do_their_work); read every 1000 ticks, stop on the first
            # advance-for: the first plasteel, ended on its tick (it was 60 stops of 1,000 ticks)
            _until(t, 60000, _appears("Plasteel", cell, before))
            if _count(t, "Plasteel", cell) <= before:
                raise ExpectationFailed("the Refurbished forge made no plasteel in a day: %s" % _inspect(t, st["ids"]["refurbished"])[-200:])
    # independent: pure read of the old forge project and setting names; reads no staging and no state an earlier row changes
    with t.component("old_forge_projects_and_settings_gone", independent=True):
        if _live(t):
            left = [p for p in OLD_FORGE_PROJECTS if (_research_row(t, p) or {}).get("success")]
            left += [s for s in OLD_FORGE_SETTINGS if _setting(t, "get", s).get("value") is not None]
            if left:
                raise ExpectationFailed("old forge names still in the game: %s" % left)
    with t.component("control_line_off_original_has_plasteel"):
        if _live(t):
            try:
                _set_line(t, "alloyforge", False)
                oid = _build(t, ORIGINAL["alloyforge"], x, z + 10)
                o, _ = _proc_names(t, oid)
                if not any("Plasteel" in p for p in o):
                    raise ExpectationFailed("the factory mod's own forge offers no plasteel (another cause): %s" % o)
            finally:
                _set_line(t, "alloyforge", True)


# --------------------------------------------------------------------------- showcase 3: relics in the house

def _net_rows(t, ids):
    """One row per id from jawa/get_power_nets_batch: netIndex (-1 unconnected), powerOn, energyOutputPerTick, ok."""
    if not ids:
        return []
    r = t.bridge_call("jawa/get_power_nets_batch", things=",".join(ids)) or {}
    rows = r.get("rows") or []
    if len(rows) != len(ids):
        raise ExpectationFailed("get_power_nets_batch answered %d rows for %d things: %s" % (len(rows), len(ids), str(r)[:200]))
    return rows


@suite.chain("scene_cell_and_emanator")
def scene_cell_and_emanator(t):
    """sc_cell_and_emanator (levels_of_function): the wrecked cell gives no power and its lamps are dark; the Kludged cell gives
    less than the Refurbished one and lights fewer of the same row of lamps; both give less than the base game's cell. No thought
    beside the wrecked emanator; Kludged weaker than Refurbished, both weaker than the base game's. Control: a fifth room with no
    emanator and a fifth net with lamps and no cell give no thought and no light."""
    st = {}
    x, z = t.anchor
    with t.component("start_cell_and_emanator"):
        if _live(t):
            t._wm_ms = ms = _start(t, "sc_cell_and_emanator")
            pc, em = _line(t, ms, "powercell"), _line(t, ms, "emanator")
            cells = [pc["wrecked"], pc["kludged"], pc["refurbished"], ORIGINAL["powercell"], None]
            ems = [em["wrecked"], em["kludged"], em["refurbished"], ORIGINAL["emanator"], None]
            st["cells"], st["lamps"], st["ems"], st["pawns"] = [], [], [], []
            for i, d in enumerate(cells):
                cx, cz = x - 30 + 13 * i, z - 12
                st["cells"].append(_build(t, d, cx, cz) if d else None)
                _many(t, [(CONDUIT, cx + 1 + k, cz) for k in range(LAMPS_PER_NET + 1)])
                _many(t, [(LAMP, cx + 1 + k, cz + 1) for k in range(LAMPS_PER_NET)])
                lamps = (t.bridge_call("jawa/list_things", defName=LAMP, rect="%d,%d,%d,1" % (cx + 1, cz + 1, LAMPS_PER_NET)) or {}).get("things") or []
                st["lamps"].append([l["id"] for l in lamps])
            # Rooms 20 apart: the soothe reaches 15 tiles through walls (ThoughtWorker_SalvagedEmanatorSoothe Radius,
            # InHorDistOf, no room test), so at 13 apart a pawn felt its neighbour's emanator. Every emanator draws power
            # (Power needed: 200-260 W, MEASURED 2026-11-27), so each room has its own base-game cell on a conduit row.
            for i, d in enumerate(ems):
                cx = x - 40 + 20 * i      # five rooms centred on the anchor: x - 44 .. x + 44, inside the run's sub-bay
                ring = [(WALL, wx, wz) for wx in range(cx - 4, cx + 5) for wz in (z + 2, z + 10)]
                ring += [(WALL, wx, wz) for wz in range(z + 3, z + 10) for wx in (cx - 4, cx + 4)]
                _many(t, ring)
                _many(t, [(CONDUIT, wx, z + 9) for wx in range(cx - 3, cx + 4)])
                _build(t, ORIGINAL["powercell"], cx - 3, z + 8)
                st["ems"].append(_build(t, d, cx, z + 6) if d else None)
                st["pawns"].append(_colonist(t, cx + 2, z + 4))
            live = [e for e in st["ems"][1:4] if e]
            off = [r_.get("query") for r_ in _net_rows(t, live) if not (r_.get("ok") and r_.get("connected"))]
            if len(live) != 3 or off:
                raise ExpectationFailed("start: emanators %s, not connected to power %s" % (st["ems"], off))
            # jawa/power_net answers no net id and no powerOn (powerOnBefore/After); the batch read answers both (netIndex,
            # powerOn), and it never forces PowerOn (JawaBenchBatchReadTools.cs get_power_nets_batch)
            # netIndex is numbered within one call, so the first lamp of every row goes in the same call
            firsts = [l[0] for l in st["lamps"] if l]
            idx = dict(zip(firsts, (r_.get("netIndex") for r_ in _net_rows(t, firsts))))
            nets = [idx.get(l[0]) if l else None for l in st["lamps"]]
            nets = [None if n is None or n < 0 else n for n in nets]
            if None in nets or len(set(nets)) != len(nets) or any(len(l) != LAMPS_PER_NET for l in st["lamps"]):
                raise ExpectationFailed("start: lamp rows %s, nets %s (want %d lamps on each of 5 nets apart)"
                                        % ([len(l) for l in st["lamps"]], nets, LAMPS_PER_NET))
            START_MARK(t, "sc_cell_and_emanator")
    with t.component("cells_light_in_order"):
        if _live(t):
            t.wait_ticks(500)
            out = [abs((t.bridge_call("jawa/power_net", thing=c) or {}).get("energyOutputPerTick") or 0) if c else 0 for c in st["cells"]]
            lit = [sum(1 for r in _net_rows(t, ls) if r.get("powerOn")) for ls in st["lamps"]]
            st["lit"] = lit
            t._current.detail = "output %s lamps lit %s of %d" % (out, lit, LAMPS_PER_NET)
            if out[0] or lit[0] or not out[1] < out[2] < out[3] or not lit[1] < lit[2] or lit[1] >= LAMPS_PER_NET:
                raise ExpectationFailed("cells: output %s, lamps lit %s of %d" % (out, lit, LAMPS_PER_NET))
    with t.component("emanators_calm_in_order"):
        if _live(t):
            _wait_days(t, 0.25)
            mood = []
            for p in st["pawns"]:
                th = t.bridge_call("jawa/pawn_thoughts", pawn=p) or {}
                mood.append(sum(float(x_.get("moodOffset") or 0) for x_ in th.get("thoughts") or []
                                if "Emanator" in str(x_.get("def")) or "Soothe" in str(x_.get("def"))))
            st["mood"] = mood
            t._current.detail = "emanator mood %s" % mood
            if mood[0] or not 0 < mood[1] < mood[2] < mood[3]:
                raise ExpectationFailed("emanator thoughts by level: %s" % mood)
    with t.component("control_empty_room_and_net"):
        if _live(t):
            if st["mood"][4] or st["lit"][4]:
                raise ExpectationFailed("no emanator gave a thought %s, or no cell lit %d lamps" % (st["mood"][4], st["lit"][4]))


@suite.chain("scene_component_gate")
def scene_component_gate(t):
    """sc_component_gate (last_repair_needs_component, repair_on_the_machine, only_by_repair): with no Ancient Component the
    Kludged smelter's last order is unavailable and names it; a delivered component comes back when the order is cancelled; given
    again, the smelter stays at its cell at every read with no frame or blueprint while a colonist works on it, ends Refurbished at
    the same cell and facing, and no component is left; the Refurbished smelter offers no further repair, with every project
    finished. Control: the power cell's order with a component in stock names the research, and the gizmo read that finds no
    order on the Refurbished smelter found one on the Kludged smelter."""
    st = {}
    x, z = t.anchor
    with t.component("start_component_gate"):
        if _live(t):
            t._wm_ms = ms = _start(t, "sc_component_gate")
            for s_ in ("1", "2"):
                _finish_first(t, "smelter", s_)
            _finish_first(t, "powercell", "1")
            _floor(t, FACTORY_FLOOR, x - 10, z - 4, 9, 9)
            st["k"] = _build(t, _line(t, ms, "smelter")["kludged"], x - 6, z, rot="east")
            st["cell"] = _build(t, _line(t, ms, "powercell")["kludged"], x + 8, z)
            _items(t, "Steel", x, z - 8, 600)
            _items(t, "ComponentIndustrial", x + 2, z - 8, 40)
            _items(t, "Plasteel", x + 4, z - 8, 200)
            st["pid"] = _colonist(t, x, z - 6)
            if _count(t, COMPONENT):
                raise ExpectationFailed("start: an Ancient Component is on the map")
            if _level(t, st["k"]) != "Kludged":
                raise ExpectationFailed("start: the smelter is not Kludged")
            START_MARK(t, "sc_component_gate")
    with t.component("no_component_order_names_it"):
        if _live(t):
            present, ok, reason, _ = _repair_order(t, st["k"])
            st["kludged_order_seen"] = present
            if not present or ok or "component" not in reason.lower():
                raise ExpectationFailed("with no component: present %s, available %s, reason %r" % (present, ok, reason))
    with t.component("delivered_component_comes_back_on_cancel"):
        if _live(t):
            _items(t, COMPONENT, x + 6, z - 8, 1)
            # the control's read, taken here: a component is in stock and the cell's second project is not finished. Read at the
            # end of the scene it could never name the research: the last row finishes every project and the component is used.
            st["cell_order"] = _repair_order(t, st["cell"])
            _give_repair(t, st["k"])
            for _ in range(60):
                t.wait_ticks(500)
                if COMPONENT in str((_proof(t, "Repair", st["k"]) or [{}])[0].get("delivered")):
                    break
            g = [g_ for g_ in _gizmos(t, st["k"]) if "cancel" in g_[0].lower()]
            if not g:
                raise ExpectationFailed("no cancel order on the smelter under repair")
            t.bridge_call("rimworld/execute_gizmo", gizmoId=g[0][3])
            t.wait_ticks(500)
            if _level(t, st["k"]) != "Kludged" or _count(t, COMPONENT) != 1:
                raise ExpectationFailed("after the cancel: level %r, components on the map %d (want Kludged, 1)"
                                        % (_level(t, st["k"]), _count(t, COMPONENT)))
    with t.component("repair_on_the_machine_to_refurbished"):
        if _live(t):
            _give_repair(t, st["k"])
            cell = "%d,%d,3,3" % (x - 7, z - 1)
            reads = []
            for i in range(40):
                t.wait_ticks(2500)
                here = (t.bridge_call("jawa/list_things", rect=cell, limit=20) or {}).get("things") or []
                defs = [str(r_.get("def") or r_.get("defName") or "") for r_ in here]
                if any(d.startswith(("Frame_", "Blueprint_")) for d in defs):
                    raise ExpectationFailed("read %d: a frame or blueprint stands on the smelter's cell: %s" % (i, defs))
                lvl = _level(t, st["k"])
                reads.append((lvl, _job(t, st["pid"])[:30]))
                if lvl not in ("Kludged", "Refurbished") or not here:
                    raise ExpectationFailed("read %d: the smelter is not at its cell (level %r)" % (i, lvl))
                if lvl == "Refurbished":
                    break
            # The smelter's own row: the cell also holds what the cancelled repair gave back, and the first row read was a
            # stack facing north (rehearsal 2026-12-11).
            done = _line(t, t._wm_ms, "smelter")["refurbished"]
            row = next((r_ for r_ in here if str(r_.get("def") or r_.get("defName")) == done), {})
            t._current.detail = "reads %s" % reads[-6:]
            if reads[-1][0] != "Refurbished" or str(row.get("rot") or row.get("rotation")) not in ("1", "east", "East") or _count(t, COMPONENT):
                raise ExpectationFailed("ended %r facing %r, %d components left" % (reads[-1][0], row.get("rot"), _count(t, COMPONENT)))
    with t.component("refurbished_offers_no_further_repair"):
        if _live(t):
            t.bridge_call("jawa/research_bulk", mode="finish_all")
            present, ok, reason, _ = _repair_order(t, st["k"])
            if present:
                raise ExpectationFailed("the Refurbished smelter still offers a repair order (%s, %r)" % (ok, reason))
    with t.component("control_cell_names_research_and_read_can_see"):
        if _live(t):
            if not st.get("kludged_order_seen"):
                raise ExpectationFailed("the gizmo read never saw the Kludged smelter's order: 'no further repair' proves nothing")
            present, ok, reason, _ = st.get("cell_order") or (False, False, "not read", None)
            if not present or ok or "research" not in reason.lower() or "component" in reason.lower():
                raise ExpectationFailed("the cell's last order, read with a component in stock: present %s, available %s, reason %r "
                                        "(want the research and not the component)" % (present, ok, reason))


# --------------------------------------------------------------------------- telling the levels apart

def ms_kludged(t, line):
    return _line(t, t._wm_ms, line)["kludged"]


@suite.chain("scene_three_looks_rows")
def scene_three_looks_rows(t):
    """sc_three_looks_rows (levels_told_apart), owner_review: rows of each machine's three levels in a shuffled, recorded order,
    one row per facing of a machine that turns, beside the base game's rubble, captured at play and near zoom with labels off.
    A fresh reader with the art judge's brief names each level (the reading is the judge's, recorded with the captures).
    Control: one planted row where Kludged is the Wrecked picture in a lighter shade; the reader must call it not told apart.
    The control row is a row of its own (CONTROL_ROW), a second row of the first line staged before the real rows, so its Kludged
    machine is the one PlantLighterWrecked takes (the first spawned) and the first line's real row is judged too: three fresh
    judges of visit 1 saw the alloy forge only in its planted form (looks 1d9f8b, 668060, f859ed, 2026-12-13). The rows' ground
    is cleared of plants, chunks and filth first (stone chunks lay over machines in look f859ed).
    The script captures and writes the key; it never judges its own pictures."""
    import random
    from game_paths import win_to_wsl

    st = {}
    x, z = t.anchor

    def cell(row, col):
        """The cell of a row's machine in column `col`: ROWS_PER_BLOCK rows six apart, the blocks side by side. One column of
        twenty rows reached 90 cells past the anchor, out of the run's sub-bay and into another run's, and a machine built
        there did not stand at its read (RM_WM_NeutroamineSynthesizer_Kludged at (390,220), rehearsal 2026-12-12). The control
        row stands above the second block, inside the scene's sub-bay (selftest_wm_range: a third block at x + 26 left it)."""
        if row == CONTROL_ROW:
            return x - 2 + col * 8, z + 30
        return x - 30 + (row // ROWS_PER_BLOCK) * 28 + col * 8, z - 30 + (row % ROWS_PER_BLOCK) * 6

    def capture_row(name, row):
        cx, cz = cell(row, 0)
        path = t.screenshot(name=name, rect=(cx - 1, cz - 1, 24, 5))
        if path and os.name != "nt":
            path = win_to_wsl(path)
        if not path or not os.path.isfile(path):
            raise ExpectationFailed("no readable screenshot for %s (path %r)" % (name, path))
    with t.component("start_three_looks_rows"):
        if _live(t):
            ms = t._wm_ms = _start(t, "sc_three_looks_rows")
            tex = _proof(t, "TextureIds")
            if not tex:
                raise ExpectationFailed("start: the art of the build under test is not identified (TextureIds)")
            t.bridge_call("jawa/weather_set", weather="Clear")
            hour = _hour(t)
            if hour is None or not 8 <= int(hour) <= 16:
                raise ExpectationFailed("start: not daylight (hour %r)" % hour)
            rng = random.Random(20261127)
            t.bridge_call("jawa/destroy_batch", rects="%d,%d,68,68" % (x - 34, z - 34), categories="Plant,Item,Filth")  # its sub-bay
            first = sorted(ms)[0]
            ctl = ["wrecked", "kludged", "refurbished"]
            rng.shuffle(ctl)
            for c, lvl in enumerate(ctl):           # staged first: its Kludged machine is the one the control plants
                _build(t, ms[first][lvl], *cell(CONTROL_ROW, c))
            st["control"] = {"line": first, "order": ctl, "row": CONTROL_ROW}
            st["key"] = []
            for r, (k, m) in enumerate(sorted(ms.items())):
                order = ["wrecked", "kludged", "refurbished"]
                rng.shuffle(order)
                for c, lvl in enumerate(order):
                    _build(t, m[lvl], *cell(r, c))
                st["key"].append({"line": k, "order": order, "row": r})
            _items(t, SLAG, x + 24, z - 32, 3)       # beside the second block of rows, not under it
            _items(t, RUBBLE, x + 26, z - 32, 1)
            START_MARK(t, "sc_three_looks_rows")
    screenshot_mode_started = False
    try:
        with t.component("rows_captured_for_the_reader"):
            if _live(t):
                if not st["key"]:
                    raise ExpectationFailed("there are no machine rows to capture")
                screenshot_mode_started = True
                t.bridge_call("jawa/screenshot_mode", enabled=True)
                for row in st["key"]:
                    capture_row("wm_rows_%s" % row["line"], row["row"])
                t._current.detail = "key (owner_review; the reader names each level against it): %s" % st["key"]
        with t.component("control_planted_row_for_the_reader"):
            if _live(t):
                planted = _proof(t, "PlantLighterWrecked", st["control"]["line"]) if st.get("control") else []
                if not planted:
                    raise ExpectationFailed("the planted row could not be made")
                cx, cz = cell(CONTROL_ROW, st["control"]["order"].index("kludged"))
                on = [r_.get("id") for r_ in _things_at(t, ms_kludged(t, st["control"]["line"]), cx, cz, r=1)]
                if planted[0].get("thing") not in on:
                    raise ExpectationFailed("the plant took %s, not the control row's Kludged machine %s" % (planted[0].get("thing"), on))
                capture_row("wm_rows_planted", CONTROL_ROW)
                t._current.detail = "control row %s; planted %s" % (st["control"], planted[0])
    finally:
        if screenshot_mode_started:
            t.session.call("jawa/screenshot_mode", enabled=False)


POWER_ON_WAIT = 2500     # ticks, sc_marks_agree: the longest wait for a fed consumer to switch on (~100-170 ticks measured on the full
                         # list, skills/live-debugging-proof-harness; 600 read live here), x10 and more; the danger: a scene that
                         # waits forever on a machine that never switches on


def _net_feeds(pn):
    """True when a jawa/power_net reply shows the thing on a net with a power source and no deficit. The reply has no
    `powerOn` (it answers powerOnBefore/powerOnAfter, and a trader's PowerOn is set by the net's own tick): a read of
    `powerOn` failed every start of sc_marks_agree on a net gaining 0.011 W per tick (rehearsal 2026-12-12)."""
    net = (pn or {}).get("net") or {}
    gain = net.get("currentEnergyGainRate")
    return bool((pn or {}).get("connected") and net.get("hasPowerSource") and isinstance(gain, (int, float)) and gain >= 0)


@suite.chain("scene_marks_agree")
def scene_marks_agree(t):
    """sc_marks_agree (levels_told_apart): a powered Refurbished smelter and emanator show no no-power mark and read powered; a
    Kludged smelter broken down shows the breakdown mark and says so; the power cell shows no power mark. Control: the same
    smelter with its net cut shows the no-power mark and reads no power."""
    st = {}
    x, z = t.anchor
    with t.component("start_marks_agree"):
        if _live(t):
            ms = _start(t, "sc_marks_agree")
            # The scene's own ground: buildings that stand there are not its (visit 1, 2026-12-13: on a shared modcheck map the
            # smelter ran on sc_forge_plasteel's conduit row and cells, and the cut of the scene's own cell cut nothing).
            t.bridge_call("jawa/destroy_batch", rects="%d,%d,36,20" % (x - 18, z - 10), categories="Building")
            _floor(t, FACTORY_FLOOR, x - 14, z - 6, 28, 12)
            # one net: the scene's cell at (x-14, z+4) and a conduit row to the emanator, laid before the machines (a machine
            # takes the nearest transmitter standing when it spawns)
            st["src"] = _build(t, "VanometricPowerCell", x - 14, z + 4)
            _many(t, [(CONDUIT, cx, z + 4) for cx in range(x - 13, x - 3)])
            st["s"] = _build(t, _line(t, ms, "smelter")["refurbished"], x - 10, z)
            st["e"] = _build(t, _line(t, ms, "emanator")["refurbished"], x - 4, z)
            st["k"] = _build(t, _line(t, ms, "smelter")["kludged"], x + 3, z)
            st["c"] = _build(t, _line(t, ms, "powercell")["refurbished"], x + 10, z)
            t.bridge_call("jawa/comp_set", thing=st["k"], comp="Breakdownable", member="brokenDownInt", value="true")
            t.wait_ticks(60)
            src_net = ((t.bridge_call("jawa/power_net", thing=st["src"]) or {}).get("net") or {})
            for k in ("s", "e"):
                pn = t.bridge_call("jawa/power_net", thing=st[k]) or {}
                if not _net_feeds(pn) or (pn.get("net") or {}) != src_net:
                    raise ExpectationFailed("start: the %s is not on the net of the scene's own cell: %s / cell %s"
                                            % ("Refurbished smelter" if k == "s" else "Refurbished emanator", str(pn)[:200], src_net))
            seen = str(t.bridge_call("jawa/inspect_string", thingIds=st["k"]))
            if "broken" not in seen.lower():
                raise ExpectationFailed("start: the Kludged smelter is not broken down: inspect %s" % seen[:600])
            START_MARK(t, "sc_marks_agree")

    def text(tid):
        return str(t.bridge_call("jawa/inspect_string", thingIds=tid)).lower()

    def power_on(tid):
        """CompPowerTrader.PowerOn, the condition under which the game draws the no-power mark (CompPowerTrader.PostDraw draws
        it while PowerOn is false): jawa/power_net answers it as powerOnBefore when nothing is forced. None when unread. The base
        game's text never says "no power" (read on a cut net, visit 1, 2026-12-13: "Power needed: 330 W / Grid excess: 0 W"),
        so a text read alone passed a powered machine and failed every cut one."""
        on = (t.bridge_call("jawa/power_net", thing=tid) or {}).get("powerOnBefore")
        return on if isinstance(on, bool) else None

    with t.component("marks_match_power_state"):
        if _live(t):
            for k in ("s", "e", "k", "c"):
                t.screenshot(name="wm_marks_%s" % k)
            bad = []
            # a consumer is switched on by its net some ticks after the net is fed (read 61 ticks after the build: PowerOn false
            # on a fed net; at 661: true, the screen showing no mark): wait for it, up to POWER_ON_WAIT ticks, and record how long
            waited, ons = 0, {k: power_on(st[k]) for k in ("s", "e")}
            while not all(ons.values()) and waited < POWER_ON_WAIT and all(v is not None for v in ons.values()):
                t.wait_ticks(100)
                waited += 100
                ons = {k: power_on(st[k]) for k in ("s", "e")}
            t._current.detail = "PowerOn %s after %d ticks of waiting" % (ons, waited)
            if any(v is None for v in ons.values()):
                raise ExpectationFailed("UNMEASURED: PowerOn of the powered machines unread: %s" % ons)
            if not all(ons.values()) or any("not connected" in text(st[k]) for k in ("s", "e")):
                bad.append("a powered machine shows the no-power mark or reads not connected: PowerOn %s" % ons)
            if "broken" not in text(st["k"]):
                bad.append("the broken-down smelter does not say so")
            if "power" in text(st["c"]) and "output" not in text(st["c"]):
                bad.append("the power cell reads a power need")
            if bad:
                raise ExpectationFailed("; ".join(bad))
    with t.component("control_cut_net_shows_no_power"):
        if _live(t):
            cut = t.bridge_call("jawa/destroy_batch", rects="%d,%d,1,1" % (x - 14, z + 4), categories="Building") or {}
            if _live(t) and cut.get("destroyed") != 1:
                raise ExpectationFailed("UNMEASURED: the scene's cell was not cut (destroyed %r): %s" % (cut.get("destroyed"), str(cut)[:160]))
            t.wait_ticks(250)
            t.screenshot(name="wm_marks_cut")
            on = power_on(st["s"])
            if on is None:
                raise ExpectationFailed("UNMEASURED: PowerOn of the smelter on the cut net unread")
            if on:
                raise ExpectationFailed("the smelter on a cut net is still on (no no-power mark): %s" % text(st["s"])[:200])


# --------------------------------------------------------------------------- Mod Settings

def _reads(t, keys, gen=True):
    """What a line's switch changes, per key; with gen, the base-game cell sampled from CELL_SET. Staging never samples:
    the crate's books (an Anomaly Tome) log "Research book had no valid projects", and an error logged in staging made
    the whole range SITE (rehearsal 2026-12-12)."""
    visible = _proof(t, "VisibleProjects")
    out = {}
    for k in keys:
        m = _line(t, _machines(t), k)
        out[k] = {"on": m.get("on"), "menu": _menu_visible(t, m.get("original") or ORIGINAL.get(k)),
                  "projects": sorted(p["_word"] for p in visible if p["_verb"] == "PROJECT" and p.get("line") == k)}
    out["_gen"] = [] if not gen else sorted(d for d in _sample(t, "thingSetMaker", CELL_SET, GENERATOR_RUNS)
                         if d in (ORIGINAL["powercell"],))
    out["_place"] = sorted(p["_word"] for p in _proof(t, "Placement") if p["_verb"] == "PLACE")
    return out


@suite.chain("scene_switch_machine_off")
def scene_switch_machine_off(t):
    """sc_switch_machine_off (switch_gives_machine_back): the autoloom's line off puts the factory's autoloom in the build menu
    and takes its projects away; the power cell's line off lets the generators produce the base game's cell; the machines on the
    map stand unchanged; the last read equals the first; each label says when it takes effect. Control: the smelter, never
    touched, reads the same in all four reads."""
    st = {}
    x, z = t.anchor
    keys = ("autoloom", "powercell", "smelter")
    with t.component("start_switch_machine_off"):
        if _live(t):
            t._wm_ms = ms = _start(t, "sc_switch_machine_off")
            _factory_researched(t, "sc_switch_machine_off")
            st["things"] = [_build(t, _line(t, ms, k)[lvl], x - 12 + 6 * i, z)
                            for i, (k, lvl) in enumerate((("autoloom", "wrecked"), ("autoloom", "kludged"),
                                                          ("powercell", "wrecked"), ("powercell", "kludged")))]
            first = _reads(t, keys, gen=False)
            want = sorted(p for _, p in _projects(t, "autoloom"))
            if len(want) != 2 or first["autoloom"]["projects"] != want:
                raise ExpectationFailed("start: the research tab does not show the autoloom's two projects")
            START_MARK(t, "sc_switch_machine_off")
    with t.component("lines_off_give_machines_back"):
        if _live(t):
            st["r"] = [_reads(t, keys)]           # the first read, sampled after the start (staging never samples)
            bad = []
            try:
                _set_line(t, "autoloom", False)
                st["r"].append(_reads(t, keys))
                if not st["r"][-1]["autoloom"]["menu"] or st["r"][-1]["autoloom"]["projects"]:
                    bad.append("autoloom off: menu %s, projects %s" % (st["r"][-1]["autoloom"]["menu"], st["r"][-1]["autoloom"]["projects"]))
                loom_w = _line(t, t._wm_ms, "autoloom")["wrecked"]
                if loom_w in st["r"][-1]["_place"]:
                    bad.append("autoloom off: its wreck is still in the placement list")
                _set_line(t, "powercell", False)
                st["r"].append(_reads(t, keys))
                for _ in range(CELL_PASSES - 1):      # a rare output: X = 1 of Y = CELL_PASSES passes
                    if st["r"][-1]["_gen"]:
                        break
                    st["r"][-1]["_gen"] = sorted(d for d in _sample(t, "thingSetMaker", CELL_SET, GENERATOR_RUNS)
                                                 if d in (ORIGINAL["powercell"],))
                if not st["r"][-1]["_gen"]:
                    bad.append("power cell off: no generator produced the base game's cell")
                if _line(t, t._wm_ms, "powercell")["wrecked"] in st["r"][-1]["_place"]:
                    bad.append("power cell off: its wreck is still in the placement list")
            finally:
                _set_line(t, "autoloom", True)
                _set_line(t, "powercell", True)
            st["r"].append(_reads(t, keys))
            if [_level(t, i) for i in st["things"]] != ["Wrecked", "Kludged", "Wrecked", "Kludged"]:
                bad.append("the machines on the map changed through the switches")
            if st["r"][-1] != st["r"][0]:
                bad.append("the last read differs from the first: %s / %s" % (st["r"][0], st["r"][-1]))
            labels = _proof(t, "LineLabels")
            if not labels or any("effect" not in (l.get("label") or "").lower() and "restart" not in (l.get("label") or "").lower()
                                 and "new map" not in (l.get("label") or "").lower() for l in labels):
                bad.append("a line's label does not say when it takes effect: %s" % labels)
            if bad:
                raise ExpectationFailed("; ".join(bad))
    with t.component("control_smelter_reads_the_same"):
        if _live(t):
            seen = [r["smelter"] for r in st["r"]]
            if any(s != seen[0] for s in seen):
                raise ExpectationFailed("the untouched smelter changed between reads: %s" % seen)


@suite.chain("scene_all_switches_off")
def scene_all_switches_off(t):
    """sc_all_switches_off (switch_gives_machine_back): every line off, every production machine is in the build menu as the
    factory mod has it, a ruin holds no wreck, the generators give the base game's cell and emanator, and the log holds no error
    of this mod. Control: one line on, that machine leaves the build menu and its wreck can be found in a ruin."""
    st = {}
    with t.component("start_all_switches_off"):
        if _live(t):
            ms = st["ms"] = _start(t, "sc_all_switches_off", lines_on=False)
            _factory_researched(t, "sc_all_switches_off", every=True)
            on = sorted(k for k, m in ms.items() if m.get("on") == "true")
            if on:
                raise ExpectationFailed("start: lines still on %s (the row starts from a load with every line off)" % on)
            t.mark_log()
            START_MARK(t, "sc_all_switches_off")
    with t.component("everything_back_to_the_factory_mod"):
        if _live(t):
            missing = [k for k, m in st["ms"].items() if m.get("original", "").startswith("VFEFactory_") and not _menu_visible(t, m["original"])]
            _gen_map(t, ruin=True)
            wrecks = [r for r in _mod_things(t, st["ms"]) if r["def"] != COMPONENT]
            sets, traders = _generators(t)
            out = _all_outputs(t, sets[:40], traders[:10])
            _cell_from_crate(t, out)
            gave = [d for d in (ORIGINAL["powercell"], ORIGINAL["emanator"]) if d in out]
            errs = _log_errors_naming_mod(t)
            if missing or wrecks or len(gave) < 2 or errs:
                raise ExpectationFailed("not in menu %s; wrecks in the ruin %d; base machines given %s; log %s" % (missing, len(wrecks), gave, errs[:3]))
    with t.component("control_one_line_on"):
        if _live(t):
            try:
                _set_line(t, "smelter", True)
                m = _line(t, _machines(t), "smelter")
                if _menu_visible(t, m.get("original")):
                    raise ExpectationFailed("the smelter's line on, the factory's smelter is still in the build menu (the mod did not load?)")
                found = False
                for _ in range(RUIN_MAPS):
                    _gen_map(t, ruin=True)
                    if any(r["def"] == m["wrecked"] for r in _mod_things(t, st["ms"])):
                        found = True
                        break
                if not found:
                    raise ExpectationFailed("the smelter's line on, no wrecked smelter in %d ruins" % RUIN_MAPS)
            finally:
                _set_line(t, "smelter", False)


# A setting word is read in its plural and compound forms too: a whole-word match let "the old ships", "a crashed starship" and
# "forgotten gods" through (blind_round look of 2026-12-11, refusals no_setting_named and inv_distillation_module;
# selftest_wm_setting_word_forms.py). A ship is any word ending in "ship" or "ships" except the abstract nouns below, which name
# no vessel, and the verb "ships" before what is shipped (About.xml: "This mod ships its own art").
NOT_A_SHIP = frozenset((
    "apprenticeship", "authorship", "censorship", "championship", "citizenship", "craftsmanship", "dictatorship",
    "fellowship", "friendship", "guardianship", "hardship", "internship", "kinship", "leadership", "membership",
    "ownership", "partnership", "readership", "relationship", "scholarship", "sponsorship", "stewardship", "township",
    "workmanship"))
SHIP_VERB = re.compile(r"\bships\s+(?:its|with|as|only|no)\b", re.I)
ANY_SHIP = re.compile(r"\b(\w*ship)s?\b", re.I)
# A god and a clan by their own forms: gods, goddess, demigod; clans, clansman, clanmates.
WORD_FORMS = {"god": r"(?:demi)?god(?:s|dess(?:es)?|hood)?", "clan": r"clan(?:s|sm[ae]n|swom[ae]n|mates?)?"}


def _setting_word_finder(word):
    """-> a function(text) -> bool: does `text` name `word` in any of its forms (singular, plural, possessive, compound)."""
    if word.lower() == "ship":
        return lambda val: any(m.group(1).lower() not in NOT_A_SHIP for m in ANY_SHIP.finditer(SHIP_VERB.sub(" ", val)))
    pat = re.compile(r"\b(?:%s)\b" % WORD_FORMS.get(word.lower(), re.escape(word) + r"(?:e?s)?"), re.I)
    return lambda val: bool(pat.search(val))


def _player_text_hits(root, words):
    """Every player-facing text field (label, description, jobString, reportString, letter text, keyed strings) of Defs, Patches,
    Languages and About.xml, and the C# string literals of Source that reach the screen, that holds one of `words` (in any of its
    forms, _setting_word_finder) or names a level Repaired. -> [(file, line, word)]"""
    hits = []
    fields = re.compile(r"<(label|description|labelShort|jobString|reportString|text|letterText|letterLabel|tooltip|"
                        r"[A-Za-z_.]+)>([^<]*)</", re.S)
    repaired = re.compile(r"\bRepaired\b")
    pats = [(w, _setting_word_finder(w)) for w in words] + [("Repaired", repaired.search)]
    # A label names the thing, so "repaired" in any case names a level there (rule R_level_names); in a description the lower-case
    # word is a verb ("it can be repaired") and is not a hit.
    label_repaired = re.compile(r"\brepaired\b", re.I)
    for dp, _, fs in os.walk(root):
        if os.sep + "art_source" in dp or os.sep + "obj" in dp or os.sep + "bin" in dp:
            continue
        for f in fs:
            p = os.path.join(dp, f)
            rel = os.path.relpath(p, root)
            if f.endswith(".xml") and (rel.startswith(("Defs", "Patches", "Languages", "About")) or "Defs" in rel or "Patches" in rel):
                txt = open(p, encoding="utf-8", errors="replace").read()
                txt = re.sub(r"<!--.*?-->", lambda m: "\n" * m.group(0).count("\n"), txt, flags=re.S)
                for m in fields.finditer(txt):
                    tag, val = m.group(1), m.group(2)
                    if tag in ("defName", "texPath", "li", "thingClass", "compClass", "workerClass") and tag != "li":
                        continue
                    if tag.endswith(("defName", "Class", "texPath", "xpath", "packageId")):
                        continue
                    for w, pat in pats:
                        if w == "Repaired" and tag in ("label", "labelShort"):
                            pat = label_repaired.search
                        if pat(val) and not (w == "Repaired" and tag not in ("label", "description", "labelShort")):
                            hits.append((rel, txt[:m.start()].count("\n") + 1, w))
            elif f.endswith(".cs") and "SelfTest" not in rel and "Kernel" not in rel:
                txt = open(p, encoding="utf-8", errors="replace").read()
                txt = re.sub(r"//[^\n]*", "", txt)
                for m in re.finditer(r'"((?:[^"\\\n]|\\.)*)"(?=\s*(?:\.Translate|\)|,|;|\+))', txt):
                    val = m.group(1)
                    if " " not in val:
                        continue              # an identifier, a def name or a key, not a sentence that reaches the screen
                    for w, pat in pats:
                        if pat(val):
                            hits.append((rel, txt[:m.start()].count("\n") + 1, w))
    return hits


def _star_wars_names():
    """The Star Wars names to keep out of this mod's text: the entries of the canon library, design/RimStarWars/canon_references
    (one folder for each canon thing; `chak_root` reads "chak root", every `droid_*` entry reads "droid"), which is this repo's
    own list of what is canon. None when the library cannot be read or reads as too few names to be believed (then the scene
    says so and reports nothing). Before 2026-11-27 this read backticked words of biome_rulings.md, which names no canon thing
    in backticks: the list was the one word `None`, so the check saw no Star Wars name and then hit the proof type's own
    "LEVEL none" line. Since 2026-12-06 the names are read from canon_names.txt beside this file, made from the library, so
    the check reads only its declared inputs (a judge's room holds no library); selftest_wm_text_check_room.py keeps the
    list equal to the library."""
    try:
        with open(os.path.join(HERE, "canon_names.txt"), encoding="utf-8") as f:
            names = {ln.strip() for ln in f if ln.strip() and not ln.startswith("#")}
    except OSError:
        return None
    return sorted(names) if len(names) >= 50 else None


@suite.chain("scene_text_names_no_setting", offline=True)
def scene_text_names_no_setting(t):
    """sc_text_names_no_setting (no_setting_named), offline: no player-facing text of the mod names the setting, and no level is
    called Repaired. Control, run first so the read is shown able to see before it reports: a planted 'the ship's' in a
    FlowWorks-only patch, a planted C# string and planted 'ships', 'starship', 'gods' and 'clans' in defs are all found, and a
    planted About.xml with the verb 'ships' and abstract -ship nouns is not."""
    import shutil
    import subprocess
    import tempfile
    st = {}
    with t.component("start_text_names_no_setting"):
        if t._guard():
            sha = subprocess.run(["git", "-C", HERE, "rev-parse", "--short=10", "HEAD"], capture_output=True, text=True).stdout.strip()
            names = _star_wars_names()
            if names is None:
                raise ExpectationFailed("start: the canon names (canon_names.txt beside validation.py) could not be read as a list of names")
            st["words"] = SETTING_WORDS + tuple(names)
            t._current.detail = "commit %s, %d words" % (sha or "UNREAD", len(st["words"]))
            START_MARK(t, "sc_text_names_no_setting")
    with t.component("control_planted_texts_found"):
        if t._guard():
            d = tempfile.mkdtemp(prefix="wm_text_")
            try:
                os.makedirs(os.path.join(d, "Patches"))
                os.makedirs(os.path.join(d, "Source"))
                with open(os.path.join(d, "Patches", "FlowWorksOnly.xml"), "w") as f:
                    f.write('<Patch><Operation Class="PatchOperationFindMod"><mods><li>FlowWorks</li></mods><match Class="PatchOperationAdd">'
                            "<value><description>A pipe from the ship's hull.</description></value></match></Operation></Patch>")
                with open(os.path.join(d, "Source", "Planted.cs"), "w") as f:
                    f.write('class P { string s = Translate("A gift of the god of the clan"); }')
                # plural and compound forms are found, one def each; abstract -ship nouns and the verb "ships" are not
                forms = (("ships", "Torn from the old ships."), ("starship", "Torn from a crashed starship."),
                         ("gods", "Blessed by forgotten gods."), ("clans", "Traded between the clans."))
                os.makedirs(os.path.join(d, "Defs"))
                with open(os.path.join(d, "Defs", "Forms.xml"), "w") as f:
                    f.write("<Defs>%s</Defs>" % "".join("<ThingDef><defName>F_%s</defName><description>%s</description></ThingDef>"
                                                        % (n, s) for n, s in forms))
                os.makedirs(os.path.join(d, "About"))
                with open(os.path.join(d, "About", "About.xml"), "w") as f:
                    f.write("<ModMetaData><description>This mod ships its own art. Its workmanship and its relationship to "
                            "the line are plain, a hardship to own.</description></ModMetaData>")
                hits = _player_text_hits(d, st["words"])
                got = {h[0].split(os.sep)[0] for h in hits}
                if got != {"Patches", "Source", "Defs"} or len([h for h in hits if h[0].split(os.sep)[0] == "Defs"]) != len(forms):
                    raise ExpectationFailed("the planted texts were not all found, or a harmless one was: %s"
                                            % sorted((h[0], h[2]) for h in hits))
            finally:
                shutil.rmtree(d, ignore_errors=True)
    with t.component("no_text_names_the_setting"):
        if t._guard():
            hits = _player_text_hits(HERE, st["words"])
            if hits:
                raise ExpectationFailed("%d hits, first %s" % (len(hits), hits[:6]))


# --------------------------------------------------------------------------- the whole run

WHOLE_START_SAVE = "wm_whole_journey_start"       # made at the first visit by make_whole_journey_start (below)
WHOLE_START_MAKER = ("MODCHECK_KEEP_MODLIST=1 python.exe src/RimMandrake/Utils/modcheck/cli.py run WreckedMachines "
                     "--chains make_whole_journey_start")
JOURNEY_LINES = ("smelter", "powercell")
# The two lines left on while the start map generates. With every line on, a ruin map holds a Wrecked smelter AND a Wrecked
# power cell well under 1 time in 100 (1 to 3 wrecks drawn by weight among the lines, RM_WreckedMachinesPlacement.PlanFor),
# so no number of maps finds the start by chance; with these two on alone about 2 maps in 5 hold both, and half of those a
# component. The switch is the player's Mod Settings act; every line is on again before the save.
JOURNEY_TILE_TRIES = 150         # ruin tiles tried before the maker gives up (danger: an endless search on a world short of
                                 # ruins). Measured: 22 settleable ruin tiles gave 1 map holding the three, all three in sealed
                                 # rooms (visit 1, 2026-12-13), so the whole world is read for its ruin tiles (_all_ruin_tiles)
JOURNEY_WORLDS = 4               # fresh debug worlds tried: one world held 22 settleable ruin tiles (visit 1, 2026-12-13)
JOURNEY_MAP = 250
JOURNEY_HOME_HALF = (17, 11)     # the home's rect, half width and half depth from its centre: the floor, the install cells,
                                 # three benches and the stock fit inside it
JOURNEY_RUIN_GAP = 26            # the home's centre stays this many cells (Chebyshev) from each thing of this mod in the ruin
JOURNEY_COLONISTS = 3            # the row: "three colonists"; each researches and builds, each at a bench of his own
JOURNEY_SKILLS = (("Intellectual", 12), ("Construction", 10))   # the starting pawns a player would pick for this colony
JOURNEY_BENCH = "SimpleResearchBench"
# The stock covers the larger order: floor 64 x 5 steel, smelter 120 + 200 steel and 3 + 5 components, cell 60 steel and 2
# components (the second order: 60 + 80 and 2 + 3, smelter 120 and 3), and food for 3 colonists for 50 days.
JOURNEY_STOCK = (("Steel", 900), ("ComponentIndustrial", 14), ("MealSurvivalPack", 300))
JOURNEY_HOLD_FIELDS = ("enableStoryteller", "enableRandomMentalStates", "enableRandomDiseases")
FLOOR_DAYS, UNINSTALL_DAYS, INSTALL_DAYS, REPAIR_DAYS = 4, 1.5, 2, 4   # each wait ends at its reading; these are its ceiling
STATE_TOOLS_ALLOWED = ("jawa/designate_batch", "jawa/install_blueprint", "rimworld/execute_gizmo", "jawa/select_things",
                       "rimworld/clear_selection", "jawa/safe_advance", "rimworld/save_game", "rimworld/load_game_ready",
                       "jawa/set_terrain_designation", "jawa/blueprint_place")
# Player acts that are allowed only in the form named: the research tab's Start, the OK on the research-finished letter, the
# allow toggle on a forbidden thing, and the hold of the quiet site after a load (static debug settings that a load turns back
# on: storyteller, random mental states and diseases off, the incident queue cleared). None of them does a step of the journey.
PLAYER_ACT_FORMS = {
    "jawa/research_progress": lambda a: a.get("action") == "set_current",
    "jawa/window_list_close": lambda a: a.get("typeName") == "Dialog_NodeTree",
    "jawa/set_forbidden": lambda a: a.get("forbidden") is False,
    "jawa/debug_settings": lambda a: a.get("action") == "list" or (a.get("action") == "set" and a.get("field")
                                                                   in JOURNEY_HOLD_FIELDS and a.get("value") is False),
    "jawa/incident_queue_clear": lambda a: True,
    "jawa/pawn_need": lambda a: a.get("action") == "list",   # the harness's read of the colonists' food before each wait
    "jawa/wild_spawner_block": lambda a: a.get("action") in ("block", "get", "release"),  # the quiet site's wildlife hold
    # the OK on the naming prompt that the game opens at 4.3 days for an unnamed colony (_foreign_save; the prompt paused
    # the game and both journey runs read 'the range clock stopped', ArchSmall 2026-12-14). It names; it does no step.
    "jawa/name_colony": lambda a: True,
}
# The harness's food top-up (suite._feed_low_colonists -> bland_world.feed_colonists): a need set full. It does no step of the
# journey, so the control counts it by name (_top_ups) and the row lists it held. With it off the three colonists starved at
# their benches inside Research Reinvented's RR_Analyse with 197 survival packs a few cells away (journey run 7, 2026-12-13).
TOP_UP_NEEDS = ("Food", "RM_Thirst")


def _top_ups(t):
    rec = getattr(t.session, "calls", None) if isinstance(t.session, _CallRecorder) else None
    return [(a.get("pawn"), a.get("need")) for tool, a in rec or [] if tool == "jawa/pawn_need" and a.get("action") == "need"
            and a.get("need") in TOP_UP_NEEDS]
# A capture's own UI clear: suite.screenshot calls jawa/clear_ui before each shot (windows and selection only; it moves no
# thing). The row asks for a capture at each change of level, and the control flagged those three clears on journey run 13
# (2026-12-13), a run that reached its end by colonists' work (selftest_wm_journey_control).
CAPTURE_TOOLS = ("jawa/clear_ui",)
READ_TOOL_ENDS = ("_get","_read", "list_things", "availability", "inspect_string", "drain_log", "pawn_thoughts", "power_net",
                  "list_selected_gizmos", "get_game_info", "get_terrain_batch", "map_info", "list_colonists", "list_pawns",
                  "get_defs", "running_mods", "cond_eval")


class _CallRecorder(object):
    """The chain's session from the journey's start mark on: every call through it is recorded as (tool, args), the record the
    control reads. The modcheck session keeps no record of its own (`calls` is the scene library's), so before this the control
    read an empty list and could not fail (visit 1, 2026-12-13)."""

    def __init__(self, session):
        self.__dict__["_s"], self.__dict__["calls"] = session, []

    def __getattr__(self, k):
        return getattr(self._s, k)

    def __setattr__(self, k, v):
        setattr(self._s, k, v)

    def call(self, tool, *a, **kw):
        self.__dict__["calls"].append((tool, dict(kw)))
        return self._s.call(tool, *a, **kw)


def _record_calls(t):
    """Right after a journey's START_MARK: from here every call is recorded for the control."""
    if _live(t) and not isinstance(t.session, _CallRecorder):
        t.session = _CallRecorder(t.session)


def _state_calls(t):
    """The calls after the journey's start that change state and that play could not make (the control's list)."""
    rec = getattr(t.session, "calls", None) if isinstance(t.session, _CallRecorder) else None
    if rec is None:
        return [("UNRECORDED", "the session recorded no calls: the control cannot read the run")] if _live(t) else []
    bad = []
    for tool, args in rec:
        if tool in STATE_TOOLS_ALLOWED or tool.endswith(READ_TOOL_ENDS) or "screenshot" in tool or tool in CAPTURE_TOOLS:
            continue
        if tool == "jawa/static_call" and args.get("method") in PROOF_READ_METHODS:
            continue                      # the proof type's reads; any other method (its level, study and repair commands,
                                          # PlantLighterWrecked, the patcher's Apply) never passes
        if tool == "jawa/study_record" and not args.get("action"):
            continue                      # a read; an action (reset_all) is not
        form = PLAYER_ACT_FORMS.get(tool)
        if form is not None and form(args or {}):
            continue
        if tool == "jawa/pawn_need" and (args or {}).get("action") == "need" and (args or {}).get("need") in TOP_UP_NEEDS:
            continue                      # the harness's top-up: counted by _top_ups and named on the row, never a step
        bad.append((tool, {k: v for k, v in (args or {}).items() if k != "ops"}))
    return bad


def _hold_after_load(t):
    """The quiet site after a load: the static debug settings that a load turns back on (quiet_site.py: 'enableStoryteller is
    not saved with the game: re-apply after any load'), and the incident queue cleared. Read back; a hold that did not take
    spoils the run (UNMEASURED)."""
    for f in JOURNEY_HOLD_FIELDS:
        t.bridge_call("jawa/debug_settings", action="set", field=f, value=False)
    t.bridge_call("jawa/incident_queue_clear")
    t.bridge_call("jawa/wild_spawner_block", action="block")       # no new wild animals over the journey's days
    if _live(t):
        r = t.bridge_call("jawa/debug_settings", action="list") or {}
        now = {f.get("name"): f.get("value") for f in r.get("fields") or []}
        left = [f for f in JOURNEY_HOLD_FIELDS if now.get(f) is not False]
        if left:
            raise ExpectationFailed("UNMEASURED: the quiet site did not hold after the load: %s read %s" % (
                left, [now.get(f) for f in left]))


def _jtick(t, ticks, rec=None):
    """wait_ticks, through a research-finished letter: the game opens a Dialog_NodeTree that pauses it until the player presses
    OK. The wait ends on it in one of two ways: the clock stops (ExpectationFailed), or safe_advance's vitals latch stops the
    chunk on a blocking window open 30 s (clockgate.GovernorStop, modal_stuck; the fourth journey run, 2026-12-13). Either way
    the letter is closed (the player's OK) and the wait goes on once; any other stop goes up as it came."""
    try:
        return t.wait_ticks(ticks)
    except Exception as exc:                # noqa: BLE001 - only the two letter stops are handled; the rest is raised
        txt = "%s %s" % (exc, getattr(exc, "result", ""))
        if not ("clock stopped" in txt or "modal_stuck" in txt and "Dialog_NodeTree" in txt):
            raise
        r = t.bridge_call("jawa/window_list_close", action="close", typeName="Dialog_NodeTree", closeAll=True) or {}
        if rec is not None:
            rec.setdefault("letters", []).append(str(r)[:80])
        if not r.get("success"):
            raise ExpectationFailed("UNMEASURED: the clock stopped and no letter could be closed: %s (%s)" % (str(r)[:120], exc))
        return t.wait_ticks(ticks)


def _jwait(t, rec, pred, days, step=2500):
    """Advance in steps until pred() reads true or `days` pass -> (the reading or None, ticks waited)."""
    for i in range(int(days * 60000 // step)):
        _jtick(t, step, rec)
        v = pred()
        if v:
            return v, (i + 1) * step
    return None, int(days * 60000)


def _things_at(t, defname, x, z, r=4):
    return (t.bridge_call("jawa/list_things", defName=defname, rect="%d,%d,%d,%d" % (x - r, z - r, 2 * r + 1, 2 * r + 1),
                          limit=20) or {}).get("things") or []


def _what_next(t, tid, key, label):
    """What the selected machine tells the player it needs: its inspect text, its repair order (present, available, reason) and
    whether it offers study. One row of the journey's reads (the bar: 'at each step the player can tell what the machine needs
    next')."""
    present, ok, reason, _ = _repair_order(t, tid)
    gz = _gizmos(t, tid)
    return {"step": label, "line": key, "level": _level(t, tid), "inspect": _inspect(t, tid)[:300],
            "order": [present, ok, reason[:200]], "study": any("study" in g[0].lower() and not g[1] for g in gz)}


def _machine_at(t, key, cell):
    """The id of the machine of `key`'s line standing at `cell`, whatever its level. A repair replaces the building, and a thing's
    id carries its def's name (RM_WM_AutomatedSmelter_Wrecked73747 became ..._Kludged73748, read live 2026-12-13), so an id
    read before a level change selects nothing after it."""
    for d in _levels_of(_line(t, t._wm_ms, key)):
        if d:
            rows = _things_at(t, d, cell[0], cell[1], r=2)
            if rows:
                t.__dict__.setdefault("_wm_pos", {})[rows[0]["id"]] = tuple(cell)
                return rows[0]["id"]
    raise ExpectationFailed("no machine of the %s line stands at %s" % (key, tuple(cell)))


def _study_on(t, tid):
    study = [g for g in _gizmos(t, tid) if "study" in g[0].lower()]
    if not study:
        return False
    t.bridge_call("rimworld/execute_gizmo", gizmoId=study[0][3])
    return True


def _journey_home(t):
    """The home of the start save: its research benches stand in a row JOURNEY_HOME_HALF[1] - 4 cells north of the home's
    centre (make_whole_journey_start). -> (x, z), set as the chain's anchor."""
    rows = (t.bridge_call("jawa/list_things", defName=JOURNEY_BENCH, limit=20) or {}).get("things") or []
    if _live(t) and len(rows) != JOURNEY_COLONISTS:
        raise ExpectationFailed("start: the save holds %d research benches, not %d" % (len(rows), JOURNEY_COLONISTS))
    if not rows:
        return t.anchor
    xs = sorted(int(r["x"]) for r in rows)
    t.anchor = (xs[len(xs) // 2], min(int(r["z"]) for r in rows) - (JOURNEY_HOME_HALF[1] - 4))
    return t.anchor


@suite.chain("make_whole_journey_start", tick_cap=2 * 60000)
def make_whole_journey_start(t):
    """The maker of the journeys' start save, WHOLE_START_SAVE, on the mod's small list: a colony founded on an ancient-ruin tile
    of the world, whose map the game generates with only the smelter's and the power cell's lines on, until its ruin rooms hold
    a Wrecked smelter, a Wrecked power cell and an Ancient Component that a colonist can reach; then every line on again, three
    starting colonists, three research benches, the stock and the factory mod's research, the quiet site, and the save. Nothing
    of this mod is placed: the wrecks and the component are the game's own generation. What the maker places by command (the
    colonists, the benches, the stock, the factory research, the home's plants cleared) is what a new colony's start and its
    first days give; its detail names each."""
    st = {"tries": []}
    with t.component("start_make_whole_journey_start"):
        if _live(t):
            st["ms"] = ms = _start(t, "make_whole_journey_start")
            st["need"] = {_line(t, ms, "smelter")["wrecked"], _line(t, ms, "powercell")["wrecked"], COMPONENT}
            try:
                from game_paths import SAVES
                st["saves"] = SAVES
            except Exception as e:              # noqa: BLE001 - the stat below is then skipped and said so
                st["saves"] = None
                st["saves_why"] = "%s: %s" % (type(e).__name__, e)
            if st["saves"] and os.path.exists(os.path.join(st["saves"], WHOLE_START_SAVE + ".rws")):
                raise ExpectationFailed("start: %s.rws exists; a start save is never overwritten (delete it by hand to remake)"
                                        % WHOLE_START_SAVE)
    with t.component("ruin_map_holds_the_journey"):
        if _live(t):
            ms, others = st["ms"], [k for k in st["ms"] if k not in JOURNEY_LINES]
            try:
                for k in others:
                    _set_line(t, k, False)
                place = {p["_word"] for p in _proof(t, "Placement") if p.get("where") == "ruin"}
                if place != st["need"]:
                    raise ExpectationFailed("staging: with only %s on, the ruin placement list reads %s" % (JOURNEY_LINES, sorted(place)))
                for world in range(JOURNEY_WORLDS):
                    if world:
                        st["worlds"] = world + 1
                        _fresh_world(t)
                    for tile in _all_ruin_tiles(t)[:JOURNEY_TILE_TRIES]:
                        if _try_tile(t, st, ms, tile):
                            break
                    if "tile" in st:
                        break
            finally:
                for k in others:
                    _set_line(t, k, True)
            t._current.detail = "tiles tried %d; found %s; tries %s" % (len(st["tries"]), st.get("tile"),
                                                                         st["tries"])
            if "tile" not in st:
                raise ExpectationFailed("UNMEASURED: no ruin tile of %d tried holds the three, reachable: %s" % (
                    len(st["tries"]), st["tries"]))
            back = sorted(k for k, m in _machines(t).items() if m.get("on") != "true")
            if back:
                raise ExpectationFailed("staging: lines still off after the search: %s" % back)
    with t.component("colony_made_and_saved"):
        if _live(t):
            ms = st["ms"]
            t.bridge_call("jawa/set_fog", action="unfogAll")
            hx, hz = st["home"]
            hw, hd = JOURNEY_HOME_HALF
            rect = "%d,%d,%d,%d" % (hx - hw, hz - hd, 2 * hw, 2 * hd)
            t.bridge_call("jawa/destroy_batch", rects=rect, categories="Plant,Filth,Item")
            pawns = []
            for i in range(JOURNEY_COLONISTS):
                pid = _colonist(t, hx - 2 + 2 * i, hz - 8, research=True, hauling=True)
                for skill, level in JOURNEY_SKILLS:
                    s = t.bridge_call("jawa/set_pawn_skill", pawn=pid, skill=skill, level=level) or {}
                    if s.get("levelRaw") not in (None, level) or s.get("success") is False:
                        raise ExpectationFailed("staging: %s of %s reads %s, not %d" % (skill, pid, s.get("levelRaw"), level))
                pawns.append(pid)
            st["retired"] = _retire_other_colonies(t, st["tile"])
            for i in range(JOURNEY_COLONISTS):
                _build(t, JOURNEY_BENCH, hx - 6 + 6 * i, hz + hd - 4)
            col = 0
            for defname, count in JOURNEY_STOCK:
                col = _stock(t, defname, hx - hw + 1, hz + hd - 2, count, col)
            st["shelved"] = _stock_on_shelves(t)
            _factory_researched(t, "make_whole_journey_start")
            keep = tuple(sorted(st["need"]))
            sys.path.insert(0, os.path.join(HERE, "..", "Utils", "modcheck"))
            import quiet_site
            st["quiet"] = quiet_site.site_profile_receipt(t.session, "make_whole_journey_start", keep_defs=keep)
            st["traps"] = _clear_traps(t)
            # the map's wild animals, removed with no death (helpers.kill_wildlife's route): a wild iguana and rhinoceroses
            # went down on this map and stopped journey runs 10 and 11 (safe_advance's vitals latch, 2026-12-13)
            wild = t.bridge_call("jawa/destroy_bulk", filter="factionlessAnimals", dryRun=False) or {}
            st["wild"] = wild.get("matchedCount")
            _hold_after_load(t)
            t.wait_ticks(2500)
            rows = {x["def"] for x in _mod_things(t, ms) if x["ruin"]}
            alive = [p for p in (t.bridge_call("rimworld/list_colonists", currentMapOnly=True) or {}).get("colonists") or []]
            if not st["need"] <= rows or len(alive) < JOURNEY_COLONISTS:
                raise ExpectationFailed("staging: after the quiet site and an hour the ruin holds %s and %d colonists stand" % (
                    sorted(rows), len(alive)))
            if [p for p, _ in _projects_all(t, ms) if _researched(t, p)]:
                raise ExpectationFailed("staging: a project of this mod is finished before the save")
            before = _saves_stat(st["saves"])
            sv = t.bridge_call("rimworld/save_game", saveName=WHOLE_START_SAVE) or {}
            if not sv.get("success", True):
                raise ExpectationFailed("the save %s was not written: %s" % (WHOLE_START_SAVE, str(sv)[:160]))
            after = _saves_stat(st["saves"])
            if before is not None and after is not None:
                touched = [f for f in before if after.get(f) != before[f]]
                if touched or WHOLE_START_SAVE + ".rws" not in after:
                    raise ExpectationFailed("the save wrote %s instead of a new %s.rws" % (touched[:3], WHOLE_START_SAVE))
            t._current.detail = ("saved %s: tile %s after %d tries, home %s, ruin %s, colonists %s (skills %s), benches %d, "
                                 "stock %s, factory research by command, retired %s, drone traps removed %s, wild animals removed %s, quiet %s" % (
                                     WHOLE_START_SAVE, st["tile"], len(st["tries"]) + 1, st["home"],
                                     [(x["def"], x["x"], x["z"]) for x in st["want"]], pawns, JOURNEY_SKILLS,
                                     JOURNEY_COLONISTS, JOURNEY_STOCK, st["retired"], st["traps"], st.get("wild"),
                                     "ok" if not (st["quiet"] or {}).get("error") else st["quiet"]["error"][:80]))


def _all_ruin_tiles(t):
    """Every settleable world tile that holds an ancient ruin, read page by page over the whole world as _tiles reads it
    (_tiles stops once it has TILE_WANT tiles of each kind)."""
    ids, start = [], 0
    while start < 2000000:                # a ceiling far past any world's tile count: the danger is a reply that never ends
        r = t.bridge_call("jawa/world_mutators_get", range="%d-%d" % (start, start + TILE_PAGE - 1), limit=TILE_PAGE) or {}
        rows = r.get("tiles") or []
        ids += [row.get("tile", row.get("id")) for row in rows if RUINS_MUTATOR in str(row.get("mutators"))]
        start += TILE_PAGE
        if not rows or (r.get("count") or 0) < TILE_PAGE and not r.get("limitHit"):
            break
    good = []
    for k in range(0, len(ids), 400):
        ok = t.bridge_call("jawa/tile_settleable", tiles=",".join(str(i) for i in ids[k:k + 400])) or {}
        good += [row.get("tile") for row in ok.get("tiles") or [] if row.get("settleable")]
    return good


def _try_tile(t, st, ms, tile):
    """Found a colony on `tile`, have the game generate its map, and keep it when its ruin rooms hold the three, each reachable on
    foot from the map's edge, with an open home; else abandon it. Every try is recorded with what its ruin held and the reach of
    each thing of this mod in it. -> True when kept."""
    f = t.bridge_call("jawa/colony_found", tile=tile, faction="Player") or {}
    if f.get("success") is False:
        st["tries"].append((tile, "colony_found refused"))
        return False
    r = t.bridge_call("jawa/world_tile_map_generate", tile=tile, sizeX=JOURNEY_MAP, sizeZ=JOURNEY_MAP) or {}
    if r.get("mapId") is None or ((r.get("mapFinalize") or {}).get("failedSteps")):
        st["tries"].append((tile, "no clean map: %s" % str(r)[:80]))
        _drop_settlement(t, tile)
        return False
    t.bridge_call("jawa/set_current_map", mapId=r["mapId"])
    rows = [x for x in _mod_things(t, ms) if x["ruin"]]
    reach = {}
    if rows:
        rr = t.bridge_call("jawa/reach_edge", cells=";".join("%s,%s" % (x["x"], x["z"]) for x in rows), mode="PassDoors") or {}
        reach = {"%s,%s" % (c.get("x"), c.get("z")): c.get("canReachEdge") for c in rr.get("cells") or []}
    seen = [(x["def"].replace("RM_WM_", ""), reach.get("%s,%s" % (x["x"], x["z"]))) for x in rows]
    ok_defs = {x["def"] for x in rows if reach.get("%s,%s" % (x["x"], x["z"])) is True}
    if st["need"] <= ok_defs:
        want = [next(x for x in rows if x["def"] == d and reach.get("%s,%s" % (x["x"], x["z"])) is True)
                for d in sorted(st["need"])]
        try:
            home = _pick_home(t, want)
        except ExpectationFailed as e:
            st["tries"].append((tile, seen, "no home: %s" % str(e)[:60]))
            _drop_settlement(t, tile)
            return False
        st.update(tile=tile, mapId=r["mapId"], rows=rows, want=want, home=home)
        st["tries"].append((tile, seen, "kept"))
        return True
    st["tries"].append((tile, seen))
    _drop_settlement(t, tile)
    return False


def _fresh_world(t):
    """A new debug world: the main menu, then the game's quicktest start, polled until Playing (a timed-out start is polled,
    never sent again)."""
    import time
    t.bridge_call("rimworld/go_to_main_menu")
    for _ in range(180):
        if (t.bridge_call("rimworld/get_ui_state") or {}).get("programState") == "Entry":
            break
        time.sleep(1)
    try:
        t.bridge_call("rimworld/start_debug_game_ready", timeoutMs=280000, readiness="mapData", pauseIfNeeded=True)
    except Exception:                       # noqa: BLE001 - a timed-out start is polled below, never sent again
        pass
    for _ in range(420):
        if (t.bridge_call("rimworld/get_ui_state") or {}).get("programState") == "Playing":
            return
        time.sleep(1)
    raise ExpectationFailed("UNMEASURED: no new debug world is Playing after 420 s")


def _projects_all(t, ms):
    return [(p, k) for k in ms for _, p in _projects(t, k)]


def _drop_settlement(t, tile):
    """Abandon the settlement the maker founded on `tile` (its map goes with it), so the next try starts clean."""
    objs = (t.bridge_call("jawa/world_objects_get", tiles=str(tile), limit=20) or {}).get("objects") or []
    for o in objs:
        if o.get("isSettlement"):
            t.bridge_call("jawa/settlement_remove", mode="settlement", settlementId=o["id"])
    t.bridge_call("jawa/window_list_close", action="close", closeAll=True, typeName="Dialog_MessageBox")


def _retire_other_colonies(t, tile):
    """Abandon every other settlement of the player (the quicktest colony the debug world began with), the vanilla Abandon."""
    site = [o for o in (t.bridge_call("jawa/world_objects_get", tiles=str(tile), limit=20) or {}).get("objects") or []
            if o.get("isSettlement")]
    fac = site[0].get("faction") if site else None
    if _live(t) and not fac:
        raise ExpectationFailed("staging: no settlement of a faction on tile %s: %s" % (tile, site))
    gone = []
    for o in (t.bridge_call("jawa/world_objects_get", faction=fac, limit=500) or {}).get("objects") or []:
        if o.get("isSettlement") and o.get("tile") != tile:
            t.bridge_call("jawa/settlement_remove", mode="settlement", settlementId=o["id"])
            gone.append(o.get("tile"))
    t.bridge_call("jawa/window_list_close", action="close", closeAll=True, typeName="Dialog_MessageBox")
    return gone


def _pick_home(t, want):
    """A home centre on open natural ground: its rect holds only plants, filth and chunks, its ground is natural and takes the
    factory floor (Heavy, _heavy_natural), and it stands JOURNEY_RUIN_GAP cells from every thing of this mod in the ruin.
    Searched outwards from the map's centre. A first set of four soils refused every map of 43 (sand, rough stone)."""
    hw, hd = JOURNEY_HOME_HALF
    c = JOURNEY_MAP // 2
    seen = []
    for ring in range(0, 9):
        for dx in range(-ring, ring + 1):
            for dz in range(-ring, ring + 1):
                if max(abs(dx), abs(dz)) != ring:
                    continue
                x, z = c + 10 * dx, c + 10 * dz
                if not (hw + 8 <= x <= JOURNEY_MAP - hw - 8 and hd + 8 <= z <= JOURNEY_MAP - hd - 8):
                    continue
                if any(max(abs(x - int(w["x"])), abs(z - int(w["z"]))) < JOURNEY_RUIN_GAP for w in want):
                    continue
                rect = "%d,%d,%d,%d" % (x - hw, z - hd, 2 * hw, 2 * hd)
                terr = (t.bridge_call("jawa/get_terrain_batch", rects=rect) or {}).get("distinctTerrains") or []
                if not terr or not all(_heavy_natural(t, g) for g in terr):
                    seen.append((x, z, "ground %s" % terr[:4]))
                    continue
                things = (t.bridge_call("jawa/list_things", rect=rect, limit=3000) or {}).get("things") or []
                bad = [str(th.get("def") or th.get("defName")) for th in things
                       if not re.match(r"(Plant_|Filth_|Chunk)", str(th.get("def") or th.get("defName")))]
                if bad:
                    seen.append((x, z, "things %s" % sorted(set(bad))[:3]))
                    continue
                return x, z
    raise ExpectationFailed("UNMEASURED: no open home on this map: %s" % seen[-6:])


def _clear_traps(t):
    """Remove the ruin's ancient security traps (Odyssey's HunterDroneTrap and WaspDroneTrap, faction AncientsHostile): a
    colonist walking to a wreck sets one off and hostile drones arrive, which ended the first journey run after 420 ticks
    (visit 1, 2026-12-13); quiet_site's threat classifier keeps them. They are the site's hazard, not this mod's things.
    -> the traps removed [(def, x, z)]; any left after the removal fails the staging."""
    def traps():
        rows = (t.bridge_call("jawa/list_things", rect="0,0,%d,%d" % (JOURNEY_MAP, JOURNEY_MAP), limit=60000) or {}).get("things") or []
        return [(str(r.get("def")), int(r["x"]), int(r["z"])) for r in rows if re.search(r"DroneTrap$", str(r.get("def")))]
    found = traps()
    if found:
        t.bridge_call("jawa/destroy_batch", rects=";".join("%d,%d,1,1" % (x, z) for _, x, z in found), categories="Building")
    left = traps() if _live(t) else []
    if left:
        raise ExpectationFailed("staging: drone traps still stand after their removal: %s" % left[:4])
    return found


def _heavy_natural(t, terrain):
    """True when the terrain is natural ground with the Heavy affordance (the factory floor's need; a ruin's own floors and
    asphalt are not natural), read from its def once."""
    cache = t.__dict__.setdefault("_wm_heavy", {})
    if terrain not in cache:
        r = t.bridge_call("jawa/get_defs", defs="TerrainDef/" + terrain, fields="affordances,natural", limit=2, deep=True) or {}
        f = (((r.get("defs") or [{}])[0]).get("fields") or {})
        cache[terrain] = str(f.get("natural")).lower() == "true" and "Heavy" in [str(a) for a in f.get("affordances") or []]
    return cache[terrain]


def _stock(t, defname, x0, z0, count, col, rows=10):
    """`count` of `defname` in full stacks, down columns of `rows` cells from (x0 + col, z0); -> the next free column."""
    limit, _ = _def_field(t, "ThingDef/" + defname, "stackLimit")
    try:
        limit = max(1, int(float(limit)))
    except (TypeError, ValueError):
        limit = count
    ops, left, k = [], count, 0
    while left > 0:
        n = min(left, limit)
        ops.append("%s:%d,%d,%d" % (defname, x0 + col + k // rows, z0 - k % rows, n))
        left, k = left - n, k + 1
    t.bridge_call("jawa/spawn_batch", ops=";".join(ops))
    return col + (k + rows - 1) // rows


def _saves_stat(saves):
    if not saves:
        return None
    try:
        return {f: os.stat(os.path.join(saves, f)).st_mtime for f in os.listdir(saves) if f.endswith(".rws")}
    except OSError:
        return None


def _foreign_save(t, name, made_by, **load_args):
    """Load a save that this range does not make (a save of play, a save made before the mod). A save not yet made spoils the scene
    (UNMEASURED); it is no failure of the mod's bar (the rule "spoiled is not failed": sc_whole_journey read FAIL for it, 2026-12-12)."""
    ld = t.bridge_call("rimworld/load_game_ready", saveName=name, timeoutMs=240000, **load_args)
    if t._guard() and not (ld or {}).get("success", False):
        raise ExpectationFailed("UNMEASURED: the save %s did not load (%s); it is made by: %s" % (name, str(ld)[:120], made_by))
    if t._guard():
        # A player faction with no name opens Dialog_NamePlayerFactionAndSettlement at 4.3 game days, and that window pauses
        # the game: both journey runs read 'the range clock stopped' at tick 258200 (ArchSmall rehearsal 2026-12-14). The
        # colony is named as a player answers that prompt (jawa/name_colony, idempotent).
        named = t.bridge_call("jawa/name_colony", factionName="Journey Colony", settlementName="Journey Home") or {}
        if named.get("success") is not True:
            raise ExpectationFailed("UNMEASURED: the colony of the save %s could not be named: %s" % (name, str(named)[:120]))
    return ld


JOURNEY_HELD = ["storyteller", "random mental states", "random diseases", "ancient drone traps (removed from the start save)",
                "wild animals (removed from the start save; the wild spawner blocked after each load)",
                "colonists' food and FlowWorks thirst (the harness tops them up; each top-up counted on the row)"]
# FlowWorks' thirst is left on: switching it off (its own Reapply, which takes RM_Thirst off live pawns) and then the harness's
# need read hung the bridge's jawa/pawn_need on the game's main thread twice (journey runs 8 and 9, 2026-12-13); with it on and
# the harness topping up food and water, runs 5 and 6 advanced to their end.


STOCK_SHELF = "ShelfSmall"     # vanilla, building.preventDeteriorationOnTop: a thing stored on it never deteriorates
SHELVED_STOCK = ("ComponentIndustrial",)


def _stock_on_shelves(t, defs=SHELVED_STOCK):
    """The colony's components on small shelves, as a player stores them (staging, before START_MARK). A stack on open ground
    deteriorates, and the game destroys the whole stack at 0 HP: journey run 12 (2026-12-13) stocked 14 components at HP 70,
    read HP 38 after 3.6 days, and found none on the map when the smelter's Refurbished order came on day 17, so that repair
    could never get its 5 components (a SITE fault, read from Autosave-6 of that run). Each stack is taken up, a small shelf
    built on its cell and the same count laid back on it; a stack already on a shelf stays. -> [(def, x, z, count)]. A stack
    not on a shelf after it, or a count changed, spoils the start (UNMEASURED)."""
    out = []
    for d in defs:
        rows = (t.bridge_call("jawa/list_things", defName=d, limit=200) or {}).get("things") or []
        before = sum(int(r.get("stackCount") or 1) for r in rows)
        for r in rows:
            x, z, n = int(r["x"]), int(r["z"]), int(r.get("stackCount") or 1)
            if not _things_at(t, STOCK_SHELF, x, z, r=0):
                t.bridge_call("jawa/destroy_batch", rects="%d,%d,1,1" % (x, z), categories="Item")
                t.bridge_call("jawa/build_batch", ops="%s:%d,%d" % (STOCK_SHELF, x, z), stuff="Steel", faction="player")
                t.bridge_call("jawa/spawn_batch", ops="%s:%d,%d,%d" % (d, x, z, n))
            out.append((d, x, z, n))
        if not _live(t):
            continue
        rows = (t.bridge_call("jawa/list_things", defName=d, limit=200) or {}).get("things") or []
        bare = [(r.get("x"), r.get("z")) for r in rows if not _things_at(t, STOCK_SHELF, int(r["x"]), int(r["z"]), r=0)]
        after = sum(int(r.get("stackCount") or 1) for r in rows)
        if bare or after != before:
            raise ExpectationFailed("UNMEASURED: staging: %s not shelved at %s, or its count moved %d -> %d" % (
                d, bare, before, after))
    return out


def _whole_start(t, sid):
    """The journeys' start: the save of WHOLE_START_SAVE as it was made, every line on and every setting shipped, no project of
    this mod finished, the factory mod's floor research done, the ruin holding the three, three colonists and the stock, its
    components on small shelves (_stock_on_shelves). The save's own research stands: no reset (a reset would take away the
    factory research the colony has)."""
    _proof(t, "Loaded")                  # this mod is loaded: its proof type answers, before anything is loaded
    _foreign_save(t, WHOLE_START_SAVE, WHOLE_START_MAKER)
    _hold_after_load(t)
    t._wm_shelved = _stock_on_shelves(t)
    ms = _start(t, sid, reset=False)
    _journey_home(t)
    started = [p for p, _ in _projects_all(t, ms) if _researched(t, p)]
    if started:
        raise ExpectationFailed("start: projects of this mod already finished: %s" % started)
    if not _researched(t, FACTORY_RESEARCH[0]):
        raise ExpectationFailed("start: the factory floor's research %s is not done in the save" % FACTORY_RESEARCH[0])
    found = {r["def"]: r for r in _mod_things(t, ms) if r["ruin"]}
    need = {_line(t, ms, "smelter")["wrecked"], _line(t, ms, "powercell")["wrecked"], COMPONENT}
    if need - set(found):
        raise ExpectationFailed("start: the ruin lacks %s" % sorted(need - set(found)))
    cols = (t.bridge_call("rimworld/list_colonists", currentMapOnly=True) or {}).get("colonists") or []
    if _live(t) and len(cols) < JOURNEY_COLONISTS:
        raise ExpectationFailed("start: %d colonists, not %d" % (len(cols), JOURNEY_COLONISTS))
    t._wm_found = found
    t.mark_log()
    return ms


def _carry_home(t, rec, key, wid, at, to):
    """By orders: Uninstall the wreck where it stands, then the install blueprint of its carried form at `to`. -> the id of the
    Wrecked machine standing at `to`."""
    ms = t._wm_ms
    d = _line(t, ms, key)["wrecked"]
    _designate(t, "Uninstall", wid, at=at)

    def carried():
        # a MinifiedThing row names no inner id (read live, 2026-12-13: id, def, label "Wrecked automated smelter", x, z): the
        # carried form is the one lying where the wreck stood, or one whose row names the wreck's id
        rows = (t.bridge_call("jawa/list_things", defName="MinifiedThing", limit=200) or {}).get("things") or []
        return next((r for r in rows if str(wid) in str(r) or r.get("x") is not None
                     and max(abs(int(r["x"]) - int(at[0])), abs(int(r["z"]) - int(at[1]))) <= 3), None)

    mini, ticks = _jwait(t, rec, carried, UNINSTALL_DAYS)
    if not mini:
        raise ExpectationFailed("the %s wreck was not uninstalled into a carried form in %s days" % (key, UNINSTALL_DAYS))
    r = t.bridge_call("jawa/install_blueprint", thing=mini["id"], x=to[0], z=to[1], rot=_facing(t, d, "south")) or {}
    if not r.get("success"):
        raise ExpectationFailed("the install blueprint of the %s wreck was refused at %s: %s" % (key, to, str(r)[:200]))

    def standing():
        return next((th["id"] for th in _things_at(t, d, to[0], to[1]) if _level(t, th["id"]) == "Wrecked"), None)

    tid, ticks2 = _jwait(t, rec, standing, INSTALL_DAYS)
    if not tid:
        raise ExpectationFailed("no Wrecked %s stands at %s %s days after its install order" % (key, to, INSTALL_DAYS))
    rec["steps"].append(("carried", key, ticks, ticks2))
    return tid


def _study_until(t, rec, key, tid, defname, label):
    """Study switched on once on the machine; the researcher studies it by himself until the study is complete."""
    if _study(t, defname).get("status") == "complete":
        rec["steps"].append(("study already complete", key, label))
        return 0
    if not _study_on(t, tid):
        raise ExpectationFailed("the %s machine (%s) offers no study" % (key, label))
    done, ticks = _jwait(t, rec, lambda: _study(t, defname).get("status") == "complete", STUDY_DAYS)
    if not done:
        raise ExpectationFailed("the study of the %s machine (%s) did not complete in %d days: %s" % (
            key, label, STUDY_DAYS, str(_study(t, defname))[:160]))
    rec["steps"].append(("studied", key, label, ticks))
    return ticks


def _research_until(t, rec, key, project):
    """The research tab's choice of the project; the researchers finish it at their benches."""
    r = _research_row(t, project)
    if not r.get("analyzedThingsRequirementsMet"):
        raise ExpectationFailed("the project %s of the %s line is not open after its study: %s" % (project, key, str(r)[:200]))
    _choose_project(t, project)
    prog = []

    def done():
        row = (_research_row(t, project).get("result") or {})
        prog.append(row.get("progress"))
        return row.get("isFinished")

    ok, ticks = _jwait(t, rec, done, BENCH_DAYS_MAX, step=15000)
    if not ok:
        raise ExpectationFailed("the researchers did not finish %s in %d days: progress %s" % (project, BENCH_DAYS_MAX, prog[-8:]))
    rec["steps"].append(("researched", key, project, ticks))
    return ticks


def _repair_until(t, rec, sid, key, tid, want, mid_save=False):
    """The repair order on the machine; colonists haul and work; with mid_save, a save and a reload in the middle of the repair,
    read before and after. Ends at the level `want` or REPAIR_DAYS."""
    _give_repair(t, tid)
    if mid_save:
        # the save is made while colonists work on the machine (the proof type's Repair record reads "working"), as
        # scene_repair_on_machine makes it: a fixed 5000 ticks found the Kludged repair already done (run 5, 2026-12-13)
        working, _ = _jwait(t, rec, lambda: (_proof(t, "Repair", tid) or [{}])[0].get("_word") == "working", 1, step=250)
        if not working:
            raise ExpectationFailed("the %s repair never read working in a day: %s" % (key, _proof(t, "Repair", tid)))
        before = (_level(t, tid), (_proof(t, "Repair", tid) or [{}])[0].get("_word"), _inspect(t, tid)[:200])
        t.bridge_call("rimworld/save_game", saveName=sid + "_mid")
        _foreign_save(t, sid + "_mid", "this chain, a moment before")
        _hold_after_load(t)
        cell = t.__dict__.setdefault("_wm_pos", {}).get(tid, t.anchor)
        tid = _machine_at(t, key, cell)
        after = (_level(t, tid), (_proof(t, "Repair", tid) or [{}])[0].get("_word"), _inspect(t, tid)[:200])
        same_cell = [th for d in _levels_of(_line(t, t._wm_ms, key)) if d for th in _things_at(t, d, *cell)]
        rec["reload"] = {"before": before, "after": after, "machines_at_cell": len(same_cell)}
        if after[:2] != before[:2] or len(same_cell) != 1:
            raise ExpectationFailed("after the reload in the middle of the repair: level and repair %s -> %s, %d machines at "
                                    "the cell" % (before[:2], after[:2], len(same_cell)))
    cell = t.__dict__.setdefault("_wm_pos", {}).get(tid, t.anchor)
    lvl, ticks = _jwait(t, rec, lambda: _level(t, _machine_at(t, key, cell)) == want, REPAIR_DAYS)
    if not lvl:
        now = _machine_at(t, key, cell)
        raise ExpectationFailed("the %s machine reads %s, not %s, %d days after its repair order: %s" % (
            key, _level(t, now), want, REPAIR_DAYS, _inspect(t, now)[:160]))
    rec["steps"].append(("repaired", key, want, ticks))
    t.screenshot(name="%s_%s_%s" % (sid, key, want), rect=(cell[0] - 5, cell[1] - 5, 11, 11))
    return _machine_at(t, key, cell)


def _journey(t, sid, first, second, study_in_ruin=False):
    """By orders only, from the start save. The first order: carry both wrecks home (the smelter onto factory floor that the
    colonists lay), study each, research each first project, repair both to Kludged with a save and a reload in the middle of
    the first repair, study both again, research both second projects, allow the component, repair `first` to Refurbished and
    read `second`'s last order. The second order (study_in_ruin): allow the component first, study both where they stand in
    the ruin with a save and a reload in the middle of a study, then carry them home and go on as the first. Returns {line:
    (level, last order reason)}; the reads and steps are on t._wm_journey."""
    ms = t._wm_ms
    x, z = t.anchor
    rec = t._wm_journey = {"steps": [], "reads": []}
    found = t._wm_found
    wd = {k: _line(t, ms, k)["wrecked"] for k in JOURNEY_LINES}
    wreck = {k: found[wd[k]]["id"] for k in JOURNEY_LINES}
    pos = {k: (found[wd[k]]["x"], found[wd[k]]["z"]) for k in JOURNEY_LINES}
    home = {"smelter": (x, z), "powercell": (x + 8, z)}
    comp = found[COMPONENT]
    for k in JOURNEY_LINES:
        rec["reads"].append(_what_next(t, wreck[k], k, "found in the ruin"))
    if study_in_ruin:
        t.bridge_call("jawa/set_forbidden", rect="%s,%s,1,1" % (comp["x"], comp["z"]), forbidden=False)
        rec["steps"].append(("component allowed", comp["x"], comp["z"]))
        for k in (first, second):
            if not _study_on(t, wreck[k]):
                raise ExpectationFailed("the %s wreck offers no study where it stands in the ruin" % k)
        prog, ticks = _jwait(t, rec, lambda: (_study(t, wd[first]).get("timesDone") or 0) >= 1, STUDY_DAYS)
        if not prog:
            raise ExpectationFailed("the study of the %s wreck in the ruin did not rise in %d days" % (first, STUDY_DAYS))
        before = {k: _study(t, wd[k]) for k in JOURNEY_LINES}
        t.bridge_call("rimworld/save_game", saveName=sid + "_mid")
        _foreign_save(t, sid + "_mid", "this chain, a moment before")
        _hold_after_load(t)
        after = {k: _study(t, wd[k]) for k in JOURNEY_LINES}
        keyf = lambda r: (r.get("status"), r.get("timesDone"), r.get("progress"))
        rec["reload"] = {k: [keyf(before[k]), keyf(after[k])] for k in JOURNEY_LINES}
        if any(keyf(before[k]) != keyf(after[k]) for k in JOURNEY_LINES):
            raise ExpectationFailed("the study's progress changed over the reload: %s" % rec["reload"])
        for k in (first, second):
            done, ticks = _jwait(t, rec, lambda: _study(t, wd[k]).get("status") == "complete", STUDY_DAYS)
            if not done:
                raise ExpectationFailed("the study of the %s wreck in the ruin did not complete" % k)
            rec["steps"].append(("studied in the ruin", k, ticks))
    refused = _order_floor(t, FACTORY_FLOOR, x - 4, z - 4, 8, 8)
    if refused:
        raise ExpectationFailed("the factory floor order was refused on %d cells: %s" % (len(refused), refused[:3]))
    laid, ticks = _jwait(t, rec, lambda: (t.bridge_call("jawa/get_terrain_batch", rects="%d,%d,8,8" % (x - 4, z - 4)) or {})
                         .get("distinctTerrains") == [FACTORY_FLOOR], FLOOR_DAYS)
    if not laid:
        raise ExpectationFailed("the colonists did not lay the factory floor in %d days" % FLOOR_DAYS)
    rec["steps"].append(("floor laid", ticks))
    mid = {}
    for k in ("smelter", "powercell"):
        mid[k] = _carry_home(t, rec, k, wreck[k], pos[k], home[k])
        t.__dict__.setdefault("_wm_pos", {})[mid[k]] = home[k]
        rec["reads"].append(_what_next(t, mid[k], k, "at home, Wrecked"))
    if study_in_ruin:
        for k in JOURNEY_LINES:
            p = [pp for s_, pp in _projects(t, k) if s_ == "1"][0]
            if not _research_row(t, p).get("analyzedThingsRequirementsMet"):
                raise ExpectationFailed("the study done in the ruin does not count at home: %s is locked" % p)
    for step, want in (("1", "Kludged"), ("2", "Refurbished")):
        for k in (first, second):
            lvl_def = _line(t, ms, k)["wrecked" if step == "1" else "kludged"]
            _study_until(t, rec, k, mid[k], lvl_def, "step %s" % step)
            rec["reads"].append(_what_next(t, mid[k], k, "step %s, studied" % step))
            p = [pp for s_, pp in _projects(t, k) if s_ == step][0]
            _research_until(t, rec, k, p)
            rec["reads"].append(_what_next(t, mid[k], k, "step %s, researched" % step))
            if step == "1":
                mid[k] = _repair_until(t, rec, sid, k, mid[k], want, mid_save=(k == first and not study_in_ruin))
        if step == "2":
            if not study_in_ruin:
                t.bridge_call("jawa/set_forbidden", rect="%s,%s,1,1" % (comp["x"], comp["z"]), forbidden=False)
                rec["steps"].append(("component allowed", comp["x"], comp["z"]))
            mid[first] = _repair_until(t, rec, sid, first, mid[first], want)
    ends = {}
    for k in JOURNEY_LINES:
        mid[k] = _machine_at(t, k, home[k])
        present, ok, reason, _ = _repair_order(t, mid[k])
        ends[k] = (_level(t, mid[k]), reason if not ok else "")
        rec["reads"].append(_what_next(t, mid[k], k, "end"))
    return ends


def _journey_readable(rec):
    """The bar's 'the player can tell what the machine needs next', read from the journey's reads: found and at home, the wreck
    offers study or its repair order names the research; after the first research its repair order is available; after the
    second, it is available or names only the missing component."""
    bad = []
    for r in rec.get("reads") or []:
        present, ok, reason = r["order"]
        if r["step"] in ("found in the ruin", "at home, Wrecked") and r["level"] == "Wrecked" and not r["study"] \
                and "research" not in reason.lower() and not ok:
            bad.append("%s %s: no study offered and the order names no research (%s)" % (r["line"], r["step"], reason[:80]))
        if r["step"] == "step 1, researched" and not ok or r["step"] == "step 2, researched" and not ok \
                and "component" not in reason.lower():
            bad.append("%s %s: the repair order is %s: %s" % (r["line"], r["step"], "missing" if not present else "unavailable",
                                                             reason[:80]))
    return bad


@suite.chain("scene_whole_journey", tick_cap=60 * 60000)
def scene_whole_journey(t):
    """sc_whole_journey (whole_journey), owner_review: from a starting save of play, by orders only, the smelter and the power
    cell are carried home, studied, researched and repaired to Kludged (a reload mid-repair), studied again, researched again, the
    component allowed, the smelter repaired to Refurbished; the cell's last order names the missing component; at each step the
    machine tells what it needs next; no error of this mod in the log; a capture at each change of level. Control: the
    state-changing calls after the start are orders, clock, saves and loads and the player acts of PLAYER_ACT_FORMS only (the
    call record of _CallRecorder). Not read by this script: the Kludged smelter making steel and the cell lighting a lamp (the
    row's expect names them; sc_levels_do_their_work and sc_cell_and_emanator read them on staged machines)."""
    st = {}
    with t.component("start_whole_journey"):
        if _live(t):
            t._wm_ms = _whole_start(t, "sc_whole_journey")
            START_MARK(t, "sc_whole_journey")
            _record_calls(t)
    with t.component("journey_ends_refurbished_and_named"):
        if _live(t):
            st["ends"] = ends = _journey(t, "sc_whole_journey", "smelter", "powercell")
            rec = t._wm_journey
            t._current.detail = "ends %s; steps %s; reload %s" % (ends, rec["steps"], rec.get("reload"))
            if ends.get("smelter", (None,))[0] != "Refurbished" or ends.get("powercell", (None,))[0] != "Kludged" \
                    or "component" not in ends.get("powercell", ("", ""))[1].lower():
                raise ExpectationFailed("journey ended %s" % ends)
            errs = _log_errors_naming_mod(t)
            if errs:
                raise ExpectationFailed("log errors of this mod: %s" % errs[:3])
    with t.component("machine_tells_what_it_needs"):
        if _live(t):
            bad = _journey_readable(t._wm_journey)
            t._current.detail = "reads %s" % [(r["line"], r["step"], r["level"], r["order"][1], r["order"][2][:60], r["study"])
                                               for r in t._wm_journey["reads"]]
            if bad:
                raise ExpectationFailed("; ".join(bad))
    with t.component("control_orders_only"):
        if _live(t):
            bad = _state_calls(t)
            t._current.detail = "%d calls recorded after the start; harness food top-ups %d: %s" % (
                len(getattr(t.session, "calls", []) or []), len(_top_ups(t)), _top_ups(t)[:12])
            t.bridge_call("jawa/wild_spawner_block", action="release")
            if bad:
                raise ExpectationFailed("state-changing calls that play could not make: %s" % bad[:6])


@suite.chain("scene_whole_second_order", tick_cap=60 * 60000)
def scene_whole_second_order(t):
    """sc_whole_second_order (whole_journey): from the same starting save, in a second order (the component allowed first, both
    wrecks studied where they stand in the ruin with a reload in the middle of a study, then carried home, the power cell repaired
    before the smelter), the run ends with the machines swapped: the cell Refurbished, the smelter Kludged naming the missing
    component; the study done in the ruin counts at home; the study's progress is the same after the reload. Control: the two
    runs' end states differ only in which machine got the component."""
    st = {}
    with t.component("start_whole_second_order"):
        if _live(t):
            t._wm_ms = _whole_start(t, "sc_whole_second_order")
            START_MARK(t, "sc_whole_second_order")
            _record_calls(t)
    with t.component("second_order_ends_swapped"):
        if _live(t):
            st["ends"] = ends = _journey(t, "sc_whole_second_order", "powercell", "smelter", study_in_ruin=True)
            rec = t._wm_journey
            t._current.detail = "ends %s; steps %s; reload %s" % (ends, rec["steps"], rec.get("reload"))
            if ends.get("powercell", (None,))[0] != "Refurbished" or ends.get("smelter", (None,))[0] != "Kludged" \
                    or "component" not in ends.get("smelter", ("", ""))[1].lower():
                raise ExpectationFailed("second order ended %s" % ends)
    with t.component("control_end_states_differ_only_by_component"):
        if _live(t):
            first = {"smelter": "Refurbished", "powercell": "Kludged"}
            got = {k: v[0] for k, v in st["ends"].items()}
            if {k: first[k] for k in got} == got or set(got.values()) != set(first.values()):
                raise ExpectationFailed("end states %s against the first run's %s" % (got, first))
            t._current.detail = "end states %s against the first run's %s" % (got, first)
            bad = _state_calls(t)
            t.bridge_call("jawa/wild_spawner_block", action="release")
            if bad:
                raise ExpectationFailed("state-changing calls that play could not make: %s" % bad[:6])


# --------------------------------------------------------------------------- interactions

@suite.chain("scene_uninstall_during_repair")
def scene_uninstall_during_repair(t):
    """sc_uninstall_during_repair (wreck_comes_home x repair_on_the_machine): Uninstall during a repair cancels it first, the
    delivered materials lie where the cell stood, the cell is carried Wrecked and installed, and a new order is accepted.
    Control: the same cell with its repair complete is carried Kludged and gives nothing back."""
    st = {}
    x, z = t.anchor
    with t.component("start_uninstall_during_repair"):
        if _live(t):
            t._wm_ms = ms = _start(t, "sc_uninstall_during_repair")
            _finish_first(t, "powercell")
            st["c"] = _build(t, _line(t, ms, "powercell")["wrecked"], x - 6, z)
            st["c2"] = _build(t, _line(t, ms, "powercell")["wrecked"], x + 6, z)
            _items(t, "Steel", x, z - 8, 400)
            _items(t, "ComponentIndustrial", x + 2, z - 8, 20)
            _colonist(t, x, z - 6)
            _give_repair(t, st["c"])
            # advance-for: the first delivery to the repair, ended on its tick (it was up to 60 stops of 500 ticks)
            _until(t, 30000, _stage_reached("delivered", st["c"]))
            if not (_proof(t, "Repair", st["c"]) or [{}])[0].get("delivered"):
                raise ExpectationFailed("start: no materials delivered to the cell's repair")
            st["deliv"] = (_proof(t, "Repair", st["c"]) or [{}])[0].get("delivered")
            START_MARK(t, "sc_uninstall_during_repair")
    with t.component("uninstall_cancels_and_gives_back"):
        if _live(t):
            _designate(t, "Uninstall", st["c"])
            # advance-for: the uninstall, ended on the tick the cell leaves its place (the colonist may be mid-haul when the
            # order is given; it was up to 5 stops of 1,500 ticks)
            _until(t, 7500, _spawned(st["c"], False))
            mini = (_carried_forms(t) or [{}])[0].get("id")
            near = {d: _count(t, d, "%d,%d,7,7" % (x - 9, z - 3)) for d in ("Steel", "ComponentIndustrial")}
            if not mini:
                raise ExpectationFailed("the cell was not carried")
            r = t.bridge_call("jawa/install_blueprint", thing=mini, x=x - 6, z=z + 10) or {}
            # the machine of this mod that stands there, not the first thing listed in the rect: on a fresh map a rock or a
            # chunk lies there too, and its level reads 'none' (seen live, 2026-11-27). The wait ends at the reading.
            if mini and (r or {}).get("success"):
                _until(t, 10000, _gone(mini))   # advance-for: the install, ended on the tick the carried form is used up
            stood = [th for th in (t.bridge_call("jawa/list_things", rect="%d,%d,5,5" % (x - 8, z + 8), limit=30) or {}).get("things") or []
                     if str(th.get("def") or th.get("defName") or "").startswith("RM_WM_")]
            lvl = _level(t, stood[0]["id"]) if stood else None
            if not any(near.values()) or lvl != "Wrecked":
                raise ExpectationFailed("delivered %s; near the old cell %s; installed level %r (%s)" % (st["deliv"], near, lvl, str(r)[:80]))
            present, ok, reason, _ = _repair_order(t, stood[0]["id"])
            if not ok:
                raise ExpectationFailed("a new repair order on the moved cell is unavailable: %s" % reason)
    with t.component("control_complete_repair_carried_kludged"):
        if _live(t):
            _give_repair(t, st["c2"])
            if _wait_level(t, st["c2"], "Kludged", 3) != "Kludged":
                raise ExpectationFailed("the control cell's repair did not complete")
            before = _count(t, "Steel")
            _designate(t, "Uninstall", st["c2"])
            rows = []
            for _ in range(5):                 # the wait ends at the reading, as in the row above
                t.wait_ticks(1500)
                rows = [r for r in _carried_forms(t) if "Kludged" in str(r)]
                if rows:
                    break
            if _count(t, "Steel") != before or not any("Kludged" in str(r) for r in rows):
                raise ExpectationFailed("a complete repair gave materials back or was not carried Kludged: %s" % str(rows)[:160])


@suite.chain("scene_repair_needs_ground")
def scene_repair_needs_ground(t):
    """sc_repair_needs_ground (wreck_comes_home x repair_on_the_machine), rule R_ground: on a plain floor the order is unavailable
    and names factory floor; on factory floor it is available; factory floor laid under a standing wreck by a colonist makes it
    available with the wreck unchanged; a wreck carried onto factory floor installs and its order is available. Control: a wrecked
    power cell on the plain floor has its order available."""
    st = {}
    x, z = t.anchor
    with t.component("start_repair_needs_ground"):
        if _live(t):
            t._wm_ms = ms = _start(t, "sc_repair_needs_ground")
            # "The factory mod's first research finished by play in the starting save": research is never in a bay of the
            # quiet range (each read's start resets it), so the start finishes it, as _finish_first does for this mod's.
            t.bridge_call("jawa/research_finish_project", project=FACTORY_RESEARCH[0], doCompletionDialog=False,
                          doCompletionLetter=False)
            if not _researched(t, FACTORY_RESEARCH[0]):
                raise ExpectationFailed("start: the factory mod's first research %s did not finish" % FACTORY_RESEARCH[0])
            _finish_first(t, "smelter")
            _finish_first(t, "powercell")
            st["a"] = _ground_wreck(t, "smelter", x - 12, z, terrain=PLAIN_FLOOR)
            st["b"] = _ground_wreck(t, "smelter", x, z, terrain=FACTORY_FLOOR)
            st["c"] = _ground_wreck(t, "smelter", x + 12, z, terrain=PLAIN_FLOOR)
            st["cell"] = _ground_wreck(t, "powercell", x - 12, z + 12, terrain=PLAIN_FLOOR)
            _floor(t, FACTORY_FLOOR, x - 4, z + 10, 8, 8)
            _items(t, "Steel", x, z - 8, 600)
            st["pid"] = _colonist(t, x, z - 6)
            START_MARK(t, "sc_repair_needs_ground")
    with t.component("plain_floor_refused_factory_floor_open"):
        if _live(t):
            a = _repair_order(t, st["a"])
            b = _repair_order(t, st["b"])
            if a[1] or "floor" not in a[2].lower() or not b[1]:
                raise ExpectationFailed("plain floor order %s, factory floor order %s" % (a[:3], b[:3]))
    with t.component("floor_laid_under_standing_wreck"):
        if _live(t):
            refused = _order_floor(t, FACTORY_FLOOR, x - 15, z - 3, 7, 7)
            if refused:
                raise ExpectationFailed("the floor order under the standing wreck was refused at %d cells: %s"
                                        % (len(refused), refused[:3]))
            # advance-for: the floor, ended on the tick its last cell is laid (it was up to 24 stops of 2,500 ticks)
            _until(t, 60000, _laid(FACTORY_FLOOR, x - 15, z - 3, 7, 7))
            if _level(t, st["a"]) != "Wrecked" or not _repair_order(t, st["a"])[1]:
                ground = (t.bridge_call("jawa/get_terrain_batch", rects="%d,%d,7,7" % (x - 15, z - 3)) or {}).get("distinctTerrains")
                skill = (t.bridge_call("jawa/set_pawn_skill", pawn=st.get("pid"), skill="Construction") or {}).get("levelRaw")
                raise ExpectationFailed("floor under the standing wreck: order %s, level %r, ground now %s, colonist's job %s, "
                                        "Construction %s" % (_repair_order(t, st["a"])[:3], _level(t, st["a"]), ground,
                                                             _job(t, st.get("pid"))[:80], skill))
    with t.component("carried_onto_factory_floor"):
        if _live(t):
            _designate(t, "Uninstall", st["c"])
            # advance-for: the uninstall, ended on the tick the wreck leaves its place (it was up to 8 stops of 1,000 ticks)
            _until(t, 8000, _spawned(st["c"], False))
            mini = next((r_.get("id") for r_ in _carried_forms(t) if "Wrecked" in str(r_)), None)
            if not mini:
                raise ExpectationFailed("the wreck on the plain floor was not uninstalled into a carried form in 8000 ticks")
            r = t.bridge_call("jawa/install_blueprint", thing=mini, x=x, z=z + 14) or {}
            if not r.get("success"):
                raise ExpectationFailed("the wreck could not be placed on factory floor: %s" % str(r)[:200])
            # The wait ends at the reading: the colonist first finishes the floor frames ordered under the standing wreck
            # (its job read FinishFrame when one fixed wait of 8000 ticks ran out, ArchSmall rehearsal 2026-12-14), then
            # installs. One clock run up to a day, as the floor's own wait above.
            _until(t, 60000, _gone(mini))   # advance-for: the install, ended on the tick the carried form is used up
            stood = [r_ for r_ in (t.bridge_call("jawa/list_things", rect="%d,%d,5,5" % (x - 2, z + 12), limit=10) or {}).get("things") or []
                     if str(r_.get("def", "")).startswith("RM_WM_")]      # the mod's machine, not the first thing in the rect
            if not stood or not _repair_order(t, stood[0]["id"])[1]:
                raise ExpectationFailed("the carried wreck did not install on factory floor with its order available: at the "
                                        "cell %s, order %s, the colonist's job %s" % (
                                            [r_.get("def") for r_ in stood], _repair_order(t, stood[0]["id"])[:3] if stood else None,
                                            _job(t, st.get("pid"))[:80]))
    with t.component("control_cell_needs_no_floor"):
        if _live(t):
            c = _repair_order(t, st["cell"])
            if not c[1]:
                raise ExpectationFailed("the wrecked cell on a plain floor: order unavailable (%s): the ground rule refuses all" % c[2])


def _loaded(t, package):
    """True when `package` is in the loaded mod list, False when it is not, None when the list cannot be read."""
    r = t.bridge_call("jawa/running_mods") or {}
    mods = r.get("mods") or r.get("running") or []
    if not mods:
        return None
    return any(package.lower() == str(m.get("packageId") if isinstance(m, dict) else m).lower() for m in mods)


@suite.chain("scene_study_without_research_reinvented")
def scene_study_without_research_reinvented(t):
    """sc_study_without_research_reinvented (study_opens_research): on a tier of the small list without Research Reinvented, the
    wreck still offers the base game's study, the first project is locked naming the wreck, the researcher studies it by himself,
    and the project opens and is finished at the bench. Control: study never turned on, the bench alone opens nothing."""
    st = {}
    with t.component("start_study_without_research_reinvented"):
        if _live(t):
            _proof(t, "Loaded")                  # the row's start: the mod's proof type answers
            rr = _loaded(t, RR_PACKAGE)
            if rr is not False:
                raise ExpectationFailed("start: Research Reinvented is %s in the loaded list (this scene runs on a tier without it)"
                                        % ("loaded" if rr else "UNREAD"))
            st.update(_study_stage(t, "sc_study_without_research_reinvented"))
            START_MARK(t, "sc_study_without_research_reinvented")
    _study_flow(t, st, second_needs_no_study=False)


@suite.chain("scene_cannery_tier")
def scene_cannery_tier(t):
    """sc_cannery_tier (only_by_repair, levels_of_function, repair_on_the_machine): on the small list plus Vanilla Cooking
    Expanded, no level of the cannery is in the build menu before or after every project; the placement list holds its wreck; the
    Wrecked cannery offers nothing and has a carried form; Kludged offers a non-empty part of the donor's processes; Refurbished
    offers all of them and is slower than the factory mod's own; the wreck and the Kludged cannery offer their repair order.
    Control: the cannery's line off puts it in the build menu and takes its wreck off the placement list."""
    st = {}
    x, z = t.anchor
    with t.component("start_cannery_tier"):
        if _live(t):
            ms = t._wm_ms = _start(t, "sc_cannery_tier")
            can = _line(t, ms, "cannery")
            v, raw = _def_field(t, "ThingDef/" + can["original"], "defName")
            if not v:
                raise ExpectationFailed("start: the cannery's def %s is not loaded (Vanilla Cooking Expanded?): %s" % (can["original"], str(raw)[:120]))
            done = [p for p in FACTORY_RESEARCH if _researched(t, p)]
            if done:
                raise ExpectationFailed("start: research already finished: %s" % done)
            START_MARK(t, "sc_cannery_tier")
    with t.component("cannery_not_in_menu_before_or_after_research"):
        if _live(t):
            can = _line(t, t._wm_ms, "cannery")
            before = [d for d in _levels_of(can) if _menu_visible(t, d)]
            t.bridge_call("jawa/research_bulk", mode="finish_all")
            after = [d for d in _levels_of(can) if _menu_visible(t, d)]
            if before or after:
                raise ExpectationFailed("cannery levels in the build menu: before %s, after %s" % (before, after))
            if can["wrecked"] not in [p["_word"] for p in _proof(t, "Placement")]:
                raise ExpectationFailed("the cannery's wreck is not in the placement list")
    with t.component("cannery_levels_do_their_work"):
        if _live(t):
            can = _line(t, t._wm_ms, "cannery")
            _floor(t, FACTORY_FLOOR, x - 22, z - 6, 44, 12)
            ids = {lvl: _build(t, can[lvl] if lvl != "original" else can["original"], x - 18 + 10 * i, z)
                   for i, lvl in enumerate(("wrecked", "kludged", "refurbished", "original"))}
            w, _ = _proc_names(t, ids["wrecked"])
            k, _ = _proc_names(t, ids["kludged"])
            r, _ = _proc_names(t, ids["refurbished"])
            o, _ = _proc_names(t, ids["original"])
            form, _ = _def_field(t, "ThingDef/" + can["wrecked"], "minifiedDef")
            sp_r, sp_o = _proof(t, "Speed", ids["refurbished"]), _proof(t, "Speed", ids["original"])
            orders = [_repair_order(t, ids[l])[0] for l in ("wrecked", "kludged")]
            bad = []
            if w or not form or form == "(null)":
                bad.append("Wrecked offers %s, carried form %r" % (w, form))
            if not k or not set(k) < set(o) or set(r) != set(o):
                bad.append("processes Kludged %s, Refurbished %s, Original %s" % (k, r, o))
            if not (sp_r and sp_o and float(sp_r[0]["_word"]) < float(sp_o[0]["_word"])):
                bad.append("Refurbished speed %s against the Original's %s" % (sp_r, sp_o))
            if not all(orders):
                bad.append("repair orders on the wreck and the Kludged cannery: %s" % orders)
            if bad:
                raise ExpectationFailed("; ".join(bad))
    with t.component("control_cannery_line_off"):
        if _live(t):
            can = _line(t, t._wm_ms, "cannery")
            try:
                _set_line(t, "cannery", False)
                if not _menu_visible(t, can["original"]):
                    raise ExpectationFailed("cannery line off: the cannery is not in the build menu (did its patches apply?)")
                if can["wrecked"] in [p["_word"] for p in _proof(t, "Placement")]:
                    raise ExpectationFailed("cannery line off: its wreck is still in the placement list")
            finally:
                _set_line(t, "cannery", True)


def _row_disagrees(row, kludged, refurbished):
    """The onboarding row against what the loaded game offers: the differences, or [] when they agree."""
    out = []
    want_k = set(x for x in row.get("kludged", "").split(",") if x)
    want_r = set(x for x in row.get("refurbished", "").split(",") if x)
    if want_k != set(kludged):
        out.append("kludged row %s, game %s" % (sorted(want_k), sorted(kludged)))
    if want_r != set(refurbished):
        out.append("refurbished row %s, game %s" % (sorted(want_r), sorted(refurbished)))
    return out


@suite.chain("scene_every_machine_onboarded")
def scene_every_machine_onboarded(t):
    """sc_every_machine_onboarded (levels_of_function, repair_on_the_machine, study_opens_research): a state read for every machine
    on the list: the first project locked naming its wreck; the wreck offers study and a repair order unavailable for research
    and available after it; Kludged offers its order to Refurbished; Wrecked offers nothing and gives no power; Kludged is a
    non-empty strict part of the donor's processes, Refurbished equals them and is slower; the loaded game equals the onboarding
    row. Control: the base game's electric smelter shows no study and no repair order; a planted copy of one row with a process
    removed is reported as disagreeing."""
    st = {}
    x, z = t.anchor
    with t.component("start_every_machine_onboarded"):
        if _live(t):
            t._wm_ms = ms = _start(t, "sc_every_machine_onboarded")
            _floor(t, FACTORY_FLOOR, x - 50, z - 50, 100, 100)
            _build(t, "VanometricPowerCell", x + 48, z + 48)
            st["ids"] = {}
            # Pitch 8 between levels and 12 between rows: the widest machine is the autofarmer (7 x 3), the deepest 5. A pitch of
            # 4 let build_batch put each level over the one before it, and six lines lost three of their four machines (seen live
            # on a fresh map, 2026-11-27: alloyforge, assembler, autofarmer, granulator, machiningbay, neutroamine).
            for i, (key, m) in enumerate(sorted(ms.items())):
                for j, lvl in enumerate(("wrecked", "kludged", "refurbished", "original")):
                    d = m.get(lvl) if lvl != "original" else m.get("original")
                    st["ids"][(key, lvl)] = _build(t, d, x - 46 + (i % 3) * 32 + j * 8, z - 46 + (i // 3) * 12)
            st["elec"] = _build(t, "ElectricSmelter", x + 40, z + 40)
            started = [p for k in ms for _, p in _projects(t, k) if _researched(t, p)]
            if started:
                raise ExpectationFailed("start: restoration projects already finished: %s" % started)
            START_MARK(t, "sc_every_machine_onboarded")
    with t.component("every_machine_reads_as_its_row"):
        if _live(t):
            bad, st["rows"] = [], {}
            for key, m in sorted(t._wm_ms.items()):
                ids = {lvl: st["ids"][(key, lvl)] for lvl in ("wrecked", "kludged", "refurbished", "original")}
                p1 = [p for s_, p in _projects(t, key) if s_ == "1"]
                lock = _research_row(t, p1[0]) if p1 else {}
                names = [pp.get("defName") for pp in _study(t, m["wrecked"]).get("projects") or []]
                if not p1 or lock.get("analyzedThingsRequirementsMet") is not False or p1[0] not in names:
                    bad.append("%s: first project not locked by its wreck (%s, %s)" % (key, p1, names))
                study = any("study" in g[0].lower() for g in _gizmos(t, ids["wrecked"]))
                pre = _repair_order(t, ids["wrecked"])
                _finish_first(t, key)
                post = _repair_order(t, ids["wrecked"])
                kl = _repair_order(t, ids["kludged"])
                if not study or not pre[0] or pre[1] or "research" not in pre[2].lower() or not post[1] or not kl[0]:
                    bad.append("%s: study %s, order before %s, after %s, Kludged order %s" % (key, study, pre[:3], post[:3], kl[:2]))
                w, _ = _proc_names(t, ids["wrecked"])
                pn = t.bridge_call("jawa/power_net", thing=ids["wrecked"]) or {}
                k, _ = _proc_names(t, ids["kludged"])
                r, _ = _proc_names(t, ids["refurbished"])
                o, _ = _proc_names(t, ids["original"])
                if w or abs(pn.get("energyOutputPerTick") or 0) > 0:
                    bad.append("%s: Wrecked offers %s or gives power" % (key, w))
                # "a non-empty strict part of the donor's (or its one product)": a donor of one process keeps it at Kludged.
                part = set(k) < set(o) or (len(set(o)) == 1 and set(k) == set(o))
                if o and (not k or not part or set(r) != set(o)):
                    bad.append("%s: processes Kludged %s, Refurbished %s, Original %s" % (key, k, r, o))
                sr, so = _proof(t, "Speed", ids["refurbished"]), _proof(t, "Speed", ids["original"])
                if not (sr and so and float(sr[0]["_word"]) < float(so[0]["_word"])):
                    bad.append("%s: Refurbished speed %s, Original %s" % (key, sr, so))
                row = (_proof(t, "Onboarding", key) or [{}])[0]
                st["rows"][key] = (row, k, r)
                bad += ["%s: %s" % (key, d) for d in _row_disagrees(row, k, r)]
            if bad:
                raise ExpectationFailed("%d machines off their rows: %s" % (len(bad), bad[:20]))
    with t.component("control_electric_smelter_and_planted_row"):
        if _live(t):
            g = [g_[0] for g_ in _gizmos(t, st["elec"]) if "study" in g_[0].lower() or any(w_ in g_[0].lower() for w_ in REPAIR_GIZMO)]
            if g:
                raise ExpectationFailed("the base game's electric smelter offers %s: the read reports study or repair anywhere" % g)
            key, (row, k, r) = next(iter(sorted(st["rows"].items())))
            planted = dict(row)
            planted["refurbished"] = ",".join(sorted(r)[1:])
            if not _row_disagrees(planted, k, r):
                raise ExpectationFailed("a planted row with %s removed was not reported as disagreeing" % (sorted(r)[:1],))


@suite.chain("scene_caravan_wreck_home")
def scene_caravan_wreck_home(t):
    """sc_caravan_wreck_home (wreck_comes_home): on a map on another world tile, a wrecked autoloom is uninstalled, a caravan of two
    colonists and a pack animal loads it by their own work, travels home and arrives with it, and colonists install the same Wrecked
    autoloom at the home cell. Control: the same load with the pack animal and one colonist left out reads over capacity."""
    st = {}
    x, z = t.anchor
    with t.component("start_caravan_wreck_home"):
        if _live(t):
            t._wm_ms = ms = _start(t, "sc_caravan_wreck_home")
            home = (t.bridge_call("jawa/map_info") or {})
            st["home_tile"] = home.get("tile")
            _floor(t, PLAIN_FLOOR, x + 10, z - 3, 8, 7)
            _gen_map(t, ruin=False, near=st["home_tile"])
            away = t.bridge_call("jawa/map_info") or {}
            if away.get("tile") == st["home_tile"] or st["home_tile"] is None:
                raise ExpectationFailed("start: no second map on another tile (home %r, now %r)" % (st["home_tile"], away.get("tile")))
            ax, az = int(away.get("sizeX") or 200) // 2, int(away.get("sizeZ") or 200) // 2
            # The away map is no range map, so the quiet profile does not hold its wildlife: the crew fled and lay downed
            # and never came home (FleeAndCower, then Wait_Downed: ArchSmall rehearsal 2026-12-14). Its wild animals are
            # removed with no death, as the journey's start does, and none come back while the caravan runs (the block is
            # game-scoped; it ends at this chain's end, or by itself at the next load, the scene's restore).
            wild = t.bridge_call("jawa/destroy_bulk", filter="factionlessAnimals", dryRun=False) or {}
            block = t.bridge_call("jawa/wild_spawner_block", action="block", minutes=240) or {}
            if wild.get("success") is False or block.get("blocked") is not True:
                raise ExpectationFailed("UNMEASURED: start: the away map's wildlife was not held: removed %s, block %s"
                                        % (str(wild)[:120], str(block)[:120]))
            # With the wildlife gone the crew still fled and lay downed (ArchSmall rehearsal 2026-12-14 09:25): the storyteller
            # sends its incidents to the away map, a player map the range's quiet profile does not hold. The journey's hold
            # (storyteller, random mental states and diseases off, incident queue cleared, read back) holds it for the trip;
            # a load (the scene's restore) turns those settings back on.
            _hold_after_load(t)
            st["w"] = _build(t, _line(t, ms, "autoloom")["wrecked"], ax, az, faction="none")
            st["crew"] = [_colonist(t, ax + 3, az + 3, hauling=True), _colonist(t, ax + 4, az + 3, hauling=True)]
            r = t.bridge_call("jawa/spawn_pawn", kindDef="Muffalo", faction="player", x=ax + 5, z=az + 3)
            st["pack"] = (((r or {}).get("pawns") or [{}])[0]).get("id")
            if not st["pack"] or None in st["crew"] or _level(t, st["w"]) != "Wrecked":
                raise ExpectationFailed("start: wreck %r, crew %s, pack animal %r" % (st["w"], st["crew"], st["pack"]))
            START_MARK(t, "sc_caravan_wreck_home")
    with t.component("caravan_brings_the_wreck_home"):
        if _live(t):
            _designate(t, "Uninstall", st["w"])
            # advance-for: the uninstall, ended on the tick the wreck leaves its place (it was up to 40 stops of 500 ticks)
            _until(t, 20000, _spawned(st["w"], False))
            rows = (t.bridge_call("jawa/list_things", defName="MinifiedThing", limit=20) or {}).get("things") or []
            mini = rows[0] if rows else None
            if not mini:
                raise ExpectationFailed("the wreck was not uninstalled into a carried form")
            st["mini"] = mini["id"]
            st["one_carrier"] = t.bridge_call("jawa/caravan_mass", pawns=st["crew"][0], things=mini["id"]) or {}
            f = t.bridge_call("jawa/caravan_form_load", pawns=",".join(st["crew"] + [st["pack"]]), things=mini["id"], destTile=st["home_tile"]) or {}
            if not f.get("success") or f.get("over"):
                raise ExpectationFailed("the caravan did not start forming with the wreck: %s" % str(f)[:200])
            arrived, placed, steps = False, {}, []
            for _ in range(40):
                t.bridge_call("jawa/safe_advance", ticks=15000)
                loaded = _loaded_maps(t.bridge_call("jawa/set_current_map", mapId=-1))
                # what the step saw, for the fail below: the crew's job and the loaded maps' tiles (the bridge reads no
                # caravan; ArchSmall rehearsal 2026-12-13 failed after 40 steps with nothing named)
                steps.append((_job(t, st["crew"][0])[:30], sorted(m_.get("tile") for m_ in loaded if m_.get("tile") is not None)))
                if not any(m_.get("tile") == st["home_tile"] for m_ in loaded):
                    continue
                _go_to_tile(t, st["home_tile"])
                # The crew is home once a colonist of it stands on this map. The home cell is beside the crew, where it
                # entered: the range's bays are walled shut, and an install blueprint in this run's bay stood 48 h
                # with the wreck at the map's edge (rehearsal 2026-12-12).
                at = _pawn_cell(t, st["crew"][0])
                if at is None:
                    continue
                for home_cell in _home_cells_near(t, at):
                    placed = t.bridge_call("jawa/install_blueprint", thing=st["mini"], x=home_cell[0], z=home_cell[1]) or {}
                    if placed.get("success"):
                        arrived = True
                        break
                if not arrived:
                    raise ExpectationFailed("UNMEASURED: no cell beside the crew at %s took the install blueprint: %s"
                                            % (at, str(placed)[:200]))
                break
            if not arrived:
                raise ExpectationFailed("the caravan did not arrive home (tile %s) with the wreck in %d steps of 15000 ticks: the "
                                        "crew's job and the loaded maps' tiles, first steps %s, last steps %s"
                                        % (st["home_tile"], len(steps), steps[:3], steps[-3:]))
            stood, seen = [], []
            for _ in range(INSTALL_WAIT_STEPS):            # the crew unloads the pack animal and installs
                t.bridge_call("jawa/safe_advance", ticks=2500)
                stood = (t.bridge_call("jawa/list_things", rect="%d,%d,6,6" % (home_cell[0] - 2, home_cell[1] - 2),
                                       limit=10) or {}).get("things") or []
                if any(_level(t, r_["id"]) == "Wrecked" for r_ in stood):
                    break
                seen.append(tuple(_job(t, p_)[:40] for p_ in st["crew"]))
            if not any(_level(t, r_["id"]) == "Wrecked" for r_ in stood):
                minis = (t.bridge_call("jawa/list_things", defName="MinifiedThing", limit=20) or {}).get("things") or []
                raise ExpectationFailed("no Wrecked autoloom stands at the home cell %d hours after the install order: at the "
                                        "cell %s; carried forms on this map %s; the crew's last jobs %s"
                                        % (INSTALL_WAIT_STEPS, [r_.get("def") for r_ in stood],
                                           [{k: m_.get(k) for k in ("id", "x", "z", "inner", "holder")} for m_ in minis][:3],
                                           sorted(set(seen))[-6:]))
    with t.component("control_too_few_carriers_read_over"):
        if _live(t):
            t.bridge_call("jawa/wild_spawner_block", action="release")
            m = st.get("one_carrier") or {}       # read before the caravan formed, on the same carried wreck
            if not m.get("over"):
                raise ExpectationFailed("one colonist and the wreck read %s of %s: a carried form with no weight" % (m.get("usage"), m.get("capacity")))



# --------------------------------------------------------------------------- sc_old_save (check C_old_save, floor line save_compat)
# Two runs on two lists. make_old_save runs on the tier wreckedmachines_old_save_maker (the mod's small list WITHOUT this mod) and
# saves a colony of working factory and base-game machines; scene_old_save runs on wreckedmachines_solo (this mod added) and loads
# that save. The maker is not a scene_ chain: it runs where this mod's proof type cannot answer.
OLD_SAVE_NAME = "RM_WM_OLD_SAVE_BEFORE_THE_MOD"
OLD_SAVE_MAKER = ("python3 src/RimMandrake/Utils/modset_builder.py --tier wreckedmachines_old_save_maker --apply; restart the "
                  "game; MODCHECK_KEEP_MODLIST=1 python.exe src/RimMandrake/Utils/modcheck/cli.py run WreckedMachines "
                  "--chains make_old_save")
# The machines the old save holds, each an Original of a line of this mod (ORIGINAL; the autofarmer is the factory machine with no
# processor comp, row plan_autofarmer_kludged_speed). Placed at these offsets from the map's anchor, south-facing, on factory floor.
OLD_SAVE_MACHINES = (("VFEFactory_AutomatedSmelter", -12, 0), ("VFEFactory_Autoloom", -2, 0), ("VFEFactory_Autofarmer", 10, 0),
                     ("VanometricPowerCell", 20, -2), ("PsychicEmanator", 17, 2))
# Every powered machine stands within 6 cells of the conduit row at z - 3 (the game's power connector reach; scene_levels_do_their_work
# reads its machines connected at 5 cells). The maker lays the conduit row BEFORE the machines: a machine connects to the nearest
# transmitter standing when it spawns, and with the row laid after them the emanator took the vanometric cell beside it as its
# parent (the save: parentThing Thing_VanometricPowerCell), a link that every load of the save, with this mod or without it, read
# "not connected to any PowerNet" (visit 1, 2026-12-13), so sc_old_save failed on the save, not on the mod.
OLD_SAVE_WORK_TICKS = 2500              # one in-game hour after the load: the machines tick and the log is read after it
LOAD_ERROR_NEEDLES = ("Could not resolve", "Could not find", "Could not load", "Exception", "compressed", "shortHash")


def _old_save_read(t, want):
    """What the loaded game shows of the old save's machines -> [faults]: each def of `want` stands (the factory mod's or the base
    game's own def, never swapped to a level of this mod), is on a powered net, is not broken down, and a factory machine with a
    process tab still offers the processes its def lists. [] when every machine reads as before."""
    bad = []
    for defname, _x, _z in want:
        rows = (t.bridge_call("jawa/list_things", defName=defname, limit=50) or {}).get("things") or []
        if not rows:
            bad.append("%s does not stand" % defname)
            continue
        tid = rows[0]["id"]
        lvl = _proof(t, "Level", tid)
        if lvl and lvl[0].get("_word") not in (None, "", "none", "Original"):
            bad.append("%s reads as level %s of this mod" % (defname, lvl[0].get("_word")))
        if defname != "VanometricPowerCell":
            pn = t.bridge_call("jawa/power_net", thing=tid) or {}
            net = pn.get("net") or {}
            if not (pn.get("connected") and net.get("hasPowerSource")):
                bad.append("%s is not on a powered net: %s" % (defname, str(pn)[:120]))
        if "broken down" in _inspect(t, tid).lower():
            bad.append("%s is broken down" % defname)
        if defname.startswith("VFEFactory_") and defname != "VFEFactory_Autofarmer":
            procs, raw = _proc_names(t, tid)
            if not procs:
                bad.append("%s offers no process after the load: %s" % (defname, str(raw)[:120]))
    return bad


@suite.chain("make_old_save", without_mod=True)
def make_old_save(t):
    """The maker of sc_old_save, on the tier without this mod: a powered colony of OLD_SAVE_MACHINES on factory floor, saved as
    OLD_SAVE_NAME. Its start refuses to run with this mod loaded (the save would not be one made before the mod)."""
    x, z = t.anchor
    with t.component("start_make_old_save"):
        if _live(t):
            here = _loaded(t, "mandrake.rm.wreckedmachines")
            if here is not False:
                raise ExpectationFailed("start: this mod is %s in the loaded list; the old save is made without it (tier "
                                        "wreckedmachines_old_save_maker)" % ("loaded" if here else "UNREAD"))
            if _loaded(t, "vanillaexpanded.vfefactory") is not True:
                raise ExpectationFailed("start: the factory mod is not loaded")
    with t.component("old_colony_saved"):
        if _live(t):
            _floor(t, FACTORY_FLOOR, x - 16, z - 4, 34, 12)
            t.bridge_call("jawa/build_batch", faction="player",
                          ops=";".join("%s:%d,%d" % (CONDUIT, cx, z - 3) for cx in range(x - 16, x + 22)))
            ids = {}
            for defname, dx, dz in OLD_SAVE_MACHINES:
                ids[defname] = _build(t, defname, x + dx, z + dz)
            for cx in (x + 22, x + 23, x + 24):
                _build(t, "VanometricPowerCell", cx, z - 2)
            t.wait_ticks(250)
            bad = []
            for defname, tid in ids.items():
                if defname == "VanometricPowerCell":
                    continue
                pn = t.bridge_call("jawa/power_net", thing=tid) or {}
                if not (pn.get("connected") and (pn.get("net") or {}).get("hasPowerSource")):
                    bad.append("%s is not on a powered net: %s" % (defname, str(pn)[:120]))
            if bad:
                raise ExpectationFailed("staging: %s" % "; ".join(bad))
            sv = t.bridge_call("rimworld/save_game", saveName=OLD_SAVE_NAME) or {}
            if not sv.get("success", True):
                raise ExpectationFailed("the save %s was not written: %s" % (OLD_SAVE_NAME, str(sv)[:160]))
            t._current.detail = "saved %s: %s" % (OLD_SAVE_NAME, ", ".join(sorted(ids)))


@suite.chain("scene_old_save")
def scene_old_save(t):
    """sc_old_save (check C_old_save, floor line save_compat): a save made on the factory mod without this mod, holding working
    factory machines, loads with this mod added: the machines stand as the factory mod's and the base game's own machines, stay
    powered and keep their processes, and the log is clean through the load and an hour of play. Control: the same read, after
    one of the machines is taken off the map, names it missing (the read can fail)."""
    st = {}
    with t.component("start_old_save"):
        if _live(t):
            _proof(t, "Loaded")                  # this mod is loaded: its proof type answers
            t.bridge_call("jawa/drain_log", limit=2000)                     # what came before the load is not this scene's
            _foreign_save(t, OLD_SAVE_NAME, OLD_SAVE_MAKER, ignoreModCompatibility=True)
            _proof(t, "Loaded")
            if _loaded(t, "mandrake.rm.wreckedmachines") is not True:
                raise ExpectationFailed("start: this mod is not in the loaded list after the load")
            START_MARK(t, "sc_old_save")
    with t.component("old_machines_stand_and_work"):
        if _live(t):
            t.wait_ticks(OLD_SAVE_WORK_TICKS)
            bad = _old_save_read(t, OLD_SAVE_MACHINES)
            if bad:
                raise ExpectationFailed("after the load with this mod added: %s" % "; ".join(bad))
    with t.component("log_clean_through_the_load"):
        if _live(t):
            r = t.bridge_call("jawa/drain_log", limit=2000, errorsOnly=True) or {}
            if t._guard() and not r.get("success"):
                raise ExpectationFailed("UNMEASURED: jawa/drain_log did not answer: %r" % (r,))
            errs = [m.get("text", "") for m in r.get("messages") or []]
            ours = [e for e in errs if any(n.lower() in e.lower() for n in tuple(ERROR_NEEDLES) + LOAD_ERROR_NEEDLES)]
            t._current.detail = "%d errors logged through the load, %d of them load or mod errors" % (len(errs), len(ours))
            if ours:
                raise ExpectationFailed("the log is not clean: %s" % [e[:160] for e in ours[:8]])
    with t.component("control_missing_machine_is_named"):
        if _live(t):
            rows = (t.bridge_call("jawa/list_things", defName="VFEFactory_Autoloom", limit=5) or {}).get("things") or []
            if rows:
                t.bridge_call("jawa/destroy_batch", rects="%d,%d,1,1" % (int(rows[0]["x"]), int(rows[0]["z"])), categories="Building")
            bad = _old_save_read(t, OLD_SAVE_MACHINES)
            if not any("VFEFactory_Autoloom does not stand" in b for b in bad):
                raise ExpectationFailed("the read did not name the autoloom taken off the map: %s" % bad)

if __name__ == "__main__":
    problems = static_checks()
    print("STATIC: %s" % ("PASS (0 findings)" if not problems else "FAIL"))
    for p in problems:
        print("  - " + p)
    sys.exit(1 if problems else 0)
