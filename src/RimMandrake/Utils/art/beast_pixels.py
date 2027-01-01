#!/usr/bin/env python3
"""beast_pixels.py: has each beast's picture enough pixels for the size the game draws it at?

The rule is skills/generating-rimworld-sprites/SKILL.md, section HOW BIG SHOULD THE TEXTURE BE, and its code is
artpipe/common.canvas_for_cells: 128 pixels for each square, up to the next power of two, never above 1024. A beast that
gets a new size keeps its old file, so its picture is stretched; this program lists those.

    beast_pixels.py                          every beast of src/ whose picture is smaller than the rule asks
    beast_pixels.py RSW_OpeeSeaKiller Horax  these beasts, each picture, short or not (a part of the name is enough)
    beast_pixels.py --under 64               only pictures under 64 pixels for each square
    beast_pixels.py --all | --json           every picture of every beast | the rows as JSON

A beast is a PawnKindDef of src/. Its size is read from the defs with the patches of src/ applied and the parents followed
(every patch of ours is taken as loaded, and a FindMod patch as if its mod is there). It is the size of the largest life stage that
draws the picture. Flight frames, for each stage and sex: its ground size times the frame size that the engine gives that stage
(selftest_skinflap_flutter.flight_sizes_by_sex); a female's frames count for the male prefix when no female prefix is set.
A picture is one texPath; its pixels are the long side of its smallest facing. A clone with no media is no trouble: a file
that the disk lacks is read from git.

States: SHORT (the rule asks for a larger file), CEILING (the file is 1024, the most the rule allows), OK, and
NO FILE (src/ ships no picture at that path: another mod's or the game's; not measured).
Exit 0: nothing is short. 1: something is short (listed). 2: a name fits no beast, or a def or patch could not be read.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import struct
import subprocess
import sys
from pathlib import Path

from lxml import etree as LX

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[3]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE.parent / "artpipe"))
import common  # noqa: E402
import selftest_skinflap_flutter as T  # noqa: E402  (the engine's flight frame sizes)
from def_inventory import resolve_inherit  # noqa: E402
import plant_draw_layers as PD  # noqa: E402  (its patch runner)

FACING = re.compile(r"_(north|south|east|west)$")
MASK = re.compile(r"_(north|south|east|west)m$")       # the colour mask of a facing: it says where a colour goes, it is no picture
STAGE_SLOTS = ("bodyGraphicData", "femaleGraphicData", "swimmingGraphicData", "femaleSwimmingGraphicData",
               "stationaryGraphicData", "femaleStationaryGraphicData")
DLC = {"ludeon.rimworld", "ludeon.rimworld.royalty", "ludeon.rimworld.ideology", "ludeon.rimworld.biotech",
       "ludeon.rimworld.anomaly", "ludeon.rimworld.odyssey"}


class AllMods(set):
    """Every mod is there: a patch for another mod's beast of ours is read as the full list reads it."""

    def __contains__(self, _name):
        return True


def xml_files(repo: Path, folder: str) -> list[Path]:
    return sorted(p for p in (repo / "src").rglob("*.xml") if folder in p.relative_to(repo).parts)


def readable(raw: bytes) -> bool:
    """Whole XML? The shared reader repairs a broken file in silence, and the defs after the break would be lost."""
    try:
        LX.fromstring(raw)
        return True
    except LX.XMLSyntaxError:
        return False


def patched_kinds(repo: Path) -> tuple[LX._Element, list[str]]:
    """(<Defs> with each PawnKindDef of src/ after the patches of src/, what could not be read)."""
    root, bad = LX.Element("Defs"), []
    for p in xml_files(repo, "Defs"):
        raw = p.read_bytes()
        if b"PawnKindDef" not in raw:
            continue
        r = PD._parse(str(p))
        if r is None or not readable(raw):
            bad.append("%s: not XML" % p.relative_to(repo))
            continue
        for e in list(r):
            if isinstance(e.tag, str) and e.tag.endswith("PawnKindDef"):
                e.tag = "PawnKindDef"
                e.set("_file", str(p.relative_to(repo)))
                root.append(e)
    runner = PD.Patcher(root, AllMods(DLC), AllMods())
    for p in xml_files(repo, "Patches"):
        raw = p.read_bytes()
        if b"PawnKindDef" in raw:
            if not readable(raw):
                bad.append("%s: not XML" % p.relative_to(repo))
            runner.run_file(str(p))
    return root, bad


