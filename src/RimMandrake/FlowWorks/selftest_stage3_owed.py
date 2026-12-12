#!/usr/bin/env python3
"""selftest_stage3_owed.py -- the six offline checks FlowWorks 0.1.0's Maturation Stage 3 owed (2026-11-14).

One section per test id of design/concepts/FlowWorks/version/test_table.json; run one with --only <section>, or all:

    python3 src/RimMandrake/FlowWorks/selftest_stage3_owed.py [--only prison_care|wetting|wetness_probe|toss_flame|fetch_fallen|coating]

The production code these bars need is Verse-bound (Harmony patches on Room, WorkGivers, JobDrivers), which the C#
SelfTest cannot run, so each section is a SOURCE LAW over the shipping .cs and XML (comments masked), the way
selftest_natives_drink_own_water.py's half A is: it names what must be true of the code for the bar to hold, and each
law's undo mutant must turn it RED, or the check is blind. A section whose behaviour does not exist yet is RED by
design (built failing first, his ruling 2026-11-13: "we build the test at the same time as the item"). The live half
of each is a scene in northstar/concept_scenes.py, run at Stage 6.

  prison_care     T_PRISON_CARE_OFFLINE    a held pawn in a drained, enclosed pit is a prisoner without a bed; fed and
                                           tended from the lip; a bed elsewhere does not move him   (code present)
  wetting         T_WETTING_OFFLINE        cells within two squares of a filled canal read wetted, the third does not;
                                           a wetted cell holds no liquid and costs no wading         (code absent)
  wetness_probe   T_WETNESS_PROBE_OFFLINE  a static_call probe reads a cell's wetting for the live scene (code absent)
  toss_flame      T_TOSS_FLAME_OFFLINE     an order: a colonist walks to the rim and tosses a flame onto the picked
                                           square                                                    (code present)
  fetch_fallen    T_FETCH_FALLEN_OFFLINE   raiders climb into a pit to bring out a comrade held there: a ladder down,
                                           the downed carried to the lip, the fetch dropped under fire (code present)
  coating         T_LIQUID_COATING_OFFLINE a pawn out of a staining liquid carries a named condition that plain water
                                           washes off                                               (code absent)
"""
import argparse
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

HERE = Path(__file__).resolve().parent
SRC = HERE / "Source"
DEFS = HERE / "Defs"


def mask(text):
    """Strip // and /* */ comments, keep string literals (a law must hold in code, not in a comment)."""
    text = re.sub(r"/\*.*?\*/", lambda m: " " * len(m.group(0)), text, flags=re.S)
    return re.sub(r'("(?:\\.|[^"\\])*")|//[^\n]*', lambda m: m.group(1) or "", text)


def cs_all():
    return {p: mask(p.read_text(encoding="utf-8", errors="replace")) for p in SRC.rglob("*.cs") if "SelfTest" not in p.parts}


def xml_all():
    # the Patches folder too: fetch_fallen's duty insert lives there
    return "\n".join(p.read_text(encoding="utf-8", errors="replace") for d in (DEFS, HERE / "Patches") for p in sorted(d.rglob("*.xml")))


