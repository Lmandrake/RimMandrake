#!/usr/bin/env python3
"""selftest_flyer_step_page.py - the flyer step page carries what the owner asked for (2026-11-07): true rate and quarter
speed, pause and frame step, the ticks each frame is on screen as the engine shows them, every facing full size and at true scale, west mirrored from
east. A missing frame is refused by name rather than drawn as a gap."""
from __future__ import annotations

import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

TOOL = Path(__file__).resolve().parent / "flyer_step_page.py"
PREFIX = "Bird_Flying_"


def frames(folder: Path, n: int) -> None:
    folder.mkdir(parents=True)
    for facing in ("north", "east", "south"):
        for k in range(1, n + 1):
            im = Image.new("RGBA", (128, 128), (0, 0, 0, 0))
            d = ImageDraw.Draw(im)
            d.ellipse((40, 40, 70, 90), fill=(90, 80, 70, 255))
            d.rectangle((70, 50 + 4 * k, 120, 56 + 4 * k), fill=(200, 90, 20, 255))   # asymmetric, so a mirror shows
            im.save(folder / f"{PREFIX}{k}_{facing}.png")


def main() -> int:
    fails = []

    def expect(name, ok, detail=""):
        print(("ok   " if ok else "FAIL ") + name)
        if not ok:
            fails.append(name)
            print(detail)

    with tempfile.TemporaryDirectory() as td:
        t = Path(td)
        frames(t / "src", 5)
        out = t / "page"
        r = subprocess.run([sys.executable, str(TOOL), "--out", str(out), "--title", "T",
                            "--cand", f"X|{t / 'src'}|{PREFIX}|5|2|1.35|what changed"], capture_output=True, text=True)
        expect("builds", r.returncode == 0, r.stdout + r.stderr)
        page = (out / "index.html").read_text() if (out / "index.html").exists() else ""
        for label in ("Play 1x", "Play 1/4x", "Pause", "< Frame", "Frame >", "ArrowRight", "ArrowLeft"):
            expect(f"page has control {label}", label in page)
        m = re.search(r"const DATA=(\[.*?\]);const TICK_MS", page, re.S)
        data = json.loads(m.group(1)) if m else []
        expect("engine ticks: frame 1 one tick, the middle ticksPerFrame, the last 3 x ticksPerFrame - 1", bool(data) and data[0]["ticks"] == [1, 2, 2, 2, 5], str(data[:1])[:300])
        expect("tick clock is 60 a second", "TICK_MS=1000/60" in page)
        views = data[0]["views"] if data else {}
        expect("four facings, five frames each, full and true scale",
               sorted(views) == ["east", "north", "south", "west"] and all(len(v) == 5 and len(v[0]) == 2 for v in views.values()), str(views)[:300])
        if views:
            expect("every full and true-scale frame exists and opens",
                   all((out / p).is_file() and Image.open(out / p).size[0] > 0 for v in views.values() for pair in v for p in pair))
            e = np.asarray(Image.open(out / views["east"][0][0]))
            w = np.asarray(Image.open(out / views["west"][0][0]))
            e5 = np.asarray(Image.open(out / views["east"][4][0]))
            expect("west is east mirrored", np.array_equal(w, e[:, ::-1]))
            expect("a 128 px frame is shown at 2x", e.shape[1] == 256, str(e.shape))
            expect("frames differ across the cycle", not np.array_equal(e, e5))
            se = np.asarray(Image.open(out / views["east"][0][1]))
            sw = np.asarray(Image.open(out / views["west"][0][1]))
            sz = round(1.35 * 64)
            be, bw = se[:, se.shape[1] - 8 - sz:se.shape[1] - 8], sw[:, sw.shape[1] - 8 - sz:sw.shape[1] - 8]
            expect("west true-scale bird is east mirrored",
                   not np.array_equal(be, bw) and np.array_equal(bw, be[:, ::-1]))
        expect("the change note is on the page", "what changed" in page)
        r = subprocess.run([sys.executable, str(TOOL), "--out", str(t / "pageA"), "--title", "T",
                            "--cand", f"X|{t / 'src'}|{PREFIX}|5|2|1.35|n|east=31.5,63.5;south=63.5,20"], capture_output=True, text=True)
        pa = (t / "pageA" / "index.html").read_text() if r.returncode == 0 else ""
        ma = re.search(r"const DATA=(\[.*?\]);const TICK_MS", pa, re.S)
        cr = json.loads(ma.group(1))[0]["cross"] if ma else {}
        expect("crosshair on the placed head, west mirrored, unplaced facing at the centre",
               cr.get("east") == [25.0, 50.0] and cr.get("west") == [75.0, 50.0]
               and cr.get("south") == [50.0, 16.02] and cr.get("north") == [50.0, 50.0], str(cr) + r.stderr)

        out_s = t / "pageSpecial"
        r = subprocess.run([sys.executable, str(TOOL), "--out", str(out_s), "--title", "T",
                            "--cand", f"#1 baseline (100%)|{t / 'src'}|{PREFIX}|5|2|1.35|hash and percent",
                            "--cand", f"v1/baseline|{t / 'src'}|{PREFIX}|5|2|1.35|slash"], capture_output=True, text=True)
        ps = (out_s / "index.html").read_text() if r.returncode == 0 else ""
        ms = re.search(r"const DATA=(\[.*?\]);const TICK_MS", ps, re.S)
        ds = json.loads(ms.group(1)) if ms else []
        s_paths = [p for c in ds for v in c["views"].values() for pair in v for p in pair]
        expect("candidate names with # / % keep display names and use URL/path-safe asset paths",
               r.returncode == 0 and [c["name"] for c in ds] == ["#1 baseline (100%)", "v1/baseline"]
               and bool(s_paths)
               and all(not any(ch in p for ch in "#?%") and p.count("/") == 1 and (out_s / p).is_file() for p in s_paths),
               r.stdout + r.stderr + str(s_paths[:2]))

        (t / "src" / f"{PREFIX}3_south.png").unlink()
        r = subprocess.run([sys.executable, str(TOOL), "--out", str(t / "page2"), "--title", "T",
                            "--cand", f"X|{t / 'src'}|{PREFIX}|5|2|1.35|n"], capture_output=True, text=True)
        expect("a missing frame is refused by name", r.returncode != 0 and "3_south" in (r.stdout + r.stderr), r.stdout + r.stderr)

    print(f"selftest_flyer_step_page: {'FAIL ' + ', '.join(fails) if fails else 'PASS'}")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
