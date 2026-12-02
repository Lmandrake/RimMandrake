#!/usr/bin/env python3
"""art_owed_check.py: the outcome check of item COLD_STORAGE_ART_BUILD_SPRITE_BATCH (the cold-storage art of
design/RimStarWars/cold_storage_line_2026-10-26.md section 7).

The need: the cold-storage things that a player sees draw our own art, not a vanilla stand-in.
A texPath counts as ours when a git-tracked file under some src/**/Textures/ serves it. Defs need texPath.png for
single textures, a facing PNG for Graphic_Multi, or a PNG in the texPath/ folder for Graphic_Random and
Graphic_StackCount. Reskin patches can inherit the layout from external defs. A slim clone without media gives
the same answer.

  python3 art_owed_check.py coldstorage   every texPath in src/RimMandrake/ColdStorage/Defs (buildings and item icons)
  python3 art_owed_check.py cooling       every texPath in src/RimStarWars/Cuisine/Defs/RSW_CoolingUnits.xml
  python3 art_owed_check.py reskin        a Cuisine patch gives VCE_CanningMachine and the 5 VCE_Canned* tins our texPath
  python3 art_owed_check.py motes         at least 3 mote or fleck defs in ColdStorage or Cuisine draw our art
  python3 art_owed_check.py carbon        every texPath in src/RimStarWars/Cuisine/Defs/RSW_CarbonFreezing.xml, and the
                                          press's freeze recipes show a carbon-steam fleck of our art while they work
                                          (item COLD_STORAGE_CARBONFREEZE_REDRAW_INTERIM_ART)

Exit 0: the need is met. Exit 1: not met (each miss printed). Exit 2: could not look (no git, no defs read).
"""
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
CS_DEFS = ROOT / "src/RimMandrake/ColdStorage/Defs"
CUISINE = ROOT / "src/RimStarWars/Cuisine"
TINS = ("VCE_CanningMachine", "VCE_CannedMeat", "VCE_CannedFish", "VCE_CannedFruit", "VCE_CannedProduce", "VCE_CannedAP")


def our_textures():
    out = subprocess.run(["git", "-C", str(ROOT), "ls-files", "-z", "--", "src"], capture_output=True, text=True)
    if out.returncode != 0:
        raise RuntimeError("git ls-files failed: " + out.stderr.strip())
    rels = set()
    for p in out.stdout.split("\0"):
        if "/Textures/" in p and p.lower().endswith(".png"):
            rels.add(p.split("/Textures/", 1)[1][:-4])
    if not rels:
        raise RuntimeError("git lists no texture under src/**/Textures/")
    return rels


def served(tex, rels, graphic_class):
    if graphic_class == "Graphic_Multi":
        return any(tex + "_" + facing in rels for facing in ("north", "east", "south", "west"))
    if graphic_class in ("Graphic_Random", "Graphic_StackCount"):
        return any(r.startswith(tex + "/") for r in rels)
    return tex in rels


def xml_files(d):
    return sorted(Path(d).rglob("*.xml")) if Path(d).is_dir() else []


def parse(f):
    try:
        return ET.parse(f).getroot()
    except ET.ParseError as e:
        raise RuntimeError("cannot parse %s: %s" % (f, e))


def graphic_class(d, tag, parents):
    while d is not None:
        gd = d.find(tag)
        if gd is not None:
            cls = (gd.findtext("graphicClass") or "").strip()
            if cls:
                return cls
            if gd.get("Inherit", "").lower() == "false":
                break
        d = parents.get((d.tag, d.get("ParentName")))
    return "Graphic_Single"


def def_texpaths(files):
    """-> [(file, defName or Name, texPath, graphicClass)] for each explicit texPath."""
    defs = [(f, d) for f in files for d in parse(f)]
    parents = {(d.tag, d.get("Name")): d for _, d in defs if d.get("Name")}
    rows = []
    for f, d in defs:
        for gd in d.iter():
            t = gd.findtext("texPath") if gd.tag.lower().endswith("graphicdata") else None
            if t and t.strip():
                cls = (gd.findtext("graphicClass") or "").strip() or graphic_class(d, gd.tag, parents)
                rows.append((f.relative_to(ROOT), d.findtext("defName") or d.get("Name") or "?", t.strip(), cls))
    return rows


def check_defs(files, rels):
    rows = def_texpaths(files)
    if not rows:
        raise RuntimeError("no texPath read from %s" % [str(f) for f in files])
    miss = [r for r in rows if not served(r[2], rels, r[3])]
    for f, n, t, _ in miss:
        print("STAND-IN  %s  %s  texPath=%s" % (f, n, t))
    print("%d of %d texPaths draw our own art" % (len(rows) - len(miss), len(rows)))
    return not miss


