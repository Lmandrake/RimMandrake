#!/usr/bin/env python3
"""RIMMANDRAKE_ADD_ONLY_WATER_BASED_LIQUIDS_DAMPEN_GROUND (FlowWorks 0.2.0 fast add), offline, no game, no dotnet.

The owner at the 0.2.0 walk, station 25, 2026-12-12: "Ooh! I see damp ground around station 25 pit. Nice! We should
indicate which of the fluids dampens ground. The slimes should also do so, but oil, chemfuel, astrofuel should not.
Only water-based things."

Bar water_based_liquids_dampen_ground: a player sees damp, darker ground round a pit of water or of slime and dry
ground round a pit of oil or fuel, and each one's inspect text says whether that liquid dampens the ground.

The danger each case guards: a fuel pit drawn with the damp band (the owner's words say it must not), a slime pit drawn
dry (they say it must not), two deciders drifting apart (the pit band reading one rule and the spilled sheet another, as
before this item: the band followed clarity, the sheet followed "is it RM_Fluid_Water"), a liquid a later mod adds that
silently takes a default, and a readout with no line. Each case reads the shipped defs or the production source; the
planted copies at the end must fail (can-fail).

Cases (each one a row of design/concepts/FlowWorks/version/test_table.json):
  defs_state_water_based        every FluidDef states <dampensGround>, water/waters/slimes true, oil/tar/fuels false
  one_decider_reads_the_field   FluidDef.dampensGround is bool?, ConfigErrors names an unstated one, and only
                                RM_GroundSoak reads it
  pit_band_and_sheet_ask_it     the pit's damp band (clear AND opaque liquids) and the sheet's damp paint ask
                                RM_GroundSoak.Dampens; nothing else picks the damp look
  inspect_lines_and_switch      pit readout, wet-square readout and tank inspect carry RM_GroundSoak.Line; the Mod
                                Settings switch exists, default on, saved, labelled
"""
import glob
import os
import re
import sys
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "Source")
DEFS = os.path.join(HERE, "Defs")
FAILS = []

# The table the owner's words decide. True = water-based (dampens), False = never dampens.
EXPECT = {
    "RM_Fluid_Water": True,
    "RM_Fluid_BoilingWater": True,
    "RM_Fluid_IcyWater": True,
    "RM_Fluid_AcidWater": True,
    "RM_Fluid_Poison": True,          # the canal form of toxic water
    "RM_Fluid_ReactionLiquor": True,  # a water-borne reaction brew, clear as water
    "RM_Fluid_Blood": True,           # water-based, as the slimes
    "RM_Fluid_SlimeRed": True,
    "RM_Fluid_SlimeGreen": True,
    "RM_Fluid_SlimeWhite": True,
    "RM_Fluid_SlimeYellow": True,
    "RM_Fluid_Oil": False,
    "RM_Fluid_Tar": False,
    "RM_Fluid_Chemfuel": False,
    "RM_Fluid_Astrofuel": False,
    "RM_Fluid_Propane": False,
}
NEVER = ("RM_Fluid_Oil", "RM_Fluid_Chemfuel", "RM_Fluid_Astrofuel")   # the owner's three, by name
ALWAYS = ("RM_Fluid_Water", "RM_Fluid_SlimeRed", "RM_Fluid_SlimeGreen", "RM_Fluid_SlimeWhite", "RM_Fluid_SlimeYellow")
DAMP_LINE = "Dampens the ground"
DRY_LINE = "Does not soak into the ground"


def read(rel):
    return open(os.path.join(SRC, rel), encoding="utf-8").read()


def strip_comments(s):
    s = re.sub(r"/\*.*?\*/", "", s, flags=re.S)
    s = re.sub(r"///[^\n]*", "", s)
    return re.sub(r"//[^\n]*", "", s)


def body_of(src, sig):
    i = src.index(sig)
    j = src.index("{", i)
    d = 0
    for k in range(j, len(src)):
        d += {"{": 1, "}": -1}.get(src[k], 0)
        if d == 0:
            return src[j:k + 1]
    raise ValueError(sig)


def fluid_defs(texts):
    """{defName: 'true'|'false'|None} over every <RimMandrake.FlowWorks.FluidDef> in the given XML texts."""
    out = {}
    for t in texts:
        root = ET.fromstring(t)
        for d in root.iter("RimMandrake.FlowWorks.FluidDef"):
            name = (d.findtext("defName") or "").strip()
            if not name:
                continue
            v = d.findtext("dampensGround")
            out[name] = v.strip().lower() if v is not None else None
    return out