# ------------------------------------------------------------------------------------------------ the laws
def prison_care(cs, xml):
    t = cs.get(SRC / "Superdeep" / "RM_PitPrisonCare.cs", "")
    return [
        ("a pit room is a prison cell: IsPrisonCell postfix sets true for PrisonRoom",
         "nameof(Room.IsPrisonCell)" in t and re.search(r"if \(!__result && RM_PitPrisonCare\.PrisonRoom\(__instance\)\) __result = true;", t)),
        ("only an enclosed pit counts: PrisonRoom needs ProperRoom and IsPitRoom",
         re.search(r"PrisonRoom\(Room room\) =>[^;]*room\.ProperRoom[^;]*RM_PitRooms\.IsPitRoom\(room\)", t)),
        ("kept = a secure prisoner of the colony, held in that pit",
         re.search(r"Kept\(Pawn p\) =>[^;]*IsPrisonerOfColony[^;]*PrisonerIsSecure[^;]*PrisonRoom\(p\.GetRoom\(\)\)[^;]*RM_SuperdeepTrap\.IsHeld\(p\)", t)),
        ("a bed elsewhere does not move him: TakeToBed returns no job for a kept pawn",
         "WorkGiver_Warden_TakeToBed" in t and re.search(r"if \(!RM_PitPrisonCare\.Kept\(t as Pawn\)\) return true;\s*__result = null;\s*return false;", t)),
        ("fed without a bed: ShouldBeFed postfix for lip care",
         "WardenFeedUtility.ShouldBeFed" in t and re.search(r"RM_PitPrisonCare\.LipCare\(p\) && RM_PitRoomMath\.HandFedInPit\(true, p\.guest\.CanBeBroughtFood", t)),
        ("tended without a bed: GoodLayingStatusForTend postfix for lip care",
         "GoodLayingStatusForTend" in t and re.search(r"RM_PitPrisonCare\.LipCare\(patient\) && patient\.Downed\) __result = true;", t)),
        ("food lands in the hole, not outside it",
         re.search(r"RM_PitPrisonCare\.LipCare\(t as Pawn\)\) __result\.targetC = t\.Position;", t)),
    ]


def _any(cs, pat):
    return [str(p.relative_to(HERE)) for p, t in cs.items() if re.search(pat, t)]


def wetting(cs, xml):
    return [
        ("a wetting law exists: a class named for wetting", _any(cs, r"\bclass \w*Wett\w*")),
        ("its reach is two squares (owner 2026-11-04: \"Two squares away from the canal\")",
         _any(cs, r"\bclass \w*Wett\w*[\s\S]*?\b\w*Reach\w*\s*=\s*2\b")),
        ("a wetted cell is never standing water: the wetting class writes no liquid",
         (lambda hits: hits and not any(re.search(r"\b(AddWater|SetWater\w*|SpawnFlood|Pour\w*)\(", cs[HERE / h]) for h in hits))(
             _any(cs, r"\bclass \w*Wett\w*"))),
    ]


def wetness_probe(cs, xml):
    return [("a static_call probe reads one cell's wetting (\"x,z\" -> \"WETTING ... wetted=b\")",
             _any(cs, r"public static string \w*Wetness\w*\(string \w+\)[\s\S]{0,1500}?wetted="))]


def toss_flame(cs, xml, project_xml=None):
    if project_xml is None:
        project_xml = CSPROJ.read_text(encoding="utf-8")
    compiled = ET.fromstring(project_xml).find("./ItemGroup/Compile[@Include='RM_TossFlame.cs']")
    return [
        ("the toss-flame driver is compiled into the mod", compiled is not None),
        ("a JobDef for the toss-flame order", re.search(r"<defName>RM_\w*Toss\w*Flame\w*</defName>", xml)),
        ("its JobDriver walks to the rim and lights the picked square", _any(cs, r"class JobDriver_\w*Toss\w*[\s\S]*?(FireUtility\.TryStartFireIn|TryIgnite)")),
        ("the player can give it: a float-menu or gizmo offers it", _any(cs, r"(FloatMenuOption|Command_Target)[\s\S]{0,400}?Toss")),
        # RIMMANDRAKE_BUILD_FLOWWORKS_TOSS_FLAME_JOBDEF_STILL_UNKNOWN: the three laws above match loose text; these pin the
        # behaviour in RM_TossFlame.cs (each has an undo mutant in TOSS_MUTANTS)
        ("the JobDef runs JobDriver_TossFlame and the code binds it",
         re.search(r"<defName>RM_TossFlame</defName>\s*<driverClass>RimMandrake\.FlowWorks\.JobDriver_TossFlame</driverClass>", xml)
         and _any(cs, r"public static JobDef RM_TossFlame;")),
        ("the toss lights a burnable canal or pond through the liquid-fire engine",
         _any(cs, r"public static bool Toss\([\s\S]{0,600}?ex\.LiquidFire\.IgniteNow\(map, ex, c\)")),
        ("a burnable spill on open ground lights too", _any(cs, r"public static bool Toss\([\s\S]{0,800}?sheet\.TryLight\(c\)")),
        ("dry burnable ground falls back to a vanilla fire",
         _any(cs, r"public static bool Toss\([\s\S]{0,1000}?FireUtility\.TryStartFireIn\(c, map, TossFireSize, pawn\)")),
        ("it is thrown from the rim: dry standable ground outside the dug squares, in sight of the target",
         _any(cs, r"static bool IsRim\([\s\S]{0,300}?c\.Standable\(map\)[\s\S]{0,200}?!ex\.IsExcavated\(c\)")
         and _any(cs, r"public static bool FindRim\([\s\S]{0,900}?IsRim\(map, ex, c\) && GenSight\.LineOfSight\(c, target, map\)")),
        ("the driver walks to the rim, then tosses", _any(cs, r"RM_TossFlame\.FindRim\(pawn, target, out IntVec3 rim\)[\s\S]{0,900}?RM_TossFlame\.Toss\(pawn, ")),
        ("the menu offers it only where something will catch, and only with its setting on",
         _any(cs, r"AppliesInt\(FloatMenuContext context\) => RimMandrakeFlowWorksSettings\.tossFlameOrderEnabled")
         and _any(cs, r"if \(p == null \|\| !RM_TossFlame\.CanLight\(context\.map, c\)\) yield break;")),
    ]