def check_reskin(rels):
    got = {}
    for f in xml_files(CUISINE / "Patches"):
        for op in parse(f).iter():
            xp = op.findtext("xpath")
            val = op.find("value")
            if not xp or val is None:
                continue
            texs = [e.text.strip() for e in val.iter("texPath") if e.text and e.text.strip()]
            for name in TINS:
                if '"%s"' % name in xp or "'%s'" % name in xp:
                    got.setdefault(name, []).extend(texs)
    ok = True
    for name in TINS:
        texs = got.get(name, [])
        # The patch can set only texPath, leaving the external def's graphic class in place.
        good = [t for t in texs if any(r == t or r.startswith(t + "_") or r.startswith(t + "/") for r in rels)]
        print("%-20s %s" % (name, ("OURS " + good[0]) if good else ("NO PATCHED texPath OF OURS (seen: %s)" % texs)))
        ok = ok and bool(good)
    return ok


def check_motes(rels):
    n = 0
    defs = [d for f in xml_files(CS_DEFS) + xml_files(CUISINE / "Defs") for d in parse(f)]
    parents = {(d.tag, d.get("Name")): d for d in defs if d.get("Name")}
    for d in defs:
        mote = d.tag == "FleckDef" or "Mote" in (d.findtext("thingClass") or "") or "Mote" in (d.get("ParentName") or "")
        t = (d.findtext("graphicData/texPath") or "").strip()
        if mote and t and served(t, rels, graphic_class(d, "graphicData", parents)):
            n += 1
            print("MOTE  %s  %s" % (d.findtext("defName") or d.get("Name"), t))
    print("%d mote or fleck defs draw our art (3 owed: stasis shimmer, frost-up, carbon steam)" % n)
    return n >= 3


def check_carbon(rels):
    """Every texPath of the carbon-freezing line draws our art, and each concrete freeze recipe (mode Encase) names an
    effectWorking EffecterDef of the same file whose flecks all draw our art (the carbon steam of spec section 7)."""
    f = CUISINE / "Defs/RSW_CarbonFreezing.xml"
    ok = check_defs([f], rels)
    root = parse(f)
    packs = [d for d in root.findall("ThingDef") if d.get("ParentName") == "RSW_CarbonitePackBase"]
    own = {d.findtext("defName"): (d.findtext("graphicData/texPath") or "").strip() for d in packs}
    if len(own) < 4 or not all(own.values()) or len(set(own.values())) != len(own):
        print("PACKS  each carbonite pack owes its own icon; texPath per pack: %s" % own)
        ok = False
    fleck_art = {}
    parents = {(d.tag, d.get("Name")): d for d in root if d.get("Name")}
    for d in root.findall("FleckDef"):
        t = (d.findtext("graphicData/texPath") or "").strip()
        fleck_art[d.findtext("defName")] = bool(t) and served(t, rels, graphic_class(d, "graphicData", parents))
    effecters = {}
    for d in root.findall("EffecterDef"):
        names = [e.text.strip() for e in d.iter("fleckDef") if e.text and e.text.strip()]
        effecters[d.findtext("defName")] = bool(names) and all(fleck_art.get(n, False) for n in names)
    freezes = [d for d in root.findall("RecipeDef")
               if d.get("Abstract") != "True" and any((e.findtext("mode") or "") == "Encase" for e in d.iter("li"))]
    if not freezes:
        raise RuntimeError("no concrete Encase recipe read from %s" % f)
    base = {d.get("Name"): d for d in root.findall("RecipeDef") if d.get("Name")}
    for d in freezes:
        eff = d.findtext("effectWorking") or base.get(d.get("ParentName"), d).findtext("effectWorking")
        good = bool(eff) and effecters.get(eff.strip(), False)
        print("%-24s effectWorking=%s %s" % (d.findtext("defName"), eff, "OUR CARBON STEAM" if good else
                                              "NO EFFECTER OF THIS FILE WHOSE FLECKS DRAW OUR ART"))
        ok = ok and good
    return ok


def main(argv):
    if len(argv) != 2 or argv[1] not in ("coldstorage", "cooling", "reskin", "motes", "carbon"):
        print(__doc__)
        return 2
    try:
        rels = our_textures()
        scope = argv[1]
        if scope == "coldstorage":
            ok = check_defs(xml_files(CS_DEFS), rels)
        elif scope == "cooling":
            ok = check_defs([CUISINE / "Defs/RSW_CoolingUnits.xml"], rels)
        elif scope == "reskin":
            ok = check_reskin(rels)
        elif scope == "carbon":
            ok = check_carbon(rels)
        else:
            ok = check_motes(rels)
    except (RuntimeError, OSError) as e:
        print("COULD NOT LOOK: %s" % e)
        return 2
    except Exception as e:  # a bug of this check is never "not met"
        print("COULD NOT LOOK: the check itself failed: %r" % e)
        return 2
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
