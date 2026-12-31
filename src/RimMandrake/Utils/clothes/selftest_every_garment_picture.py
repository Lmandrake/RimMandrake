#!/usr/bin/env python3
"""selftest_every_garment_picture.py: no garment of ours has a missing picture, for any body and any side.

    python3 src/RimMandrake/Utils/clothes/selftest_every_garment_picture.py [--list]     exit 0 = none is missing; --list prints what was looked at

The owner saw the red cross on a fat person in a cloak (Dec 28 2026: "I see red x magenta stuff on Cloaks display"). The program reads every def of every mod
below src/ that is worn (a ThingDef with a worn picture, and a ThingStyleDef), parents and patches included, and asks for each picture as the game does
(ApparelGraphicRecordGetter, Graphic_Multi.Init): a thing for the head or a pack is one set of pictures, everything else is one set for each of the five bodies,
and for the child when a child may wear it. It is a fault when
  * a set has no picture at all: the game draws the red cross;
  * the front or the side is missing: the game shows another side there;
  * the back is missing, but for the cross belts of BACK_IS_FRONT, which look right with their front turned;
  * a set for another kind of head or body (RM_PaintedClothes/On...) lacks a side that the garment itself has, or belongs to no garment;
  * the picture of the garment on the ground is missing.
A path of the game's own is looked up among the pictures that Painted Clothes has for the game's garments. A picture that git holds but that this clone did
not fetch (a slim clone) counts as there."""
import copy
import json
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
BODIES, SIDES = ("Male", "Female", "Thin", "Fat", "Hulk"), ("south", "east", "north")
ONE_BODY = {"MadeForTheRakatan"}                                             # the rule in the code of the garment lets only the thin body put it on
HEAD = {"Overhead", "EyeCover"}
SETS = "RM_PaintedClothes/"
BACK_IS_FRONT = {"SWApparel/Accessories/bandolier_traveler/Apparel", "SWApparel/Accessories/bandolier_chewbacca/Apparel"}


def merged(parent, child):
    """A def with what it takes from its parent, as the game merges them: a list grows, a child with Inherit="False" stands alone."""
    if (child.get("Inherit") or "").lower() == "false": return copy.deepcopy(child)
    out = copy.deepcopy(child)
    for p in parent:
        if p.tag == "li": continue
        mine = out.find(p.tag)
        if mine is None: out.append(copy.deepcopy(p))
        elif len(p) and len(mine): out.remove(mine); out.append(merged(p, mine))
    if any(c.tag == "li" for c in child): out[:0] = [copy.deepcopy(p) for p in parent if p.tag == "li"]
    return out


def garments(src):
    """(mod folder, def) of everything worn below `src`."""
    raw = []
    for f in sorted(src.glob("Rim*/*/**/*.xml")):
        mod = src / f.relative_to(src).parts[0] / f.relative_to(src).parts[1]
        if not {"Defs", "Patches"} & set(f.relative_to(mod).parts): continue
        try: root = ET.parse(f).getroot()
        except ET.ParseError as e: raise SystemExit(f"{f}: not XML: {e}")
        raw += [(mod, d) for d in root.iter() if d.tag in ("ThingDef", "ThingStyleDef")]
    named = {d.get("Name"): d for _, d in raw if d.get("Name")}

    def full(d, deep=0):
        up = named.get(d.get("ParentName")); return merged(full(up, deep + 1), d) if up is not None and deep < 20 else d
    for mod, d in raw:
        if (d.get("Abstract") or "").lower() == "true": continue
        d = full(d)
        paths = [p for p in [d.findtext("apparel/wornGraphicPath"), d.findtext("wornGraphicPath")] + [x.text for x in d.findall("apparel/wornGraphicPaths/li")] if p and p.strip()]
        if paths: yield mod, d, [p.strip() for p in paths]


