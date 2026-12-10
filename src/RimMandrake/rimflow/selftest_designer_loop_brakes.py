#!/usr/bin/env python3
"""selftest_designer_loop_brakes.py - the Designer loop's brakes count only evidence of the loop they guard
(design/specs/2026-12-10-designer-loop-brakes/boundary.md; line RIMMANDRAKE_REPAIR_DESIGNER_LOOP_BRAKES_TRIPPED_BY_OLD_COUNTS).

Measured 2026-12-10, the first runs after he lifted the mod holds of 2026-11-16: Contagion parked on a ceiling count of
which 2,000,000 were placeholder charges and 7,928,045 were of 2026-11-16; the Conductor's release of that park was read
as his new words and sent the concept back to stage 2; Cauldron's stage-5 run stopped on two not_covered verdicts of
2026-11-16 that read none of the present tree; a concept just under its cap got a 31,667-token run; and a run the judge
stopped before any model started was rejected as a lost Codex transport result. Each test below is named for the
page's promise it proves. Every write goes to a temp dir and a temp control store."""
import json
import os
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
FAILS = []


def check(name, ok, got=""):
    print("%s %s%s" % ("ok  " if ok else "FAIL", name, "" if ok else "  got: %r" % (got,)))
    if not ok:
        FAILS.append(name)


def epoch(iso):
    import designer_stage as DS
    return DS.epoch(iso)


OLD = "2026-11-16T00:15:08Z"        # the loop's first judge, before the hold
LIFT = "2026-12-10T04:12:26Z"       # his lift of the hold (control store act, Archmagi)
NEW = "2026-12-10T04:26:29Z"        # the first run after the lift


def concept(root, mod="Foo", stage=5):
    import concept_tree as CT
    d = os.path.join(root, "design", "concepts", mod)
    os.makedirs(d, exist_ok=True)
    os.makedirs(os.path.join(root, os.path.dirname(CT.OWNER_SHARD)), exist_ok=True)
    open(os.path.join(root, CT.OWNER_SHARD), "a").close()
    with open(os.path.join(d, "stage.json"), "w") as f:
        json.dump({"stage": stage, "status": "ready", "item": "FOO_ITEM", "mod": mod, "results": [], "history": [],
                   "budget": {"cap": 4000000, "reserve": 60000, "spent": 0, "charges": []}}, f)
    with open(os.path.join(d, "tree.json"), "w") as f:
        json.dump({"kind": "mod", "leaves": []}, f)
    with open(os.path.join(d, "sheet.md"), "w") as f:
        f.write("sheet\n")
    return d


def charge(st, at, tokens, kind="stage", ref="run r"):
    st["budget"]["charges"].append({"at": at, "tokens": tokens, "kind": kind, "ref": ref, "stage": 5})
    st["budget"]["spent"] += tokens


def lift_hold(mod, at):
    """His hold set on 2026-11-16 and lifted at `at`, through the store's own doors (a temp store)."""
    import control as C
    C.hold_owner(mod, "And stop the new biome mods work.", date="2026-11-16", now=epoch("2026-11-16T20:00:00Z"))
    C.lift_owner(mod, said="I lift mod restrictions", now=epoch(at))


