#!/usr/bin/env python3
"""Regression tests for design/specs/2026-12-29-world-map-look/method/{check.py,world.py}."""
import json
import math
import os
import pickle
import shutil
import struct
import subprocess
import sys
import tempfile
import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))


def _make_dxt1_pair(dds_path, png_path, w, h, mips):
    """Write a bottom-up DXT1 DDS and matching top-down PNG with a smooth seamless vertical wave."""
    bw, bh = w // 4, h // 4
    rows_rgb = []
    dds_rows = []
    for by in range(bh):
        # Asymmetric smooth periodic wave so wrap seam is tiny while vertical flip is clearly wrong.
        val = 128.0 + 50.0 * math.sin(2.0 * math.pi * by / bh) + 18.0 * math.sin(4.0 * math.pi * by / bh)
        r5 = max(0, min(31, int(round(val * 31.0 / 255.0))))
        g6 = max(0, min(63, int(round(val * 63.0 / 255.0))))
        c = (r5 << 11) | (g6 << 5) | r5
        blk = struct.pack("<HHI", c, c, 0)
        dds_rows.append(blk * bw)
        r8 = (r5 << 3) | (r5 >> 2)
        g8 = (g6 << 2) | (g6 >> 4)
        rows_rgb.append((r8, g8, r8))

    # Master PNG (top-down)
    img = np.zeros((h, w, 3), dtype=np.uint8)
    for by, (r8, g8, b8) in enumerate(rows_rgb):
        img[by * 4:(by + 1) * 4, :, 0] = r8
        img[by * 4:(by + 1) * 4, :, 1] = g8
        img[by * 4:(by + 1) * 4, :, 2] = b8
    os.makedirs(os.path.dirname(png_path), exist_ok=True)
    Image.fromarray(img, mode="RGB").save(png_path)

    # Bottom-up DXT1 DDS header (128 bytes) + mip-0 data
    flags = 0x1 | 0x2 | 0x4 | 0x1000 | 0x20000 | 0x80000
    linear_size = bw * bh * 8
    header = bytearray(128)
    header[0:4] = b"DDS "
    struct.pack_into("<IIIIIII", header, 4, 124, flags, h, w, linear_size, 0, mips)
    struct.pack_into("<II4sIIIII", header, 76, 32, 0x4, b"DXT1", 0, 0, 0, 0, 0)
    struct.pack_into("<I", header, 108, 0x1000 | 0x400008)
    os.makedirs(os.path.dirname(dds_path), exist_ok=True)
    with open(dds_path, "wb") as f:
        f.write(header)
        for row_bytes in reversed(dds_rows):
            f.write(row_bytes)