def def_texts():
    return [open(p, encoding="utf-8").read() for p in sorted(glob.glob(os.path.join(DEFS, "**", "*.xml"), recursive=True))
            if "FluidDef" in open(p, encoding="utf-8").read()]


def defs_problems(defs):
    p = []
    if not defs:
        return ["COULD NOT LOOK: no FluidDef found under Defs/"]
    for name, v in sorted(defs.items()):
        if v is None:
            p.append(name + " does not state <dampensGround>")
        elif v not in ("true", "false"):
            p.append(name + " states dampensGround=" + v + " (want true or false)")
        elif name in EXPECT and (v == "true") != EXPECT[name]:
            p.append(name + " dampensGround=" + v + ", want " + str(EXPECT[name]).lower())
        elif name not in EXPECT:
            p.append(name + " is not in this test's table: add it to EXPECT by its nature (water-based or not)")
    for n in NEVER + ALWAYS:
        if n not in defs:
            p.append(n + " is missing from the defs (the owner named it)")
    return p


def decider_problems(fluiddef_src, soak_src, all_sources):
    p = []
    code = strip_comments(fluiddef_src)
    if not re.search(r"public\s+bool\?\s+dampensGround\s*;", code):
        p.append("FluidDef has no `public bool? dampensGround;` (an unstated liquid must be told apart from false)")
    ce = strip_comments(body_of(fluiddef_src, "public override IEnumerable<string> ConfigErrors()"))
    if not re.search(r"dampensGround\s*==\s*null[^;]*\)\s*\{?\s*yield\s+return", ce):
        p.append("ConfigErrors does not refuse a FluidDef with dampensGround unstated")
    if soak_src is None:
        return p + ["Source/RM_GroundSoak.cs is missing (the one decider)"]
    s = strip_comments(soak_src)
    dampens = re.search(
        r"public\s+static\s+bool\s+Dampens\s*\(\s*FluidDef\s+(\w+)\s*\)\s*=>\s*Decide\(\s*"
        r"RimMandrakeFlowWorksSettings\.waterBasedDampOnlyEnabled\s*,\s*\1\s*!=\s*null\s*,\s*\1\?\.dampensGround\s*\)\s*;",
        s,
    )
    if not dampens:
        p.append("RM_GroundSoak.Dampens(FluidDef f) does not delegate to Decide(waterBasedDampOnlyEnabled, f != null, f?.dampensGround)")
    dec = re.search(r"static\s+bool\s+Decide\s*\(\s*bool\s+(\w+)\s*,\s*bool\s+(\w+)\s*,\s*bool\?\s+(\w+)\s*\)\s*=>\s*([^;]+);", s)
    if not dec:
        p.append("RM_GroundSoak.Decide(bool ruleOn, bool hasLiquid, bool? waterBased) is missing")
    else:
        # evaluate the one rule on its truth table: no liquid never dampens; rule on -> only a stated true; rule off -> all
        on, has, wb, expr = dec.group(1), dec.group(2), dec.group(3), dec.group(4)
        py = expr.replace("&&", " and ").replace("||", " or ").replace("!", " not ").replace("==", " == ")
        py = py.replace("true", "True").replace("false", "False").replace("null", "None")
        for r in (True, False):
            for h in (True, False):
                for w in (True, False, None):
                    want = h and (w is True or not r)
                    try:
                        got = bool(eval(py, {}, {on: r, has: h, wb: w}))
                    except Exception as e:   # noqa: BLE001 - a rule this test cannot read is a failure, named
                        return p + ["COULD NOT LOOK: Decide's rule `" + expr + "` did not evaluate: " + str(e)]
                    if got != want:
                        p.append("Decide(ruleOn=%s, hasLiquid=%s, waterBased=%s) = %s, want %s" % (r, h, w, got, want))
    for rel, text in all_sources.items():
        if rel.replace("\\", "/") in ("FluidDef.cs", "RM_GroundSoak.cs") or rel.startswith("SelfTest"):
            continue
        if re.search(r"\.dampensGround\b", strip_comments(text)):
            p.append(rel + " reads dampensGround itself (a second decider): ask RM_GroundSoak")
    return p


