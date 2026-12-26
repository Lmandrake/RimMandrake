#!/usr/bin/env python3
"""selftest_water_ramp_lint.py - a water with a painted tile is caught (own edgeType, inherited, and through the game's
Water* parents); a ramp, a solid ground on FadeRough and a def on the game's own ramp are not; an unreadable picture is not
a pass; the repo's own waters all have ramps, the KEPT list apart."""
import contextlib
import io
import sys
import tempfile
from pathlib import Path
from unittest import mock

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
        (mod / "1.6/Defs").mkdir(parents=True)
        (mod / "1.6/Textures/T").mkdir(parents=True)
        Image.new("RGB", (256, 256), (40, 70, 80)).save(mod / "Textures/T/painted.png")
        Image.new("RGB", (256, 256), (40, 70, 80)).save(mod / "1.6/Textures/T/nested.png")
        Image.new("RGB", (64, 64), (40, 70, 80)).save(mod / "Textures/T/ramp.png")
        (mod / "Textures/T/torn.png").write_bytes(b"not a picture")

        def t(name, tex, parent="WaterDeepBase", extra=""):
            return (f'<TerrainDef ParentName="{parent}"><defName>{name}</defName><texturePath>{tex}</texturePath>{extra}'
                    "</TerrainDef>")
        abstract_parent = ('<TerrainDef Name="WaterBaseLocal" Abstract="True" ParentName="WaterBase">'
                           "<texturePath>T/painted</texturePath></TerrainDef>")
        abstract_child = '<TerrainDef ParentName="WaterBaseLocal"><defName>BadFromAbstract</defName></TerrainDef>'
        (mod / "Defs/a.xml").write_text(
            "<Defs>" + t("Bad", "T/painted") + t("BadChild", "T/painted", "Bad") + t("Good", "T/ramp")
            + t("Crust", "T/painted", extra="<edgeType>FadeRough</edgeType>") + t("Vanilla", "Terrain/Surfaces/WaterDeepRamp")
            + t("BadOwn", "T/painted", "NaturalTerrainBase", "<edgeType>Water</edgeType>")
            + t("Soil", "T/painted", "NaturalTerrainBase") + t("Torn", "T/torn")
            + abstract_parent + abstract_child + "</Defs>")
        (mod / "1.6/Defs/b.xml").write_text("<Defs>" + t("BadNested", "T/nested") + "</Defs>")
        bad, unread = W.faults(src)
        ok(sorted(b.split(":")[0] for b in bad) == ["Bad", "BadChild", "BadFromAbstract", "BadNested", "BadOwn"],
           f"the painted waters are named (nested load folders and abstract Name parents included): {bad}")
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

        for label, right_rgb, split_x in [
            ("near-isoluminant hue shift", (50, 90, 71), 128),
            ("isoluminant non-power-of-two split", (50, 90, 70), 84),
        ]:
            hue = Image.new("RGB", (256, 256), (30, 80, 100))
            hue.paste(right_rgb, (split_x, 0, 256, 256))
            hp = mod / f"Textures/T/hue_{split_x}.png"
            hue.save(hp)
            hr = np.asarray(W.ramp(hp), dtype=float)
            hstep = max(abs(hr - np.roll(hr, 1, 0)).max(), abs(hr - np.roll(hr, 1, 1)).max())
            hmean = np.asarray(hue, dtype=float).mean(axis=(0, 1))
            ok(hr.shape == (64, 64, 3) and abs(hr.mean(axis=(0, 1)) - hmean).max() < 1 and hstep <= 2,
               f"ramp handles {label} without clipping or hard edges: mean_err {abs(hr.mean(axis=(0, 1)) - hmean).max():.2f}, step {hstep}")

        cli_repo = Path(d) / "cli_repo"
        cli_mod = cli_repo / "src/RimMandrake/M"
        (cli_mod / "Defs").mkdir(parents=True)
        (cli_mod / "Textures/T").mkdir(parents=True)
        Image.new("RGB", (256, 256), (40, 70, 80)).save(cli_mod / "Textures/T/painted.png")
        (cli_mod / "Textures/T/torn.png").write_bytes(b"not a picture")
        kept_name = "RM_KeptForTheTest"

        def run_main(xml_body, argv=()):
            (cli_mod / "Defs/c.xml").write_text("<Defs>" + xml_body + "</Defs>")
            with mock.patch.object(W, "REPO", cli_repo), mock.patch.object(W, "KEPT", {kept_name}), \
                    contextlib.redirect_stdout(io.StringIO()):
                return W.main(list(argv))

        ok(run_main(t("Bad", "T/painted")) == 1, "main exits 1 on a painted water")
        ok(run_main(t(kept_name, "T/painted") + t("Torn", "T/torn")) == 2,
           "main exits 2 when only KEPT painted waters remain alongside an unreadable picture")
        ok(run_main(t(kept_name, "T/painted")) == 0, "main exits 0 when only KEPT painted waters remain")
        ramp_out = Path(d) / "out_ramp.png"
        rc_ramp = run_main("", ["ramp", str(mod / "Textures/T/lined.png"), str(ramp_out)])
        with Image.open(ramp_out) as ro:
            ramp_size = ro.size
        ok(rc_ramp == 0 and ramp_size == (64, 64), "main ramp subcommand writes a 64x64 ramp")
    bad, unread = W.faults(W.REPO / "src")
    ok({b.split(":")[0] for b in bad} == W.KEPT and not unread,
       f"every water of the repo has a ramp, but the kept ones, and no kept one is stale: {bad + unread}")
    print("FAILED" if FAILS else "OK", len(FAILS))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
