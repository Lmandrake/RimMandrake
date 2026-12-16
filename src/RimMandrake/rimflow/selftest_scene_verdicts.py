#!/usr/bin/env python3
"""selftest_scene_verdicts: the promises of design/specs/2026-11-23-scene-verdicts/boundary.md, one test per promise, each
named as the promise is. The ledger is mutated in place on every run: each planted fault must turn at least one test red.
No game; every file is in a temp root.

    python3 selftest_scene_verdicts.py            every test, then the planted faults
    python3 selftest_scene_verdicts.py <name>...  only the named tests (dashes or underscores), no plants"""
import json
import os
import shutil
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import live_kinds as LK  # noqa: E402
import scene_verdicts as SV  # noqa: E402

TMP = tempfile.mkdtemp(prefix="scene_verdicts_")
MOD = "WMod"
EV = "the target's own choice of path; tried: a calm profile and one cast member; a path choice still draws"
B = {"kind": "live", "stage": "6", "test_kind": "B", "tag_evidence": EV, "budget": 3}
A = {"kind": "live", "stage": "6"}
N = [0]


def run(outcome, **kw):
    N[0] += 1
    line = {"rec": "run", "run": "r%d" % N[0], "scene": "c1", "claim": "plan1", "build": "b1", "outcome": outcome,
            "receipt": "h%d" % N[0], "overlay": "none", "tainted": False, "arm": SV.REFERENCE, "build_kind": "RELEASE",
            "map_kind": "settlement", "at": "2026-11-24T00:00:00Z"}
    if outcome == LK.ENVIRONMENT:
        line["spoiled_by"] = "a wild boar walked onto the station: trace row 40, tap animal_enter"
    line.update(kw)
    return line


def cls(r, outcome, how="classed", **kw):
    return dict({"rec": "class", "run": r["run"], "outcome": outcome, "how": how, "by": "BENCH",
                 "why": "the trace shows the door opened by the raider, not the mod"}, **kw)


def v(spec, *lines, **kw):
    return SV.summary(spec, list(lines), "c1", **kw)


def root():
    N[0] += 1
    r = os.path.join(TMP, "root%d" % N[0])
    os.makedirs(r)
    return r


# ---- the promises ----------------------------------------------------------------------------------------------------

def t_kind_a_one_success_passes():
    s = v(A, run(LK.SUCCESS))
    return s["state"] == SV.READ and s["verdict"] == "PASS" and s["counted"] == 1, s


def t_kind_a_one_mod_failure_fails():
    s, two = v(A, run(LK.MOD_FAILURE)), v(A, run(LK.MOD_FAILURE), run(LK.SUCCESS))
    seen = v(A, run(LK.SUCCESS, forbidden=["a pawn was deleted"]), run(LK.SUCCESS))   # a forbidden effect is a MOD FAILURE
    return s["verdict"] == two["verdict"] == seen["verdict"] == "FAIL", (s, two, seen)


def t_kind_b_one_success_passes():
    s = v(B, run(LK.ENVIRONMENT), run(LK.SUCCESS))
    return s["verdict"] == "PASS" and s["counted"] == 2, s


def t_kind_b_mod_failure_blocks_the_pass():
    s = v(B, run(LK.SUCCESS), run(LK.MOD_FAILURE), run(LK.SUCCESS))
    return s["verdict"] == "FAIL", s


def t_kind_b_unresolved_blocks_the_pass():
    s = v(B, run(LK.UNRESOLVED), run(LK.SUCCESS))
    return s["verdict"] == "HELD" and any("UNRESOLVED" in w for w in s["why"]), s


def t_spent_budget_is_inconclusive():
    s = v(B, *[run(LK.ENVIRONMENT) for _ in range(3)])
    left = v(B, run(LK.ENVIRONMENT), run(LK.APPARATUS), run(LK.NO_LOOK))  # our faults spend no trial
    return s["verdict"] == "INCONCLUSIVE" and left["verdict"] == "NO VALID RUN", (s, left)


def t_x_of_y_short_is_held_for_the_conductor():
    xy = dict(B, x_of_y=[2, 3], budget=3)
    short = v(xy, run(LK.SUCCESS), run(LK.RANDOM_MISS), run(LK.RANDOM_MISS))
    enough = v(xy, run(LK.SUCCESS), run(LK.RANDOM_MISS), run(LK.SUCCESS))
    return (short["verdict"] == "SHORT" and short["short"]["got"] == 1 and enough["verdict"] == "PASS"), (short, enough)