def t_placeholder_charges_are_not_loop_spend(base):
    import designer_stage as DS
    d = concept(os.path.join(base, "ph"), "Ph")
    st = DS.load_state(d)
    st["coverage_rounds"] = [{"judge": "rm-coverage-judge-1", "at": OLD, "verdict": "not_covered", "tokens": 1}]
    charge(st, OLD, 6500000)
    for k in range(4):     # Contagion: four runs that left no result, charged 500,000 each as a placeholder
        charge(st, OLD, 500000, "unmeasured", "run dead-%d" % k)
        st["results"].append({"stage": 5, "outcome": "rejected", "run": "dead-%d" % k, "at": OLD,
                              "why": ["no result.json (a closing message is not a result)"]})
    check("placeholder-charges-are-not-loop-spend: 6.5M measured + 2M placeholder is under the 8M ceiling",
          DS.loop_ceiling(st) is None and DS.loop_spend(st) == 6500000, (DS.loop_spend(st), DS.loop_ceiling(st)))
    charge(st, OLD, 2000000)
    why = DS.loop_ceiling(st) or ""
    check("placeholder-charges-are-not-loop-spend: 8.5M of measured loop spend still parks, and the line names the "
          "placeholders it left out", why.startswith("the judge-and-rework loop has spent 8500000")
          and "4 placeholder charges of runs that left no result" in why, why)
    d2 = concept(os.path.join(base, "ph2"), "Ph2")
    st = DS.load_state(d2)
    st["coverage_rounds"] = [{"judge": "rm-coverage-judge-1", "at": OLD, "verdict": "not_covered", "tokens": 1}]
    charge(st, OLD, 6500000)
    charge(st, OLD, 3940000, "unmeasured", "run worked-1")     # EK's night: unmeasured runs that did the work
    st["results"].append({"stage": 3, "outcome": "done", "run": "worked-1", "at": OLD})
    charge(st, OLD, 500000, "unmeasured", "run gone-1 never closed")
    check("placeholder-charges-are-not-loop-spend: an unmeasured run that left a result counts at its reservation; "
          "a run that never closed does not", DS.loop_spend(st) == 10440000 and bool(DS.loop_ceiling(st)),
          DS.loop_spend(st))


def t_hold_lift_restarts_the_loop(base):
    import designer_stage as DS
    d = concept(os.path.join(base, "lift"), "Lifted")
    st = DS.load_state(d)
    st["coverage_rounds"] = [{"judge": "rm-coverage-judge-1", "at": OLD, "verdict": "not_covered", "tokens": 1}]
    charge(st, OLD, 8795304)
    check("hold-lift-restarts-the-loop: with no lift, the old count still parks (the brake stands)",
          bool(DS.loop_ceiling(st)), DS.loop_spend(st))
    lift_hold("Lifted", LIFT)
    charge(st, NEW, 867259)
    check("hold-lift-restarts-the-loop: after his lift the loop counts from the lift: 867,259, no ceiling",
          DS.loop_spend(st) == 867259 and DS.loop_ceiling(st) is None
          and DS.loop_start(st) == epoch(LIFT), (DS.loop_spend(st), DS.loop_start(st)))
    st["coverage_rounds"].append({"judge": "rm-coverage-judge-2", "at": NEW, "verdict": "not_covered", "tokens": 1})
    check("hold-lift-restarts-the-loop: refusals since the loop count only the one after the lift",
          DS.refusals_since_loop(st) == 1, DS.refusals_since_loop(st))
    for k in range(8):
        charge(st, NEW, 1000000)
    check("hold-lift-restarts-the-loop: a loop after the lift that spends 8M parks again",
          bool(DS.loop_ceiling(st)), DS.loop_spend(st))