def fetch_fallen(cs, xml):
    return [
        ("the ladder half exists: raiders already set a ladder (trench raids)", re.search(r"<defName>RM_RaiderSetLadder</defName>", xml)),
        ("a raider job to fetch a comrade held in a pit", re.search(r"<defName>RM_Raider\w*(Fetch|Rescue|Carry)\w*(Fallen|Comrade|Ally)\w*</defName>", xml)),
        ("its target is a pawn of the raider's own faction held in a pit",
         _any(cs, r"(Fallen|Comrade)[\s\S]{0,600}?RM_SuperdeepTrap\.IsHeld\([\s\S]{0,300}?Faction")),
        # RIMMANDRAKE_BUILD_FLOWWORKS_THREE_RED_OFFLINE_TESTS_NOBODY_OWED: the three laws above match loose text; these pin the
        # behaviour in RM_RaiderFetchFallen.cs (each has an undo mutant in FETCH_MUTANTS)
        ("the JobDef runs JobDriver_RM_RaiderFetchFallen and the code binds it",
         re.search(r"<defName>RM_RaiderFetchFallen</defName>\s*<driverClass>RimMandrake\.FlowWorks\.JobDriver_RM_RaiderFetchFallen</driverClass>", xml)
         and _any(cs, r"public static JobDef RM_RaiderFetchFallen;")),
        ("the assault duty asks it before it fights",
         re.search(r'DutyDef\[defName="AssaultColony"\]/thinkNode/subNodes/li\[@Class="JobGiver_AIFightEnemies"\]</xpath>\s*'
                   r'<order>Prepend</order>\s*<value>\s*<li Class="RimMandrake\.FlowWorks\.JobGiver_RM_FetchFallen" />', xml)
         and _any(cs, r"class JobGiver_RM_FetchFallen[\s\S]{0,300}?return RM_RaiderFetchFallen\.TryFetch\(pawn\);")),
        ("fallen = his own faction, held in the pit, or downed down there",
         _any(cs, r"static bool IsFallen\(Pawn p, Pawn c\)[\s\S]{0,500}?RM_SuperdeepTrap\.IsHeld\(c\) \|\| \(c\.Downed && RM_SuperdeepTrap\.StepDepthAt\(")
         and _any(cs, r"static bool IsFallen\(Pawn p, Pawn c\)[\s\S]{0,300}?c\.Faction == p\.Faction")),
        ("no way down yet: the rescuer plans a ladder line to him and sets it (carried, taken, or chopped wood)",
         _any(cs, r"RM_RaiderTrench\.TryPlan\(p, k, fallen, [\s\S]{0,600}?LadderFor\(p, plan, k,")
         and _any(cs, r"internal static Job LadderFor\([\s\S]{0,400}?RM_RaiderTrench\.LadderJob\(p, plan, k, out waiting, true\)")),
        # the same sitting: LadderSlots refused a ladder on the line's last square, and a fetch plan always ends on the
        # pit's edge square, so no fetch ever got a ladder job. The fetch asks for the end-in-the-pit slots.
        ("the fetch's ladder may stand on the pit's edge square (the plan's last), a crossing's never",
         _any(cs, r"LadderSlots\(int\[\] d, int k, int reach, bool endsInPit = false\)[\s\S]{0,900}?deep == d\.Length - 1 && !endsInPit")
         and _any(cs, r"LadderJob\(Pawn p, Plan plan, int k, out bool waiting, bool endsInPit = false, bool fallShort = false\)[\s\S]{0,900}?LadderSlots\(plan\.depths, k, fallShort \? 0 : reach, endsInPit\)")),
        # RIMMANDRAKE_TRACE_FLOWWORKS_FALLEN_RAIDER_WAITS_FOR_NO_LADDER (live game b 2026-11-21): "a way down" was judged
        # by touch (CanReach ClosestTouch on the man), and a held man on a pit square beside undug ground is touched from
        # the lip: 9 of 9 free raiders read reach=True for 40 reads and none set a ladder (63 of 63 ProofReachPair reads:
        # on his square False, touch True). The way down is a walk ONTO his square.
        ("a way down is a walk onto the fallen's square, never a touch from the lip; then a downed one is carried to the lip",
         _any(cs, r"p\.CanReach\(fallen\.Position, PathEndMode\.OnCell, Danger\.Deadly\)[\s\S]{0,400}?CarryJob\(p, fallen")
         and not _any(cs, r"static Job TryFetch\(Pawn p\)[\s\S]{0,1200}?p\.CanReach\(fallen, PathEndMode\.(ClosestTouch|Touch)")
         and _any(cs, r"class JobDriver_RM_RaiderFetchFallen[\s\S]{0,2500}?Toils_Haul\.StartCarryThing\(TargetIndex\.A\)"
                      r"[\s\S]{0,400}?Toils_Goto\.GotoCell\(TargetIndex\.B, PathEndMode\.OnCell\)[\s\S]{0,600}?TryDropCarriedThing\(")),
        ("under fire they leave the fallen: a harmed raider neither starts nor keeps a fetch",
         _any(cs, r"public static bool UnderFire\(Pawn p\)[\s\S]{0,300}?mindState\.lastHarmTick")
         and _any(cs, r"if \(UnderFire\(p\)\)\s*\{\s*return null;")
         and _any(cs, r"this\.FailOn\(\(\) => RM_RaiderFetchFallen\.UnderFire\(pawn\)\);")),
        # a .cs the csproj does not list is never compiled: every law above would pass on code that is not in the DLL
        ("the file is compiled: the csproj lists it",
         re.search(r'<Compile Include="Superdeep\\RM_RaiderFetchFallen\.cs" />', CSPROJ.read_text(encoding="utf-8", errors="replace"))),
        ("a setting switches it off", _any(cs, r"public static bool On => RM_RaiderTrenchSettings\.raiderFetchFallenEnabled")
         and _any(cs, r'Scribe_Values\.Look\(ref raiderFetchFallenEnabled, "raiderFetchFallenEnabled", true\);')),
    ]