def t_unresolved_holds_until_classed():
    r = root()
    u, g = run(LK.UNRESOLVED), run(LK.SUCCESS)
    SV.add_run(r, MOD, u)
    SV.add_run(r, MOD, g)
    held = SV.read_summary(r, MOD, B, "c1")
    try:
        SV.add_class(r, MOD, u["run"], LK.ENVIRONMENT, "too short", "BENCH")
        short_why = False
    except SV.Refused:
        short_why = True
    SV.add_class(r, MOD, u["run"], LK.ENVIRONMENT, "the trace shows a wild boar on the station at tick 40", "BENCH",
                 spoiled_by="a wild boar: trace row 40")
    after = SV.read_summary(r, MOD, B, "c1")
    return held["verdict"] == "HELD" and short_why and after["verdict"] == "PASS", (held, after)


def t_reclassification_keeps_the_history():
    r = root()
    u = run(LK.UNRESOLVED)
    SV.add_run(r, MOD, u)
    SV.add_class(r, MOD, u["run"], LK.MOD_FAILURE, "the trace shows the mod's patch threw at tick 12", "BENCH")
    lines, _ = SV.read(r, MOD)
    first = dict(lines[0])
    first.pop("at")
    want = dict(u)
    want.pop("at")
    h = SV.history(lines)[u["run"]]
    return (len(lines) == 2 and first == want and [o["outcome"] for o in h["outcomes"]] == [LK.UNRESOLVED, LK.MOD_FAILURE]
            and h["now"] == LK.MOD_FAILURE), (lines, h)


def t_a_replay_is_not_a_sample():
    first = run(LK.ENVIRONMENT)
    s = v(B, first, run(LK.SUCCESS, replay_of=first["run"]))
    same = v(B, first, run(LK.SUCCESS, receipt=first["receipt"]))
    g = run(LK.SUCCESS)
    moved = v(A, g, run(LK.SUCCESS, claim="plan2", receipt=g["receipt"]), claim="plan2")   # a new claim, an old receipt
    other = run(LK.SUCCESS, scene="c2", claim="plan9")
    scene = v(A, other, run(LK.SUCCESS, receipt=other["receipt"]))      # another scene's receipt, filed again under c1
    return (s["verdict"] == "NO VALID RUN" and s["counted"] == 1 and "REPLAY" in s["runs"][1]["reads"]
            and same["verdict"] == "NO VALID RUN" and moved["state"] == scene["state"] == SV.ZERO), (s, same, moved, scene)


def t_a_cluster_counts_as_one():
    xy = dict(B, x_of_y=[2, 2], budget=2)
    s = v(xy, run(LK.SUCCESS, cluster="k1"), run(LK.SUCCESS, cluster="k1"))
    two = v(xy, run(LK.SUCCESS, cluster="k1"), run(LK.SUCCESS, cluster="k2"))
    bad = v(B, run(LK.SUCCESS, cluster="k3"), run(LK.MOD_FAILURE, cluster="k3"))
    seen = v(A, run(LK.SUCCESS, cluster="k4"), run(LK.SUCCESS, cluster="k4", forbidden=["a pawn was deleted"]))
    unproven = v(B, run(LK.SUCCESS, cluster="k5"), run(LK.ENVIRONMENT, cluster="k5", spoiled_by=None))
    return (s["counted"] == 1 and s["verdict"] != "PASS" and two["verdict"] == "PASS" and bad["verdict"] == "FAIL"
            and seen["verdict"] == "FAIL" and unproven["verdict"] == "HELD"), (s, two, bad, seen, unproven)


def t_a_stamped_run_reads_tuned():
    s = v(A, run(LK.SUCCESS, overlay="tune:FlowRate=3"))
    return s["state"] == SV.ZERO and s["verdict"] is None and s["runs"][0]["reads"].startswith("TUNED"), s


def t_the_taint_mark_counts_for_nothing():
    s = v(A, run(LK.SUCCESS, overlay="none", tainted=True))
    unknown = v(A, run(LK.SUCCESS, overlay="none", tainted=None))
    return (s["state"] == SV.ZERO and s["runs"][0]["reads"].startswith("TUNED") and unknown["state"] == SV.ZERO), (
        s, unknown)