def t_hold_lift_restarts_refusal_strikes(base):
    import coverage_judge as CJ
    import designer_stage as DS
    d = concept(os.path.join(base, "strikes"), "Struck")
    st = DS.load_state(d)
    st["coverage_rounds"] = [
        {"judge": "rm-coverage-judge-1794838039", "at": "2026-11-16T14:07:19Z", "verdict": "not_covered", "tokens": 1},
        {"judge": "rm-coverage-judge-1794844087", "at": "2026-11-16T15:48:07Z", "verdict": "not_covered", "tokens": 1}]
    why = CJ.stop_reason(st, d) or ""
    check("hold-lift-restarts-refusal-strikes: with no lift, two old refusals stop judging (the brake stands)",
          "2 not_covered verdicts" in why, why)
    lift_hold("Struck", LIFT)
    check("hold-lift-restarts-refusal-strikes: after his lift no verdict reads the present tree: judging goes on",
          CJ.stop_reason(st, d) is None, CJ.stop_reason(st, d))
    st["coverage_rounds"] += [
        {"judge": "rm-coverage-judge-3", "at": "2026-12-10T10:00:00Z", "verdict": "not_covered", "tokens": 1},
        {"judge": "rm-coverage-judge-4", "at": "2026-12-10T11:00:00Z", "verdict": "not_covered", "tokens": 1}]
    why = CJ.stop_reason(st, d) or ""
    check("hold-lift-restarts-refusal-strikes: two refusals after the lift stop judging again",
          "2 not_covered verdicts since the hold lift" in why, why)
    # a release given before the lift no longer stands; one given after it does (its one look)
    st["coverage_rounds"] = st["coverage_rounds"][:2]
    st["coverage_releases"] = [{"at": "2026-11-16T16:03:15Z", "why": "old", "final": True,
                                "judges_at": ["rm-coverage-judge-1794838039", "rm-coverage-judge-1794844087"]}]
    st["history"] = [{"at": "2026-11-16T16:30:00Z", "what": "coverage_stop", "why": "old final look refused"}]
    st["coverage_rounds"].append(
        {"judge": "rm-coverage-judge-5", "at": "2026-12-10T10:00:00Z", "verdict": "not_covered", "tokens": 1})
    import maturation_autonomy as AUT
    check("hold-lift-restarts-refusal-strikes: a release older than the lift does not stand (one refusal since the "
          "lift is no stop)", CJ.stop_reason(st, d) is None and CJ.look_balance(st, d) is None
          and AUT.final_stop(st) is None,
          (CJ.stop_reason(st, d), CJ.look_balance(st, d), AUT.final_stop(st)))
    # a release given after the lift stands (grants one look after two post-lift refusals, stops on its refusal)
    st["coverage_rounds"].append(
        {"judge": "rm-coverage-judge-6", "at": "2026-12-10T11:00:00Z", "verdict": "not_covered", "tokens": 1})
    st["coverage_releases"].append(
        {"at": "2026-12-10T12:00:00Z", "why": "post-lift", "final": True,
         "judges_at": ["rm-coverage-judge-1794838039", "rm-coverage-judge-1794844087",
                       "rm-coverage-judge-5", "rm-coverage-judge-6"]})
    bal = CJ.look_balance(st, d)
    check("hold-lift-restarts-refusal-strikes: a release after the lift stands and grants its look",
          CJ.stop_reason(st, d) is None and isinstance(bal, dict) and bal.get("used") == 0,
          (CJ.stop_reason(st, d), bal))
    st["coverage_rounds"].append(
        {"judge": "rm-coverage-judge-7", "at": "2026-12-10T13:00:00Z", "verdict": "not_covered", "tokens": 1})
    st["history"].append({"at": "2026-12-10T13:05:00Z", "what": "coverage_stop", "why": "post-lift final look refused"})
    why = CJ.stop_reason(st, d) or ""
    check("hold-lift-restarts-refusal-strikes: a refusal on the post-lift release stops judging and stands as final_stop",
          "final look" in why and AUT.final_stop(st) is not None, (why, AUT.final_stop(st)))
    # pre-lift system faults (void_system) also restart at the hold lift
    st_fault = DS.load_state(d)
    st_fault["coverage_rounds"] = [
        {"judge": "rm-coverage-judge-f%d" % k, "at": "2026-11-16T14:0%d:00Z" % k, "void_system": "timed out"}
        for k in range(CJ.CS.setting("coverage.faults"))]
    check("hold-lift-restarts-refusal-strikes: pre-lift system faults do not stop judging after the lift",
          CJ.stop_reason(st_fault, d) is None, CJ.stop_reason(st_fault, d))
    # a round with an unparseable timestamp has unknown time and stays counted (stricter reading); a pre-lift round drops
    kept = CJ.after_lift([
        {"judge": "j-old", "at": "2026-11-16T14:00:00Z"},
        {"judge": "j-bad", "at": "not-a-timestamp"},
        {"judge": "j-new", "at": "2026-12-10T10:00:00Z"}], epoch(LIFT))
    check("hold-lift-restarts-refusal-strikes: after_lift keeps an unparseable timestamp (unknown time) and drops pre-lift",
          [r["judge"] for r in kept] == ["j-bad", "j-new"], kept)


