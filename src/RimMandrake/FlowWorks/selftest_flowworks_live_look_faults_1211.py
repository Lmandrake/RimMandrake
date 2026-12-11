#!/usr/bin/env python3
# selftest-timeout: 1500   (part 3 builds and runs the FlowWorks C# SelfTest: 302 s alone, 720 s under load)
"""selftest_flowworks_live_look_faults_1211.py: the four faults of the sealed live look of 2026-12-11.

WHAT WAS SEEN (judge look LOOK-FlowWorks-live_game-1-8cb80e, commit 8a42de35, ArchSmall, tick 9246):
  - tank_side_shows_fill_and_liquid: four tanks staged empty, half water, full water and half tar drew alike; no sight
    glass on any tank side (station "tank gauges").
  - fountain_runs_and_returns: each fountain drew as a thin pipe cross (its def's texPath was the pipe menu icon); no
    bowl, pillar, cairn, basin, notch or jet (stations "three fountains", "network panel").
  - fountain_liquid_reads_by_motion: water, chemfuel, slime and tar fountains drew alike, with no jet; the only jet code
    was one flat-coloured quad (station "four fountain liquids").
  - pour_spreads_inspect_tells: 1600 of poured tar read as a faint grey film beside the water pour (station "two pours").

THE DANGERS GUARDED, one part each:
  1. A building whose own picture is drawn in DrawAt (or by a comp's DrawAt) never shows it when its def resolves to
     drawerType MapMeshOnly: vanilla Thing.DynamicDrawPhase calls DrawAt only when drawerType != MapMeshOnly
     (decompile rw16 Verse/Thing.cs DynamicDrawPhase), and vanilla BuildingBase sets MapMeshOnly
     (Data/Core/Defs/ThingDefs_Buildings/Buildings_Base.xml). The tank gauge and the fountain jet both died this way.
  2. A fountain design that ships no picture of its own reads as the placeholder it borrows (the pipe icon).
  3. A fountain jet that is one flat quad cannot tell water, chemfuel, mucus and tar apart by motion. Part 3 runs the
     SelfTest cases FountainJet_* on the production RM_FountainJetMath and SheetTint_* on RM_SheetTintMath, and reads
     the source text: the fountain's DrawAt and the sheet layer must call them (a revert guard).
  4. A spilled sheet tinted with its fill terrain's colour (a texture tint, mid-grey for tar) reads pale; the liquid's
     own colour must reach the sheet (SheetTint_* and the source guard of part 3).

CAN IT FAIL: on the judged commit every part is red (parts 1 and 2 by the defs, part 3 because the cases and the calls
do not exist). Each part's mutation probe (--probe) flips one input and must go red.

    python3 src/RimMandrake/FlowWorks/selftest_flowworks_live_look_faults_1211.py [--no-csharp] [--probe]
"""
from __future__ import annotations

import os
import re
import struct
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
DEFS = HERE / "Defs"
SOURCE = HERE / "Source"
TEXTURES = HERE / "Textures"
UTILS = REPO / "src" / "RimMandrake" / "Utils"

# Vanilla abstract parents' drawerType when no game Data folder can be read here. The source of each line:
# BuildingBase: Data/Core/Defs/ThingDefs_Buildings/Buildings_Base.xml line 9 (1.7 install, read 2026-12-11).
VANILLA_FALLBACK = {"BuildingBase": "MapMeshOnly"}
FOUNTAINS = {"RM_Fountain_TieredBowl": "A", "RM_Fountain_SpoutPillar": "B", "RM_Fountain_CairnSpring": "C"}
FOUNTAIN_TEX = "RimMandrake/FlowWorks/Fountain"
FOUNTAIN_PICTURES = ("dry", "wet", "water_f1", "water_f2", "water_f3")
CSHARP_CASES = ("FountainJet_", "SheetTint_")