def draw_problems(walls_src, sheet_layer_src):
    p = []
    w = strip_comments(walls_src)
    regen = strip_comments(body_of(walls_src, "public override void Regenerate()"))
    m = re.search(r"bool\s+(\w+)\s*=\s*[^;]*RM_GroundSoak\.Dampens\(", regen)
    if not m:
        p.append("Regenerate does not ask RM_GroundSoak.Dampens for the pit's liquid")
        return p
    damp = m.group(1)
    if not re.search(r"WaterSurface\([^;]*,\s*" + damp + r"\s*,[^;]*\)\s*;", regen):
        p.append("the clear-liquid sheet (WaterSurface) is not handed the damp answer")
    if not re.search(r"if\s*\(\s*!\s*sheet\s*&&\s*" + damp + r"\b[^)]*\)\s*\{?\s*OpaqueWetEdges\(", regen):
        p.append("an opaque damp liquid (the slimes) draws no damp band: Regenerate has no `!sheet && damp` OpaqueWetEdges")
    ws = strip_comments(body_of(walls_src, "private void WaterSurface("))
    if not re.search(r"if\s*\(\s*damp\s*\)\s*\{?\s*WetEdges\(", ws):
        p.append("WaterSurface draws WetEdges whatever the liquid (a fuel pit gets the damp band)")
    calls = re.findall(r"(?<!void )\bWetEdges\(", w)
    if len(calls) != 2:
        p.append("WetEdges is called %d times (want 2: the clear sheet and the opaque band, both behind the decider)" % len(calls))
    if not re.search(r"eng\.NoteDamp\([^;]*\b" + damp + r"\b[^;]*\);", regen):
        p.append("the walls layer does not trace what it decided (eng.NoteDamp with the damp answer): the live scene reads it")
    s = strip_comments(sheet_layer_src)
    if re.search(r"FluidAt\(c\)\s*==\s*RimMandrakeFlowWorks_DefOf\.RM_Fluid_Water\s*\?\s*Damp\(\)", s):
        p.append("the spilled sheet still picks the damp look by `== RM_Fluid_Water` (a second rule; slimes stay undamp)")
    if not re.search(r"Paint\.Damp\s*&&\s*RM_GroundSoak\.Dampens\(\s*s\.FluidAt\(c\)\s*\)\s*\?\s*Damp\(\)", s):
        p.append("the spilled sheet's damp look does not ask RM_GroundSoak.Dampens")
    return p