def t_a_planted_run_counts_for_nothing():
    red = v(A, run(LK.SUCCESS, stamps=["PLANTED light_limit_5"]))      # a red run of scene.py both-ways, every other mark clean
    explored = v(A, run(LK.SUCCESS, stamps=["EXPLORED"]))
    tuned = v(A, run(LK.SUCCESS, stamps=["TUNED"]))
    clean = v(A, run(LK.SUCCESS, stamps=[]))
    return (red["state"] == SV.ZERO and red["runs"][0]["reads"].startswith("NOT COUNTED: a red run") and explored["state"] == SV.ZERO
            and tuned["state"] == SV.ZERO and tuned["runs"][0]["reads"].startswith("TUNED")
            and clean["verdict"] == "PASS"), (red, explored, tuned, clean)


def t_an_uncompared_arm_counts_for_nothing():
    s = v(A, run(LK.SUCCESS, arm="STEP", compared=False))
    done = v(A, run(LK.SUCCESS, arm="STEP", compared=True))
    return s["state"] == SV.ZERO and "not compared" in s["runs"][0]["reads"] and done["verdict"] == "PASS", (s, done)


def t_a_proof_build_or_a_map_the_bar_refuses_counts_for_nothing():
    proof = v(A, run(LK.SUCCESS, build_kind="PROOF"))
    pocket = v(A, run(LK.SUCCESS, map_kind="pocket"))
    allowed = v(dict(A, map_kinds=["pocket"]), run(LK.SUCCESS, map_kind="pocket"))
    no_map = v(dict(A, map_kinds=[]), run(LK.SUCCESS))     # an empty list accepts no map; only an absent one defaults
    return (proof["state"] == pocket["state"] == no_map["state"] == SV.ZERO and allowed["verdict"] == "PASS"), (
        proof, pocket, allowed, no_map)


def t_an_untouched_change_keeps_the_verdict():
    g = run(LK.SUCCESS, build="b1")
    kept = v(A, g, build="b2", relation=lambda s, old, new: True)
    touched = v(A, g, build="b2", relation=lambda s, old, new: False)
    unknown = v(A, g, build="b2", relation=lambda s, old, new: None)
    return (kept["verdict"] == "PASS" and touched["state"] == unknown["state"] == SV.ZERO), (kept, touched, unknown)


def t_a_serious_unresolved_opens_a_hunt_notice():
    parts = {"what": "the raider was lifted out once", "why_it_matters": "a prisoner escapes in play",
             "next_step": "order the rescue by hand", "cost": "one load"}
    s = v(B, run(LK.UNRESOLVED, serious=True, hunt=parts))
    quiet = v(B, run(LK.UNRESOLVED))
    again = v(B, run(LK.UNRESOLVED, symptom="lifted out"), run(LK.UNRESOLVED, symptom="lifted out"))
    n = s["hunts"][0] if s["hunts"] else {}
    return (len(s["hunts"]) == 1 and all(n.get(k) == parts[k] for k in SV.HUNT_PARTS) and n["missing"] == []
            and n["text"].startswith("FOR THE CONDUCTOR:") and "hunt_open.py" in n["command"][1] and quiet["hunts"] == []
            and len(again["hunts"]) == 1 and set(again["hunts"][0]["missing"]) == set(SV.HUNT_PARTS)), (s, quiet, again)


def t_zero_none_could_not_look_and_failed_are_four_answers():
    none = v(A)
    zero = v(A, run(LK.SUCCESS, overlay="tune:x"))
    r = root()
    os.makedirs(os.path.dirname(SV.path(r, MOD)))
    with open(SV.path(r, MOD), "w") as f:
        f.write("{not json\n")
    blind = SV.read_summary(r, MOD, A, "c1")
    failed = v({"test_kind": "B"}, run(LK.SUCCESS))
    states = [x["state"] for x in (none, zero, blind, failed)]
    return (states == [SV.NONE, SV.ZERO, SV.NO_LOOK, SV.FAILED] and len({SV.EXIT[s] for s in states}) == 4
            and all(x["verdict"] is None for x in (none, zero, blind, failed))), states


def t_a_rejudged_run_shows_both_outcomes():
    g = run(LK.SUCCESS)
    s = v(A, g, cls(g, LK.MOD_FAILURE, how="rejudged"))
    row = s["runs"][0]
    return ([o["outcome"] for o in row["outcomes"]] == [LK.SUCCESS, LK.MOD_FAILURE] and row["outcomes"][1]["how"] ==
            "rejudged" and s["verdict"] == "FAIL"), s