# ------------------------------------------------------------------------------------------------- part 1: DrawAt
def drawing_classes(source_root=SOURCE):
    """Class name -> True when it (or a FlowWorks base class) overrides DrawAt. Comps included."""
    bases, own = {}, set()
    decl = re.compile(r"\bclass\s+([A-Za-z_][A-Za-z_0-9]*)\s*(?:<[^>]*>)?\s*:\s*([A-Za-z_][A-Za-z_0-9.]*)")
    for f in source_root.rglob("*.cs"):
        if "SelfTest" in f.parts:
            continue
        text = f.read_text(encoding="utf-8", errors="replace")
        classes = [(m.start(), m.group(1), m.group(2).split(".")[-1]) for m in decl.finditer(text)]
        for _, name, base in classes:
            bases[name] = base
        for m in re.finditer(r"override\s+void\s+DrawAt\s*\(", text):
            owner = [c for c in classes if c[0] < m.start()]
            if owner:
                own.add(owner[-1][1])
    draws = {}
    for name in bases:
        n, seen = name, set()
        while n in bases and n not in seen:
            if n in own:
                draws[name] = True
                break
            seen.add(n)
            n = bases[n]
    return {k for k, v in draws.items() if v}


def _vanilla_abstracts():
    """Name -> (ParentName, drawerType or None) for the vanilla abstract ThingDefs, read from the game's Data."""
    try:
        sys.path.insert(0, str(UTILS))
        import game_paths   # noqa: E402
        data = game_paths.game_data()
    except Exception:
        data = None
    out = {}
    if not data or not os.path.isdir(data):
        return out
    for sub in ("Core",):
        root = Path(data) / sub / "Defs" / "ThingDefs_Buildings"
        for f in root.glob("*.xml"):
            try:
                tree = ET.parse(f)
            except ET.ParseError:
                continue
            for d in tree.getroot().iter("ThingDef"):
                nm = d.get("Name")
                if nm:
                    out[nm] = (d.get("ParentName"), d.findtext("drawerType"))
    return out


def thing_defs(defs_root=DEFS):
    """defName or Name -> dict(parent, drawerType, thingClass, compClasses, file) for every FlowWorks ThingDef."""
    out = {}
    for f in defs_root.rglob("*.xml"):
        try:
            tree = ET.parse(f)
        except ET.ParseError:
            continue
        for d in tree.getroot().iter("ThingDef"):
            key = d.findtext("defName") or d.get("Name")
            if not key:
                continue
            comps = [li.findtext("compClass") for li in d.findall("comps/li") if li.findtext("compClass")]
            comps += [li.get("Class") for li in d.findall("comps/li") if li.get("Class")]
            out[key] = dict(name=d.get("Name"), parent=d.get("ParentName"), drawerType=d.findtext("drawerType"),
                            thingClass=d.findtext("thingClass"), comps=comps, abstract=d.get("Abstract") == "True",
                            file=f.relative_to(HERE).as_posix())
    return out


def resolve(defs, key, field, vanilla):
    named = {v["name"]: v for v in defs.values() if v["name"]}
    node, seen = defs.get(key), set()
    while node is not None:
        if node.get(field):
            return node[field]
        p = node.get("parent")
        if not p or p in seen:
            return None
        seen.add(p)
        if p in named:
            node = named[p]
            continue
        while p:                                   # a vanilla parent
            if p in vanilla:
                par, dt = vanilla[p]
                if field == "drawerType" and dt:
                    return dt
                p = par
                continue
            return VANILLA_FALLBACK.get(p) if field == "drawerType" else None
        return None
    return None


def part1(defs=None, classes=None, vanilla=None):
    defs = thing_defs() if defs is None else defs
    classes = drawing_classes() if classes is None else classes
    vanilla = _vanilla_abstracts() if vanilla is None else vanilla
    bad, checked = [], []
    for key, d in sorted(defs.items()):
        if d["abstract"]:
            continue
        cls = (resolve(defs, key, "thingClass", vanilla) or "").split(".")[-1]
        comp_draw = [c.split(".")[-1] for c in d["comps"] if c.split(".")[-1] in classes]
        if cls not in classes and not comp_draw:
            continue
        dt = resolve(defs, key, "drawerType", vanilla) or "RealtimeOnly"   # ThingDef's own default
        checked.append(key)
        if dt == "MapMeshOnly":
            bad.append("%s (%s): class %s draws in DrawAt%s but drawerType resolves to MapMeshOnly"
                       % (key, d["file"], cls, (" (comps " + ",".join(comp_draw) + ")") if comp_draw else ""))
    for must in ("RM_LiquidTank",) + tuple(FOUNTAINS):
        if must not in checked:
            bad.append("%s was not checked: its class no longer draws in DrawAt, or the def moved" % must)
    return bad, checked