def t_check_wrong_size():
    """check.py must report wrong-sized DDS files with <-- WRONG and keep checking remaining files instead of crashing."""
    with tempfile.TemporaryDirectory(prefix="wlook_check_") as tmp:
        method_dir = os.path.join(tmp, "design", "specs", "2026-12-29-world-map-look", "method")
        os.makedirs(method_dir, exist_ok=True)
        shutil.copy2(os.path.join(HERE, "check.py"), os.path.join(method_dir, "check.py"))

        looks_root = os.path.join(tmp, "src", "RimMandrake", "BiomesShell", "Textures", "World", "Looks")
        wlook = os.path.join(tmp, "wlook")

        # Case 1: 1024x1024 DDS vs 2048x2048 master (previously crashed in err(a) shape broadcast)
        _make_dxt1_pair(
            os.path.join(looks_root, "TestA", "Ground", "A_bad_mismatch.dds"),
            os.path.join(tmp, "unused_a.png"),
            1024, 1024, 11,
        )
        _make_dxt1_pair(
            os.path.join(tmp, "unused_a.dds"),
            os.path.join(wlook, "ship", "TestA", "Ground", "A_bad_mismatch.png"),
            2048, 2048, 12,
        )

        # Case 2: 1024x1024 DDS vs 1024x1024 master (previously crashed in patch(a) reshape)
        _make_dxt1_pair(
            os.path.join(looks_root, "TestA", "Ground", "B_bad_same.dds"),
            os.path.join(wlook, "ship", "TestA", "Ground", "B_bad_same.png"),
            1024, 1024, 11,
        )

        # Case 3: 2048x2048 DDS vs 1024x1024 master (previously crashed in err(a) shape broadcast)
        _make_dxt1_pair(
            os.path.join(looks_root, "TestA", "Ground", "C_bad_master.dds"),
            os.path.join(tmp, "unused_c.png"),
            2048, 2048, 12,
        )
        _make_dxt1_pair(
            os.path.join(tmp, "unused_c.dds"),
            os.path.join(wlook, "ship", "TestA", "Ground", "C_bad_master.png"),
            1024, 1024, 11,
        )

        # Case 4: valid 2048x2048 DDS that must still be checked after the bad files
        _make_dxt1_pair(
            os.path.join(looks_root, "TestA", "Ground", "D_good.dds"),
            os.path.join(wlook, "ship", "TestA", "Ground", "D_good.png"),
            2048, 2048, 12,
        )
        _make_dxt1_pair(
            os.path.join(looks_root, "TestB", "Ground", "D_good.dds"),
            os.path.join(wlook, "ship", "TestB", "Ground", "D_good.png"),
            2048, 2048, 12,
        )

        env = dict(os.environ, WLOOK=wlook)
        r = subprocess.run(
            [sys.executable, os.path.join(method_dir, "check.py"), "TestA"],
            cwd=tmp, env=env, capture_output=True, text=True, timeout=60,
        )
        if r.returncode != 1:
            return ["TestA expected exit 1, got %d; stderr=%r" % (r.returncode, r.stderr)]
        if "Traceback" in r.stderr or "ValueError" in r.stderr:
            return ["check.py crashed on wrong-sized DDS: %s" % r.stderr.strip()]
        lines = {line.split()[1]: line for line in r.stdout.splitlines() if len(line.split()) >= 2}
        bad = []
        for name in ("Ground/A_bad_mismatch", "Ground/B_bad_same"):
            if name not in lines:
                bad.append("missing output line for %s; stdout=%r" % (name, r.stdout))
            elif "<-- WRONG" not in lines[name] or "1024x1024" not in lines[name]:
                bad.append("expected 1024x1024 <-- WRONG for %s, got %r" % (name, lines[name]))
        if "Ground/C_bad_master" not in lines or "<-- WRONG" not in lines["Ground/C_bad_master"]:
            bad.append("expected <-- WRONG for Ground/C_bad_master, got %r" % (lines.get("Ground/C_bad_master"),))
        if "Ground/D_good" not in lines:
            bad.append("did not continue to check Ground/D_good; stdout=%r" % r.stdout)
        elif "<-- WRONG" in lines["Ground/D_good"]:
            bad.append("valid Ground/D_good falsely marked WRONG: %r" % lines["Ground/D_good"])

        r_ok = subprocess.run(
            [sys.executable, os.path.join(method_dir, "check.py"), "TestB"],
            cwd=tmp, env=env, capture_output=True, text=True, timeout=60,
        )
        if r_ok.returncode != 0 or "<-- WRONG" in r_ok.stdout:
            bad.append("TestB should exit 0 without WRONG, got rc=%d out=%r err=%r" % (
                r_ok.returncode, r_ok.stdout, r_ok.stderr))
        r_none = subprocess.run(
            [sys.executable, os.path.join(method_dir, "check.py"), "TestB", "TestNone"],
            cwd=tmp, env=env, capture_output=True, text=True, timeout=60,
        )
        if r_none.returncode != 2 or "UNMEASURED" not in r_none.stdout:
            bad.append("a look with no DDS file must exit 2 and say UNMEASURED, got rc=%d out=%r" % (r_none.returncode, r_none.stdout))
        return bad


