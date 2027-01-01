#!/usr/bin/env python3
"""flier_coats.py - does every coat of every flier have flight frames of its own?

The game gives all `alternateGraphics` of a kind the one flip-book of the kind (and a female with a picture of her own the
male's, unless flyingAnimationFramePathPrefixFemale is set), so an animal in another coat changes coat when it takes off.
RM_CoatFlight.cs (Creature Behaviors) plays `<coat texPath>_Flying_<n>_<facing>` for a coat that has all those frames.
This module lists the coats of each kind of ours with a flip-book and names each coat whose frames are missing. A kind with
no flip-book needs none: it flies as its ground picture, which already wears the coat.

    python3 src/RimMandrake/Utils/art/flier_coats.py      exit 0 every coat has its frames (or is excused by name), 1 not,
                                                          2 the scan saw too little to say
flyer_gate.py audit holds the same check; selftest_flier_coats.py runs it at ./publish.
"""
from __future__ import annotations

import re
import subprocess
import sys
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from pathlib import Path

REPO = Path(__file__).resolve().parents[4]
TIERS = ("RimMandrake", "RimStarWars", "RimUtinni")
FACINGS = ("east", "north", "south")
SUFFIX = "_Flying_"          # RM_CoatFlight.cs reads the same word
# kind -> who makes its frames. Another live run holds the files.
EXCUSED = {"RM_Murrelith": "HanSolo's FeverWood run holds the six coats"}
# Known coats: a scan that does not see them is blind, not clean.
MUST_SEE = {"RM_Krizzak", "RM_FireWasp", "RSW_Shyrack", "RSW_Urusai"}


@dataclass(frozen=True)
class Coat:
    kind: str
    first: str            # texPath of the first coat (adult)
    tex: str              # texPath of this coat
    prefix: str           # flip-book of the first coat
    frames: int
    mod: Path
    own: str              # prefix that this coat's frames must have
    file: str

    def png(self, tex: str) -> Path | None:
        hits = sorted(self.mod.glob(f"**/Textures/{tex}.png"))
        return hits[0] if hits else None

    def ground(self, tex: str, facing: str) -> Path:
        p = self.png(f"{tex}_{facing}")
        if p is None:
            raise FileNotFoundError(f"{tex}_{facing}.png under {self.mod}")
        return p

    def first_frame(self, n: int, facing: str) -> Path:
        return self.ground(f"{self.prefix}{n}", facing)


def mod_of(p: Path, src: Path) -> Path:
    return src.joinpath(*p.relative_to(src).parts[:2])


def coats(src: Path | None = None) -> list[Coat]:
    """Every second coat of every kind of ours that has a flip-book."""
    src = src or REPO / "src"
    out = []
    for p in sorted(src.rglob("*.xml")):
        if "Defs" not in p.parts:
            continue
        raw = p.read_bytes()
        if b"flyingAnimationFramePathPrefix" not in raw:
            continue
        for k in ET.fromstring(raw).iter("PawnKindDef"):
            prefix = (k.findtext("flyingAnimationFramePathPrefix") or "").strip()
            stages = k.findall("lifeStages/li")
            if not prefix or not stages:
                continue
            name, n = k.findtext("defName") or "?", int(k.findtext("flyingAnimationFrameCount") or 0)
            first = (stages[-1].findtext("bodyGraphicData/texPath") or "").strip()
            row = lambda tex, own: Coat(name, first, tex, prefix, n, mod_of(p, src), own, str(p.relative_to(src.parent)))  # noqa: E731
            her = (stages[-1].findtext("femaleGraphicData/texPath") or "").strip()
            if her and her != first:
                out.append(row(her, (k.findtext("flyingAnimationFramePathPrefixFemale") or "").strip()))
            for li in k.findall("alternateGraphics/li"):
                tex = (li.findtext("texPath") or "").strip()
                if tex and tex != first:
                    out.append(row(tex, tex + SUFFIX))
    return out


def tracked(src: Path) -> set[str]:
    """Texture paths without .png. From git too: a slim clone holds no pictures, and that is no finding."""
    names = {str(p) for p in src.rglob("*.png")}
    r = subprocess.run(["git", "-C", str(src), "ls-files", "-v", "--full-name", "*.png"], capture_output=True, text=True,
                       timeout=600)     # hang guard: the list of a full clone comes in about a second
    if r.returncode == 0:
        names |= {line[2:] for line in r.stdout.split("\n") if line.startswith("S ")}
    return {re.sub(r"^.*/Textures/", "", n)[:-4] for n in names if "/Textures/" in n and n.endswith(".png")}


def missing(src: Path | None = None) -> tuple[list[str], list[Coat]]:
    """(one line for each coat with no frames of its own, the coats looked at)."""
    src = src or REPO / "src"
    rows, have, bad = coats(src), tracked(src), []
    for c in rows:
        if c.kind in EXCUSED:
            continue
        if not c.own:
            bad.append(f"{c.kind}: the female's picture {c.tex} has no flyingAnimationFramePathPrefixFemale ({c.file})")
            continue
        gone = [f"{n}_{f}" for n in range(1, c.frames + 1) for f in FACINGS if f"{c.own}{n}_{f}" not in have]
        if gone:
            bad.append(f"{c.kind}: the coat {c.tex} has no flight frames {c.own}<{', '.join(gone[:3])}"
                       f"{', ...' if len(gone) > 3 else ''}> ({c.file}); make them: flier_coat_frames.py {c.kind}")
    return bad, rows


def main() -> int:
    bad, rows = missing()
    lost = MUST_SEE - {c.kind for c in rows}
    if lost:
        print(f"UNMEASURED: the scan did not see {sorted(lost)}")
        return 2
    for b in bad:
        print("BAD", b)
    print(f"{len(rows)} second coats of {len({c.kind for c in rows})} fliers, {len(bad)} with no flight frames of their own; "
          f"excused: {', '.join(f'{k} ({v})' for k, v in EXCUSED.items())}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
