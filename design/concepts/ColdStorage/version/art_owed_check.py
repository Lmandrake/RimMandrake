#!/usr/bin/env python3
"""art_owed_check.py: the outcome check of item COLD_STORAGE_ART_BUILD_SPRITE_BATCH (the cold-storage art of
design/RimStarWars/cold_storage_line_2026-10-26.md section 7).

The need: the cold-storage things that a player sees draw our own art, not a vanilla stand-in.
A texPath counts as ours when a git-tracked file under some src/**/Textures/ serves it (texPath.png, texPath_<suffix>.png
for Graphic_Multi, or a texPath/ folder for Graphic_Random and Graphic_StackCount). Git, not the disk, is read, so a
slim clone without media gives the same answer.

  python3 art_owed_check.py coldstorage   every texPath in src/RimMandrake/ColdStorage/Defs (buildings and item icons)
  python3 art_owed_check.py cooling       every texPath in src/RimStarWars/Cuisine/Defs/RSW_CoolingUnits.xml
  python3 art_owed_check.py reskin        a Cuisine patch gives VCE_CanningMachine and the 5 VCE_Canned* tins our texPath
  python3 art_owed_check.py motes         at least 3 mote or fleck defs in ColdStorage or Cuisine draw our art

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


def served(tex, rels):
    return any(r == tex or r.startswith(tex + "_") or r.startswith(tex + "/") for r in rels)


def xml_files(d):
    return sorted(Path(d).rglob("*.xml")) if Path(d).is_dir() else []


def parse(f):
    try:
        return ET.parse(f).getroot()
    except ET.ParseError as e:
        raise RuntimeError("cannot parse %s: %s" % (f, e))


def def_texpaths(files):
    """-> [(file, defName or Name, texPath)] for each def that sets a texPath."""
    rows = []
    for f in files:
        for d in parse(f):
            for gd in d.iter():
                t = gd.findtext("texPath") if gd.tag.lower().endswith("graphicdata") else None
                if t and t.strip():
                    rows.append((f.relative_to(ROOT), d.findtext("defName") or d.get("Name") or "?", t.strip()))
    return rows


def check_defs(files, rels):
    rows = def_texpaths(files)
    if not rows:
        raise RuntimeError("no texPath read from %s" % [str(f) for f in files])
    miss = [r for r in rows if not served(r[2], rels)]
    for f, n, t in miss:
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
        good = [t for t in texs if served(t, rels)]
        print("%-20s %s" % (name, ("OURS " + good[0]) if good else ("NO PATCHED texPath OF OURS (seen: %s)" % texs)))
        ok = ok and bool(good)
    return ok


def check_motes(rels):
    n = 0
    for f in xml_files(CS_DEFS) + xml_files(CUISINE / "Defs"):
        for d in parse(f):
            mote = d.tag == "FleckDef" or "Mote" in (d.findtext("thingClass") or "") or "Mote" in (d.get("ParentName") or "")
            t = d.findtext("graphicData/texPath")
            if mote and t and served(t.strip(), rels):
                n += 1
                print("MOTE  %s  %s" % (d.findtext("defName") or d.get("Name"), t.strip()))
    print("%d mote or fleck defs draw our art (3 owed: stasis shimmer, frost-up, carbon steam)" % n)
    return n >= 3


def main(argv):
    if len(argv) != 2 or argv[1] not in ("coldstorage", "cooling", "reskin", "motes"):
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
        else:
            ok = check_motes(rels)
    except (RuntimeError, OSError) as e:
        print("COULD NOT LOOK: %s" % e)
        return 2
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
