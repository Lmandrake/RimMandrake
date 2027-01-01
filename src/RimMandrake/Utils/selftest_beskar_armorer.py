#!/usr/bin/env python3
"""BESKAR_ARMORER_QUEST_1 L3 offline: beskar mass, melt count x0.8, smelt ceil(n/3)+1 slag, the bill gate and the route gates.

Compiles Source/Kernel/ArmorerKernel.cs into a console selftest through winbuild.stage_build and runs it.

    python3 src/RimMandrake/Utils/selftest_beskar_armorer.py
"""
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
sys.path.insert(0, HERE)
import winbuild  # noqa: E402

SRC = os.path.join(REPO, "src", "RimUtinni", "BeskarArmorer", "Source")
SELFTEST = os.path.join(os.path.dirname(SRC), "SelfTest")
CSPROJ = os.path.join(SELFTEST, "BeskarArmorer.SelfTest.csproj")


def _method_body(cs, sig):
    i = cs.find(sig)
    if i < 0:
        return ""
    j = cs.find("{", i)
    depth, k = 0, j
    while k < len(cs):
        depth += cs[k] == "{"
        depth -= cs[k] == "}"
        if depth == 0:
            return cs[j:k + 1]
        k += 1
    return ""


def probe_checks():
    """Regression checks on ArmorerProbe.cs:
    1. Every CanFireNow check outside CanFireNowFresh must use CanFireNowFresh (avoids RimWorld's per-tick cache).
    2. Every method mutating or resetting prisonBreakEarliestDay must call ArmorerStartup.ApplySettings() both after
       setting it and in its restore/restoreSpan callback so RUT_BlackstarPrisonBreakOffer.earliestDay stays in sync.
    3. L9Offer and L10 must include a positive CanFireNowFresh check when unblocked so negative rows cannot pass
       vacuously on a day-0 quicktest colony."""
    probe_path = os.path.join(SRC, "ArmorerProbe.cs")
    cs = open(probe_path, encoding="utf-8").read()
    bad = []
    fresh_body = _method_body(cs, "private static bool CanFireNowFresh(")
    if not fresh_body:
        return ["ArmorerProbe.cs: CanFireNowFresh helper not found"]
    outside_fresh = cs.replace(fresh_body, "", 1)
    if re.search(r"\.\s*CanFireNow\s*\(", outside_fresh):
        bad.append("ArmorerProbe.cs calls .CanFireNow(...) directly outside CanFireNowFresh (per-tick cache bug)")
    for sig in ("public static void Reset()", "public static void L8Guard()", "public static void L9Offer()",
                "public static void L9Fail()", "public static void L10()"):
        body = _method_body(cs, sig)
        if not body:
            bad.append("ArmorerProbe.cs: %s not found" % sig)
            continue
        if "ArmorerStartup.ApplySettings()" not in body:
            bad.append("ArmorerProbe.cs %s mutates/resets prisonBreakEarliestDay without calling ArmorerStartup.ApplySettings()" % sig)
        for m in re.finditer(r"restore(?:Span)?\s*\+=\s*\(\)\s*=>[^\n]+", body):
            if "prisonBreakEarliestDay" in m.group(0) and "ArmorerStartup.ApplySettings()" not in m.group(0):
                bad.append("ArmorerProbe.cs %s restore callback puts back prisonBreakEarliestDay without ArmorerStartup.ApplySettings()" % sig)
    for sig in ("public static void L9Offer()", "public static void L10()"):
        body = _method_body(cs, sig)
        if not re.search(r"=\s*CanFireNowFresh\s*\(", body):
            bad.append("ArmorerProbe.cs %s has no positive CanFireNowFresh check when unblocked" % sig)
    return bad


def wiring_checks():
    """The kernel rules prove nothing unless the game code asks them: each call site must."""
    bad = []
    for name, sig, call in (("ClaimState.cs", "private bool CanCarry(", "BeskarClaimKernel.MayBeSent(ClaimPieces.Exempt(p))"),
                            ("ClaimState.cs", "private void Step(", "Attack(BeskarClaimKernel.Cause(now))"),
                            ("Covert.cs", "public override void Notify_MyMapAboutToBeRemoved(",
                             "ArmorerKernel.StaysBehind(p.Dead, p.IsPrisonerOfColony, p.Faction == Faction.OfPlayer)")):
        cs = open(os.path.join(SRC, name), encoding="utf-8").read()
        if call not in _method_body(cs, sig):
            bad.append("%s: %s... does not ask %s" % (name, sig, call))
    return bad


def main():
    rc, rec = winbuild.stage_build(CSPROJ, stage_name="BeskarArmorerSelfTest", extra_dirs=[os.path.join(SRC, "Kernel")])
    if rc:
        print("selftest build FAILED")
        return rc
    dll = winbuild.staged_win(rec, SELFTEST) + "\\bin\\Release\\net8.0\\BeskarArmorer.SelfTest.dll"
    r = winbuild.run_interop_captured([winbuild.dotnet_exe(), dll], cwd="/mnt/c", capture_output=True, text=True)
    kernel_out = (r.stdout or r.stderr).strip()[-2000:]
    probe_bad = probe_checks() + wiring_checks()
    if probe_bad:
        print(kernel_out)
        for b in probe_bad:
            print("FAIL " + b)
        return 1
    print(kernel_out)
    return r.returncode


if __name__ == "__main__":
    sys.exit(main())
