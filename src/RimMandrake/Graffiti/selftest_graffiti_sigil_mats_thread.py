#!/usr/bin/env python3
"""A sigil's materials are built on the main thread and marked built only after they are (item
GRAFFITI_SIGILMATS_FIX_OFF_THREAD_FIRST_GAME; bundle step 5 of Graffiti 0.1.0).

The fault: Filth_Mark.RebuildSigilMats set `sigilMatsBuilt = true` before it built anything, with no main-thread check, so
the first new game after a launch (its map printed from a worker thread) drew a sigil without its frame for good. A source
read (no game): PASS when RebuildSigilMats returns before any build off the main thread (UnityData.IsInMainThread), sets
sigilMatsBuilt true only after the build, and the owed marks are built on the main thread (a MapComponentUpdate calls
Filth_Mark.BuildOwedSigils, which reprints the cell). The live check sc_sigil reads the frame on the main thread.
Args: [--filth <Filth_Mark.cs>] [--social <GraffitiSocial.cs>]. Exit 0 PASS, 1 FAIL, 2 could not read."""
import os as _os, sys as _sys; _sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.dirname(_os.path.abspath(__file__))), "Utils"))  # the shared helpers stay in src/RimMandrake/Utils
import os
import re
import sys

import graffiti_src_read as S

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
SRC = os.path.join(ROOT, "src", "RimMandrake", "Graffiti", "Source")


def body(text, header_re):
    m = re.search(header_re, text)
    if not m:
        return None
    i = text.find("{", m.end())
    depth = 0
    for j in range(i, len(text)):
        depth += {"{": 1, "}": -1}.get(text[j], 0)
        if depth == 0:
            return text[i:j + 1]
    return None


def judge(filth, social):
    why = []
    rb = body(S.strip_comments(filth), r"private void RebuildSigilMats\s*\(\s*\)")
    if rb is None:
        return ["no RebuildSigilMats"]
    guard = re.search(r"if\s*\(\s*!\s*UnityData\.IsInMainThread\s*\)", rb)
    built = [m.start() for m in re.finditer(r"sigilMatsBuilt\s*=\s*true", rb)]
    work = re.search(r"BuildSigilMats\s*\(\s*\)\s*;|cached\w+Mat\s*=|MaterialPool\.MatFrom", rb)
    branch = re.match(r"\s*\{", rb[guard.end():]) if guard else None
    start = guard.end() + branch.end() - 1 if branch else -1
    end = S._match(rb, start, "{", "}") if branch else -1
    if end < 0 or (work and end > work.start()) or not re.search(r"(?:^|[;{}])\s*return\s*;\s*$", rb[start + 1:end]):
        why.append("RebuildSigilMats must return from its off-thread branch before building materials")
    if not built or not work or min(built) < work.start():
        why.append("sigilMatsBuilt is set true before the materials are built")
    owed = body(filth, r"internal static void BuildOwedSigils\s*\(\s*\)") or ""
    if "RebuildSigilMats" not in owed or "MapMeshDirty" not in owed:
        why.append("no BuildOwedSigils builds the owed marks and reprints their cells")
    upd = body(social, r"public override void MapComponentUpdate\s*\(\s*\)") or ""
    if "Filth_Mark.BuildOwedSigils" not in upd:
        why.append("no MapComponentUpdate calls Filth_Mark.BuildOwedSigils on the main thread")
    return why


def main(argv):
    def arg(flag, default):
        return argv[argv.index(flag) + 1] if flag in argv else default
    try:
        filth = open(arg("--filth", os.path.join(SRC, "Filth_Mark.cs")), encoding="utf-8").read()
        social = open(arg("--social", os.path.join(SRC, "GraffitiSocial.cs")), encoding="utf-8").read()
    except OSError as e:
        print("UNMEASURED: %s" % e)
        return 2
    planted, count = re.subn(r"(if\s*\(\s*!UnityData\.IsInMainThread\s*\)[\s\S]*?)\breturn\s*;", r"\1", filth, count=1)
    if not count or not judge(planted, social):
        print("T_SIGIL_MATS_THREAD: FAIL (off-thread fallthrough plant was not caught)")
        return 1
    why = judge(filth, social)
    if why:
        print("T_SIGIL_MATS_THREAD: FAIL (%s)" % "; ".join(why))
        return 1
    print("T_SIGIL_MATS_THREAD: PASS (built on the main thread, marked built after the build)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