def fluid_blocks(xml):
    """Read each FluidDef independently in the concatenated XML documents."""
    return {node.findtext("defName"): (node, block)
            for block in re.findall(r"<RimMandrake\.FlowWorks\.FluidDef(?:\s[^>]*)?>[\s\S]*?</RimMandrake\.FlowWorks\.FluidDef>", xml)
            for node in [ET.fromstring(block)]}


def coating(cs, xml):
    fluids = fluid_blocks(xml)
    def flag(name, field):
        return name in fluids and fluids[name][0].findtext(field, "").strip().lower() == "true"
    return [
        ("a named condition for a staining coat", re.search(r"<HediffDef[\s\S]{0,300}?<defName>RM_\w*Coat\w*</defName>", xml)),
        ("leaving oil, tar, blood or another staining liquid applies it", _any(cs, r"Coat\w*[\s\S]{0,800}?(Oil|Tar|Blood|stain)")),
        ("normal water washes it off", _any(cs, r"(Wash|Rinse)\w*[\s\S]{0,600}?(RM_Liquid_FreshWater|Fresh|Water)[\s\S]{0,300}?Coat")),
        # RIMMANDRAKE_BUILD_FLOWWORKS_COATING_WASH_PASSED_ON_NOTHING: the three laws above match loose text; these pin the
        # behaviour in RM_LiquidCoating.cs (each has an undo mutant in COAT_MUTANTS)
        ("the map ticks the coating", _any(cs, r"RM_LiquidCoating\.Tick\(map, this\);")),
        ("stepping out of a coating liquid adds the coat",
         _any(cs, r"if \(f != null && f\.coats\)[\s\S]{0,200}?wading\.Remove\(id\);\s*Coat\(p, left\);")
         and _any(cs, r"public static void Coat\([\s\S]{0,700}?p\.health\.AddHediff\(h\);")),
        ("wading a washing liquid removes the coat",
         _any(cs, r"if \(f != null && f\.washesCoat\)\s*\{\s*Wash\(p, f\);")
         and _any(cs, r"public static bool Wash\([\s\S]{0,400}?p\.health\.RemoveHediff\(h\);")),
        ("oil, tar and blood coat; water washes",
         all(flag(d, f)
             for d, f in (("RM_Fluid_Oil", "coats"), ("RM_Fluid_Tar", "coats"), ("RM_Fluid_Blood", "coats"),
                          ("RM_Fluid_Water", "washesCoat")))),
        ("the coat is named for its liquid", _any(cs, r"class Hediff_LiquidCoat[\s\S]{0,300}?LabelBase => \"coated in \" \+")),
        # RIMMANDRAKE_PIN_FLOWWORKS_COATING_LAWS_MISS_DEAD_TICK (blind cycle 2): planted faults that kill the bar stayed green
        # above (a guarded tick, the HediffDef on a plain class, every liquid coating or washing by default, a slime or icy
        # water losing its flag, the file left out of the build); each law below has an undo mutant in COAT_MUTANTS or
        # COAT_XML_MUTANTS
        ("the map tick calls it as a statement of its own (no guard in front)",
         _any(cs, r"[;{}]\s*RM_LiquidCoating\.Tick\(map, this\);")),
        ("the coat's HediffDef runs Hediff_LiquidCoat (the code casts to it)",
         re.search(r"<defName>RM_LiquidCoat</defName>[\s\S]{0,400}?<hediffClass>RimMandrake\.FlowWorks\.Hediff_LiquidCoat</hediffClass>", xml)),
        ("a FluidDef neither coats nor washes unless its def says so",
         re.search(r"public bool coats;", cs.get(SRC / "FluidDef.cs", "")) and re.search(r"public bool washesCoat;", cs.get(SRC / "FluidDef.cs", ""))),
        ("the four slimes coat and icy water washes (the setting's own words: oil, tar, blood and slime)",
         all(flag(d, f)
             for d, f in (("RM_Fluid_SlimeRed", "coats"), ("RM_Fluid_SlimeGreen", "coats"), ("RM_Fluid_SlimeWhite", "coats"),
                          ("RM_Fluid_SlimeYellow", "coats"), ("RM_Fluid_IcyWater", "washesCoat")))),
        ("the file is compiled: the csproj lists it",
         re.search(r'<Compile Include="RM_LiquidCoating\.cs" />', CSPROJ.read_text(encoding="utf-8", errors="replace"))),
    ]


