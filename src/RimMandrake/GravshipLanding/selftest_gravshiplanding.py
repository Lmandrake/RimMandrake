#!/usr/bin/env python3
"""selftest_gravshiplanding.py -- offline proof for GravshipLanding's arrival_map_reveal and landing_rule chains.

Run bare: python3 src/RimMandrake/GravshipLanding/selftest_gravshiplanding.py   (exit 0 = clean)

A mock jawa/static_call answers GravshipLandingProof.ProofReveal the way the shipped C# does. Clean must PASS;
a partial reveal, a reveal that leaks into the roofed room, a toggle that does not gate, a non-arrival map that
reveals, an ERROR and a stale DLL must each redden their bar; REFUSED (no open rect) must read UNMEASURED, never
PASS. Statically: the proof is compiled and calls the shipped RevealIfArrival, which the postfix also calls.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
UTILS = os.path.abspath(os.path.join(HERE, "..", "Utils"))
for p in (HERE, UTILS, os.path.join(UTILS, "modcheck")):
    if p not in sys.path:
        sys.path.insert(0, p)

import census_landing                                          # noqa: E402
import prove_landing_crush                                     # noqa: E402
import prove_landing_guide                                     # noqa: E402
import runner                                                  # noqa: E402
import validation as V                                         # noqa: E402
from modcheck import Suite                                     # noqa: E402
from northstar_driver.session import FastSession               # noqa: E402
from northstar_driver.transport import MockGame, MockTransport  # noqa: E402

FAILS = []


def check(name, cond, detail=""):
    print("%s  %s %s" % ("ok  " if cond else "FAIL", name, ("" if cond else detail)))
    if not cond:
        FAILS.append(name)


def make_ext(brk):
    def ext(game, tool, p):
        if tool == "jawa/harmony_patches":
            missing = ("thruster" in brk and p.get("methodName") == "IsBlocked") or ("outdoors" in brk and p.get("methodName") == "IsOutdoors")
            return {"success": True, "methods": [{"postfixes": [] if missing else [{"owner": V.HARMONY_ID}]}]}
        if tool != "jawa/static_call" or p.get("type") != V.PROOF_TYPE:
            return None
        if "stale" in brk:
            return {"success": False, "message": "no public static method %s" % p.get("method")}
        if "refused" in brk:
            return {"success": True, "result": "REFUSED: no open unroofed 21x21 rect within 60 cells of the map centre"}
        if "error" in brk:
            return {"success": True, "result": "ERROR NullReferenceException: x"}
        if p.get("method") == "ProofLandingRule":
            return {"success": True, "result": "soft=%d/13 mountain=%d/64 lava=%d/1 trunk=%d/1 boulder0=%d/1 off=%d/1 crushed=%d/13 left=%d" % (
                12 if "soft" in brk else 13, 0 if "mountain" in brk else 64, 0 if "lava" in brk else 1, 0 if "trunk" in brk else 1, 0 if "boulder0" in brk else 1,
                0 if "gate" in brk else 1, 12 if "crushed" in brk else 13, 1 if "rubble" in brk else 0)}
        return {"success": True, "result": "outdoor=%d/416 interiorFogged=%d/9 off_unfogged=%d nonarrival_unfogged=%d" % (
            200 if "partial" in brk else 416, 4 if "leak" in brk else 9,
            416 if "ungated" in brk else 0, 416 if "nonarrival" in brk else 0)}
    return ext


def run(brk=(), chain="arrival_map_reveal"):
    suite = Suite("GravshipLanding")
    suite.chain(chain)(dict(V.suite.chains)[chain])
    game = MockGame()
    game.ext = make_ext(set(brk))
    s = FastSession(transport=MockTransport(game), strict=False)
    with s:
        res = runner.run_suite(suite, s, anchor=None, mod=None)
    return [c["verdict"] for ch in res["chains"] for c in ch["components"]]


def main():
    src = os.path.join(HERE, "Source")
    proj = open(os.path.join(src, "RM_GravshipLanding.csproj"), encoding="utf-8").read()
    check("GravshipLandingProof.cs compiled", '<Compile Include="GravshipLandingProof.cs" />' in proj)
    proof = open(os.path.join(src, "GravshipLandingProof.cs"), encoding="utf-8").read()
    patch = open(os.path.join(src, "Patch_GenStep_GravshipMarker.cs"), encoding="utf-8").read()
    check("proof calls the shipped RevealIfArrival three times", proof.count("Patch_GenStep_GravshipMarker_Generate.RevealIfArrival(") == 3)
    check("the postfix runs RevealIfArrival on the whole map", "RevealIfArrival(map, parms.gravship != null, map.BoundsRect())" in patch)
    check("setting, walls, roof and fog restored in finally",
          all(x in proof.split("finally", 1)[1] for x in ("revealOutdoorsBeforeLanding = was", "Destroy(", "SetRoof(c, null)", "Unfog(")))
    judge = open(os.path.join(src, "RM_LandingJudge.cs"), encoding="utf-8").read()
    check("RM_LandingJudge delegates cell combining to RM_CrushKernel.CombineCell", "RM_CrushKernel.CombineCell(" in judge)
    check("static_checks clean", V.static_checks() == [], V.static_checks())
    arrival = open(os.path.join(src, "RM_Arrival.cs"), encoding="utf-8").read()
    check("arrival keeps a spot that is still good before it searches off the taken ground",
          0 <= arrival.find("RM_FieldKernel.Stands(") < arrival.find("RM_FieldKernel.Solve("))
    check("the census rules and exit code", census_landing.selftest() == 0)
    check("the landing proof's exit code", prove_landing_crush.offline() == 0)
    check("the guide proof's smooth row", prove_landing_guide.offline() == 0)
    real_read = V._read
    try:
        V._read = lambda name: real_read(name).replace('Scribe_Values.Look(ref crushOnLanding, "crushOnLanding", true);', "") if name == "GravshipLandingMod.cs" else real_read(name)
        planted = V.static_checks()
    finally:
        V._read = real_read
    check("static_checks catches an un-scribed setting", any("crushOnLanding is not Scribed" in m for m in planted), planted)

    check("clean: all PASS", run() == ["PASS"] * 4, run())
    for brk, idx in (("partial", 0), ("leak", 1), ("ungated", 2), ("nonarrival", 3), ("error", 0), ("stale", 0)):
        got = run((brk,))
        check("break %-10s reddens bar %d" % (brk, idx), got[idx] == "FAIL", got)
    rule = lambda *b: run(b, "landing_rule")
    check("landing rule clean: all PASS", rule() == ["PASS"] * 9, rule())
    for brk, idx in (("soft", 0), ("mountain", 1), ("lava", 2), ("trunk", 3), ("boulder0", 4), ("gate", 5), ("crushed", 6), ("rubble", 6), ("thruster", 7), ("outdoors", 8), ("error", 0), ("stale", 0)):
        got = rule(brk)
        check("break %-10s reddens landing bar %d" % (brk, idx), got[idx] == "FAIL", got)
    check("landing rule REFUSED reads UNMEASURED, never PASS", set(rule("refused")) == {"UNMEASURED"}, rule("refused"))
    got = run(("refused",))
    check("REFUSED reads UNMEASURED on every bar, never PASS", got == ["UNMEASURED"] * 4, got)

    if FAILS:
        print("\n%d GravshipLanding selftest(s) FAILED" % len(FAILS))
        return 1
    print("\nall GravshipLanding selftests passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