def t_a_line_without_identity_is_refused():
    r = root()
    bad = dict(run(LK.SUCCESS))
    bad.pop("receipt")
    try:
        SV.add_run(r, MOD, bad)
        return False, "written"
    except SV.Refused as e:
        refused = "receipt" in str(e)
    g = run(LK.SUCCESS)
    SV.add_run(r, MOD, g)
    try:
        SV.add_run(r, MOD, g)
        twice = False
    except SV.Refused:
        twice = True
    return refused and twice and len(SV.read(r, MOD)[0]) == 1, SV.read(r, MOD)


def t_exit_holds_a_pass_the_ledger_refuses():
    """The Stage 6 exit (maturation.read_ingame_exit) counts c1 `pass` from its visit rows; a tuned run in the ledger
    takes that pass away, an UNRESOLVED run holds it, a clean SUCCESS leaves it, and a check with no ledger line is not
    touched."""
    import selftest_wrong_check_fixed_in_sitting as S
    M = S.M
    M.BM.RR.relate = lambda root, mod, tests, last, **k: {"rows": {t: {"state": "untouched"} for t in tests}}
    out = {}
    for name, lines in (("clean", [run(LK.SUCCESS, build=S.SHA)]),
                        ("tuned", [run(LK.SUCCESS, build=S.SHA, overlay="tune:FlowRate=3")]),
                        ("tainted", [run(LK.SUCCESS, build=S.SHA, tainted=True)]),
                        ("held", [run(LK.UNRESOLVED, build=S.SHA), run(LK.SUCCESS, build=S.SHA)]),
                        ("none", None)):
        N[0] += 1
        r = S.visit("sv%d" % N[0], S.ALL_PASS)
        if lines is not None:
            S.put(r, "design/concepts/%s/%s" % (S.MOD, SV.FILE), S.lines(lines))
        ex = M.read_ingame_exit(r, S.MOD, 1)
        out[name] = (ex["state"], ex["lines"]["c1"]["count"], ex["lines"]["c2"]["count"])
    return (out["clean"] == out["none"] == ("met", "pass", "pass") and out["tuned"][:2] == ("not_met", "spoiled")
            and out["tainted"][:2] == ("not_met", "spoiled") and out["held"][:2] == ("not_met", "unresolved")
            and all(o[2] == "pass" for o in out.values())), out



def t_exit_reads_the_scene_its_command_runs():
    """A check whose command runs a dense scenario (scene.py accept .../dn_two.py) has its runs in the ledger under dn_two:
    the exit reads them there, never the stale solo runs under the check's own id (Ignition 0.1.0, 2026-12-04: every
    check read its old sc_* lines and the dense runs were never read). The relation stays keyed by the check's id."""
    seen = []

    def rel(scene, old, new):
        seen.append(scene)
        return True
    out = {}
    for name, cmd, dense_word in (
            ("posix", "python.exe src/RimMandrake/Utils/scene.py accept src/RimMandrake/WMod/scenes/dn_two.py --game <free game>", LK.SUCCESS),
            ("windows", "python.exe src\\RimMandrake\\Utils\\scene.py accept src\\RimMandrake\\WMod\\scenes\\dn_two.py", LK.SUCCESS),
            ("failed", "python.exe src/RimMandrake/Utils/scene.py accept src/RimMandrake/WMod/scenes/dn_two.py", LK.MOD_FAILURE),
            ("no dense run", "python.exe src/RimMandrake/Utils/scene.py accept src/RimMandrake/WMod/scenes/dn_two.py", None),
            ("own runner", "python3 src/RimMandrake/WMod/validation.py --scene c1", LK.SUCCESS)):
        r = root()
        os.makedirs(os.path.dirname(SV.path(r, MOD)))
        lines = [run(LK.SUCCESS, scene="c1", overlay=None)]
        if dense_word is not None:
            lines.append(run(dense_word, scene="dn_two", build="b2"))
        with open(SV.path(r, MOD), "w", encoding="utf-8") as f:
            f.write("".join(json.dumps(x) + "\n" for x in lines))
        out[name] = SV.exit_veto(r, MOD, [("c1", dict(A, command=cmd))], {"c1": "pass"}, builds={"c1": "b9"},
                                 relation=rel)[0]
    return (out["posix"] == out["windows"] == out["no dense run"] == {}
            and out["failed"].get("c1", ("",))[0] == "mod"
            and out["own runner"].get("c1", ("",))[0] == "spoiled" and seen and set(seen) == {"c1"}), (out, seen)