def coating_xml_fields_ignore_comments():
    """A new field or a long comment does not change which named fluid coats or washes."""
    fields = (("RM_Fluid_Water", "washesCoat"), ("RM_Fluid_Oil", "coats"),
              ("RM_Fluid_Tar", "coats"), ("RM_Fluid_Blood", "coats"))
    def document(padding, missing=None):
        return '<Defs>' + ''.join('<RimMandrake.FlowWorks.FluidDef><defName>' + name + '</defName>'
               + padding + ('' if name == missing else '<%s>true</%s>' % (field, field))
               + '</RimMandrake.FlowWorks.FluidDef>' for name, field in fields) + '</Defs>'
    def law(xml):
        return bool(dict(coating({}, xml))["oil, tar and blood coat; water washes"])
    for padding in ('', '<dampensGround>true</dampensGround><!--' + 'comment ' * 100 + '-->'):
        assert law(document(padding)), 'unrelated XML content changed the coating law'
        for name, _ in fields:
            assert not law(document(padding, name)), name + ' borrowed another fluid flag'


COAT_FILE = SRC / "RM_LiquidCoating.cs"
COAT_MUTANTS = {
    "never ticked": (SRC / "RM_MapComponent_Excavation.cs", "RM_LiquidCoating.Tick(map, this);", ""),
    "leaving forgets the coat": (COAT_FILE, "Coat(p, left);", ""),
    "coat never added": (COAT_FILE, "p.health.AddHediff(h);", ""),
    "water never washes": (COAT_FILE, "Wash(p, f);", ""),
    "wash keeps the coat": (COAT_FILE, "p.health.RemoveHediff(h);", ""),
    "nameless coat": (COAT_FILE, 'LabelBase => "coated in " +', 'LabelBase => "x" +'),
    "tick behind a guard": (SRC / "RM_MapComponent_Excavation.cs", "RM_LiquidCoating.Tick(map, this);", "if (map == null) RM_LiquidCoating.Tick(map, this);"),
    "every liquid coats": (SRC / "FluidDef.cs", "public bool coats;", "public bool coats = true;"),
    "every liquid washes": (SRC / "FluidDef.cs", "public bool washesCoat;", "public bool washesCoat = true;"),
}
COAT_XML_MUTANTS = {
    "plain hediff class": ("<hediffClass>RimMandrake.FlowWorks.Hediff_LiquidCoat</hediffClass>", "<hediffClass>HediffWithComps</hediffClass>"),
}


