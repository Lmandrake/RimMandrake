#!/usr/bin/env python3
"""selftest_flowworks_swim_copy_one_seven.py: no FlowWorks C# copies a NativeArray with the (NativeArray<T>, Allocator)
constructor, and RM_SwimPathing.Patch still copies the live grid (allocate, then CopyFrom).

WHY (RIMMANDRAKE_FIX_FLOWWORKS_SWIM_COPY_FOR_ONE_SEVEN): RimWorld 1.7.5028's UnityStubs.dll has no
NativeArray<T>(NativeArray<T>, Allocator) constructor. RM_SwimPathing.Patch called it, so on 1.7 every swim-grid patch
threw MissingMethodException at JIT (probe 4 of design/specs/2026-12-03-rimworld-1-7-move/probe_results.md; FlowWorks
0.2.0 in-game visit 1 on ArchBig: sc_walk_reload, sc_walk_switch, sc_pipe_down_pit_wall, sc_pool_intake_lift and
sc_wet_sluice_face logged it). The (int, Allocator, NativeArrayOptions) constructor and CopyFrom exist on 1.6 and 1.7.

WHAT IT CHECKS, over every production .cs under FlowWorks/Source (SelfTest and obj excluded, comments masked):
  * no `new NativeArray<T>(<expr>.cells, Allocator...)` and no `new NativeArray<T>(<a NativeArray field or local>,
    Allocator...)`: the copy form, recognised by a first argument that names a known NativeArray (`.cells`, or an
    identifier declared NativeArray<...> in the same file);
  * RM_Swim.cs still copies the old grid into the new one: `.CopyFrom(g.block.cells)` and `.CopyFrom(g.avoid.cells)`
    (so deleting the copy, which would also silence the error but lose the grid, reads red).

CAN IT FAIL: each run plants the old constructor into a throwaway copy of RM_Swim.cs and re-scans; it must read red.
A plant that stays green is itself a FAIL.

    python3 src/RimMandrake/FlowWorks/selftest_flowworks_swim_copy_one_seven.py
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

FW = Path(__file__).resolve().parent
SRC = FW / "Source"
SWIM = SRC / "Swimming" / "RM_Swim.cs"

CTOR = re.compile(r"new\s+NativeArray<[^>]+>\s*\(\s*([A-Za-z_][\w.]*)\s*,\s*Allocator\.")
DECL = re.compile(r"NativeArray<[^>]+>\s+([A-Za-z_]\w*)\s*[;=,)]")


def mask_comments(text: str) -> str:
    text = re.sub(r"/\*.*?\*/", lambda m: re.sub(r"[^\n]", " ", m.group(0)), text, flags=re.S)
    return re.sub(r"//[^\n]*", lambda m: " " * len(m.group(0)), text)


def copies(text: str) -> list[str]:
    """The copy-constructor calls in one file's text: first arg is `.cells` or a name declared NativeArray<...>."""
    body = mask_comments(text)
    arrays = set(DECL.findall(body))
    bad = []
    for m in CTOR.finditer(body):
        first = m.group(1)
        if first.endswith(".cells") or first.split(".")[-1] in arrays:
            line = body.count("\n", 0, m.start()) + 1
            bad.append("%d: %s" % (line, m.group(0)))
    return bad


def scan(files: dict[str, str]) -> list[str]:
    errs = []
    for name, text in files.items():
        errs += ["%s:%s copies a NativeArray with the constructor 1.7 lacks" % (name, b) for b in copies(text)]
    swim = files.get("Swimming/RM_Swim.cs", "")
    for need in ("CopyFrom(g.block.cells)", "CopyFrom(g.avoid.cells)"):
        if need not in mask_comments(swim):
            errs.append("Swimming/RM_Swim.cs: RM_SwimPathing.Patch no longer does %s (the grid copy is lost)" % need)
    return errs


def production_files() -> dict[str, str]:
    out = {}
    for p in sorted(SRC.rglob("*.cs")):
        rel = p.relative_to(SRC).as_posix()
        if rel.startswith(("SelfTest/", "obj/")) or "/obj/" in rel:
            continue
        out[rel] = p.read_text(encoding="utf-8", errors="replace")
    return out


def main() -> int:
    files = production_files()
    errs = scan(files)
    planted = dict(files)
    planted["Swimming/RM_Swim.cs"] = files["Swimming/RM_Swim.cs"] + (
        "\nclass Plant { void P(Grid g) { var b = new NativeArray<ushort>(g.block.cells, Allocator.Persistent); } }\n")
    if not scan(planted):
        errs.append("PLANT: the old copy constructor planted into RM_Swim.cs read green (the scan is blind)")
    for e in errs:
        print("FAIL", e)
    print("PASS" if not errs else "FAIL: %d" % len(errs))
    return 1 if errs else 0


if __name__ == "__main__":
    sys.exit(main())
