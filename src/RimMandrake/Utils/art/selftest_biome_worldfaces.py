#!/usr/bin/env python3
"""Selftest for biome_worldfaces.py: the noise wraps, and every installed world face in src/ meets its bounds
(512 RGB, seamless; the land faces with a row in world_decal_rows.json by the look C bounds LOOK_C and equal to what
the generator draws from that row; Abyss, The Rot and Rust Cathedral by the owner's overrides; water and sea floors by
the calm spec: sd 3-9, blk <= 2.5, value/saturation band, water cool and dark), RUT twins are byte-identical to their
RM face, and biomes that touch on the dev-world record differ by dE >= NEIGHBOUR_MIN_DE."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import biome_worldfaces as B

from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
import subprocess
import tempfile
from unittest.mock import patch
from PIL import Image
import check_world_glyphs as G


def check_installed_fixtures():
    key = "BlueDesert"
    row = B.F[key]
    with tempfile.TemporaryDirectory() as tmp:
        rels = [Path("src", mod, "Textures/World/Biomes", name + ".png") for mod, name in row[6]]
        primary, twin = [Path(tmp) / rel for rel in rels]
        primary.parent.mkdir(parents=True)
        twin.parent.mkdir(parents=True)
        with patch.multiple(B, REPO=tmp, F={key: row}), patch.object(B, "neighbour_pairs", return_value={}):
            Image.new("RGB", (256, 512)).save(primary)
            try:
                res, _, bad = B.check_dir(None, from_src=True)
                shape_ok = bad == 1 and any("shape" in err for err in res[key]["bad"])
            except ValueError:
                shape_ok = False

            Image.fromarray(B.make(key)).save(primary)
            Image.new("RGB", (512, 512)).save(twin)
            res, _, bad = B.check_dir(None, from_src=True)
            twins_ok = bad == 1 and res[key]["bad"] == [f"twin {row[6][1][1]} differs"]

            subprocess.run(["git", "init", "-q", tmp], check=True)
            subprocess.run(["git", "-C", tmp, "add", str(rels[0])], check=True)
            primary.unlink()
            twin.unlink()
            output = StringIO()
            with patch.object(G, "REPO", tmp), redirect_stdout(output):
                code = G.faces()
            lines = output.getvalue().splitlines()
            mixed_ok = code == 1 and lines == [
                "COULD NOT LOOK (listed by git, not on disk) " + str(rels[0]),
                "FAIL not installed " + str(rels[1]),
            ]
    return [name for name, ok in (("wrong face dimensions", shape_ok),
                                  ("different installed twin", twins_ok),
                                  ("mixed missing faces", mixed_ok)) if not ok]


fixture_failures = check_installed_fixtures()
for failure in fixture_failures:
    print("FAIL fixture:", failure)
fails = len(fixture_failures)
n = B.band(10, 30, 7)
seam = (np.abs(n[:, 0] - n[:, -1]).mean() + np.abs(n[0] - n[-1]).mean()) / 2
inner = (np.abs(np.diff(n, axis=1)).mean() + np.abs(np.diff(n, axis=0)).mean()) / 2
if seam > 1.5 * inner: print(f"FAIL band() does not wrap: seam {seam:.3f} vs {inner:.3f}"); fails += 1
w = B.warp(n, B.band(2, 6, 1) * 10, B.band(2, 6, 2) * 10)
seam = (np.abs(w[:, 0] - w[:, -1]).mean() + np.abs(w[0] - w[-1]).mean()) / 2
if seam > 1.5 * inner * 1.5: print(f"FAIL warp() does not wrap: seam {seam:.3f}"); fails += 1
res, nb, f = B.check_dir(None, from_src=True)
for k, st in res.items():
    if st.get("bad"): print("FAIL", k, st["bad"])
for x in nb:
    if not x["ok"]: print("FAIL neighbour", x)
fails += f
if not nb: print("FAIL no neighbour pairs measured (record unreadable?)"); fails += 1
print(f"{'PASS' if not fails else 'FAIL'} biome_worldfaces: {len(res)} faces, {len(nb)} neighbour pairs, {fails} failures")
sys.exit(1 if fails else 0)