def t_a_claimed_overlay_counts_for_its_own_check():
    """A check whose claim is about a settings overlay (its test spec names it in claim_overlay: a settings bar, every
    switch off) counts a run under exactly that overlay, whose own TUNED and SAVE_DIRTY stamps and taint mark the overlay
    sets by construction (JawaBenchDeviationCore.cs). Any other stamp, another overlay, no overlay, or a check that claims
    none still counts for nothing."""
    # the companion stamps an overlay "<name> <12 hex of its entries>" (JawaBenchDeviationCore.OverlayStamp; Ignition
    # sc_settings, 2026-12-04: "ignition_all_off 6d59941dfce9"); the spec names the overlay, the stamp's name part is read
    spec = dict(A, claim_overlay="all_off")
    marks = dict(tainted=True, stamps=["SAVE_DIRTY", "TUNED"])
    own = v(spec, run(LK.SUCCESS, overlay="all_off 6d59941dfce9", **marks))
    named = v(dict(A, claim_overlay="all_off 6d59941dfce9"), run(LK.SUCCESS, overlay="all_off 6d59941dfce9", **marks))
    other = v(spec, run(LK.SUCCESS, overlay="all_off_but_wind 0a1b2c3d4e5f", **marks))
    prefix = v(spec, run(LK.SUCCESS, overlay="all_off_extra 0a1b2c3d4e5f", **marks))
    rehashed = v(dict(A, claim_overlay="all_off 6d59941dfce9"), run(LK.SUCCESS, overlay="all_off 0a1b2c3d4e5f", **marks))
    unclaimed = v(A, run(LK.SUCCESS, overlay="all_off 6d59941dfce9", **marks))
    explored = v(spec, run(LK.SUCCESS, overlay="all_off 6d59941dfce9", tainted=True, stamps=["EXPLORED", "SAVE_DIRTY", "TUNED"]))
    planted = v(spec, run(LK.SUCCESS, overlay="all_off 6d59941dfce9", tainted=True, stamps=["PLANTED x", "SAVE_DIRTY", "TUNED"]))
    plain = v(spec, run(LK.SUCCESS))
    refused = (other, prefix, rehashed, unclaimed, explored, planted, plain)
    return (own["verdict"] == "PASS" and named["verdict"] == "PASS" and all(x["state"] == SV.ZERO for x in refused)
            and "claims overlay all_off" in plain["runs"][0]["reads"]), (own, named) + refused


def t_exit_reads_a_repaired_scene_at_its_repair_commit():
    """A check whose last row reruns a repaired scene (the row's `repair` names its commit; the row keeps the deployed
    build's mod_sha) reads its ledger at the repair commit: the rerun on the repaired scene counts, and the run the repair
    made wrong (an APPARATUS FAULT on the old scene) reads OTHER BUILD. Ignition visit 3, 2026-12-05: sc_breathing's rerun
    at bc6367fed8d read OTHER BUILD against the rows' mod_sha d51d4b67e6e, so the exit read NO VALID RUN."""
    import selftest_wrong_check_fixed_in_sitting as S
    M = S.M
    real = M.BM.RR.relate
    real_summary = SV.summary
    summaries = {}

    def relate(root, mod, tests, last, new=None, **k):  # a change between two commits touches the scene, as a repair does
        return {"rows": {t: {"state": "untouched" if (last.get(t) or {}).get("mod_sha") == new else "touched"}
                         for t in tests}}

    def record_summary(*args, **kwargs):
        result = real_summary(*args, **kwargs)
        summaries[kwargs["check"]] = result
        return result

    M.BM.RR.relate = relate
    SV.summary = record_summary
    out = {}
    try:
        for name, rows, lines in (
                ("repaired", S.repaired("c1", "SITE", commit="ced1234abc") + [S.row("c2"), S.row("c3")],
                 [run(LK.APPARATUS, build=S.SHA), run(LK.SUCCESS, build="ced1234abc")]),
                ("plain", S.ALL_PASS, [run(LK.SUCCESS, build=S.SHA)]),
                ("only the old run", S.repaired("c1", "SITE", commit="ced1234abc") + [S.row("c2"), S.row("c3")],
                 [run(LK.APPARATUS, build=S.SHA)])):
            N[0] += 1
            r = S.visit("svr%d" % N[0], rows)
            S.put(r, "design/concepts/%s/%s" % (S.MOD, SV.FILE), S.lines([dict(x, scene="c1") for x in lines]))
            summaries.clear()
            ex = M.read_ingame_exit(r, S.MOD, 1)
            ledger = summaries["c1"]
            reads = {row["run"]: row["reads"] for row in ledger["runs"]}
            out[name] = (ex["state"], ex["lines"]["c1"]["count"], ledger["counted"], [reads[x["run"]] for x in lines])
    finally:
        SV.summary = real_summary
        M.BM.RR.relate = real
    repaired = out["repaired"]
    return (repaired[:3] == ("met", "pass", 1) and repaired[3][0].startswith("OTHER BUILD ")
            and repaired[3][1] == LK.SUCCESS and out["plain"][:2] == ("met", "pass")
            and out["only the old run"][:2] == ("not_met", "spoiled")), out