# ------------------------------------------------------------------------------------------------- part 2: pictures
def png_size(p):
    with open(p, "rb") as fh:
        head = fh.read(24)
    if head[:8] != b"\x89PNG\r\n\x1a\n":
        return None
    return struct.unpack(">II", head[16:24])


def part2(defs_root=DEFS, tex_root=TEXTURES):
    bad = []
    seen_paths = {}
    for f in defs_root.rglob("*.xml"):
        text = f.read_text(encoding="utf-8", errors="replace")
        for m in re.finditer(r"<ThingDef\b[^>]*>(.*?)</ThingDef>", text, re.S):
            body = m.group(1)
            dn = re.search(r"<defName>([^<]+)</defName>", body)
            if not dn or dn.group(1) not in FOUNTAINS:
                continue
            tp = re.search(r"<graphicData>.*?<texPath>([^<]+)</texPath>", body, re.S)
            seen_paths[dn.group(1)] = tp.group(1).strip() if tp else None
    for name, letter in FOUNTAINS.items():
        tp = seen_paths.get(name)
        if tp is None:
            bad.append("%s: no texPath of its own (it borrows its base's picture)" % name)
            continue
        if "/Pipe/" in tp or "MenuIcon" in tp:
            bad.append("%s: texPath %s is a pipe picture, not a fountain" % (name, tp))
        want = "%s/RM_Fountain_%s_dry" % (FOUNTAIN_TEX, letter)
        if tp != want:
            bad.append("%s: texPath %s, want %s (the design's own dry picture)" % (name, tp, want))
        for pic in FOUNTAIN_PICTURES:
            p = tex_root / FOUNTAIN_TEX / ("RM_Fountain_%s_%s.png" % (letter, pic))
            if not p.is_file():
                bad.append("%s: picture %s is not shipped" % (name, p.relative_to(HERE).as_posix()))
            elif png_size(p) != (256, 384):
                bad.append("%s: %s is %s, the design canvas is 256 x 384" % (name, p.name, png_size(p)))
    if len(set(v for v in seen_paths.values() if v)) < len(FOUNTAINS):
        bad.append("the three designs share a picture: %s" % seen_paths)
    return bad


# ------------------------------------------------------------------------------------------------- part 3: C# cases
SOURCE_GUARDS = (
    ("Source/Machinery/Building_RM_Fountain.cs", "RM_FountainJetMath.Frame(", "the fountain draws the jet math's frame"),
    ("Source/Sheet/SectionLayer_RMSheetWater.cs", "RM_SheetTintMath.", "the sheet layer tints by the liquid's own colour"),
    # the walk's four-liquid fountains: an unset fountain is never fed a fuel, so the chemfuel and tar ones stayed dry
    # (restaged 2026-12-11 on the fixed build: water and slime jetted, chemfuel and tar did not)
    ("northstar/walk_map.py", '"ProofFountainLiquids", "%d,%d;choose=%s"', "the walk sets each fountain to its tank's liquid"),
)


def part3_guards(root=HERE):
    bad = []
    for rel, needle, what in SOURCE_GUARDS:
        p = root / rel
        text = p.read_text(encoding="utf-8", errors="replace") if p.is_file() else ""
        if p.suffix == ".cs":
            text = re.sub(r'/\*.*?\*/|//[^\n]*', ' ', text, flags=re.S)
        if needle not in text:
            bad.append("%s: %s (%s not found)" % (rel, what, needle))
    return bad


