"""The drawbridge functional script runs every path offline (drawbridge_proof.py --mock, FakeBridge): all fourteen rows (the eleven R13 rows
plus WINCH_DESPAWN_CRASHES, ONE_DRAG_PACKAGE and ONE_DRAG_FOUR_WIDE) are written, every mock verdict is PASS, and no mock row claims a live verdict. Can-fail, one per row: a FakeBridge fault that
breaks the ruled behaviour turns that row's mock verdict FAIL. The MOD/SITE/HARNESS split (PROOF_VERDICTS_REPAIR_SAME_BUG_
EVERY_ROUND): the owed C# proof class missing, a clock that never moved, a site that is not the scene and raiders that
never came near each read UNMEASURED with the right class, never a mod FAIL. Proves the SCRIPT, never the game.

    python3 src/RimMandrake/FlowWorks/northstar/selftest_drawbridge_proof.py
"""
import io
import json
import os
import sys
import tempfile
from contextlib import redirect_stdout

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import drawbridge_proof as DP  # noqa: E402

# fault -> (row it must break, the mock verdict it must give, the class it must carry)
CAN_FAIL = {
    "tip_all_fall": ("RAISE_TIPS_RIDERS", "FAIL", "MOD"),
    "no_repath": ("RAISE_PATH", "FAIL", "MOD"),
    "underpass_tipped": ("RAISE_SPARES_UNDERPASS", "FAIL", "MOD"),
    "lower_from_far": ("LOWER_ONLY_FROM_WINCH", "FAIL", "MOD"),
    "two_leaf_allowed": ("LONG_SPAN_NOT_A_DRAWBRIDGE", "FAIL", "MOD"),
    "trapped_locks": ("HOSTILE_LOCKS", "FAIL", "MOD"),
    "power_ignored": ("STEEL_UNPOWERED_FREEZES", "FAIL", "MOD"),
    "no_crash": ("WINCH_LOST_CRASHES", "FAIL", "MOD"),
    "despawn_stale": ("WINCH_DESPAWN_CRASHES", "FAIL", "MOD"),
    "raid_loop": ("RAID_UP", "FAIL", "MOD"),
    "dup_plank": ("RAID_PLANK", "FAIL", "MOD"),
    "replay_tip": ("SAVE_MIDRAISE", "FAIL", "MOD"),
    "drag_unlinked": ("ONE_DRAG_PACKAGE", "FAIL", "MOD"),
    "four_refused": ("ONE_DRAG_FOUR_WIDE", "FAIL", "MOD"),
    "wide_flat": ("ONE_DRAG_FOUR_WIDE", "FAIL", "MOD"),
    "rebuild_unlinked": ("ONE_DRAG_PACKAGE", "FAIL", "MOD"),
    "no_free": ("RAISE_TIPS_RIDERS", "UNMEASURED", "SITE"),
    "far_reaches_winch": ("LOWER_ONLY_FROM_WINCH", "UNMEASURED", "SITE"),
    "far_raiders": ("RAID_UP", "UNMEASURED", "SITE"),
}
TICKLESS = {"LONG_SPAN_NOT_A_DRAWBRIDGE"}   # LOWER_ONLY_FROM_WINCH ticks since 2026-10-22 (1.6 pathfinder settle)


def run(d, name, *argv):
    out = os.path.join(d, name + ".json")
    buf = io.StringIO()
    with redirect_stdout(buf):
        rc = DP.main(["--mock", out] + list(argv))
    rows = json.load(open(out, encoding="utf-8"))["rows"]
    return rc, {r["id"]: r for r in rows}, buf.getvalue()


