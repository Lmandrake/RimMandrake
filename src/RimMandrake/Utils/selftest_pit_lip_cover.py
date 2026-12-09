#!/usr/bin/env python3
# selftest-timeout: 900   (the FlowWorks SelfTest stage+build alone took 487 s from an ext4 clone, 2026-11-02)
"""PIT_LIP_OCCLUDER_FIX_GHOSTED_HALVES: the near-lip pit cover on br1f's s8 frame, offline.

1. The live proof's pure verdicts (FlowWorks/northstar/proof_pit_lip_cover.py): each passes a good frame record and fails
   a planted bad one (a piece over the ground muffalo, a piece outside its pawn's rect, a missing side piece, a covered
   occupant window), and answers UNMEASURED when the record cannot see (no pieces, the pawn absent).
2. The C# cases PitLip_* and PitSide_* of FlowWorks' SelfTest (selftest_flowworks_stock.py --only): the shipped decision math
   on s8's real pit (outside muffalo never covered, the west overhang is the in-pit muffalo under the side bank, the
   occupant window opens past half and stays shut at the clamp, the frame record is wired).
3. A harness crash inside the live proof (a bridge exception) exits 2, UNMEASURED, never a traceback's exit 1 (= FAIL).

    python3 selftest_pit_lip_cover.py [--no-dotnet]
"""
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
sys.path.insert(0, os.path.join(REPO, "src", "RimMandrake", "FlowWorks", "northstar"))
import proof_pit_lip_cover as P  # noqa: E402

GOOD = """frame 10 now 11 enabled 1 cutSetting 1 clamp 0 cutWidth 1
sunk Muffalo1 4 131 134 112.5 115.5 0
sunk Human2 4 134.9 136.1 112.55 114.05 1
piece Muffalo1 N 131 132 112.5 113 
piece Muffalo1 N 131 132 113 114
piece Muffalo1 S 131 132 114 114.82
piece Muffalo1 N 132 134 112.5 114
piece Human2 N 134.9 135 112.55 114
piece Human2 X 136 136.1 112.55 114
pawn Muffalo1 4 131 134 112.5 115.5
pawn Human2 4 134.9 136.1 112.55 114.05
pawn Muffalo3 0 136 139 112 115
"""


def check(ok, msg):
    if not ok:
        raise SystemExit("FAIL " + msg)
    print("ok   " + msg)


def pure():
    rep = P.parse_report(GOOD)
    check(len(rep["sunk"]) == 2 and len(rep["pawns"]) == 3 and len(rep["pieces"]) == 6, "the record parses (6 pieces)")
    check(rep["head"].get("clamp") == "0", "the header parses")
    st, det = P.v_no_ghost(rep, "Muffalo3")
    check(st == "PASS", "A1 good frame passes: %s" % det)
    bad = P.parse_report(GOOD.replace("piece Human2 X", "piece Human2 N"))
    check(P.v_no_ghost(bad, "Muffalo3")[0] == "FAIL", "can-fail A1: a drawn piece over the ground muffalo")
    check(P.v_no_ghost(rep, "Nobody9")[0] == "UNMEASURED", "A1 cannot see an absent pawn")
    blind = P.parse_report("\n".join(x for x in GOOD.splitlines() if not x.startswith("piece")))
    check(P.v_no_ghost(blind, "Muffalo3")[0] == "UNMEASURED", "A1 with no piece drawn is UNMEASURED, never PASS")
    st, det = P.v_cover_with_pit(rep, "Muffalo1", 131, 114)
    check(st == "PASS", "A2 good frame passes: %s" % det)
    check(P.v_cover_with_pit(P.parse_report(GOOD.replace("piece Muffalo1 S", "piece Muffalo1 N 131 132 113 113.5 \n#")), "Muffalo1", 131, 114)[0]
          == "FAIL", "can-fail A2: no side piece above the lip in the overhang column (the seam)")
    check(P.v_cover_with_pit(P.parse_report(GOOD.replace("piece Muffalo1 N 132 134", "piece Muffalo1 N 132 135.5")), "Muffalo1", 131, 114)[0]
          == "FAIL", "can-fail A2: a piece past its pawn's own rect")
    st, det = P.v_window(rep, "Human2", clamp_on=False)
    check(st == "PASS" and det["hiddenShare"] > 0.9, "A3 clamp off: window open and bare: %s" % det)
    check(P.v_window(rep, "Human2", clamp_on=True)[0] == "FAIL", "can-fail A3: a cut with the clamp on")
    covered = P.parse_report(GOOD + "piece Human2 N 135 136 112.55 114\n")
    check(P.v_window(covered, "Human2", clamp_on=False)[0] == "FAIL", "can-fail A3: a near piece inside the window")
    shut = P.parse_report(GOOD.replace("112.55 114.05 1", "112.55 114.05 0"))
    check(P.v_window(shut, "Human2", clamp_on=True)[0] == "PASS", "A3 clamp on: shut passes")
    check(P.v_window(shut, "Human2", clamp_on=False)[0] == "FAIL", "can-fail A3: clamp off with the window shut")
    # FAIL before UNMEASURED in A2: a piece outside its sunk pawn's rect is FAIL even if the muffalo doesn't overhang west_col
    bad_rect = P.parse_report(GOOD.replace("piece Muffalo1 N 132 134", "piece Muffalo1 N 132 135.5"))
    check(P.v_cover_with_pit(bad_rect, "Muffalo1", 120, 114)[0] == "FAIL",
          "can-fail A2: piece outside own rect stays FAIL even when muffalo does not overhang west_col")


