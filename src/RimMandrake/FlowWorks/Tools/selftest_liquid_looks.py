#!/usr/bin/env python3
"""selftest_liquid_looks.py -- FLOWWORKS_LIQUID_LOOKS_1: the per-liquid look table is complete and shipped.

Pins, offline:
  1. every field a look row uses is a real public field of RM_LiquidSurfaceLook (a misspelt XML field would be a
     load error that discards the whole LiquidDef);
  2. every liquid that reaches a terrain has a look: each LIQUID_DEF_ROWS row with a terrainSuite or canalFluid,
     and each canal FluidDef in Defs/Canals/FluidDefs (through its row or FLUID_SURFACE_LOOKS);
  3. no two looks are the same surface (shader + texture + tint), so each liquid can be told apart;
  4. the water family draws no overlay (owner: "make the water just look like Shallow water"); every liquid has a
     wading wake (ruling #19, 2026-10-11), thin water strongest, slime between, tar barely;
  5. the generated registry and fluid-look patch match the table byte-for-byte (edit the table, never the XML).
"""
import importlib.util
import re
import sys
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path

HERE = Path(__file__).resolve().parent
MOD = HERE.parent
fails = []


def check(ok, msg):
    print(("PASS " if ok else "FAIL ") + msg)
    if not ok:
        fails.append(msg)


spec = importlib.util.spec_from_file_location("gls", HERE / "generate_liquid_suite.py")
G = importlib.util.module_from_spec(spec)
spec.loader.exec_module(G)

# 1 field names
cs = (MOD / "Source" / "RM_LiquidSurface.cs").read_text(encoding="utf-8")
body = cs[cs.index("public class RM_LiquidSurfaceLook"):cs.index("public class RM_LiquidSurface :")]
names = set()
for decl in re.findall(r"public\s+(?:float|bool|string|Color)\s+([^;]+);", body):
    # Strip parenthesized initializers (e.g. new Color(0.84f, 0.91f, 0.96f)) before splitting multi-declarators on ','
    cleaned = re.sub(r"\([^)]*\)", "", decl)
    for part in cleaned.split(","):
        names.add(part.split("=")[0].strip())
bad_names = sorted(n for n in names if not re.fullmatch(r"[A-Za-z_]\w*", n))
check(not bad_names, "parsed C# field names are clean identifiers (bad: %s)" % bad_names)
all_looks = dict(G.SURFACE_LOOKS)
all_looks.update(G.FLUID_SURFACE_LOOKS)
unknown = sorted({f for look in all_looks.values() for f in look} - names)
check(not unknown, "every look field is a C# field (unknown: %s)" % unknown)
check(set(G._LOOK_FIELDS) <= names, "emitter field list is all C# fields (%s)" % sorted(set(G._LOOK_FIELDS) - names))
check(all(f in G._LOOK_FIELDS for look in all_looks.values() for f in look), "emitter writes every field a row sets")

# 2 coverage
missing = [k for k, r in G.LIQUID_DEF_ROWS.items()
           if (r.get("terrainSuite") or r.get("canalFluid")) and k not in G.SURFACE_LOOKS
           and k not in G.VANILLA_LOOK_ROWS]
check(not missing, "every row that reaches a terrain has a look (missing: %s)" % missing)
bad_vanilla = sorted(k for k in G.VANILLA_LOOK_ROWS
                     if k in G.SURFACE_LOOKS or G.LIQUID_DEF_ROWS[k].get("canalFluid"))
check(not bad_vanilla, "a vanilla-look row has no look and no canal fluid (bad: %s)" % bad_vanilla)
canal = set()
for p in (MOD / "Defs" / "Canals" / "FluidDefs").glob("*.xml"):
    for el in ET.parse(p).getroot():
        if el.tag == "RimMandrake.FlowWorks.FluidDef":
            dn = (el.findtext("defName") or "").strip()
            if dn:
                canal.add(dn)
