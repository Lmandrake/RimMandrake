#!/usr/bin/env python3
"""A face tattoo is never drawn over an alien's painted head, and an eye gene is drawn on the painted eyes.
The harm (seen live 2026-12-25): black tattoos across snouts and a breath mask, and a Hutt with a second pair of eyes on its mouth.
Reads: the C# (RSW_PaintedHeads.cs), the head defs, and that every head picture folder the C# tests for is the one the defs use."""
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

MOD = Path(__file__).resolve().parent
bad = 0


def check(name, ok, detail=""):
    global bad
    bad += not ok
    print("PASS" if ok else "FAIL", name, "" if ok else str(detail)[:300])


src = (MOD / "Source/RSW_PaintedHeads.cs").read_text(encoding="utf-8")
folder = re.search(r'HeadFolder = "([^"]+)"', src).group(1)
heads = [h for f in sorted((MOD / "Defs/HeadTypeDefs").glob("*.xml")) for h in ET.parse(f).getroot().findall("HeadTypeDef")]
paths = {h.findtext("defName"): h.findtext("graphicPath") for h in heads if h.findtext("defName") and h.findtext("graphicPath")}
outside = sorted(n for n, p in paths.items() if not p.startswith((folder, "Things/Pawn/Humanlike/Heads/")))      # the game draws tattoos for its own heads
check(f"every head picture is an alien one under {folder} or the game's own", len(paths) > 40 and not outside, outside or len(paths))
check("the C# is compiled into the mod", "RSW_PaintedHeads.cs" in (MOD / "Source/RSW_StarWarsRaces.csproj").read_text(encoding="utf-8"))

xeno = ET.parse(MOD / "Defs/XenotypeDefs/RimMandrakeXenotypes.xml").getroot()
hutt = next(x for x in xeno if x.findtext("defName") == "RSW_RimMandrakeHutt")
genes = [g.text for g in hutt.findall("genes/li")]
mine = [h for h in heads if h.findtext("requiredGenes/li") in genes and h.findtext("defName")]
check("a Hutt has a head of each sex", {h.findtext("gender") for h in mine} == {"Male", "Female"}, [h.findtext("defName") for h in mine])
vec = lambda t: tuple(float(v) for v in t.strip("()").split(","))      # noqa: E731
for h in mine:
    e = next((x for x in h.findall("modExtensions/li") if x.get("Class") == "RimMandrake.StarWars.Races.RSW_PaintedEyes"), None)
    if e is None:
        check(f"{h.findtext('defName')}: says where its painted eyes are", False, "no RSW_PaintedEyes")
        continue
    r, l, s = (vec(e.findtext(k)) for k in ("southRight", "southLeft", "east"))
    check(f"{h.findtext('defName')}: eyes level, a pair, above the game's place for a human's (z 0.18)",
          r[0] < 0 < l[0] and r[2] == l[2] > 0.18 and s[0] > 0 and s[2] > 0.18, (r, l, s))
for f in ("southRight", "southLeft", "east"):
    check(f"the C# has the field {f}", re.search(rf"public Vector3 {f};", src))
print(f"selftest_painted_heads: {bad} failed")
sys.exit(1 if bad else 0)
