#!/usr/bin/env python3
"""Live scene (kind A): a colonist walking through river water, shoved by the current, walks on to where it was going.

RIMMANDRAKE_RESUME_SWEPT_PAWN_STUCK_MID_RIVER (umbrella RIMMANDRAKE_FINISH_FLOWWORKS_RIVERS_PLACERS_EIGHT_OLD_TICKETS). Before
the fix the shove (RM_MapComponent_RiverCurrent.Move) stopped the pawn's path and kept its job, so the goto never arrived: live
2026-11-12, a colonist ordered west went 58 cells south and stood frozen until drafted. The fix: after each shove, a pawn that
was walking re-paths to the same destination (RM_RiverMath.RepathAfterShove). Offline: SelfTest/RiverSweptRepathChecks.cs.

Contract.
- claim: a drafted colonist given a move order out of an edge-lane river cell, shoved once by the current while it walks, is
  still walking to the same square after the shove, and stands on that square within WAIT ticks of ordinary play.
- entry point: RM_RiverWorksProof.ProofSweptWalker "stage" (spawns the colonist on an edge-lane cell with river downstream,
  gives the ordered Goto the player's click gives, applies ONE shove through the mod's own StepOne), then the game's own ticks.
- valid opportunity: the order was taken, the colonist was walking before the shove and the shove moved it a square.
- success: movingAfter=True and destAfter == target at once; at the end the colonist stands on the target (the current may
  shove it again on the way: that is the mod at work, not a spoiler).
- forbidden effects: an exception from the probe; the colonist standing in the water with no walk while its Goto is unfinished.
- end: the throwaway colonist is destroyed ("clean") in finally.

Usage (Windows python, a river map current: the river test site, extension_proof.py --site river loads it):
  python.exe src/RimMandrake/FlowWorks/northstar/live_swept_pawn_repaths.py <out.json>
Exit 0 PASS, 1 FAIL, 2 UNMEASURED (could not look; the reason is in the row).
"""
import argparse
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, ".."))

PROOF = "RimMandrake.FlowWorks.Rivers.RM_RiverWorksProof"
WAIT = 2500       # ticks: a 12-cell walk through shallow water is a few hundred ticks; ten times that is a hang guard
CHUNK = 250


def _kv(line):
    return dict(p.split("=", 1) for p in str(line).split() if "=" in p)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("out")
    a = ap.parse_args(argv)
    import proof_hose as PH    # noqa: E402  (bridge-side import on a live run only)
    B = PH.PB()
    rows = []
    res = {"script": "live_swept_pawn_repaths.py", "started": time.strftime("%Y-%m-%dT%H:%M:%S"), "rows": rows}

    def save():
        with open(a.out, "w", encoding="utf-8") as f:
            json.dump(res, f, indent=1, default=str)

    def row(rid, st, det):
        rows.append({"id": rid, "status": st, "detail": det})
        print("%-34s %-10s %s" % (rid, st, json.dumps(det, default=str)[:500]), flush=True)
        save()

    def probe(arg):
        r = B.call("jawa/static_call", type=PROOF, method="ProofSweptWalker", args=arg) or {}
        return str(r.get("result", "")) if r.get("success") is not False else "UNMEASURED static_call refused: %r" % (r,)

    import validation_core as V    # noqa: E402
    if not V._wait_playing(B, leave_s=0)[0]:
        row("SW_site", "UNMEASURED", {"why": "no game reached Playing"})
        return 2
    probe("clean")
    try:
        st = probe("stage")
        kv = _kv(st)
        if not st.startswith("SWEPTWALK") or "target" not in kv:
            row("SW_site", "UNMEASURED", {"why": "the probe staged nothing", "probe": st})
            return 2
        if kv.get("took") != "True" or kv.get("movingBefore") != "True" or kv.get("carried") != "True" \
                or kv.get("shoved") == kv.get("start"):
            row("SW_site", "UNMEASURED", {"why": "no valid opportunity: the order was not taken, the colonist was not walking,"
                                                 " or the shove did not move it", "probe": kv})
            return 2
        ok_now = kv.get("movingAfter") == "True" and kv.get("destAfter") == kv.get("target") and kv.get("job") == "Goto"
        row("SW_walks_on_after_shove", "PASS" if ok_now else "FAIL",
            {"probe": kv, "why": "after the shove the colonist still walks to its target" if ok_now
             else "after the shove the colonist has no walk to its target (the frozen-goto fault)"})
        waited, last = 0, {}
        while waited < WAIT:
            B.call("rimworld/step_game_ticks", ticks=CHUNK, pauseFirst=True, timeoutMs=120000)
            waited += CHUNK
            last = _kv(probe("read"))
            if last.get("at") == kv["target"]:
                break
        arrived = last.get("at") == kv["target"]
        frozen = (not arrived and last.get("moving") == "False" and last.get("job") == "Goto")
        row("SW_reaches_its_target", "PASS" if arrived else "FAIL",
            {"after_ticks": waited, "read": last, "target": kv["target"],
             "why": "the colonist stands on its target" if arrived else
             ("it stands still in its unfinished Goto (frozen)" if frozen else "it did not reach its target in %d ticks" % WAIT)})
        return 0 if ok_now and arrived else 1
    finally:
        res["clean"] = probe("clean")
        save()


if __name__ == "__main__":
    sys.exit(main())
