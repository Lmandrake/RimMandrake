#!/usr/bin/env python3
"""A Tusken is never drawn bare: the gene is on the xenotype, its node classes exist, and every texture that
RSW_TuskenLook.cs can name (mask, wraps, shroud, child, baby) is there in three facings with its cloth mask.
The harm: a missing texture draws a pink square, a missing mask dyes leather and metal, a lost gene shows a bare face."""
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

MOD = Path(__file__).resolve().parent
sys.path.insert(0, str(MOD.parents[1] / "RimMandrake" / "Utils"))
TEX = MOD / "Textures"


def names(node):
    """Every texture name the C# builds for one render node."""
    if node.findtext("head") == "true":
        return ["Head_Child", "Head_Female"] + ["Head_Male" + chr(65 + i) for i in range(int(node.findtext("maleMasks") or 1))]
    return ["Body_Child", "Body_Baby"] + ["Wraps_" + b for b in ("Male", "Female", "Thin", "Fat", "Hulk")] + ["Shroud_" + b for b in ("Female", "Thin", "Fat", "Hulk")]


def class_errors(nodes, src):
    """Every Class and nodeClass on the render nodes must match namespace + class in RSW_TuskenLook.cs."""
    m = re.search(r"\bnamespace\s+([A-Za-z0-9_.]+)", src)
    ns = m.group(1) if m else ""
    errs = []
    for n in nodes:
        for cls in (n.get("Class"), n.findtext("nodeClass")):
            if not cls:
                errs.append("render node missing Class or nodeClass")
                continue
            short = cls.rsplit(".", 1)[-1]
            if (ns and cls != f"{ns}.{short}") or not re.search(r"class %s\b" % re.escape(short), src):
                errs.append(f"{cls}: no such class in RSW_TuskenLook.cs")
    return errs


def main():
    bad = []; seen = 0
    src = (MOD / "Source/RSW_TuskenLook.cs").read_text(encoding="utf-8")
    gene = next(g for g in ET.parse(MOD / "Defs/GeneDefs/RSW_TuskenMasked.xml").getroot() if g.findtext("defName") == "RSW_Tusken_Masked")
    nodes = gene.findall("renderNodeProperties/li")
    if sorted(n.findtext("head") == "true" for n in nodes) != [False, True]:
        bad.append("the gene needs one body node and one head node")
    bad.extend(class_errors(nodes, src))
    for n in nodes:
        for name in names(n):
            if name.split("_")[0] + "_" not in src:
                bad.append(f"{name}: the C# no longer builds this name; correct names() here")
            for v in ("south", "east", "north"):
                for m in ("", "m"):
                    p = TEX / (n.findtext("texRoot") + f"{name}_{v}{m}.png"); seen += 1
                    if not p.exists():
                        bad.append(f"missing {p.relative_to(MOD)}")
    xeno = next(x for x in ET.parse(MOD / "Defs/XenotypeDefs/RimMandrakeXenotypes.xml").getroot() if x.findtext("defName") == "RSW_RimMandrakeTusken")
    if "RSW_Tusken_Masked" not in [g.text for g in xeno.findall("genes/li")]:
        bad.append("RSW_RimMandrakeTusken does not carry RSW_Tusken_Masked")
    import gen_races_mod
    if "RSW_Tusken_Masked" not in gen_races_mod.OWNER_GENE_ADDITIONS.get("RSW_RimMandrakeTusken", ()):
        bad.append("gen_races_mod would drop RSW_Tusken_Masked on the next build")
    print("\n".join("FAIL " + b for b in bad) or f"PASS {seen} Tusken textures present, gene wired in the shipped file and the generator")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
