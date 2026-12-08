#!/usr/bin/env python3
"""selftest_tool_names_unique.py - build.py refuses a companion whose sources declare one [Tool] name twice.

The instance (RIMMANDRAKE_FIX_STEVE_TWO_SCREENSHOT_NEVER_WRITTEN_ON_WAYLITH, 2026-12-08): 9e77f13f2b00 added a second
`[Tool("jawa/render_state")]` beside JawaBenchRenderGuard.cs. build.py --gm compiled it with 0 errors, and RimBridgeServer
then refused the WHOLE companion at registration ("Capability alias 'jawa/render_state' is already registered"), so no
jawa/ tool loaded on ArchSmall. tool_metadata.tool_names_from_source returns a set, so the duplicate collapsed unseen.
"""
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import tool_metadata as TM  # noqa: E402
import build as B  # noqa: E402

FAILS = []


def check(ok, msg, detail=""):
    print("%-5s %s%s" % ("ok" if ok else "FAIL", msg, ("  -- %s" % detail) if detail and not ok else ""))
    if not ok:
        FAILS.append(msg)


SRC = os.path.join(HERE, "JawaBench.BridgeTools")
real = TM.duplicate_tool_names(SRC)
check(real == {}, "the companion's own sources declare each [Tool] name once", real)

with tempfile.TemporaryDirectory(prefix="st_tool_unique_") as d:
    open(os.path.join(d, "A.cs"), "w").write('[Tool(\n    "jawa/render_state",\n    Description = "x")]\n')
    open(os.path.join(d, "B.cs"), "w").write('[Tool("jawa/render_state", Description = "y")]\n[Tool("jawa/other")]\n')
    dup = TM.duplicate_tool_names(d)
    check(dup == {"jawa/render_state": ["A.cs", "B.cs"]}, "a name declared in two files is named, with both files", dup)
    try:
        B.refuse_duplicate_tools(d)
        check(False, "build.py refuses the duplicate before it compiles", "no refusal")
    except SystemExit as ex:
        check("jawa/render_state" in str(ex) and "A.cs" in str(ex), "build.py refuses the duplicate before it compiles",
              str(ex))
    os.remove(os.path.join(d, "B.cs"))
    check(TM.duplicate_tool_names(d) == {}, "foil: one declaration is no duplicate")
    try:
        B.refuse_duplicate_tools(d)
        check(True, "foil: build.py passes unique names")
    except SystemExit as ex:
        check(False, "foil: build.py passes unique names", str(ex))

print("PASS" if not FAILS else "FAIL: %d" % len(FAILS))
sys.exit(1 if FAILS else 0)