def t_visit_plan_reowes_a_check_the_ledger_refuses():
    """The next visit's check list (maturation.ingame_to_run) agrees with read_ingame_exit on the scene verdict ledger:
    a check whose earlier PASS is refused by scene_verdicts.exit_veto goes into to_run (with the ledger's refusal as
    its reason), not counted. A clean ledger PASS, a check with no ledger line, a Conductor-asserted check, and a
    repaired check whose rerun at its repair commit reads PASS stay in counted."""
    import selftest_wrong_check_fixed_in_sitting as S
    M = S.M
    real_relate = M.BM.RR.relate

    def relate(root, mod, tests, last, new=None, **k):
        def state(t):
            old = (last.get(t) or {}).get("mod_sha")
            return "touched" if new is not None and old != new and "ced1234abc" in (old, new) else "untouched"
        return {"rows": {t: {"state": state(t)} for t in tests}}

    M.BM.RR.relate = relate
    out = {}
    try:
        for name, rows, lines in (
                ("clean", [S.row("c1"), S.row("c2"), S.row("c3")], [run(LK.SUCCESS, build=S.SHA)]),
                ("tuned", [S.row("c1"), S.row("c2"), S.row("c3")], [run(LK.SUCCESS, build=S.SHA, overlay="tune:FlowRate=3")]),
                ("tainted", [S.row("c1"), S.row("c2"), S.row("c3")], [run(LK.SUCCESS, build=S.SHA, tainted=True)]),
                ("held", [S.row("c1"), S.row("c2"), S.row("c3")], [run(LK.UNRESOLVED, build=S.SHA), run(LK.SUCCESS, build=S.SHA)]),
                ("none", [S.row("c1"), S.row("c2"), S.row("c3")], None),
                ("asserted", [dict(S.row("c1"), asserted={"by": M.CA.BY, "at": "2026-12-13T00:00:00Z", "why": "test"}),
                              S.row("c2"), S.row("c3")], [run(LK.SUCCESS, build=S.SHA, overlay="tune:FlowRate=3")]),
                ("repaired", S.repaired("c1", "SITE", commit="ced1234abc") + [S.row("c2"), S.row("c3")],
                 [run(LK.MOD_FAILURE, build=S.SHA), run(LK.SUCCESS, build="ced1234abc")]),
                ("repaired old only", S.repaired("c1", "SITE", commit="ced1234abc") + [S.row("c2"), S.row("c3")],
                 [run(LK.SUCCESS, build=S.SHA)])):
            N[0] += 1
            r = S.visit("svp%d" % N[0], rows)
            if lines is not None:
                S.put(r, "design/concepts/%s/%s" % (S.MOD, SV.FILE), S.lines(lines))
            why = {}
            to_run, counted = M.ingame_to_run(r, S.MOD, 2, S.TT6, reasons=why)
            out[name] = (to_run, counted, why.get("c1", ""))
    finally:
        M.BM.RR.relate = real_relate
    return (out["clean"][:2] == out["none"][:2] == out["asserted"][:2] == out["repaired"][:2] == ([], ["c1", "c2", "c3"])
            and out["tuned"][:2] == (["c1"], ["c2", "c3"]) and "scene verdict ledger reads ZERO" in out["tuned"][2]
            and out["tainted"][:2] == (["c1"], ["c2", "c3"]) and "scene verdict ledger reads ZERO" in out["tainted"][2]
            and out["held"][:2] == (["c1"], ["c2", "c3"]) and "scene verdict ledger reads HELD" in out["held"][2]
            and out["repaired old only"][:2] == (["c1"], ["c2", "c3"])
            and "scene verdict ledger reads ZERO" in out["repaired old only"][2]), out