class Kinds:
    def __init__(self, root):
        self.by_name = {e.get("Name"): e for e in root if e.get("Name")}
        self.kinds = [e for e in root if (e.get("Abstract") or "").lower() != "true" and e.findtext("defName")]
        self.cache: dict = {}

    def whole(self, e):
        """The def merged with its parents, as the engine reads it."""
        return resolve_inherit(e, self.by_name, self.cache)[0]

    def chain(self, e):
        seen = set()
        while e is not None and id(e) not in seen:
            seen.add(id(e))
            yield e
            e = self.by_name.get(e.get("ParentName"))

    def find(self, e, path):
        return next((n for a in self.chain(e) if (n := a.find(path)) is not None), None)

    def text(self, e, path):
        n = self.find(e, path)
        return (n.text or "").strip() if n is not None else ""


def cells(text: str | None) -> float:
    """drawSize as the game reads it: one number, or (x, y): the longer side. Absent: 1."""
    nums = [float(x) for x in re.findall(r"\d*\.?\d+", text or "")]
    return max(nums[:2]) if nums else 1.0


def pictures(k: Kinds, e) -> dict[str, tuple[float, str]]:
    """{texPath, or a flight prefix with a closing *: (the most squares it is drawn on, the slot)} of one PawnKindDef."""
    out: dict[str, tuple[float, str]] = {}

    def add(tex, size, slot):
        tex = (tex or "").strip().replace("\\", "/")
        if tex and size > out.get(tex, (0, ""))[0]:
            out[tex] = (size, slot)

    stages = k.find(e, "lifeStages")
    male, female = [], []
    for st in (stages if stages is not None else []):
        if not isinstance(st.tag, str):
            continue
        for slot in STAGE_SLOTS:
            g = st.find(slot)
            if g is not None:
                size = cells(g.findtext("drawSize"))
                add(g.findtext("texPath"), size, slot)
                if slot == "bodyGraphicData":
                    male.append(size)
                elif slot == "femaleGraphicData":
                    female.append(size)
    alts = k.find(e, "alternateGraphics")
    for li in (alts if alts is not None else []):
        if isinstance(li.tag, str) and male:
            # AlternateGraphic.GetGraphic: the stage's own drawSize, unless the look states one
            stated = li.findtext("drawSize") or li.findtext("graphicData/drawSize")
            for path in ("texPath", "graphicData/texPath", "swimmingTexPath", "stationaryTexPath"):
                add(li.findtext(path), cells(stated) if stated else max(male), "alternateGraphics")
    whole = k.whole(e)
    prefix, prefix_f = ((whole.findtext(t) or "").strip() for t in
                        ("flyingAnimationFramePathPrefix", "flyingAnimationFramePathPrefixFemale"))
    lives = whole.findall("lifeStages/li")
    if (prefix or prefix_f) and lives:
        air, air_f = [], []        # squares in the air: the frame is drawn on the stage's own mesh
        for st, frames in zip(lives, T.flight_sizes_by_sex(whole)):
            for into, slot, frame in zip((air, air_f), ("bodyGraphicData", "femaleGraphicData"), frames):
                if st.find(slot) is not None and frame is not None:
                    into.append(cells(st.findtext(slot + "/drawSize")) * frame)
        for tex, sizes in ((prefix, air if prefix_f else air + air_f), (prefix_f, air_f or air)):
            if tex and sizes:
                add(tex + "*", max(sizes), "flight")
    return out


