#!/usr/bin/env python3
"""water_ramp_lint.py - a terrain that the game draws with its water shader has a colour ramp for a picture, not a painted
tile.

Danger: `edgeType` Water (every child of the game's WaterBase) picks the shader Map/TerrainWater. That shader does not lay
the picture on the ground: it looks a colour up in it as the water moves. The game's own pictures there (WaterDeepRamp,
WaterShallowRamp, HotSpringRamp) are 64x64 and almost one colour. A painted 1024x1024 tile comes out as rings some
twenty cells wide over the whole sea. Seen live 2026-12-25 on eleven waters of TerminalBiomes and two of FlowWorks.

    water_ramp_lint.py                 every TerrainDef under src/ ; exit 1 when a water has a painted tile (KEPT apart)
    water_ramp_lint.py ramp <painted.png> <out.png>     a ramp in the painted picture's own colours

A frozen or solid ground that must show its painting takes <edgeType>FadeRough</edgeType> instead of a ramp.
Exit 2: a picture could not be read (that is no pass)."""
from __future__ import annotations

import sys
import xml.etree.ElementTree as ET
from pathlib import Path

import numpy as np
from PIL import Image

REPO = Path(__file__).resolve().parents[4]
RAMP_MAX = 64            # px a side: every water ramp of the game is 64x64, every painted ground of ours is 256 or more
LIFT = 9.0               # brightness levels from a ramp's darkest to its brightest part: the span of the game's WaterDeepRamp

# A painted tile that the user kept is his to replace: it is reported as OWED and does not fail the lint.
KEPT: set[str] = set()  # empty since 2026-12-26: the user said yes to ramps for RM_WaterThin and RM_WaterVeryShallow


def terrains(src: Path) -> dict:
    out = {}
    for f in sorted(src.glob("*/*/**/Defs/**/*.xml")):
        try:
            root = ET.parse(f).getroot()
        except ET.ParseError:
            continue                    # xml well-formedness is another check's
        for t in root.findall("TerrainDef"):
            for name in {t.get("Name"), (t.findtext("defName") or "").strip()} - {None, ""}:
                out[name] = (t, f)
    return out


def field(defs: dict, name: str | None, key: str) -> str | None:
    """The value after inheritance. A parent that is not ours and is named Water* is the game's WaterBase family."""
    seen = set()
    while name in defs and name not in seen:
        seen.add(name)
        t = defs[name][0]
        v = t.findtext(key)
        if v:
            return v.strip()
        name = t.get("ParentName")
    return "Water" if key == "edgeType" and (name or "").startswith("Water") else None


def faults(src: Path) -> tuple[list[str], list[str]]:
    """(waters with a painted tile, pictures that could not be read)"""
    defs = terrains(src)
    pics = {p.relative_to(src).as_posix().split("/Textures/", 1)[1][:-4]: p
            for p in sorted(src.glob("*/*/**/Textures/**/*.png"))}
    bad, unread = [], []
    for name, (t, f) in sorted(defs.items()):
        if (t.findtext("defName") or "").strip() != name or field(defs, name, "edgeType") != "Water":
            continue
        p = pics.get(field(defs, name, "texturePath") or "")
        if p is None:
            continue                    # the game's own ramp; a path that nothing ships is texture_gap_lint's
        try:
            with Image.open(p) as im:
                size = im.size
        except OSError as e:
            unread.append(f"{name}: {p}: {e}")
            continue
        if max(size) > RAMP_MAX:
            bad.append(f"{name}: {p.relative_to(src)} is a painted {size[0]}x{size[1]} tile under the water shader (it draws "
                       f"rings). REPAIR: water_ramp_lint.py ramp {p} {p}, or <edgeType>FadeRough</edgeType> for a solid ground")
    return bad, unread


def ramp(painted: Path) -> Image.Image:
    """The painting's own colours, blurred until no line is left and spread over LIFT levels; it wraps, as its blur does."""
    with Image.open(painted) as im:
        a = np.asarray(im.convert("RGB").resize((RAMP_MAX, RAMP_MAX), Image.BOX), dtype=float)
    f = np.fft.fftfreq(RAMP_MAX) * RAMP_MAX                         # waves a side
    keep = np.exp(-(f[:, None] ** 2 + f[None, :] ** 2) / 4.0)       # one or two broad waves, periodic
    b = np.real(np.fft.ifft2(np.fft.fft2(a, axes=(0, 1)) * keep[..., None], axes=(0, 1)))
    mean = b.mean(axis=(0, 1))
    b -= mean
    span = max(float(np.ptp(b, axis=(0, 1)).max()), 1e-6)
    return Image.fromarray(np.clip(mean + b * (LIFT / span), 0, 255).round().astype(np.uint8), "RGB")


def main(argv: list[str]) -> int:
    if argv[:1] == ["ramp"] and len(argv) == 3:
        ramp(Path(argv[1])).save(argv[2])
        print(f"ramp {argv[2]}")
        return 0
    if argv:
        print(__doc__)
        return 2
    found, unread = faults(REPO / "src")
    bad = [x for x in found if x.split(":")[0] not in KEPT]
    for line in found:
        if line not in bad:
            print("OWED (the user kept this picture)", line)
    for line in bad:
        print("PAINTED", line)
    for line in unread:
        print("UNREAD", line)
    print(f"water_ramp_lint: {len(bad)} painted, {len(unread)} unread")
    return 1 if bad else 2 if unread else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
