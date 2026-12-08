#!/usr/bin/env python3
"""selftest_tool_metadata.py - the DLL's [Tool] surface must equal the source's.

WHY THIS EXISTS
================
BUILD_PY_TOOLNAME_SCAN_FALSE_LOSS_1, 2026-09-06: build.py's tool-removal guard
used to byte-scan a compiled DLL for `jawa/[a-z_]{3,40}` after decoding the
whole file as UTF-16LE and UTF-8. That can truncate a real name (reported
live as a fictitious lost tool, `jawa/pawn_`, which was really a
prefix-truncated read of a real, still-present name) and can also match a
name merely MENTIONED in another tool's Description prose (`jawa/revoke`).
tool_metadata.py replaced it with an exact CustomAttribute-table read.

This is the regression test for that fix, and it is deliberately built to
compare against the SOURCE declarations rather than a previous scan --
"a scan that passes because both sides are wrong the same way" is exactly
the failure mode a self-comparison would let through.

WHAT "EQUAL" MEANS
==================
A non-GM build legitimately ships FEWER tools than the source declares, because
`#if JAWA_GM_TOOLS` compiles a whole class of world-acts-on-the-player tools
out. So the comparison subtracts the gated set read from SOURCE
(`gm_gated_names_from_source`), never `build.GM_TOOLS` -- that tuple is a
two-name spot check for "did the #if fire", and using it as the gated set is
what made this test fail on a healthy DLL (see that function's own note).

WHAT IT NEEDS
=============
A locally built companion DLL (src/RimMandrake/bridgetools/artifacts/...),
which needs `dotnet` and, per build.py's own refusal, Windows Python -- not
guaranteed to exist in every checkout or CI box. When it is missing this
SKIPS (exit 2) rather than failing the whole suite; run
`python.exe src/RimMandrake/bridgetools/build.py --gm` first to produce one.

A built DLL is gitignored and outlives every later source edit, so it must be a
build OF THESE SOURCES before the comparison means anything. The DLL embeds the
hash of the sources it was compiled from (companion_identity.py); a different or
absent hash is UNMEASURED, because "absent from DLL" would only say the tree moved
after the last build (NIGHTLY_COP_FIX_RED_INLFTF_XEWJ: a Nov 1 DLL against three
tools added Nov 3 read as FAIL). selftest_tool_metadata_stale.py pins all of this.

    python3 src/RimMandrake/bridgetools/selftest_tool_metadata.py
"""
import glob
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import build            # noqa: E402  (GM_TOOLS, ARTIFACT_DIR, DLL_NAME, REPO_ROOT)
import companion_identity  # noqa: E402
import tool_metadata     # noqa: E402

SOURCE_DIR = os.path.join(HERE, "JawaBench.BridgeTools")
DLL_PATH = os.path.join(build.ARTIFACT_DIR, build.DLL_NAME)

# Stated in the item that created this test, 2026-09-06 -- reported, never
# asserted against blindly: the source is the ground truth, this number is
# only a sanity trip-wire for "did the roster move a lot without me noticing".
EXPECTED_COUNT_AS_OF_FILING = 313

_TOOL_ATTR = re.compile(r'\[Tool\(\s*"(jawa/[A-Za-z0-9_]+)"')


def gm_gated_names_from_source(source_dir):
    """Every `[Tool("jawa/...")]` declared inside an `#if JAWA_GM_TOOLS` region.

    🔴 THIS IS WHY, and it cost a green suite: `build.GM_TOOLS` is a two-name
    SPOT CHECK, not the GM surface. build.py's own comment says so -- it names
    `jawa/fire_incident` and `jawa/send_letter` so a build can prove BY NAME
    that the `#if` fired at all. This selftest used to subtract that pair and
    call the remainder "what a non-GM DLL must contain", which was true when the
    gate held 2 tools and silently false once it held 43: a correct non-GM build
    then read as 41 tools lost, and the whole suite failed on a healthy DLL
    (MEASURED 2026-09-18: source declares 327 = 284 plain + 43 gated; the DLL
    carried exactly the 284).

    ⚠️ The attribute is regularly written across two lines --

        [Tool(
            "jawa/fire_raid",

    -- so the regions are matched as TEXT, never line by line. A line-scanning
    version of this function measured 0 gated tools and looked like proof that
    the gate was empty.
    """
    gated = set()
    for path in sorted(glob.glob(os.path.join(source_dir, "*.cs"))):
        # stack: one [is-GM, the region's lines] per open #if. A region of another symbol (#if !JAWA_RW17 in
        # JawaBenchInit.cs, 0b5fad80d70) is fine while it declares no [Tool]: only a tool inside one is unmodelled.
        depth, inside, stack = 0, [], []
        for line in tool_metadata.source_without_comments(path).splitlines(keepends=True):
            s = line.strip()
            if s.startswith("#if"):
                stack.append([s.split() == ["#if", "JAWA_GM_TOOLS"], [], s])
                depth += 1 if stack[-1][0] else 0
                continue
            if s.startswith("#endif"):
                if stack:
                    gm, body, head = stack.pop()
                    if gm:
                        depth = max(0, depth - 1)
                    elif _TOOL_ATTR.findall("".join(body)):
                        print("FAIL - a [Tool] inside an unexpected preprocessor region in %s: %s\n"
                              "  this function only models #if JAWA_GM_TOOLS" % (os.path.basename(path), head))
                        sys.exit(1)
                continue
            for frame in stack:
                if not frame[0]:
                    frame[1].append(line)
            if (s.startswith("#else") or s.startswith("#elif")) and stack and not stack[-1][0]:
                continue                     # a branch of a non-GM region: its body is still read for a [Tool] above
            if s.startswith("#else") or s.startswith("#elif"):
                print("FAIL - #else/#elif in %s is not modelled here: %s"
                      % (os.path.basename(path), s))
                sys.exit(1)
            # Keep line numbering intact in both buffers so a multi-line
            # attribute is never stitched across a region boundary.
            inside.append(line if depth > 0 else "\n")
        gated |= set(_TOOL_ATTR.findall("".join(inside)))
    return gated


