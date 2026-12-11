#!/usr/bin/env python3
# selftest-timeout: 900   (one SelfTest build and five filtered cases)
"""Regression test: a pipe across a pit is DRAWN following the pit (pipe_follows_pit_floor_and_wall).

The danger it guards: the sealed live refusal LOOK-FlowWorks-live_game-1-9deb51 (station 91, "Pipe across a pit") saw the
pipe "drawn as one straight, level line at the same brightness as the pipe on the bank ... no riser or elbow at either
wall, no change of shade on the floor run". The route math (RM_PipeAtPitMath.BuildLayout) was built and tested offline,
but no production code printed it, so every pipe cell kept the flat linked atlas and the offline row stayed green.

Two readings, both needed:
  1. The print path: a Harmony patch on Graphic_Linked.Print under Source/ (not Source/SelfTest/) asks
     RM_PipeAtPitMath.LeavesAtlas and prints RM_PipeAtPitMath.CellStrokes (itself, or through RM_PipeAtPit.CellPicture). FAIL on the judged build 9680487331:
     BuildLayout had no caller outside the SelfTest.
  2. What a cell prints, on station 91's geometry (C# cases PipeAtPitDraw_*, Source/SelfTest/PipeAtPitDrawChecks.cs):
     the bank and pit cells leave the atlas, the floor run is darker than the bank, each wall carries a riser with two
     elbows, and the strokes form one line from bank edge to bank edge. PASS: all five cases run and pass. FAIL: a case
     fails, or fewer than five run.

    python3 src/RimMandrake/FlowWorks/selftest_flowworks_pipe_pit_draw.py
"""
from __future__ import annotations

import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SOURCE = os.path.join(HERE, "Source")
CASES = 5


def print_path_findings() -> list[str]:
    """Problems with the production print path; empty when a Graphic_Linked.Print patch draws the pit layout."""
    patch = re.compile(r"HarmonyPatch\(\s*typeof\(\s*Graphic_Linked\s*\)\s*,\s*nameof\(\s*Graphic_Linked\.Print\s*\)\s*\)")
    drawers, layout_callers, picture_texts = [], [], []
    for root, dirs, files in os.walk(SOURCE):
        dirs[:] = [d for d in dirs if d not in ("SelfTest", "obj", "bin")]
        for f in files:
            if not f.endswith(".cs"):
                continue
            p = os.path.join(root, f)
            text = open(p, encoding="utf-8", errors="replace").read()
            rel = os.path.relpath(p, HERE)
            if "RM_PipeAtPitMath.BuildLayout(" in text:
                layout_callers.append(rel)
            if patch.search(text) and ("RM_PipeAtPitMath.CellStrokes(" in text or "RM_PipeAtPit.CellPicture(" in text):
                drawers.append((rel, text))
            if "public static bool CellPicture(" in text:
                picture_texts.append(text)
    out = []
    if not layout_callers:
        out.append("no production file calls RM_PipeAtPitMath.BuildLayout: the pit route is computed only in the SelfTest, "
                   "so the game draws every pipe cell from the flat atlas")
    def asks_layout(text: str) -> bool:
        if "RM_PipeAtPitMath.LeavesAtlas(" in text and "RM_PipeAtPitMath.CellStrokes(" in text:
            return True
        # through the map-side helper RM_PipeAtPit.CellPicture, which must itself ask both
        return "RM_PipeAtPit.CellPicture(" in text and any(
            "RM_PipeAtPitMath.LeavesAtlas(" in t and "RM_PipeAtPitMath.CellStrokes(" in t for t in picture_texts)
    drawers = [rel for rel, text in drawers if asks_layout(text)]
    if not drawers:
        out.append("no Harmony patch on Graphic_Linked.Print asks RM_PipeAtPitMath.LeavesAtlas and prints "
                   "RM_PipeAtPitMath.CellStrokes: nothing draws the riser, the elbows or the darker floor run")
    return out


def run_cases() -> tuple[int, str]:
    cmd = [sys.executable, os.path.join(HERE, "selftest_flowworks_stock.py"), "--only", "PipeAtPitDraw_*"]
    r = subprocess.run(cmd, capture_output=True, text=True)
    return r.returncode, (r.stdout or "") + (r.stderr or "")


def main() -> int:
    bad = print_path_findings()
    for b in bad:
        print("FAIL print path: " + b)
    if not bad:
        print("ok   print path: a Graphic_Linked.Print patch draws RM_PipeAtPitMath.CellStrokes where LeavesAtlas")
    rc, out = run_cases()
    m = re.search(r"--only [^:]*: (\d+) case\(s\)", out)
    ran = int(m.group(1)) if m else 0
    tail = "\n".join(out.strip().splitlines()[-25:])
    if rc != 0 or ran < CASES:
        print(f"FAIL cases: PipeAtPitDraw_* rc={rc}, {ran} of {CASES} case(s) ran\n{tail}")
        bad.append("cases")
    else:
        print(f"ok   cases: PipeAtPitDraw_* {ran} case(s) passed")
    print("RESULT: " + ("FAIL" if bad else "PASS"))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