TOSS_FILE = SRC / "RM_TossFlame.cs"
TOSS_MUTANTS = {
    "canal never lit": (TOSS_FILE, "ex.LiquidFire.IgniteNow(map, ex, c)", "false"),
    "spill never lit": (TOSS_FILE, "sheet.TryLight(c)", "false"),
    "no ground fire": (TOSS_FILE, "FireUtility.TryStartFireIn(c, map, TossFireSize, pawn)", "false"),
    "thrown from inside the pit": (TOSS_FILE, "!ex.IsExcavated(c)", "true"),
    "no line of sight": (TOSS_FILE, "&& GenSight.LineOfSight(c, target, map)", ""),
    "driver never tosses": (TOSS_FILE, "RM_TossFlame.Toss(pawn, ", "RM_TossFlame.CanLight(Map, "),
    "setting ignored": (TOSS_FILE, "=> RimMandrakeFlowWorksSettings.tossFlameOrderEnabled", "=> true"),
    "offered everywhere": (TOSS_FILE, "|| !RM_TossFlame.CanLight(context.map, c)", ""),
}


FETCH_FILE = SRC / "Superdeep" / "RM_RaiderFetchFallen.cs"
CSPROJ = SRC / "RimMandrake_FlowWorks.csproj"
FETCH_MUTANTS = {
    "giver asks nothing": (FETCH_FILE, "return RM_RaiderFetchFallen.TryFetch(pawn);", "return null;"),
    "a standing captive forgotten": (FETCH_FILE, "RM_SuperdeepTrap.IsHeld(c) || (c.Downed && RM_SuperdeepTrap.StepDepthAt(", "(c.Downed && RM_SuperdeepTrap.StepDepthAt("),
    "any faction's fallen": (FETCH_FILE, "c.Faction == p.Faction", "c.Faction != null"),
    "touched from the lip": (FETCH_FILE, "if (p.CanReach(fallen.Position, PathEndMode.OnCell, Danger.Deadly))",
                             "if (p.CanReach(fallen, PathEndMode.ClosestTouch, Danger.Deadly))"),
    "no ladder set": (FETCH_FILE, "RM_RaiderTrench.LadderJob(p, plan, k, out waiting, true)", "RM_RaiderTrench.GotoNothing(out waiting)"),
    "a crossing's slots for a fetch": (FETCH_FILE, "RM_RaiderTrench.LadderJob(p, plan, k, out waiting, true)", "RM_RaiderTrench.LadderJob(p, plan, k, out waiting)"),
    "never carried": (FETCH_FILE, "Toils_Haul.StartCarryThing(TargetIndex.A)", "Toils_General.Wait(1)"),
    "dropped in the pit": (FETCH_FILE, "Toils_Goto.GotoCell(TargetIndex.B, PathEndMode.OnCell)", "Toils_General.Wait(1)"),
    "brave under fire": (FETCH_FILE, "this.FailOn(() => RM_RaiderFetchFallen.UnderFire(pawn));", ""),
    "setting ignored": (FETCH_FILE, "=> RM_RaiderTrenchSettings.raiderFetchFallenEnabled", "=> true"),
}