class Files:
    """The PNG files of src/ by texPath, and the pixels of each: from the disk, or from git where the disk has none."""

    def __init__(self, repo: Path, listing: list[str] | None = None):
        self.repo = repo
        if listing is None:
            listing = subprocess.run(["git", "-C", str(repo), "ls-files", "-z", "--", "src"], capture_output=True, text=True,
                                     check=True, timeout=600).stdout.split("\0")
        self.by_tex: dict[str, list[str]] = {}
        for f in listing:
            if f.endswith(".png") and "/Textures/" in f and not MASK.search(f[:-4]):
                self.by_tex.setdefault(f.split("/Textures/", 1)[1][:-4].lower(), []).append(f)
        self.by_stem: dict[str, list[str]] = {}
        for t in self.by_tex:
            self.by_stem.setdefault(FACING.sub("", t), []).append(t)
        self.tex = sorted(self.by_tex)
        self._cat = None

    def of(self, tex: str, near: str) -> list[str]:
        """The files that draw `tex`. Where two mods ship the path, those of the mod that holds the def `near`."""
        low = tex.lower()
        hits = [t for t in self.tex if t.startswith(low[:-1])] if low.endswith("*") else self.by_stem.get(low, [])
        files = [f for t in hits for f in self.by_tex[t]]
        mod = "/".join(near.split("/")[:3]) + "/"
        return sorted([f for f in files if f.startswith(mod)] or files)

    def pixels(self, rel: str) -> tuple[int, int]:
        p = self.repo / rel
        if p.is_file():
            with open(p, "rb") as fh:
                head = fh.read(24)
        else:
            if self._cat is None:
                self._cat = subprocess.Popen(["git", "-C", str(self.repo), "cat-file", "--batch"], stdin=subprocess.PIPE,
                                             stdout=subprocess.PIPE)
            self._cat.stdin.write(("HEAD:%s\n" % rel).encode())
            self._cat.stdin.flush()
            said = self._cat.stdout.readline().split()
            if said[-1:] == [b"missing"]:
                raise ValueError("%s: neither the disk nor HEAD has it" % rel)
            head = self._cat.stdout.read(int(said[2]) + 1)[:24]
        if head[:8] != b"\x89PNG\r\n\x1a\n":
            raise ValueError("%s: not a PNG" % rel)
        return struct.unpack(">II", head[16:24])

    def close(self):
        if self._cat is not None:
            self._cat.stdin.close()
            self._cat.stdout.close()
            self._cat.wait()


def census(repo: Path = REPO, files: Files | None = None) -> tuple[list[dict], list[str]]:
    """One row for each picture of each beast, the fewest pixels for each square first; and what could not be read."""
    root, bad = patched_kinds(repo)
    k, files = Kinds(root), files or Files(repo)
    rows = []
    for e in k.kinds:
        for tex, (size, slot) in pictures(k, e).items():
            row = {"beast": e.findtext("defName").strip(), "def_file": e.get("_file"), "picture": tex, "slot": slot,
                   "squares": round(size, 3), "asks": common.canvas_for_cells(size), "files": files.of(tex, e.get("_file"))}
            try:
                row["pixels"] = min((max(files.pixels(f)) for f in row["files"]), default=None)
            except ValueError as exc:
                bad.append(str(exc))
                row["pixels"] = None
            if row["pixels"] is None:
                row.update(each=None, state="NO FILE")
            else:
                row["each"] = round(row["pixels"] / size, 1)
                row["state"] = ("SHORT" if row["pixels"] < row["asks"] else
                                "CEILING" if row["pixels"] >= common.CANVAS_CEILING_PX and row["each"] < 128 else "OK")
            rows.append(row)
    files.close()
    return sorted(rows, key=lambda r: (r["each"] is None, r["each"] or 0, r["beast"], r["picture"])), bad


def line(r: dict) -> str:
    px = "no file" if r["pixels"] is None else "%d px" % r["pixels"]
    each = "   ?" if r["each"] is None else "%4.0f" % r["each"]
    return "%s for each square  %-8s %-26s %6.2f squares  file %-8s rule %4d  %s (%s)" % (
        each, r["state"], r["beast"], r["squares"], px, r["asks"], r["picture"], r["slot"])


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("names", nargs="*", help="beasts, or parts of their defNames")
    ap.add_argument("--under", type=float, help="only pictures with fewer pixels for each square than this")
    ap.add_argument("--all", action="store_true", help="every picture, short or not")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    rows, bad = census(REPO)
    lost = [n for n in a.names if not any(n.lower() in r["beast"].lower() for r in rows)]
    if a.names:
        rows = [r for r in rows if any(n.lower() in r["beast"].lower() for n in a.names)]
    short = [r for r in rows if r["state"] == "SHORT" and (a.under is None or r["each"] < a.under)]
    show = rows if (a.all or a.names) and a.under is None else \
        [r for r in rows if r["each"] is not None and r["each"] < a.under] if a.all or a.names else short
    print(json.dumps(show, indent=1) if a.json else "\n".join(map(line, show)) or "no picture is short", flush=True)
    for b in bad:
        print("COULD NOT READ " + b, file=sys.stderr)
    for n in lost:
        print("NO BEAST of src/ has %r in its defName" % n, file=sys.stderr)
    if not a.json:
        print("%d picture(s) short of the rule, %d shown" % (len(short), len(show)), file=sys.stderr)
    return 2 if bad or lost else 1 if short else 0


if __name__ == "__main__":
    sys.exit(main())
