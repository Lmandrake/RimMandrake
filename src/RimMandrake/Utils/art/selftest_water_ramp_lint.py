#!/usr/bin/env python3
"""selftest_water_ramp_lint.py - a water with a painted tile is caught (own edgeType, inherited, and through the game's
Water* parents); a ramp, a solid ground on FadeRough and a def on the game's own ramp are not; an unreadable picture is not
a pass; the repo's own waters all have ramps, the KEPT list apart."""
import sys
import tempfile
from pathlib import Path

import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import water_ramp_lint as W  # noqa: E402

FAILS = []


def ok(cond, what):
    print(("PASS " if cond else "FAIL ") + what)
    if not cond:
        FAILS.append(what)


def main():
    with tempfile.TemporaryDirectory(prefix="st_water_ramp_") as d:
        src = Path(d)
        mod = src / "RimMandrake/M"
        (mod / "Defs").mkdir(parents=True)
        (mod / "Textures/T").mkdir(parents=True)
        Image.new("RGB", (256, 256), (40, 70, 80)).save(mod / "Textures/T/painted.png")
        Image.new("RGB", (64, 64), (40, 70, 80)).save(mod / "Textures/T/ramp.png")
        (mod / "Textures/T/torn.png").write_bytes(b"not a picture")

        def t(name, tex, parent="WaterDeepBase", extra=""):
            return (f'<TerrainDef ParentName="{parent}"><defName>{name}</defName><texturePath>{tex}</texturePath>{extra}'
                    "</TerrainDef>")
        (mod / "Defs/a.xml").write_text(
            "<Defs>" + t("Bad", "T/painted") + t("BadChild", "T/painted", "Bad") + t("Good", "T/ramp")
            + t("Crust", "T/painted", extra="<edgeType>FadeRough</edgeType>") + t("Vanilla", "Terrain/Surfaces/WaterDeepRamp")
            + t("BadOwn", "T/painted", "NaturalTerrainBase", "<edgeType>Water</edgeType>")
            + t("Soil", "T/painted", "NaturalTerrainBase") + t("Torn", "T/torn") + "</Defs>")
        bad, unread = W.faults(src)
        ok(sorted(b.split(":")[0] for b in bad) == ["Bad", "BadChild", "BadOwn"], f"the painted waters are named: {bad}")
        ok([u.split(":")[0] for u in unread] == ["Torn"], f"a picture that cannot be read is reported apart: {unread}")
        im = Image.new("RGB", (256, 256), (40, 70, 80))
        im.paste((120, 150, 160), (0, 0, 256, 3))               # a hard line, which the shader would draw as a ring
        im.paste((60, 90, 100), (0, 100, 256, 200))
        im.save(mod / "Textures/T/lined.png")
        r = np.asarray(W.ramp(mod / "Textures/T/lined.png"), dtype=float)
        step = max(abs(r - np.roll(r, 1, 0)).max(), abs(r - np.roll(r, 1, 1)).max())
        mean = np.asarray(im, dtype=float).mean(axis=(0, 1))
        ok(r.shape == (64, 64, 3) and abs(r.mean(axis=(0, 1)) - mean).max() < 1, "a ramp keeps the painted colour")
        ok(step <= 2 and 8 <= np.ptp(r.mean(axis=2)) <= 10, f"a ramp has no line, its wrap included: step {step}")
    bad, unread = W.faults(W.REPO / "src")
    ok({b.split(":")[0] for b in bad} == W.KEPT and not unread,
       f"every water of the repo has a ramp, but the kept ones, and no kept one is stale: {bad + unread}")
    print("FAILED" if FAILS else "OK", len(FAILS))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
