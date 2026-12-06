#!/usr/bin/env python3
"""selftest_flowworks_swale.py — static half of the swale floor (swale_soaks_and_enriches, FlowWorks 0.2.0).

Reads the shipped source, terrain/thing defs and validation and reds on each break the swale's bounds exist to
prevent: RM_Swale defined as a Building ThingDef instead of a TerrainDef floor with designationCategory, the floor
tick not gated on swaleEnabled or on IsFed, the cap (top rung never stepped) gone, excavated cells stepped, a
non-water fluid feeding it, the setting missing from Scribe/UI/suite.toggles, or the .cs missing from the csproj.
Mutants are applied to in-memory copies, never the files.
"""
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

FW = Path(__file__).resolve().parent
CS = FW / "Source" / "Swale" / "RM_Swale.cs"
MOD = FW / "Source" / "RimMandrakeFlowWorksMod.cs"
PROJ = FW / "Source" / "RimMandrake_FlowWorks.csproj"
THINGS = FW / "Defs" / "Canals" / "ThingDefs" / "FlowWorks_ThingDefs.xml"
TERRAIN = FW / "Defs" / "Canals" / "TerrainDefs" / "FlowWorks_Terrain.xml"
VAL = FW / "northstar" / "extensions.py"


def findings(cs, mod, proj, things, terrain, val):
    out = []
    tick = re.search(r"public override void MapComponentTick\(\)(.*?)\n\t\t}\n", cs, re.S)
    body = tick.group(1) if tick else ""
    if "if (!RimMandrakeFlowWorksSettings.swaleEnabled" not in body:
        out.append("RM_MapComponent_Swale.MapComponentTick not gated on swaleEnabled")
    if "RM_SwaleRules.IsFed(" not in body:
        out.append("RM_MapComponent_Swale.MapComponentTick not gated on IsFed")
    step = re.search(r"public static bool TryStep\((.*?)\n\t\t}\n", cs, re.S)
    sb = step.group(1) if step else ""
    if "r >= props.ladder.Count - 1" not in sb:
        out.append("TryStep lost the cap (top rung must never step)")
    if "IsExcavated(c)" not in sb:
        out.append("TryStep may step excavated cells")
    if "BaseTerrainAt(c)" not in sb:
        out.append("TryStep does not read base terrain")
    fed = re.search(r"public static bool IsFed\((.*?)\n\t\t}\n", cs, re.S)
    if not fed or 'fluid.defName == "RM_Fluid_Water"' not in fed.group(1):
        out.append("IsFed accepts a non-water fluid")
    if 'Scribe_Values.Look(ref swaleEnabled, "swaleEnabled", true)' not in mod:
        out.append("swaleEnabled not Scribed under its own key, default true")
    if not re.search(r'CheckboxLabeled\("[^"]*",\s*ref swaleEnabled,', mod):
        out.append("swaleEnabled has no checkbox in the settings window")
    if 'Compile Include="Swale\\RM_Swale.cs"' not in proj:
        out.append("RM_Swale.cs missing from the csproj (EnableDefaultCompileItems false)")
    if 'Compile Include="Swale\\RM_SwaleFloorMath.cs"' not in proj:
        out.append("RM_SwaleFloorMath.cs missing from the csproj")
    troot = ET.fromstring(things.encode())
    old_thing = next((x for x in troot.iter("ThingDef") if x.findtext("defName") == "RM_Swale"), None)
    if old_thing is not None:
        out.append("RM_Swale must not be a Building ThingDef in FlowWorks_ThingDefs.xml")
    froot = ET.fromstring(terrain.encode())
    terr = next((x for x in froot.iter("TerrainDef") if x.findtext("defName") == "RM_Swale"), None)
    if terr is None:
        out.append("RM_Swale TerrainDef missing from FlowWorks_Terrain.xml")
    else:
        if not (terr.findtext("designationCategory") or "").strip():
            out.append("RM_Swale TerrainDef missing designationCategory")
    if '"swaleEnabled"' not in val or '@suite.chain("swale_enrichment")' not in val:
        out.append("validation lacks the swaleEnabled toggle or its chain")
    return out


def main():
    src = [p.read_text() for p in (CS, MOD, PROJ, THINGS, TERRAIN, VAL)]
    live = findings(*src)
    print("shipped:", live or "ok")
    fails = list(live)
    cs, mod, proj, things, terrain, val = src
    muts = {
        "tick ungated": (cs.replace("if (!RimMandrakeFlowWorksSettings.swaleEnabled || map == null)", "if (map == null)"), mod, proj, things, terrain, val),
        "cap removed": (cs.replace("r >= props.ladder.Count - 1", "r >= props.ladder.Count"), mod, proj, things, terrain, val),
        "tar feeds": (cs.replace('fluid.defName == "RM_Fluid_Water"', "fluid != null"), mod, proj, things, terrain, val),
        "dropped from csproj": (cs, mod, proj.replace('Compile Include="Swale\\RM_Swale.cs"', ""), things, terrain, val),
        "not scribed": (cs, mod.replace('Scribe_Values.Look(ref swaleEnabled, "swaleEnabled", true);', ""), proj, things, terrain, val),
        "old ThingDef put back": (cs, mod, proj, things.replace("</Defs>", "<ThingDef><defName>RM_Swale</defName></ThingDef></Defs>"), terrain, val),
        "no designationCategory": (cs, mod, proj, things, terrain.replace("<designationCategory>Floors</designationCategory>", ""), val),
    }
    for name, args in muts.items():
        red = bool(findings(*args))
        print("mutant %s: %s" % (name, "red" if red else "STAYED GREEN"))
        if not red:
            fails.append("mutant stayed green: " + name)
    print("FAIL" if fails else "PASS", *fails, sep="\n  ")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