def t_world_edge_def_edit():
    """world.py must keep edited RiverDef/RoadDef values from dec29b.jsonl instead of reverting to pre-edit defs."""
    with tempfile.TemporaryDirectory(prefix="wlook_world_") as tmp:
        method_dir = os.path.join(tmp, "design", "specs", "2026-12-29-world-map-look", "method")
        utils_dir = os.path.join(tmp, "src", "RimMandrake", "Utils")
        map_dir = os.path.join(tmp, "world", "map_table")
        os.makedirs(method_dir, exist_ok=True)
        os.makedirs(utils_dir, exist_ok=True)
        os.makedirs(map_dir, exist_ok=True)
        shutil.copy2(os.path.join(HERE, "world.py"), os.path.join(method_dir, "world.py"))

        with open(os.path.join(utils_dir, "game_paths.py"), "w", encoding="utf-8") as f:
            f.write("from pathlib import Path\nLOCALLOW = Path(%r)\n" % tmp)

        with open(os.path.join(utils_dir, "worldgeom.py"), "w", encoding="utf-8") as f:
            f.write(
                "class Geometry:\n"
                "    def __init__(self, n):\n"
                "        self.vec = [[1.0, 0.0, 0.0]] * n\n"
                "        self.lat = [0.0] * n\n"
                "        self.lon = [0.0] * n\n"
                "        self.nb = [[1, 2, 3], [0, 2, 3], [0, 1, 3], [0, 1, 2]]\n"
            )

        with open(os.path.join(utils_dir, "worldmap.py"), "w", encoding="utf-8") as f:
            f.write(
                "import struct\n"
                "DECODE = {'tileTemperature': (lambda x: x,), 'tileElevation': (lambda x: x,)}\n"
                "def load_hash_table(kind):\n"
                "    if kind == 'RiverDef':\n"
                "        return ({1: 'Creek', 2: 'River', 3: 'LargeRiver'},)\n"
                "    return ({1: 'DirtPath', 2: 'StoneRoad'},)\n"
                "class WorldGrid:\n"
                "    def __init__(self, save):\n"
                "        self.tiles = 4\n"
                "        self.text = '<tileBiome></tileBiome><tileRiverOrigins></tileRiverOrigins>'\n"
                "        self.biome_by_hash = {1: 'RM_Rockland'}\n"
                "        self.arrays = {\n"
                "            'tileBiome': [1, 1, 1, 1],\n"
                "            'tileHilliness': [1, 1, 1, 1],\n"
                "            'tileTemperature': [20, 20, 20, 20],\n"
                "            'tileElevation': [100, 100, 100, 100],\n"
                "        }\n"
                "    def _read_array(self, name):\n"
                "        data = {\n"
                "            'tileRiverOrigins': struct.pack('<2i', 0, 2),\n"
                "            'tileRiverAdjacency': struct.pack('<2B', 0, 2),\n"
                "            'tileRiverDef': struct.pack('<2H', 1, 3),\n"
                "            'tileRoadOrigins': struct.pack('<1i', 1),\n"
                "            'tileRoadAdjacency': struct.pack('<1B', 1),\n"
                "            'tileRoadDef': struct.pack('<1H', 1),\n"
                "        }\n"
                "        return data.get(name)\n"
                "class WorldObjects:\n"
                "    def __init__(self, save): pass\n"
                "    def settlements(self): return []\n"
                "    def landmarks(self): return []\n"
            )

        def row(tile, river, road):
            return "%d|RM_Rockland|100|1|20|0|0|0|0|%s|%s|||0" % (tile, river, road)

        edit = {
            "tiles": {
                "0": [row(0, "1:Creek", ""), row(0, "1:River", "")],
                "1": [row(1, "0:Creek", "2:DirtPath"), row(1, "0:River", "2:StoneRoad")],
                "2": [row(2, "3:LargeRiver", "1:DirtPath"), row(2, "", "1:StoneRoad")],
                "3": [row(3, "2:LargeRiver", ""), row(3, "", "")],
            }
        }
        with open(os.path.join(map_dir, "dec29b.jsonl"), "w", encoding="utf-8") as f:
            f.write(json.dumps(edit) + "\n")

        r = subprocess.run(
            [sys.executable, os.path.join(method_dir, "world.py")],
            cwd=tmp, capture_output=True, text=True, timeout=30,
        )
        if r.returncode != 0:
            return ["world.py failed rc=%d: %s" % (r.returncode, (r.stdout + r.stderr).strip())]

        with open(os.path.join(tmp, "world.pkl"), "rb") as f:
            W = pickle.load(f)
        bad = []
        if sorted(W["River"]) != [(0, 1, "River")]:
            bad.append("expected River=[(0, 1, 'River')], got %r" % (W["River"],))
        if sorted(W["Road"]) != [(1, 2, "StoneRoad")]:
            bad.append("expected Road=[(1, 2, 'StoneRoad')], got %r" % (W["Road"],))
        return bad


def main():
    checks = (t_check_wrong_size, t_world_edge_def_edit)
    bad = [(c.__name__, w) for c in checks for w in c()]
    for name, why in bad:
        print("FAIL %s: %s" % (name, why))
    print("RESULT: %s (%d checks)" % ("FAIL" if bad else "PASS", len(checks)))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