def part3_csharp():
    cmd = [sys.executable, str(HERE / "selftest_flowworks_stock.py"), "--only", ",".join(c + "*" for c in CSHARP_CASES)]
    r = subprocess.run(cmd, capture_output=True, text=True, cwd=str(REPO))
    out = r.stdout + r.stderr
    ok = {ln.split()[1] for ln in r.stdout.splitlines() if ln.startswith("ok    ")}
    fail = [ln.split()[1] for ln in r.stdout.splitlines() if ln.startswith("FAIL  ")]
    bad = []
    if "UNMEASURED" in out and not ok and not fail:
        return None, out          # no dotnet here: not a pass and not a fail
    for prefix in CSHARP_CASES:
        if not any(n.startswith(prefix) for n in ok):
            bad.append("no SelfTest case %s* passed (cases that ran: ok=%s fail=%s, rc %d)"
                       % (prefix, sorted(ok), fail, r.returncode))
    for n in fail:
        bad.append("SelfTest case failed: %s" % n)
    return bad, out


# ------------------------------------------------------------------------------------------------- probes
def probes():
    """Each part must go red on a planted fault."""
    bad = []
    defs = thing_defs()
    classes = drawing_classes()
    vanilla = _vanilla_abstracts()
    planted = {k: dict(v) for k, v in defs.items()}
    planted["RM_LiquidTank"]["drawerType"] = "MapMeshOnly"
    if not any("RM_LiquidTank" in b for b in part1(planted, classes, vanilla)[0]):
        bad.append("probe 1: a tank set to MapMeshOnly did not go red")
    import tempfile
    import shutil
    with tempfile.TemporaryDirectory() as tmp:
        d = Path(tmp) / "Defs"
        shutil.copytree(DEFS / "Machinery", d / "Machinery")
        f = d / "Machinery" / "RM_Fountains.xml"
        f.write_text(f.read_text().replace("Fountain/RM_Fountain_B_dry", "Pipe/Scrapper/UniversalPipe_MenuIcon"))
        if not part2(d, TEXTURES):
            bad.append("probe 2: a fountain set to the pipe icon did not go red")
        rel, needle, _ = SOURCE_GUARDS[0]
        for guard_path, _, _ in SOURCE_GUARDS:
            dest = Path(tmp) / guard_path
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(HERE / guard_path, dest)
        if part3_guards(Path(tmp)):
            bad.append("probe 3: the unmodified source guards failed")
        fountain = Path(tmp) / rel
        fountain.write_text(fountain.read_text(encoding="utf-8").replace(needle, "FlatQuad(")
                            + "\n// " + needle + " was replaced by a flat quad\n", encoding="utf-8")
        failures = part3_guards(Path(tmp))
        if len(failures) != 1 or not failures[0].startswith(rel + ":"):
            bad.append("probe 3: the commented-out jet math did not produce the fountain-only failure")
    return bad


def main(argv):
    failed = False
    b1, checked = part1()
    print("part 1 (DrawAt reaches the screen): %d defs draw in DrawAt: %s" % (len(checked), ", ".join(checked)))
    for b in b1:
        print("FAIL  " + b)
    b2 = part2()
    print("part 2 (each fountain ships its own pictures): %s" % ("ok" if not b2 else "%d faults" % len(b2)))
    for b in b2:
        print("FAIL  " + b)
    b3 = part3_guards()
    for b in b3:
        print("FAIL  " + b)
    failed = bool(b1 or b2 or b3)
    if "--no-csharp" not in argv:
        b4, out = part3_csharp()
        if b4 is None:
            print("part 3 (C# cases): UNMEASURED, no dotnet here\n" + out[-800:])
            failed = True
        else:
            print("part 3 (C# cases FountainJet_*, SheetTint_*): %s" % ("ok" if not b4 else "%d faults" % len(b4)))
            for ln in out.splitlines():
                if ln.startswith(("ok    FountainJet_", "ok    SheetTint_", "FAIL  ", "        ")):
                    print("  " + ln)
            for b in b4:
                print("FAIL  " + b)
            failed = failed or bool(b4)
    if "--probe" in argv:
        bp = probes()
        print("probes: %s" % ("all red as they must be" if not bp else bp))
        failed = failed or bool(bp)
    print("RESULT: %s" % ("FAIL" if failed else "PASS"))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
