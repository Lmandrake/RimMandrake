#!/usr/bin/env python3
"""Selftest: the PRODUCTION map-awareness core (JawaBenchAwarenessCore.cs) built and unit-tested offline.

Items THING_LOOKUP_BUILD_OWNER_IS_NOT_PAINTER / INCIDENT_JOURNAL_BUILD_CALLED_IS_NOT_FIRED /
PAWN_ORIGIN_BUILD_SAY_ORIGIN_UNKNOWN. Builds bridgetools/AwarenessSelfTest (net8.0, no RimWorld references) through
winbuild staging and runs its unit group: context chain, explicit cross-thread tokens, skip-safe scopes, epochs,
bounded tags and seen-set, reuse-not-overwrite, spawn classification, forbidden-upgrade lint, switches (a cut id is
noted, never fatal), thing_explain selector and provider rules.

Without dotnet.exe this FAILS as UNMEASURED (pass --no-cs to accept that). No game, no bridge.
Run: python3 src/RimMandrake/Utils/selftest_map_awareness_core.py
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
sys.path.insert(0, HERE)


def _line_ok(ln):
    return ln.endswith(" ok") and " FAIL" not in ln


def judge_output(stdout, stderr, returncode):
    """Parse and judge AwarenessSelfTest stdout/stderr/rc. Returns exit code (0 = pass, 1 = fail)."""
    lines = [ln.strip() for ln in stdout.splitlines() if ln.startswith("U ")]
    counts = [ln.strip() for ln in stdout.splitlines() if ln.startswith("U-count ")]
    bad = [ln for ln in lines if not _line_ok(ln)]
    for ln in lines:
        print(("ok   " if _line_ok(ln) else "FAIL ") + ln[2:])
    want = -1
    if len(counts) == 1:
        parts = counts[0].split()
        if len(parts) == 2:
            try:
                want = int(parts[1])
            except ValueError:
                want = -1
    if want != len(lines) or want < 40:
        print("FAIL unit count: printed %d, declared %s (expected >= 40) -- the harness did not run whole: %s"
              % (len(lines), want, stderr[-400:]))
        return 1
    print("map awareness core: %d/%d passed" % (len(lines) - len(bad), len(lines)))
    return 1 if bad or returncode else 0


def main(argv):
    if "--no-cs" in argv:
        print("map awareness core: SKIPPED by --no-cs")
        return 0
    import winbuild
    try:
        dotnet = winbuild.dotnet_exe()      # the one discovery rule (WINBUILD_DOTNET, any Windows user, Program Files)
    except SystemExit as e:
        print("FAIL map awareness core UNMEASURED: %s (pass --no-cs to accept)" % e)
        return 1
    proj = os.path.join(REPO, "src", "RimMandrake", "bridgetools", "AwarenessSelfTest")
    rc, rec = winbuild.stage_build(os.path.join(proj, "AwarenessSelfTest.csproj"), stage_name="AwarenessSelfTest")
    if rc:
        print("FAIL harness build FAILED (rc %s)" % rc)
        return 1
    dll = winbuild.staged_win(rec, proj) + "\\bin\\Release\\net8.0\\AwarenessSelfTest.dll"
    os.makedirs(winbuild.BUILD_ROOT, exist_ok=True)
    p = winbuild.run_interop_captured([dotnet, dll], capture_output=True, text=True, cwd=winbuild.BUILD_ROOT)
    return judge_output(p.stdout, p.stderr, p.returncode)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