def t_exit_gives_one_hunt_notice_per_run():
    """Several checks whose commands run one dense scenario share its runs: the exit gives a serious UNRESOLVED run's hunt
    notice once, not once per check (waste read 75, 2026-12-16: four checks on one scene gave four copies of one notice;
    Ignition has four scenes that hold three or four checks each)."""
    r = root()
    os.makedirs(os.path.dirname(SV.path(r, MOD)))
    with open(SV.path(r, MOD), "w", encoding="utf-8") as f:
        f.write(json.dumps(run(LK.UNRESOLVED, scene="dn_two", serious=True)) + "\n")
    spec = dict(A, command="python3 src/RimMandrake/Utils/scene.py accept src/RimMandrake/WMod/scenes/dn_two.py")
    checks = [("c%d" % i, spec) for i in range(4)]
    veto, notices = SV.exit_veto(r, MOD, checks, {t: "pass" for t, _ in checks})
    return (len(notices) == 1 and set(veto) == {t for t, _ in checks}
            and all(c == "unresolved" for c, _ in veto.values())), (len(notices), veto)


def check(tests, quiet=False):
    fails = []
    for fn in tests:
        name = fn.__name__[2:].replace("_", "-")
        try:
            ok, got = fn()
        except Exception as e:  # noqa: BLE001  a test that raises is a failure by name, never a pass
            ok, got = False, "%s: %s" % (type(e).__name__, e)
        if not quiet:
            print("%s  %s%s" % ("PASS" if ok else "FAIL", name, "" if ok else "  got: %r" % (got,)))
        if not ok:
            fails.append(name)
        if quiet and fails:
            return fails
    return fails


def _mutants():
    """The plants: each is a wrong ledger that some test must turn red."""
    br, hist = SV.bar_refusal, SV.history

    def stamp_only(line, spec=None):         # the ticket's plant: checks the overlay stamp and not the taint mark
        return br(dict(line, tainted=False), spec)
    yield "the overlay stamp is checked and the taint mark is not", SV, "bar_refusal", stamp_only
    yield "every receipt counts", SV, "bar_refusal", lambda line, spec=None: None
    yield "a planted or stamped run counts", SV, "bar_refusal", lambda line, spec=None: br(dict(line, stamps=[]), spec)
    yield "an arm counts uncompared", SV, "bar_refusal", lambda line, spec=None: br(dict(line, compared=True), spec)
    yield "a PROOF build counts", SV, "bar_refusal", lambda line, spec=None: br(dict(line, build_kind="RELEASE"), spec)
    yield "any map kind counts", SV, "bar_refusal", lambda line, spec=None: br(dict(line, map_kind="settlement"),
                                                                                dict(spec or {}, map_kinds=None))
    real_reading = LK.reading

    def b_pass_over_unresolved(spec, runs):  # the ticket's plant: a kind B pass with an UNRESOLVED run standing
        k = real_reading(spec, runs)
        if k and k["count"] == "unresolved" and any(r.get("outcome") == LK.SUCCESS for _, r in runs):
            k = dict(k, count="pass", passes=True)
        return k
    yield "a kind B pass stands over an UNRESOLVED run", LK, "reading", b_pass_over_unresolved
    yield "a cluster folds the written words, not the read ones", SV, "_fold", lambda members, scene, build, spec: \
        SV._row(members[0], scene, build, next(w for w in SV.CLUSTER_ORDER if w in [m["now"] for m in members]))
    yield "a cluster reads its best copy", SV, "CLUSTER_ORDER", (LK.SUCCESS,) + SV.CLUSTER_ORDER

    def overwrite(lines):                    # a class line replaces the history instead of adding to it
        h = hist(lines)
        for x in h.values():
            x["outcomes"] = x["outcomes"][-1:]
        return h
    yield "a reclassification overwrites", SV, "history", overwrite
    yield "a class line is ignored", SV, "history", lambda lines: hist([x for x in lines if x.get("rec") == "run"])
    yield "no hunt opens", SV, "hunts", lambda runs: []
    yield "every UNRESOLVED opens a hunt", SV, "hunts", lambda runs: [{"run": h["line"]["run"], "missing": []}
                                                                       for h in runs if h["now"] == LK.UNRESOLVED]
    yield "zero reads as none", SV, "ZERO", SV.NONE
    yield "the exit does not read the ledger", SV, "exit_veto", lambda *a, **k: ({}, [])
    yield "the exit reads a check's ledger under its own id", SV, "ledger_scene", lambda test, spec=None: test
    real_summary = SV.summary

    def stale_if_no_dense_run(spec, lines, scene, claim=None, build=None, relation=None, check=None):
        result = real_summary(spec, lines, scene, claim, build, relation, check)
        if result["state"] == SV.NONE and check is not None and scene != check:
            return real_summary(spec, lines, check, claim, build, relation, check)
        return result

    yield "the exit falls back to stale check runs if the commanded scene has no runs", SV, "summary", stale_if_no_dense_run
    yield "a claimed overlay is compared with the whole stamp", SV, "overlay_name", lambda stamp: str(stamp or "").strip()
    yield "a claimed overlay matches any stamp that starts with its name", SV, "overlay_name", lambda stamp: str(stamp or "").strip()[:7]
    yield "a claimed overlay is not read", SV, "bar_refusal", lambda line, spec=None: br(line, dict(spec or {}, claim_overlay=None))
    yield "a claimed overlay lets every overlay count", SV, "bar_refusal", lambda line, spec=None: br(
        dict(line, overlay=(spec or {}).get("claim_overlay") or line.get("overlay")), spec)