by_row = {r.get("canalFluid"): k for k, r in G.LIQUID_DEF_ROWS.items() if r.get("canalFluid")}
uncovered = sorted(f for f in canal if f not in G.FLUID_SURFACE_LOOKS and by_row.get(f) not in G.SURFACE_LOOKS)
check(len(canal) >= 8, "sanity: found the canal fluids (%d)" % len(canal))
check(not uncovered, "every canal fluid has a look (uncovered: %s)" % uncovered)

# 3 distinct (rows that ADOPT vanilla terrains -- fresh/salt -- are vanilla water and exempt)
seen = {}
for k, look in all_looks.items():
    if k in ("freshwater", "saltwater"):
        continue
    key = (look.get("shader", "Water"), look.get("texture"), look.get("tint"))   # the documented surface, no extras
    seen.setdefault(key, []).append(k)
dups = [v for v in seen.values() if len(v) > 1]
check(not dups, "no two liquids share one surface (dups: %s)" % dups)

# 4 water family
for k in ("freshwater", "saltwater", "brine", "toxic", "boiling", "icy"):
    look = G.SURFACE_LOOKS[k]
    check(not look.get("overlay") and look.get("shader", "Water") == "Water",
          "%s is vanilla water: no overlay" % k)
# ruling #19 (owner card, 2026-10-11): "Every liquid gets a wading wake value"
every = dict(all_looks)
every.update(G.FLUID_SURFACE_LOOKS)
nowake = sorted(k for k, look in every.items() if not (0 < float(look.get("wake", 0)) <= 1))
check(len(every) >= 20 and not nowake, "every liquid has a wake in (0, 1] (%d looks; missing: %s)" % (len(every), nowake))
w = lambda k: float(G.SURFACE_LOOKS[k]["wake"])
check(w("freshwater") >= 0.9 and w("tar") <= 0.15, "water ripples clearly (%.2f), tar barely moves (%.2f)" % (w("freshwater"), w("tar")))
check(w("tar") < w("slime_red") < w("freshwater"), "slime sits between tar and water")
check(float(G.FLUID_SURFACE_LOOKS["RM_Fluid_Oil"]["wake"]) < float(G.FLUID_SURFACE_LOOKS["RM_Fluid_Blood"]["wake"]) < w("freshwater"),
      "oil stirs less than blood, blood less than water")
for k in ("slime_red",):
    check(G.SURFACE_LOOKS[k].get("shader") == "Flow" and G.SURFACE_LOOKS[k].get("splashes") is False,
          "%s is a thick liquid: flow shader, no splash" % k)

# round 1b (13e7f8c82) moved tar off the water shader onto the plain Solid terrain shader (the lava shader tinted it olive)
check(G.SURFACE_LOOKS["tar"].get("shader") == "Solid"
      and G.SURFACE_LOOKS["tar"].get("tint") == "(0.07,0.065,0.06)",
      "tar uses the plain Solid terrain shader with a near-black tint (owner 2026-10-06, round 1b; darker by his look "
      "2026-11-12: \"It should be dark indeed.\")")

# 5 generated output in sync
with tempfile.TemporaryDirectory() as td:
    td = Path(td)
    G.build_liquiddef_registry(td)
    G.build_fluid_looks_patch(td)
    for gen, shipped in (("RM_LiquidDefRegistry.xml", MOD / "Defs" / "LiquidTypes" / "LiquidDefs"),
                         ("RM_FluidSurfaceLooks.xml", MOD / "Patches" / "LiquidTypes")):
        same = (td / gen).read_bytes() == (shipped / gen).read_bytes()
        check(same, "%s matches the table (regenerate: python3 Tools/generate_liquid_suite.py)" % gen)
pit = (MOD / "Defs" / "Canals" / "FluidDefs" / "FlowWorks_PitFluids.xml").read_text(encoding="utf-8")
check("<surfaceLook>" not in pit, "no hand-written surfaceLook left in FlowWorks_PitFluids.xml (the patch carries it)")

print("%d FAIL" % len(fails) if fails else "ALL PASS")
sys.exit(1 if fails else 0)