# wetting and its probe left 0.1.0 for 0.2.0 by his card 2026-11-14 (OWNER:1794721673433243094, 39753a53ff;
# design/concepts/FlowWorks/version/next_version/wetting_from_0.1.0.json): the default run leaves them out, --only runs them
NEXT_VERSION = ("wetting", "wetness_probe")
SECTIONS = {"prison_care": prison_care, "wetting": wetting, "wetness_probe": wetness_probe, "toss_flame": toss_flame,
            "fetch_fallen": fetch_fallen, "coating": coating}

# undo mutants for the one section with code today: each must turn a law RED, or the law is blind
PRISON_MUTANTS = {
    "room patch gone": ("if (!__result && RM_PitPrisonCare.PrisonRoom(__instance)) __result = true;", ""),
    "stay lets the bed win": ("__result = null;\n            return false;", "return true;"),
    "kept forgets the hold": ("&& RM_SuperdeepTrap.IsHeld(p)", ""),
    "feed patch gone": ("RM_PitPrisonCare.LipCare(p) && RM_PitRoomMath.HandFedInPit(true, p.guest.CanBeBroughtFood", "false"),
    "food drops outside": ("__result.targetC = t.Position;", ""),
}


def run(name, cs, xml):
    laws = SECTIONS[name](cs, xml)
    bad = [w for w, ok in laws if not ok]
    for w, ok in laws:
        print("  %s  %s" % ("ok  " if ok else "RED ", w))
    return bad


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", choices=sorted(SECTIONS))
    a = ap.parse_args()
    cs, xml = cs_all(), xml_all()
    faults = []
    for name in ([a.only] if a.only else [n for n in SECTIONS if n not in NEXT_VERSION]):
        print(name)
        faults += ["%s: %s" % (name, w) for w in run(name, cs, xml)]
        if name == "prison_care":
            p = SRC / "Superdeep" / "RM_PitPrisonCare.cs"
            raw = mask(p.read_text(encoding="utf-8"))
            for m, (old, new) in PRISON_MUTANTS.items():
                if old not in raw:
                    faults.append("prison_care mutant %r: its text is not in the source (the law moved)" % m)
                    continue
                if not [w for w, ok in prison_care({**cs, p: raw.replace(old, new)}, xml) if not ok]:
                    faults.append("prison_care mutant %r stayed green (blind law)" % m)
            print("  %d undo mutants checked" % len(PRISON_MUTANTS))
        if name == "toss_flame" and not [f for f in faults if f.startswith("toss_flame:")]:
            for m, (p, old, new) in TOSS_MUTANTS.items():
                if old not in cs[p]:
                    faults.append("toss_flame mutant %r: its text is not in the source (the law moved)" % m)
                    continue
                if not [w for w, ok in toss_flame({**cs, p: cs[p].replace(old, new)}, xml) if not ok]:
                    faults.append("toss_flame mutant %r stayed green (blind law)" % m)
            bad = xml.replace("<driverClass>RimMandrake.FlowWorks.JobDriver_TossFlame</driverClass>", "<driverClass>JobDriver_Wait</driverClass>")
            if bad == xml or not [w for w, ok in toss_flame(cs, bad) if not ok]:
                faults.append("toss_flame mutant wrong driver stayed green (blind law)")
            project = CSPROJ.read_text(encoding="utf-8")
            omitted = project.replace('<Compile Include="RM_TossFlame.cs" />', '')
            if omitted == project or dict(toss_flame(cs, xml, omitted))["the toss-flame driver is compiled into the mod"]:
                faults.append("toss_flame mutant missing Compile item stayed green (blind law)")
            print("  %d undo mutants checked" % (len(TOSS_MUTANTS) + 2))
        if name == "fetch_fallen" and not [f for f in faults if f.startswith("fetch_fallen:")]:
            for m, (p, old, new) in FETCH_MUTANTS.items():
                if old not in cs[p]:
                    faults.append("fetch_fallen mutant %r: its text is not in the source (the law moved)" % m)
                    continue
                if not [w for w, ok in fetch_fallen({**cs, p: cs[p].replace(old, new)}, xml) if not ok]:
                    faults.append("fetch_fallen mutant %r stayed green (blind law)" % m)
            for m, (old, new) in (("wrong driver", ("<driverClass>RimMandrake.FlowWorks.JobDriver_RM_RaiderFetchFallen</driverClass>",
                                                    "<driverClass>JobDriver_Wait</driverClass>")),
                                  ("asked after the fight", ("<order>Prepend</order>\n    <value>\n      <li Class=\"RimMandrake.FlowWorks.JobGiver_RM_FetchFallen\"",
                                                             "<order>Append</order>\n    <value>\n      <li Class=\"RimMandrake.FlowWorks.JobGiver_RM_FetchFallen\""))):
                bad = xml.replace(old, new)
                if bad == xml or not [w for w, ok in fetch_fallen(cs, bad) if not ok]:
                    faults.append("fetch_fallen mutant %s stayed green (blind law)" % m)
            print("  %d undo mutants checked" % (len(FETCH_MUTANTS) + 2))
        if name == "coating":
            coating_xml_fields_ignore_comments()
        if name == "coating" and not [f for f in faults if f.startswith("coating:")]:
            for m, (p, old, new) in COAT_MUTANTS.items():
                if old not in cs[p]:
                    faults.append("coating mutant %r: its text is not in the source (the law moved)" % m)
                    continue
                if not [w for w, ok in coating({**cs, p: cs[p].replace(old, new)}, xml) if not ok]:
                    faults.append("coating mutant %r stayed green (blind law)" % m)
            for m, (old, new) in COAT_XML_MUTANTS.items():
                bad = xml.replace(old, new)
                if bad == xml or not [w for w, ok in coating(cs, bad) if not ok]:
                    faults.append("coating mutant %s stayed green (blind law)" % m)
            for d, f in (("RM_Fluid_Water", "washesCoat"), ("RM_Fluid_Oil", "coats"), ("RM_Fluid_SlimeYellow", "coats"), ("RM_Fluid_IcyWater", "washesCoat")):
                node, block = fluid_blocks(xml)[d]
                field = node.find(f)
                if field is not None:
                    node.remove(field)
                bad = xml.replace(block, ET.tostring(node, encoding="unicode"), 1)
                if bad == xml or not [w for w, ok in coating(cs, bad) if not ok]:
                    faults.append("coating mutant %s loses %s stayed green (blind law)" % (d, f))
            print("  %d undo mutants checked" % (len(COAT_MUTANTS) + len(COAT_XML_MUTANTS) + 4))
    print(("RED %d: " % len(faults) + "; ".join(faults)) if faults else "PASS")
    return 1 if faults else 0


if __name__ == "__main__":
    sys.exit(main())
