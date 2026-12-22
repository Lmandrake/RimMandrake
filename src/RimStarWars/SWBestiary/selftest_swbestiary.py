#!/usr/bin/env python3
"""selftest_swbestiary.py -- offline proof for SWBestiary's beast-mechanics chain (scrap hoarding). Metal eating moved to
CreatureBehaviors with RM_Khorrak (KHORRAK_STEEL_DIET_TIER_1); its proof is src/RimMandrake/Utils/selftest_metal_eater.py.

Run bare: python3 src/RimStarWars/SWBestiary/selftest_swbestiary.py   (exit 0 = clean)

A mock jawa/static_call answers RSW_BeastMechanicsProof the way the shipped C# does on a healthy game. Clean must
PASS; a hoarder carrying to the wrong place, a toggle that does not gate and a stale DLL with no such method must each
turn the component red.
The C# side is checked statically: the proof file is in the csproj compile list (EnableDefaultCompileItems is off,
so a file missing there compiles into nothing) and calls the shipped giver's own TryGiveJob.
"""
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
UTILS = os.path.join(ROOT, "src", "RimMandrake", "Utils")
for p in (HERE, UTILS, os.path.join(UTILS, "modcheck")):
    if p not in sys.path:
        sys.path.insert(0, p)

import runner                                                  # noqa: E402
import validation as V                                         # noqa: E402
from modcheck import Suite                                     # noqa: E402
from northstar_driver.session import FastSession               # noqa: E402
from northstar_driver.transport import MockGame, MockTransport  # noqa: E402

FAILS = []
BM = os.path.join(HERE, "Source", "BeastMechanics")


def check(name, cond, detail=""):
    print("%s  %s %s" % ("ok  " if cond else "FAIL", name, ("" if cond else detail)))
    if not cond:
        FAILS.append(name)


def make_ext(brk):
    def ext(game, tool, p):
        if tool != "jawa/static_call" or p.get("type") != V._PROOF_TYPE:
            return None
        m = p.get("method")
        if "stale" in brk:
            return {"success": False, "message": "no public static method %s" % m}
        if m == "ProofHoard":
            on = "RSW_HoardScrap|target=ComponentIndustrial|targetB=RSW_ScrapNest"
            if "hoard_wrong_nest" in brk:
                on = "RSW_HoardScrap|target=ComponentIndustrial|targetB=-"
            off = on if "hoard_ungated" in brk else "none"
            return {"success": True, "result": "hoarder=RSW_ScrapNestBird nest=RSW_ScrapNest scrap=ComponentIndustrial "
                                               "on=%s off=%s" % (on, off)}
        if m == "ProofBrineTank":
            if "tank_wrong_ticker" in brk:
                return {"success": True, "result": "ERROR RSW_TaozinBrineTank tickerType is Never, expected Rare"}
            off_jars = "1" if "tank_off_works" in brk else "0"
            pale = "False" if "tank_no_pale" in brk else "True"
            return {"success": True, "result": "accepted=True off_jars=%s off_brine=3 off_pale=False "
                                               "jars=2 brine=1 pale=%s alternate=0" % (off_jars, pale)}
        raise RuntimeError("mock: unknown method %s" % m)
    return ext


def run(brk=()):
    suite = Suite("SWBestiaryBeasts")
    suite.chain("scrap_hoarder_carries_to_its_nest")(V.scrap_hoarder_carries_to_its_nest)
    suite.chain("taozin_brine_tank_infuses_and_whitens")(V.taozin_brine_tank_infuses_and_whitens)
    game = MockGame()
    game.ext = make_ext(set(brk))
    s = FastSession(transport=MockTransport(game), strict=False)
    with s:
        res = runner.run_suite(suite, s, anchor=None, mod=None)
    return dict((c["name"], c["verdict"]) for ch in res["chains"] for c in ch["components"])


def main():
    proj = open(os.path.join(BM, "RimMandrakeBeastMechanicsRSW.csproj"), encoding="utf-8").read()
    check("RSW_BeastMechanicsProof.cs is in the csproj compile list",
          '<Compile Include="RSW_BeastMechanicsProof.cs" />' in proj)
    src = open(os.path.join(BM, "RSW_BeastMechanicsProof.cs"), encoding="utf-8").read()
    check("the proof calls the SHIPPED giver (subclass + TryGiveJob), not a copy",
          re.search(r"class HoardProbe : JobGiver_HoardScrap", src) and src.count("TryGiveJob(p)") == 1)
    check("the toggle is restored in a finally", "RSW_BeastMechanicsSettings.scrapHoardingEnabled = was;" in src)
    check("ProofBrineTank verifies tankDef.tickerType == TickerType.Rare before calling TickRare()",
          "tankDef.tickerType != TickerType.Rare" in src)
    tank_xml = open(os.path.join(HERE, "Defs", "TaozinBrineTank", "RSW_TaozinBrineTank.xml"), encoding="utf-8").read()
    check("RSW_TaozinBrineTank.xml sets <tickerType>Rare</tickerType>",
          "<tickerType>Rare</tickerType>" in tank_xml)

    HOARD = "a_rested_hoarder_takes_scrap_to_its_nest"
    TANK_OFF = "tank_switch_off_does_nothing"
    TANK_ON = "tank_fills_jars_and_whitens_grub"
    got = run()
    check("clean: PASS", got == {HOARD: "PASS", TANK_OFF: "PASS", TANK_ON: "PASS"}, got)
    for brk in ("hoard_wrong_nest", "hoard_ungated"):
        got = run((brk,))
        check("break %-18s reddens %s" % (brk, HOARD), got.get(HOARD) == "FAIL" and got.get(TANK_OFF) == "PASS", got)
    for brk in ("tank_wrong_ticker", "tank_off_works"):
        got = run((brk,))
        check("break %-18s reddens %s" % (brk, TANK_OFF), got.get(TANK_OFF) == "FAIL" and got.get(HOARD) == "PASS", got)
    got = run(("tank_no_pale",))
    check("break %-18s reddens %s" % ("tank_no_pale", TANK_ON), got.get(TANK_ON) == "FAIL" and got.get(HOARD) == "PASS", got)
    got = run(("stale",))
    check("break stale DLL (no method) reddens both proofs", got.get(HOARD) == "FAIL" and got.get(TANK_OFF) == "FAIL", got)

    if FAILS:
        print("\n%d SWBestiary selftest(s) FAILED" % len(FAILS))
        return 1
    print("\nall SWBestiary beast-mechanics selftests passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
