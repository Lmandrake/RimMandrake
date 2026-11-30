#!/usr/bin/env python3
"""The ash cover draws on a loaded save (RIMMANDRAKE_STAGE_PYRELANDS_WALK_ON_ARCHSMALL_PENS_SMOKE_UNREAD, 2026-11-29).

Vanilla's SandGrid.ExposeData restores the depth grid but never its running `totalDepth` (RimSage, Verse/SandGrid.cs:
ExposeData writes depthGrid only; TotalDepth sums SetDepth/AddDepth deltas since the load). On the Pyrelands 0.2.0 walk save,
loaded on ArchSmall, `sandGrid.TotalDepth` read -0.0127 after one test write and the deep ash at stations 5 and 7 drew black:
SectionLayer_PyrelandsAsh gated its whole draw on `Map.sandGrid.TotalDepth > AshDepthEpsilon`. So the layer must decide from
the cells it reads, never from SandGrid.TotalDepth. Static read of the production file; the live decider is the walk capture
of station 7 (the bare patch under deep ash is grey, not black) after a save load.
Run: python3 <this file>   (PYRE_ASH_COVER points at another copy: the red-first run against the parent)
"""
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.environ.get("PYRE_ASH_COVER") or os.path.join(HERE, "Source", "PyrelandsAshCover.cs")
FAILS = []


def check(name, ok, detail=""):
    print("%s %s%s" % ("ok  " if ok else "FAIL", name, (": " + detail) if detail and not ok else ""))
    if not ok:
        FAILS.append(name)


def regenerate_body(text):
    m = re.search(r"public override void Regenerate\(\)\s*\{", text)
    if not m:
        return None
    i, depth = m.end(), 1
    while i < len(text) and depth:
        depth += {"{": 1, "}": -1}.get(text[i], 0)
        i += 1
    return text[m.end():i - 1]


def code_only(s):
    s = re.sub(r"//[^\n]*", "", s)
    return re.sub(r"/\*.*?\*/", "", s, flags=re.S)


def main():
    text = open(SRC, encoding="utf-8").read()
    body = regenerate_body(text)
    check("regenerate_found", body is not None)
    if body is None:
        return 1
    code = code_only(body)
    check("draw_not_gated_on_total_depth", "TotalDepth" not in code,
          "Regenerate reads SandGrid.TotalDepth, which a save load leaves at 0")
    check("draw_reads_cell_depth", "sandGrid.GetDepth" in code)
    check("empty_section_still_disables", re.search(r"disabled\s*=\s*true", code) is not None)
    print("selftest_pyrelands_ash_cover_after_load: %s (%d fail)" % ("FAIL" if FAILS else "PASS", len(FAILS)))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