def missed_mutants(tests):
    missed = []
    for what, mod, attr, fake in _mutants():
        real = getattr(mod, attr)
        setattr(mod, attr, fake)
        try:
            if not check(tests, quiet=True):
                missed.append(what)
        finally:
            setattr(mod, attr, real)
    return missed


def main(argv):
    TESTS = [t_kind_a_one_success_passes, t_kind_a_one_mod_failure_fails, t_kind_b_one_success_passes,
             t_kind_b_mod_failure_blocks_the_pass, t_kind_b_unresolved_blocks_the_pass, t_spent_budget_is_inconclusive,
             t_x_of_y_short_is_held_for_the_conductor, t_unresolved_holds_until_classed, t_reclassification_keeps_the_history,
             t_a_replay_is_not_a_sample, t_a_cluster_counts_as_one, t_a_stamped_run_reads_tuned, t_a_planted_run_counts_for_nothing,
             t_the_taint_mark_counts_for_nothing, t_an_uncompared_arm_counts_for_nothing,
             t_a_proof_build_or_a_map_the_bar_refuses_counts_for_nothing, t_an_untouched_change_keeps_the_verdict,
             t_a_serious_unresolved_opens_a_hunt_notice, t_zero_none_could_not_look_and_failed_are_four_answers,
             t_a_rejudged_run_shows_both_outcomes, t_a_line_without_identity_is_refused, t_exit_holds_a_pass_the_ledger_refuses,
             t_exit_reads_the_scene_its_command_runs, t_a_claimed_overlay_counts_for_its_own_check,
             t_exit_reads_a_repaired_scene_at_its_repair_commit, t_visit_plan_reowes_a_check_the_ledger_refuses,
             t_exit_gives_one_hunt_notice_per_run]
    names = {a.replace("-", "_") for a in argv}
    tests = [t for t in TESTS if not names or t.__name__[2:] in names]
    if names and len(tests) != len(names):
        print("FAIL selftest_scene_verdicts: no test named %s" % ", ".join(sorted(names - {t.__name__[2:] for t in TESTS})))
        return 2
    fails, missed = check(tests), []
    if not fails and not names:
        missed = missed_mutants(tests)
        fails = check(tests, quiet=True)
    shutil.rmtree(TMP, ignore_errors=True)
    if fails or missed:
        print("FAIL selftest_scene_verdicts: %d test(s) red, %d planted fault(s) not caught%s" % (
            len(fails), len(missed), "".join("\n  - NOT CAUGHT: " + m for m in missed)))
        return 1
    print("PASS selftest_scene_verdicts: %d checks passed%s" % (
        len(tests), "" if names else "; every planted fault caught (%d)" % len(list(_mutants()))))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