def t_hold_lift_restarts_judge_spend(base):
    import coverage_judge as CJ
    import designer_stage as DS
    d = concept(os.path.join(base, "spend"), "Spent")
    st = DS.load_state(d)
    limit = CJ.CS.setting("coverage.spend_tokens")
    st["coverage_rounds"] = [
        {"judge": "rm-coverage-judge-1", "at": OLD, "verdict": "not_covered", "tokens": limit}]
    why = CJ.stop_reason(st, d) or ""
    check("hold-lift-restarts-judge-spend: one pre-lift round at the spend cap stops judging",
          why.startswith("judge spend "), why)
    lift_hold("Spent", LIFT)
    why = CJ.stop_reason(st, d)
    check("hold-lift-restarts-judge-spend: pre-lift spend leaves room for a new round", why is None, why)
    st["coverage_rounds"].append(
        {"judge": "rm-coverage-judge-2", "at": NEW, "verdict": "not_covered", "tokens": limit})
    why = CJ.stop_reason(st, d) or ""
    check("hold-lift-restarts-judge-spend: post-lift spend at the cap stops judging again",
          why.startswith("judge spend %d tokens since the hold lift" % limit), why)


def owner_event(root, **kw):
    import concept_tree as CT
    t = time.time()
    ev = dict({"seat": "OWNER", "event": "note", "id": "FOO_ITEM", "ts": time.strftime("%Y-%m-%dT%H:%M:%SZ",
               time.gmtime(t)), "tsn": int(t * 1e9)}, **kw)
    with open(os.path.join(root, CT.OWNER_SHARD), "a", encoding="utf-8") as f:
        f.write(json.dumps(ev) + "\n")
    return str(ev["tsn"])


def parked_at_four(root, mod):
    """A concept at stage 4 with stages 0-3 accepted on today's inputs, parked at its ceiling."""
    import designer_stage as DS
    d = concept(root, mod, stage=4)
    st = DS.load_state(d)
    for s in range(4):
        st["results"].append({"stage": s, "outcome": "done", "run": "r%d" % s, "at": DS.now_iso(),
                              "inputs": DS.inputs(d, st, root), "owner_uncited": DS.owner_uncited(root, "FOO_ITEM", d)})
    DS.write_json(DS.state_path(d), st)
    DS.park(d, "ceiling", "selftest: the ceiling", root)
    time.sleep(1.1)     # a word after the park's second
    return d


def t_conductor_release_is_not_owner_input(base):
    import conductor_acts as CA
    import designer_stage as DS
    root = os.path.join(base, "rel")
    d = parked_at_four(root, "Released")
    tsn = owner_event(root, text="CEILING RELEASED by the Conductor", perRuling=CA.RULING, ranBy="BENCH",
                      why="delegated: conductor act: release the Designer loop ceiling on Released, evidence named")
    DS.open_run(d, "r-after", repo=root)
    st = DS.load_state(d)
    lifts = [h for h in st["history"] if h.get("what") == "park_lifted"]
    check("conductor-release-is-not-owner-input: the release lifts the park and sends no stage back (stage 4)",
          st["stage"] == 4 and "park" not in st and not any(h.get("what") == "invalidated" for h in st["history"]),
          (st["stage"], [h.get("what") for h in st["history"]]))
    check("conductor-release-is-not-owner-input: the record names the Conductor's act, never his word",
          lifts and "CONDUCTOR:%s" % tsn in lifts[-1]["why"] and "his word" not in lifts[-1]["why"]
          and (st.get("parks") or [{}])[-1].get("released_by") == ["CONDUCTOR:%s" % tsn], lifts)
    check("conductor-release-is-not-owner-input: the owner feed is unchanged by the release (close and the next "
          "open read the same feed)", DS.inputs(d, st, root)["owner"] == st["results"][1]["inputs"]["owner"]
          and tsn not in (DS.uncited(root, st, d) or []), DS.uncited(root, st, d))
    # his own word on the item still lifts the park AND is his input: stage 2 takes it in
    root2 = os.path.join(base, "his")
    d2 = parked_at_four(root2, "His")
    tsn2 = owner_event(root2, ownerSaid="go on, and make the spores visible at night")
    DS.open_run(d2, "r-his", repo=root2)
    st2 = DS.load_state(d2)
    lifts2 = [h for h in st2["history"] if h.get("what") == "park_lifted"]
    check("conductor-release-is-not-owner-input: his word lifts the park and is taken in (back to stage 2)",
          st2["stage"] == 2 and tsn2 in (st2.get("must_cite") or []) and lifts2
          and "his word OWNER:%s" % tsn2 in lifts2[-1]["why"], (st2["stage"], lifts2))