def inspect_problems(soak_src, mouseover_src, sheet_src, tank_src, mod_src, excavation_src):
    p = []
    upd = strip_comments(body_of(excavation_src, "public override void MapComponentUpdate()"))
    if "RM_GroundSoak.RedrawOnRuleChange();" not in upd:
        p.append("no frame calls RM_GroundSoak.RedrawOnRuleChange (a switch change leaves the old damp look drawn)")
    s = strip_comments(soak_src or "")
    m_damp = re.search(r'public\s+const\s+string\s+(\w+)\s*=\s*"' + re.escape(DAMP_LINE) + r'"\s*;', s)
    m_dry = re.search(r'public\s+const\s+string\s+(\w+)\s*=\s*"' + re.escape(DRY_LINE) + r'"\s*;', s)
    if not m_damp or not m_dry:
        p.append("RM_GroundSoak does not define the two string constants \"%s\" / \"%s\"" % (DAMP_LINE, DRY_LINE))
    damp_const = m_damp.group(1) if m_damp else "DampensLine"
    dry_const = m_dry.group(1) if m_dry else "DryLine"
    line_m = re.search(
        r"public\s+static\s+string\s+Line\s*\(\s*FluidDef\s+(\w+)\s*\)\s*=>\s*"
        r"\1\s*==\s*null\s*\|\|\s*!\s*RimMandrakeFlowWorksSettings\.waterBasedDampOnlyEnabled\s*\?\s*null\s*:\s*"
        r"\(\s*Dampens\(\s*\1\s*\)\s*\?\s*" + re.escape(damp_const) + r"\s*:\s*" + re.escape(dry_const) + r"\s*\)\s*;",
        s,
    )
    if not line_m:
        p.append("RM_GroundSoak.Line(FluidDef f) does not return null when f==null or switch off, else Dampens(f) ? DampensLine : DryLine")
    line_at = strip_comments(body_of(mouseover_src, "public static string LineAt("))
    m_pit = re.search(
        r"string\s+(\w+)\s*=\s*pit\s*!=\s*null\s*&&\s*ex\.WaterDlAt\(\s*c\s*\)\s*>\s*0\s*\?\s*RM_GroundSoak\.Line\([^;]+\)\s*:\s*null\s*;",
        line_at,
    )
    if not m_pit:
        p.append("the pit readout (RM_MouseoverDepth.LineAt) does not gate RM_GroundSoak.Line on ex.WaterDlAt(c) > 0")
    elif not re.search(r"return\s+[^;]*\b" + m_pit.group(1) + r"\b[^;]*;", line_at):
        p.append("the pit readout (RM_MouseoverDepth.LineAt) discards the damp line instead of returning it")
    readout = strip_comments(body_of(sheet_src, "public static string ReadoutAt("))
    m_sheet = re.search(r"string\s+(\w+)\s*=\s*RM_GroundSoak\.Line\(\s*fluid\s*\)\s*;", readout)
    if not m_sheet:
        p.append("the wet-square readout (RM_MapComponent_Sheet.ReadoutAt) does not ask RM_GroundSoak.Line(fluid)")
    elif not re.search(r"return\s+[^;]*\b" + m_sheet.group(1) + r"\b[^;]*;", readout):
        p.append("the wet-square readout (RM_MapComponent_Sheet.ReadoutAt) discards the damp line instead of returning it")
    if not re.search(r"RM_FilmMath\.Inspect\([^;]*RM_GroundSoak\.Dampens\(\s*fluid\s*\)\s*\)", readout):
        p.append("a fuel film's readout still says \"Damp ground\" (ReadoutAt does not pass RM_GroundSoak.Dampens(fluid) to RM_FilmMath.Inspect)")
    if not re.search(r"static\s+void\s+RedrawOnRuleChange\(\)", s) or "RedrawAll()" not in body_of(soak_src or "x{}", "RedrawOnRuleChange()"):
        p.append("RM_GroundSoak.RedrawOnRuleChange does not redraw the maps when the switch changes")
    tank = strip_comments(body_of(tank_src, "public override string GetInspectString()"))
    m_tank = re.search(r"string\s+(\w+)\s*=\s*Empty\s*\?\s*null\s*:\s*RM_GroundSoak\.Line\(\s*storedLiquid\.canalFluid\s*\)\s*;", tank)
    if not m_tank:
        p.append("the tank's inspect text does not ask RM_GroundSoak.Line(storedLiquid.canalFluid) when non-empty")
    elif not re.search(r'content\s*\+=\s*"\\n"\s*\+\s*' + m_tank.group(1) + r"\s*;", tank):
        p.append("the tank's inspect text discards the damp line instead of appending it")
    m = strip_comments(mod_src)
    if not re.search(r"public\s+static\s+bool\s+waterBasedDampOnlyEnabled\s*=\s*true\s*;", m):
        p.append("no Mod Setting waterBasedDampOnlyEnabled defaulting to true")
    if not re.search(r'Scribe_Values\.Look\(ref\s+waterBasedDampOnlyEnabled,\s*"waterBasedDampOnlyEnabled",\s*true\)', m):
        p.append("waterBasedDampOnlyEnabled is not saved with default true")
    if not re.search(r'CheckboxLabeled\("[^"]+",\s*ref\s+waterBasedDampOnlyEnabled,', m):
        p.append("waterBasedDampOnlyEnabled has no labelled checkbox in Mod Settings")
    keys = re.search(r'Section\(list,\s*"How cuts and liquids look",\s*new\[\]\s*\{[^}]*\}', m)
    if keys is None or '"waterBasedDampOnlyEnabled"' not in keys.group(0):
        p.append("waterBasedDampOnlyEnabled is not in the \"How cuts and liquids look\" section's search keys")
    return p


def check(name, problems, want_ok=True):
    ok = (not problems) == want_ok
    print("  %-5s %s %s" % ("ok" if ok else "FAIL", name, "" if ok else ("; ".join(problems) or "planted regression passed")))
    if not ok:
        FAILS.append(name)


def opt(rel):
    path = os.path.join(SRC, rel)
    return open(path, encoding="utf-8").read() if os.path.exists(path) else None