def refused_clamp_toggle():
    """A refused pitSinkClampEnabled=False in A3 must read UNMEASURED (exit 2), never a false MOD FAIL (exit 1)."""
    import tempfile
    import types

    shut_rep = GOOD.replace("112.55 114.05 1", "112.55 114.05 0")

    class FakeBridge:
        def call(self, tool, **kw):
            if tool == "rimworld/get_ui_state":
                return {"programState": "Playing"}
            if tool == "jawa/mod_settings_field":
                if kw.get("action") == "get":
                    return {"success": True, "value": "True"}
                if kw.get("field") == "pitSinkClampEnabled" and kw.get("value") == "False":
                    return {"success": False, "error": "refused"}
                return {"success": True}
            if tool == "jawa/static_call":
                if kw.get("method") == "ProofResetRect":
                    return {"success": True, "result": "RESET cells=0 levels=0 rolled=0 left=0"}
                if kw.get("method") == "LastFrameCovers":
                    return {"success": True, "result": shut_rep}
            if tool == "jawa/flowworks_excavation_drive":
                return {"success": True, "depth": 4}
            if tool == "jawa/spawn_pawn":
                pid = {"Muffalo": "Muffalo1" if kw.get("x") == 120 else "Muffalo3", "Colonist": "Human2"}[kw["kindDef"]]
                return {"success": True, "pawns": [{"id": pid}]}
            return {"success": True}

    fake = types.ModuleType("validation_core")
    fake.Bridge = FakeBridge
    fake.prepare_site = lambda *a, **k: True
    real = sys.modules.get("validation_core")
    sys.modules["validation_core"] = fake
    real_sleep = P.time.sleep
    P.time.sleep = lambda _s: None
    try:
        with tempfile.TemporaryDirectory() as d:
            rc = P.run(["--clause", "A3", "--origin", "120,180", "--no-shots", "--out-dir", d])
    finally:
        P.time.sleep = real_sleep
        if real is not None:
            sys.modules["validation_core"] = real
        else:
            sys.modules.pop("validation_core", None)
    check(rc == 2, "A3 refused pitSinkClampEnabled=False exits 2 (UNMEASURED), not 1 (FAIL): got %s" % rc)


def harness_crash():
    """A bridge exception mid-proof reads UNMEASURED (exit 2), never a traceback's exit 1 (= a mod FAIL)."""
    import tempfile
    import types

    class Boom(RuntimeError):
        pass

    class FakeBridge:
        def call(self, tool, **kw):
            if tool == "rimworld/get_ui_state":
                return {"programState": "Playing"}
            raise Boom("refusing %s: an earlier mutating call has an UNKNOWN outcome" % tool)

    fake = types.ModuleType("validation_core")
    fake.Bridge = FakeBridge
    real = sys.modules.get("validation_core")
    sys.modules["validation_core"] = fake
    try:
        with tempfile.TemporaryDirectory() as d:
            rc = P.run(["--clause", "A1", "--no-shots", "--out-dir", d])
    finally:
        if real is not None:
            sys.modules["validation_core"] = real
        else:
            sys.modules.pop("validation_core", None)
    check(rc == 2, "a harness crash exits 2 (UNMEASURED), not 1: got %s" % rc)


def main(argv):
    pure()
    harness_crash()
    refused_clamp_toggle()
    if "--no-dotnet" in argv:
        return 0
    r = subprocess.run([sys.executable, os.path.join(HERE, "selftest_flowworks_stock.py"), "--only", "PitLip*,PitSide*"])
    return r.returncode


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