def look(src):
    """-> (faults, what was looked at)."""
    textures = {}
    for t in list(src.glob("Rim*/*/Textures")) + list(src.glob("Rim*/*/*/Textures")):
        for f in t.rglob("*.png"): textures.setdefault(f.relative_to(t).as_posix()[:-4], f)
    git = subprocess.run(["git", "ls-files", "-t", "-z", "."], cwd=src, capture_output=True, text=True)
    for line in git.stdout.split("\0") if git.returncode == 0 else []:
        if line.startswith("S ") and line.endswith(".png") and "/Textures/" in line: textures.setdefault(line.split("/Textures/", 1)[1][:-4], None)      # held, not fetched here
    faults, seen, stems = [], [], set()
    for mod, d, paths in garments(src):
        name = d.findtext("defName") or "?"; layers = {x.text for x in d.findall("apparel/layers/li")}
        if d.tag == "ThingDef" and not layers: faults.append(f"{name}: its layers are not known"); continue
        stages = d.findtext("apparel/developmentalStageFilter") or "Adult"; cut = ONE_BODY & {str(e.get("Class")).rsplit(".", 1)[-1] for e in d.findall("modExtensions/li")}; bodies = [b for b in BODIES if "Adult" in stages and (not cut or b == "Thin")] + (["Child"] if "Child" in stages else [])
        for path in paths:
            pack = "Belt" in layers and (d.find("apparel/wornGraphicData") is None or (d.findtext("apparel/wornGraphicData/renderUtilityAsPack") or "false").lower() == "true")
            flat = bool(layers & HEAD) or pack or d.tag == "ThingStyleDef" and any(f"{path}_{s}" in textures for s in SIDES)
            game = not any(k.startswith(path + "_") for k in textures); base = SETS if game else ""        # the game's own picture: we have painted it
            for stem in [path] if flat else [f"{path}_{b}" for b in bodies]:
                stems.add(stem); have = [s for s in SIDES if f"{base}{stem}_{s}" in textures]; seen.append(f"{name} {stem}")
                if not have: faults.append(f"{name}: {stem} has no picture at all: a red cross"); continue
                for s in SIDES:
                    if s not in have and not (s == "north" and path in BACK_IS_FRONT) and not game: faults.append(f"{name}: {stem}_{s} is missing")
        lying = d.findtext("graphicData/texPath")
        if d.tag == "ThingDef" and lying and lying not in textures and not any(k.startswith((lying + "/", lying + "_")) for k in textures) and f"{SETS}{lying}" not in textures and lying.startswith(("SWApparel", "RSW", "RUT", "RM_")):
            faults.append(f"{name}: {lying} (on the ground) is missing")
    # The game and its expansions are outside src. Their painted paths are in the shipped manifest.
    manifest = src / "RimMandrake/PaintedClothes/worn_looks.json"
    if manifest.is_file():
        for path, bodies in json.loads(manifest.read_text()).items():
            stems.update(f"{path}_{body}" if body else path for body in bodies)
    sets = {}
    for k in textures:
        if k.startswith(SETS + "On") and k.rsplit("_", 1)[-1] in SIDES:
            stem, side = k.rsplit("_", 1); parts = stem[len(SETS):].split("/"); cut = 2 if parts[1].startswith("On") else 1
            sets.setdefault((" ".join(parts[:cut]), "/".join(parts[cut:])), set()).add(side)
    for (kind, stem), sides in sorted(sets.items()):
        own = {s for s in SIDES if f"{stem}_{s}" in textures or f"{SETS}{stem}_{s}" in textures} - ({"north"} if stem.rsplit("_", 1)[0] in BACK_IS_FRONT else set())
        if stem not in stems or not own: faults.append(f"{kind}: {stem} belongs to no garment")
        elif own - sides: faults.append(f"{kind}: {stem} has no {' and '.join(sorted(own - sides))}")
        seen.append(f"{kind} {stem}")
    return faults, seen


def trial():
    """The program itself must go red: a small mod with one good cloak, then the same with a picture taken away."""
    with tempfile.TemporaryDirectory() as tmp:
        mod = Path(tmp) / "RimTrial/Cloaks"; (mod / "Defs").mkdir(parents=True); tex = mod / "Textures"
        (mod / "Defs/a.xml").write_text("""<Defs><ThingDef Name="Base" Abstract="True"><apparel><layers><li>Shell</li></layers></apparel></ThingDef>
            <ThingDef ParentName="Base"><defName>Cloak</defName><apparel><wornGraphicPath>RM_T/Cloak</wornGraphicPath></apparel></ThingDef>
            <ThingDef><defName>Cap</defName><apparel><layers><li>Overhead</li></layers><wornGraphicPath>RM_T/Cap</wornGraphicPath></apparel></ThingDef></Defs>""")
        files = [f"RM_T/Cloak_{b}_{s}" for b in BODIES for s in SIDES] + [f"RM_T/Cap_{s}" for s in SIDES] + [f"{SETS}OnManChins/OnPaintedBodies/RM_T/Cap_{s}" for s in SIDES]
        for f in files: p = tex / f"{f}.png"; p.parent.mkdir(parents=True, exist_ok=True); p.write_bytes(b"")
        bad = [f"whole mod: {f}" for f in look(Path(tmp))[0]]
        for gone, word in ((["RM_T/Cloak_Fat_" + s for s in SIDES], "red cross"), (["RM_T/Cloak_Hulk_north"], "Hulk_north is missing"), (["RM_T/Cap_east"], "Cap_east is missing"),
                           ([f"{SETS}OnManChins/OnPaintedBodies/RM_T/Cap_north"], "has no north")):
            for g in gone: (tex / f"{g}.png").unlink()
            if not any(word in f for f in look(Path(tmp))[0]): bad.append(f"it does not see that {gone[0]} is gone")
            for g in gone: (tex / f"{g}.png").write_bytes(b"")
        defs = mod / "Defs/a.xml"
        tree = ET.parse(defs)
        cap = next(d for d in tree.getroot() if d.findtext("defName") == "Cap")
        tree.getroot().remove(cap)
        tree.write(defs)
        if not any("RM_T/Cap belongs to no garment" in f for f in look(Path(tmp))[0]):
            bad.append("it accepts a cap variant after its def is removed")
        return bad


if __name__ == "__main__":
    broken = trial()
    for b in broken: print("FAIL  the program itself:", b)
    faults, seen = look(ROOT / "src")
    if "--list" in sys.argv: print("\n".join(seen))
    for f in faults: print("FAIL ", f)
    print(f"{len(seen)} sets of pictures looked at, {len(faults)} fault(s)"); sys.exit(1 if faults or broken or len(seen) < 300 else 0)