def _build_if_stale(dll_path):
    """A clone that never built the companion (every pool clone, the nightly's) builds it here: build.py without --apply
    compiles into artifacts/ and deploys nothing (~10 s). A build that fails leaves the UNMEASURED path below to say so."""
    import subprocess
    want = companion_identity.srchash_worktree(build.REPO_ROOT)
    if os.path.exists(dll_path) and want and companion_identity.verdict(dll_path, build.REPO_ROOT, None, want=want)["state"] == "FRESH":
        return
    try:
        r = subprocess.run([sys.executable, os.path.join(HERE, "build.py")], capture_output=True, text=True, timeout=900,
                           stdin=subprocess.DEVNULL)
        print("built the companion for this check (build.py, plan only): rc %d" % r.returncode)
    except (OSError, subprocess.SubprocessError) as e:
        print("could not build the companion for this check: %s: %s" % (type(e).__name__, e))


def main(dll_path=DLL_PATH, want_hash=None, read_dll=tool_metadata.tool_names_from_dll):
    """`want_hash` and `read_dll` exist for selftest_tool_metadata_stale.py's fixtures."""
    if not os.path.isdir(SOURCE_DIR):
        print("FAIL - source dir not found: %s" % SOURCE_DIR)
        return 1

    source_set = tool_metadata.tool_names_from_source(SOURCE_DIR)
    print("source declares %d tools (%d at filing time; drift is expected, "
          "not a failure)" % (len(source_set), EXPECTED_COUNT_AS_OF_FILING))
    if not source_set:
        print("FAIL - source scan found zero [Tool(...)] declarations -- "
              "the regex or the source path is broken, not the roster")
        return 1

    if dll_path == DLL_PATH:
        _build_if_stale(dll_path)
    if not os.path.exists(dll_path):
        # DETERMINISM_ASSESSMENT.md SS11a (item 4): a missing companion DLL is a
        # Windows-toolchain absence, not a failure of this test -- `run_selftests.py`
        # only reads that distinction from the exact phrase below (never from the exit
        # code alone), the convention every other dotnet-needing selftest already
        # follows (selftest_pit_logic.py etc.). Before this, a real Mac/no-DLL machine
        # printed "SKIP" with none of that phrase and exit 2, which the harness could
        # only read as FAIL.
        print("SKIP - no local build at %s\n"
              "  run: python.exe %s --gm\n"
              "  needs the user-local Windows-side .NET SDK (see CLAUDE.md's C# "
              "build toolchain note); UNMEASURED, not a pass or a fail"
              % (dll_path, os.path.join(HERE, "build.py")), file=sys.stderr)
        return 2

    if want_hash is None:
        want_hash = companion_identity.srchash_worktree(build.REPO_ROOT)
    fresh = companion_identity.verdict(dll_path, build.REPO_ROOT, None, want=want_hash or "")
    if not want_hash or fresh["state"] != "FRESH":
        print("SKIP - the local build is not a build of these sources: %s\n"
              "  run: python.exe %s --gm\n"
              "  comparing it would only report how far the tree moved since it was built; "
              "UNMEASURED, not a pass or a fail"
              % (companion_identity.describe(fresh), os.path.join(HERE, "build.py")), file=sys.stderr)
        return 2

    dll_set = read_dll(dll_path)
    if not dll_set:
        print("FAIL - metadata read found zero tools in a real DLL -- "
              "the reader is broken, not the roster")
        return 1

    gm = set(build.GM_TOOLS)
    gm_present = gm & dll_set
    if gm_present and gm_present != gm:
        print("FAIL - GM pair is PARTIALLY present in the DLL (%s) -- "
              "build.py's own verify_gm_gate should already refuse this build"
              % sorted(gm_present))
        return 1

    gated = gm_gated_names_from_source(SOURCE_DIR)
    if not gm <= gated:
        print("FAIL - build.GM_TOOLS names %s, which is NOT inside an "
              "#if JAWA_GM_TOOLS region in source -- the spot check and the "
              "gate have drifted apart" % sorted(gm - gated))
        return 1
    print("source gates %d of those behind #if JAWA_GM_TOOLS (%d ungated)"
          % (len(gated), len(source_set) - len(gated)))

    expected = source_set if gm_present == gm else (source_set - gated)
    missing = sorted(expected - dll_set)
    extra = sorted(dll_set - expected)
    ok = not missing and not extra

    if not ok:
        print("FAIL - DLL tool surface != source declarations "
              "(built %s GM pair)" % ("WITH" if gm_present == gm else "WITHOUT"))
        if missing:
            print("  declared in source, absent from DLL: %s" % ", ".join(missing))
        if extra:
            print("  in DLL, not declared in source (phantom/truncation?): %s"
                  % ", ".join(extra))
        return 1

    print("ok    DLL tool surface == source declarations, %d tools "
          "(GM-gated %s)" % (len(dll_set),
                             "included" if gm_present == gm else "excluded"))
    print("\n1/1 passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