def main():
    fails = []
    with tempfile.TemporaryDirectory() as d:
        rc, rows, txt = run(d, "clean")
        if rc != 0:
            fails.append("clean mock exit %s: %s" % (rc, txt.strip().splitlines()[-1]))
        if list(rows) != DP.ROW_IDS:
            fails.append("rows %s, want the fourteen rows in order %s" % (list(rows), DP.ROW_IDS))
        for rid, r in rows.items():
            if r["status"] != "SKIP":
                fails.append("%s: a mock row claimed a live verdict (%s)" % (rid, r["status"]))
            if r["detail"].get("mock") != "PASS":
                fails.append("%s: clean mock verdict %s" % (rid, r["detail"].get("mock")))
        for fault, (rid, want, cls) in sorted(CAN_FAIL.items()):
            _, got, _ = run(d, fault, "--only", rid, "--mock-faults", fault)
            r = got.get(rid) or {}
            if r.get("detail", {}).get("mock") != want or r.get("class") != cls:
                fails.append("can-fail %s: %s reads %s/%s, want %s/%s" % (fault, rid, r.get("detail", {}).get("mock"),
                                                                          r.get("class"), want, cls))
        # RM_DrawbridgeProofs not in the loaded FlowWorks (an old deploy): every row UNMEASURED/HARNESS, none FAIL, exit 2
        rc, got, _ = run(d, "no_proofs", "--mock-faults", "no_proofs")
        if rc != 2 or list(got) != DP.ROW_IDS or any((r["detail"].get("mock"), r["class"]) != ("UNMEASURED", "HARNESS")
                                                       for r in got.values()):
            fails.append("owed proof class: rc=%s rows=%s" % (rc, {k: (v["detail"].get("mock"), v["class"]) for k, v in got.items()}))
        # a clock that never moved: every row that waits on it is UNMEASURED/HARNESS; the tickless ones still PASS
        _, got, _ = run(d, "noclock", "--mock-faults", "noclock")
        for rid, r in got.items():
            want = ("PASS", "MOD") if rid in TICKLESS else ("UNMEASURED", "HARNESS")
            if (r["detail"].get("mock"), r["class"]) != want:
                fails.append("clock never moved: %s reads %s/%s, want %s/%s" % ((rid, r["detail"].get("mock"), r["class"]) + want))
        if any(r["detail"].get("mock") == "FAIL" for r in got.values()):
            fails.append("clock never moved: a row scored a mod FAIL")
        # Leave the readout and work giver alone. Only the drive ignores the power cut.
        original_bridge = DP.FakeBridge
        class DriveIgnoresPowerCut(original_bridge):
            def _step(self, leaf, ticks):
                if leaf["winch"] and not leaf["powered"]:
                    leaf["hands"] = True
                super()._step(leaf, ticks)

        DP.FakeBridge = DriveIgnoresPowerCut
        try:
            _, got, _ = run(d, "unpowered_drive", "--only", "STEEL_UNPOWERED_FREEZES")
        finally:
            DP.FakeBridge = original_bridge
        result = got["STEEL_UNPOWERED_FREEZES"]
        if (result["detail"].get("mock"), result["class"]) != ("FAIL", "MOD"):
            fails.append("the unpowered drive moved without changing its readout or worker offer")
        # HARNESS_REPAIR_CAUSE_825B3A99: while raid tests are paused, jawa/lord_assault_spawn raises RaidPausedError.
        # HOSTILE_LOCKS and RAID_UP record NOT_RUN with the pause word and leave no stray hostiles or mutated speed,
        # while all twelve non-raid rows still run and PASS (instead of crashing at HOSTILE_LOCKS and leaving 9 rows absent).
        raid_rows = {"HOSTILE_LOCKS", "RAID_UP"}
        rimflow_dir = os.path.abspath(os.path.join(HERE, "..", "..", "rimflow"))
        utils_dir = os.path.abspath(os.path.join(HERE, "..", "..", "Utils"))
        for p_ in (rimflow_dir, utils_dir):
            if p_ not in sys.path:
                sys.path.insert(0, p_)
        import raid_pause as RP  # noqa: E402
        from modcheck import suite as SU  # noqa: E402
        if getattr(DP, "RAID_PAUSED", None) != RP.WORD or getattr(DP, "RAID_PAUSED", None) != SU.RAID_PAUSED:
            fails.append("DP.RAID_PAUSED %r != raid_pause.WORD %r / suite.RAID_PAUSED %r"
                         % (getattr(DP, "RAID_PAUSED", None), RP.WORD, SU.RAID_PAUSED))
        if "raid_paused" not in DP.FakeBridge.FAULTS:
            fails.append("FakeBridge.FAULTS missing raid_paused")
        else:
            last_fb = []
            orig_fb_rp = DP.FakeBridge

            class _InspectRaidPaused(orig_fb_rp):
                def __init__(self, faults=()):
                    super().__init__(faults)
                    last_fb.append(self)

            DP.FakeBridge = _InspectRaidPaused
            try:
                rc_rp, got_rp, txt_rp = run(d, "raid_paused", "--mock-faults", "raid_paused")
            except Exception as ex:
                fails.append("raid_paused crashed drawbridge_proof instead of continuing: %s" % ex)
                rc_rp, got_rp, txt_rp = -1, {}, ""
            finally:
                DP.FakeBridge = orig_fb_rp
            if rc_rp != 0:
                fails.append("raid_paused exit %s, want 0: %s" % (rc_rp, txt_rp.strip().splitlines()[-1:] if txt_rp else ""))
            if list(got_rp) != DP.ROW_IDS:
                fails.append("raid_paused rows %s, want all 14 rows %s" % (list(got_rp), DP.ROW_IDS))
            for rid, r in got_rp.items():
                if rid in raid_rows:
                    if r.get("detail", {}).get("mock") != "NOT_RUN" or RP.WORD not in str(r.get("detail", {}).get("why") or ""):
                        fails.append("raid_paused %s: got %r, want NOT_RUN with pause word" % (rid, r))
                elif r.get("detail", {}).get("mock") != "PASS":
                    fails.append("raid_paused non-raid %s: got %s, want PASS" % (rid, r.get("detail", {}).get("mock")))
            # After HOSTILE_LOCKS alone aborts on RaidPausedError, raiseSpeed is restored and its spawned hostile is gone.
            last_fb.clear()
            DP.FakeBridge = _InspectRaidPaused
            try:
                rc_hl, got_hl, _ = run(d, "raid_paused_hl", "--only", "HOSTILE_LOCKS", "--mock-faults", "raid_paused")
            finally:
                DP.FakeBridge = orig_fb_rp
            if rc_hl != 0 or (got_hl.get("HOSTILE_LOCKS") or {}).get("detail", {}).get("mock") != "NOT_RUN":
                fails.append("raid_paused HOSTILE_LOCKS alone: rc=%s row=%r" % (rc_hl, got_hl.get("HOSTILE_LOCKS")))
            if last_fb and last_fb[-1].speed != 1.0:
                fails.append("raid_paused left raiseSpeed=%r after HOSTILE_LOCKS, want 1.0" % (last_fb[-1].speed,))
            if last_fb and last_fb[-1]._free_hostiles() != 0:
                fails.append("raid_paused leaked %d live hostile(s) after HOSTILE_LOCKS abort" % last_fb[-1]._free_hostiles())
        # Pre-check guard: hostile_locks and raid_up check raid pause BEFORE staging/destroying anything on the map.
        for rid in ("HOSTILE_LOCKS", "RAID_UP"):
            calls = []
            fake_ctx = {
                "check_raid_pause": lambda: (_ for _ in ()).throw(RuntimeError(RP.WORD + ". Refused: jawa/lord_assault_spawn")),
                "setting": lambda *a, **k: calls.append(("setting", a)),
                "dig": lambda *a, **k: calls.append(("dig", a)),
                "B": type("_B", (), {"call": lambda self, tool, **k: calls.append((tool, k))})(),
                "P": lambda x, z: (x, z),
                "xz": lambda c: "%d,%d" % c,
                "row": lambda *a, **k: calls.append(("row", a)),
                "dproof": lambda *a, **k: calls.append(("dproof", a)),
                "ticks": lambda *a, **k: calls.append(("ticks", a)),
                "spawn": lambda *a, **k: calls.append(("spawn", a)),
                "a": type("_A", (), {"mock": False})(),
            }
            try:
                DP.SCENES[rid](fake_ctx)
                fails.append("%s did not call check_raid_pause before staging" % rid)
            except RuntimeError as ex:
                if RP.WORD not in str(ex) or calls:
                    fails.append("%s called bridge/staging before check_raid_pause: err=%r calls=%r" % (rid, ex, calls))
            except Exception as ex:
                fails.append("%s failed before check_raid_pause (%s); calls=%r" % (rid, ex, calls))
        # Negative control (stays green): a non-raid exception in a scene still propagates, never swallowed as NOT_RUN.
        orig_fb_boom = DP.FakeBridge

        class _NonRaidBoom(orig_fb_boom):
            def call(self, tool, **kw):
                if tool == "jawa/lord_assault_spawn":
                    raise RuntimeError("boom: unrelated transport error")
                return super().call(tool, **kw)

        DP.FakeBridge = _NonRaidBoom
        try:
            try:
                run(d, "non_raid_boom", "--only", "HOSTILE_LOCKS")
                fails.append("non-raid RuntimeError was swallowed instead of propagating")
            except RuntimeError as ex:
                if "unrelated transport error" not in str(ex):
                    fails.append("unexpected RuntimeError: %s" % ex)
        finally:
            DP.FakeBridge = orig_fb_boom
    # validation.py's drawbridges chain names exactly these rows and every DrawbridgeChecks.cs case, and reads this driver
    import re
    fw = os.path.dirname(HERE)
    for p_ in (os.path.join(os.path.dirname(fw), "Utils"), fw):
        if p_ not in sys.path:
            sys.path.insert(0, p_)
    import validation as VAL  # noqa: E402
    if [r[0] for r in VAL.DRAWBRIDGE_LIVE] != DP.ROW_IDS:
        fails.append("validation.DRAWBRIDGE_LIVE ids %s != drawbridge_proof.ROW_IDS" % [r[0] for r in VAL.DRAWBRIDGE_LIVE])
    cs = open(os.path.join(fw, "Source", "SelfTest", "DrawbridgeChecks.cs"), encoding="utf-8").read()
    cases = re.findall(r'Case\("(Drawbridge_\w+)"', cs)
    if not cases or sorted(cases) != sorted(VAL.DRAWBRIDGE_CASES):
        fails.append("validation.DRAWBRIDGE_CASES drifted from DrawbridgeChecks.cs: missing %s, extra %s"
                     % (sorted(set(cases) - set(VAL.DRAWBRIDGE_CASES)), sorted(set(VAL.DRAWBRIDGE_CASES) - set(cases))))
    # the C# proof class has every method the rows call, each answering the word its contract names (can-fail: a method
    # missing or renamed, or a reply word drifted from OWED_PROOFS, is caught here instead of as HARNESS on a live run)
    prf = open(os.path.join(fw, "Source", "Pits", "Drawbridge", "RM_DrawbridgeProofs.cs"), encoding="utf-8").read()
    if "public static class RM_DrawbridgeProofs" not in prf or "namespace RimMandrake.FlowWorks.Pits" not in prf:
        fails.append("RM_DrawbridgeProofs is not public static in RimMandrake.FlowWorks.Pits (DPROOF %s)" % DP.DPROOF)
    for m_, contract in sorted(DP.OWED_PROOFS.items()):
        if "public static string %s(string arg)" % m_ not in prf:
            fails.append("RM_DrawbridgeProofs.%s(string) missing" % m_)
        word = re.search(r"'([A-Z]+) ", contract)
        if word and '"%s ' % word.group(1) not in prf:
            fails.append("RM_DrawbridgeProofs.%s never answers %s" % (m_, word.group(1)))
    if '"LEAF none"' not in prf:
        fails.append("ProofLeaf off a leaf must answer 'LEAF none' (the preflight probe asks an off-map square)")
    if "drawbridge_result_*.json" not in VAL.DRIVER_RESULTS:
        fails.append("validation.DRIVER_RESULTS does not read drawbridge_result_*.json")
    # RAID_UP's plot sweep never vanishes the map's last colonists (testq J20261026T153314Z-bbef21: the sapper variant's sweep took
    # the assault island's two, colony_loss stopped the driver, the canary read no live colonist). Origin plot corner (136,138).
    o = (136, 138)
    pawns = {"Isl1": {"x": 168, "z": 210, "kind": "Colonist"}, "Isl2": {"x": 169, "z": 210, "kind": "Colonist"},
             "Old": {"x": 150, "z": 150, "kind": "Colonist"}, "Dead": {"x": 150, "z": 151, "dead": True},
             "Far": {"x": 20, "z": 20, "kind": "Colonist"}, "Edge": {"x": 134, "z": 136}, "Out": {"x": 186, "z": 230}}
    gone, kept = DP.plot_vanish_ids(pawns, o, ["Isl1", "Isl2", None])
    if sorted(gone) != ["Edge", "Old"] or sorted(kept) != ["Isl1", "Isl2"]:
        fails.append("plot sweep: gone %s kept %s, want gone [Edge, Old] kept [Isl1, Isl2]" % (sorted(gone), sorted(kept)))
    only_island = {k: v for k, v in pawns.items() if k in ("Isl1", "Isl2")}
    old_gone, _ = DP.plot_vanish_ids(only_island, o)            # can-fail: the pre-fix sweep (no keep) empties the colony
    new_gone, _ = DP.plot_vanish_ids(only_island, o, ["Isl1", "Isl2"])
    if sorted(old_gone) != ["Isl1", "Isl2"] or new_gone:
        fails.append("plot sweep can-fail: without keep %s (want both island colonists), with keep %s (want none)"
                     % (sorted(old_gone), new_gone))
    src = open(os.path.join(HERE, "drawbridge_proof.py"), encoding="utf-8").read()
    if ('plot_vanish_ids(ctx["pawns"](), o, ctx.get("raid_island_colonists")' not in src
            or 'ctx["raid_island_colonists"] = [i for i in inside if i]' not in src):
        fails.append("_raid_variant no longer hands its island colonists to the next variant's plot sweep")
    if "site_calm_restore" not in src:
        fails.append("main() calls site_calm without restoring it via site_calm_restore in finally")
    if 'kv.get("leaves") in ("0", None)' in src:
        fails.append("LONG_SPAN_NOT_A_DRAWBRIDGE treats missing leaves (None) as PASS")
    # _save_midraise must not crash with TypeError if k1 lacks progress (V.require records HARNESS and continues)
    orig_fb = DP.FakeBridge
    class _EmptyK1(orig_fb):
        def __init__(self, faults=()):
            orig_fb.__init__(self, faults)
            self._leaf_reads = 0
        def dproof(self, m, arg):
            if m == "ProofLeaf" and arg != "-1,-1":
                self._leaf_reads += 1
                if self._leaf_reads == 1:
                    return "LEAF none"
            return orig_fb.dproof(self, m, arg)
    DP.FakeBridge = _EmptyK1
    try:
        with tempfile.TemporaryDirectory() as d2:
            rc_sm, got_sm, _ = run(d2, "sm_empty_k1", "--only", "SAVE_MIDRAISE")
            r_sm = got_sm.get("SAVE_MIDRAISE") or {}
            if r_sm.get("detail", {}).get("mock") != "UNMEASURED" or r_sm.get("class") != "HARNESS":
                fails.append("SAVE_MIDRAISE empty k1: got %s/%s, want UNMEASURED/HARNESS"
                             % (r_sm.get("detail", {}).get("mock"), r_sm.get("class")))
    except TypeError as ex:
        fails.append("SAVE_MIDRAISE crashed with TypeError when k1 had no progress: %s" % ex)
    finally:
        DP.FakeBridge = orig_fb
    for f in fails:
        print("FAIL " + f)
    print("drawbridge proof mock: %d rows, %d can-fail faults, %s" % (len(DP.ROW_IDS), len(CAN_FAIL), "ok" if not fails else "FAIL"))
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