def t_run_budget_has_no_cliff(base):
    import designer_stage as DS
    st = {"mod": "Foo", "budget": {"cap": 4000000, "reserve": 60000, "spent": 3908333, "charges": []}}
    just_under = DS.run_budget(st, 4000000)
    st["budget"]["spent"] = 13940504
    over = DS.run_budget(st, 4000000)
    st["budget"]["spent"] = 0
    fresh = DS.run_budget(st, 4000000)
    check("run-budget-has-no-cliff: a concept just under its cap gets the same run as a fresh one and one over it",
          just_under[0] == over[0] == fresh[0] == 4000000 and not just_under[1] and over[1],
          (just_under, over, fresh))
    st["budget"]["spent"] = 3908333
    check("run-budget-has-no-cliff: with no run cap a run gets the task's room, cap less reserve",
          DS.run_budget(st)[0] == 3940000, DS.run_budget(st))


def t_judge_stopped_run_leaves_no_rejection(base):
    import designer_stage as DS
    import role_launch as RL

    for runner in ("claude", "codex"):
        root = os.path.join(base, "stop-" + runner)
        d = concept(root, "Stopped")
        unit = "rm-role-designer-1"
        DS.open_run(d, unit, repo=root)
        before = DS.load_state(d)
        now = time.time()
        stopped = dict(before, status="blocked", coverage_stop={"at": RL.iso(now - 1), "why": "judge spend limit"})
        DS.write_json(DS.state_path(d), stopped)
        run = {"state": "running", "unit": unit, "at": now - 5, "day": RL.day_of(now), "mode": "run",
               "item": before["item"], "concept": d, "scope": "S.scope", "marker": "M", "runner": runner,
               "budget": 3940000}
        rs, acts = {"runs": [run]}, []
        obs = {"unit_state": lambda u: "inactive", "result": lambda r: None, "procs": lambda *a, **k: [],
               "transcript": lambda r: None, "stage_land": lambda c, u: None}
        RL._supervise_one("Designer", rs, dict(RL.ROLE_DEFAULTS, chain_stages=True), obs, now,
                          lambda **kw: acts.append(kw), set())
        st = DS.load_state(d)
        rows = st["history"][len(before["history"]):]
        alarms = [a["kind"] for a in acts if a["do"] == "alarm"]
        check("judge-stopped-run-leaves-no-rejection (%s): the harvest drops the run uncharged with the stop named"
              % runner, st.get("running") is None and st["results"] == before["results"]
              and st["budget"] == before["budget"] and [h["what"] for h in rows] == ["abort"]
              and "coverage judge stopped it" in rows[0]["why"] and "judge spend limit" in rows[0]["why"]
              and alarms == ["role:Designer:coverage_stop"] and not rs.get("run_now") and not rs.get("run_now_queue"),
              (st.get("running"), st["results"], rows, alarms))


def main():
    with tempfile.TemporaryDirectory() as base:
        os.environ["RM_CONTROL_DB"] = os.path.join(base, "control.sqlite")
        import control as C
        import control_settings as CS
        C.init(os.environ["RM_CONTROL_DB"])
        CS.seed_fixture_store(os.environ["RM_CONTROL_DB"], steps=["steering-judges"])
        for t in (t_placeholder_charges_are_not_loop_spend, t_hold_lift_restarts_the_loop,
                  t_hold_lift_restarts_refusal_strikes, t_hold_lift_restarts_judge_spend,
                  t_conductor_release_is_not_owner_input,
                  t_run_budget_has_no_cliff, t_judge_stopped_run_leaves_no_rejection):
            try:
                t(base)
            except Exception as e:  # noqa: BLE001 - a crash is a failure of its promise
                import traceback
                traceback.print_exc()
                check("%s crashed: %s: %s" % (t.__name__, type(e).__name__, e), False)
    print("selftest_designer_loop_brakes: %s" % ("FAIL (%d)" % len(FAILS) if FAILS else "PASS"))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