def main():
    sources = {}
    for path in glob.glob(os.path.join(SRC, "**", "*.cs"), recursive=True):
        sources[os.path.relpath(path, SRC)] = open(path, encoding="utf-8").read()
    texts = def_texts()
    defs = fluid_defs(texts)
    fluiddef = read("FluidDef.cs")
    soak = opt("RM_GroundSoak.cs")
    walls = read("Superdeep/RM_ExcavationWalls.cs")
    layer = read("Sheet/SectionLayer_RMSheetWater.cs")
    mouse = read("RM_MouseoverDepth.cs")
    sheet = read("Sheet/RM_MapComponent_Sheet.cs")
    tank = read("LiquidTypes/Building_LiquidTank.cs")
    mod = read("RimMandrakeFlowWorksMod.cs")
    excav = read("RM_MapComponent_Excavation.cs")

    print("water-based liquids dampen the ground (RIMMANDRAKE_ADD_ONLY_WATER_BASED_LIQUIDS_DAMPEN_GROUND)")
    check("defs_state_water_based", defs_problems(defs))
    check("one_decider_reads_the_field", decider_problems(fluiddef, soak, sources))
    check("pit_band_and_sheet_ask_it", draw_problems(walls, layer))
    check("inspect_lines_and_switch", inspect_problems(soak, mouse, sheet, tank, mod, excav))

    print("planted regressions (each must FAIL its case)")
    chem_wet = dict(defs, RM_Fluid_Chemfuel="true")
    check("planted: chemfuel marked water-based", defs_problems(chem_wet), want_ok=False)
    slime_dry = dict(defs, RM_Fluid_SlimeGreen="false")
    check("planted: a slime marked dry", defs_problems(slime_dry), want_ok=False)
    unstated = dict(defs, RM_Fluid_Astrofuel=None)
    check("planted: astrofuel unstated", defs_problems(unstated), want_ok=False)
    if soak:
        always = re.sub(r"(static\s+bool\s+Decide\s*\([^)]*\)\s*=>\s*)[^;]+;", r"\1hasLiquid;", soak)
        check("planted: the decider ignores the field", decider_problems(fluiddef, always, sources), want_ok=False)
        bypass = re.sub(r"(static\s+bool\s+Dampens\s*\(\s*FluidDef\s+\w+\s*\)\s*=>\s*)[^;]+;", r"\1f != null;", soak)
        check("planted: Dampens bypasses Decide", decider_problems(fluiddef, bypass, sources), want_ok=False)
        swapped = soak.replace("Dampens(f) ? DampensLine : DryLine", "Dampens(f) ? DryLine : DampensLine")
        check("planted: Line swaps DampensLine and DryLine", inspect_problems(swapped, mouse, sheet, tank, mod, excav), want_ok=False)
        no_switch = soak.replace("|| !RimMandrakeFlowWorksSettings.waterBasedDampOnlyEnabled ", "")
        check("planted: Line ignores the switch", inspect_problems(no_switch, mouse, sheet, tank, mod, excav), want_ok=False)
    second = dict(sources)
    second["Sheet/SectionLayer_RMSheetWater.cs"] = layer + "\n// x\nclass Z { bool b(FluidDef f) => f.dampensGround == true; }\n"
    check("planted: a second decider reads the field", decider_problems(fluiddef, soak, second), want_ok=False)
    banded = re.sub(r"if\s*\(\s*damp\s*\)\s*(\{?\s*WetEdges\()", r"\1", walls, count=1)
    check("planted: the clear sheet draws the band for every liquid", draw_problems(banded, layer), want_ok=False)
    old_sheet = re.sub(r"RM_GroundSoak\.Dampens\(\s*s\.FluidAt\(c\)\s*\)",
                       "s.FluidAt(c) == RimMandrakeFlowWorks_DefOf.RM_Fluid_Water", layer)
    check("planted: the sheet keeps the water-only rule", draw_problems(walls, old_sheet), want_ok=False)
    pit_wet_at = mouse.replace("ex.WaterDlAt(c) > 0", "ex.WetAt(c)")
    check("planted: pit readout gates on WetAt (misses <=5 cm)", inspect_problems(soak, pit_wet_at, sheet, tank, mod, excav), want_ok=False)
    pit_drop = mouse.replace(' + (soak != null ? " · " + soak : "")', "")
    check("planted: pit readout discards the damp line", inspect_problems(soak, pit_drop, sheet, tank, mod, excav), want_ok=False)
    no_tank = tank.replace("RM_GroundSoak.Line(", "RM_GroundSoakX(")
    check("planted: the tank has no line", inspect_problems(soak, mouse, sheet, no_tank, mod, excav), want_ok=False)
    tank_drop = tank.replace('content += "\\n" + soak;', "")
    check("planted: the tank discards the damp line", inspect_problems(soak, mouse, sheet, tank_drop, mod, excav), want_ok=False)

    if FAILS:
        print("FAIL: %d of the cases above (%s)" % (len(FAILS), ", ".join(FAILS)))
        return 1
    print("PASS: all cases and every planted regression caught")
    return 0


if __name__ == "__main__":
    sys.exit(main())
