#!/usr/bin/env python3
"""selftest_judge_fault_source.py - the live look's telemetry and the judge's fault_source field
(design/specs/2026-12-15-scene-telemetry/boundary.md §Judge). No game, no judge: fakes and planted records.

The field's check (the brief of RIMMANDRAKE_BUILD_THE_THREE_FAST_DIAGNOSIS_RULES_INTO_THE): one scene run with a staged
thing missing from its cell (a staging fault) and one with every staged thing found and a failed claim (a mod fault).
The judge's input must tell them apart, and a verdict that calls the staging fault a mod fault without naming the fact
it overrules is refused.
    python3 src/RimMandrake/rimflow/selftest_judge_fault_source.py
"""
import contextlib
import io
import json
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
UTILS = os.path.join(os.path.dirname(HERE), "Utils")
for p in (HERE, UTILS):
    if p not in sys.path:
        sys.path.insert(0, p)
TMP = tempfile.mkdtemp(prefix="judge_fault_source_")
os.environ["RM_SCENE_TELEMETRY_DIR"] = os.path.join(TMP, "store")
os.environ["RM_SITE_WATCH_DIR"] = os.path.join(TMP, "site")

import judge_beside as JB  # noqa: E402
import scene_telemetry as ST  # noqa: E402
import site_watch as SW  # noqa: E402



def _games():
    """-> (a game of this machine, a game of the other): the test passes on Archmagi and on SteveDesktop alike (it named
    ArchBig as the near game, which SteveDesktop's game table refuses, so it failed there on every run)."""
    def here(game):
        try:
            SW.port_of(game)
            return True
        except Exception:  # noqa: BLE001 - a game of the other machine
            return False
    return ("ArchBig", "Steve1") if here("ArchBig") else ("Steve1", "ArchBig")


NEAR, FAR = _games()
PORT = SW.port_of(NEAR)


def planted_run(staging_fault):
    """One scene run through the telemetry hook: a stage, a read, the staged-things read, and the claim's FAIL."""
    clock = [5000.0]
    ST._now = lambda: clock[0]
    os.makedirs(os.environ["RM_SITE_WATCH_DIR"], exist_ok=True)
    with open(SW.journal_path(PORT), "w") as f:
        f.write(json.dumps(dict(SW.quiet_fixture(tick=100), at=5001.0)) + "\n")
    log = os.path.join(TMP, "Player.log")
    open(log, "w").close()
    ST.PLAYER_LOG = log

    class C(object):
        port = PORT
    with contextlib.redirect_stderr(io.StringIO()):
        ST.begin("sc_shock_floor_live", mod="GimmeSomeSlack", port=PORT)
        ST.note("rimworld/get_mod_configuration_status", {}, True, 5000.0, 5000.1, out={
            "success": True, "loadedSessionHash": "h", "activeMods": [{"packageId": "x", "activeLoadOrder": 0}]}, client=C())
        ST.note("jawa/spawn_thing", {}, False, 5000.1, 5000.5, out={"success": True}, client=C())
        things = [] if staging_fault else [{"def": "RM_ShockFloor", "position": {"x": 5, "y": 0, "z": 6}}]
        ST.check_staged(lambda tool, **a: {"success": True, "things": things},
                        [{"name": "floor", "def": "RM_ShockFloor", "cell": [5, 6]}])
        ST.fault("SF1_live_floor_sparks: live 0 of 4", "MOD")
        clock[0] = 5010.0
        path = ST.end("FAIL")
    with open(path) as f:
        return json.load(f)


def refusal(**kw):
    r = {"clause": "SF1", "observed": "live 0 of 4", "evidence": ["evidence/state.json"]}
    r.update(kw)
    return r


def t_the_live_packet_carries_the_telemetry_record():
    rec = planted_run(staging_fault=True)

    class Bridge(object):
        def pause(self):
            pass

        def read_tick(self):
            return 500

        def scene_fingerprint(self):
            return "fp"

        def site_census(self):
            return SW.quiet_fixture(tick=500)

    class WithTelemetry(Bridge):
        def scene_telemetry(self):
            return {"match": "scene", "path": "p", "record": rec}
    ev = JB.gather_live_evidence({}, WithTelemetry(), "buildB")
    assert ev["telemetry"]["record"]["reading"]["state"] == ST.TEST_FAULT, ev["telemetry"]
    ev = JB.gather_live_evidence({}, Bridge(), "buildB")
    assert ev["telemetry"]["match"] == "none", ev["telemetry"]
    # the look's own reader finds the record of its scene in the store, and a Steve game seen from here is "none"
    live = JB.LiveEvidence(TMP, "GimmeSomeSlack", NEAR, {}, TMP, None, "c", scene="sc_shock_floor_live")
    # The last run started before the look but finished after it.
    for start in (5500.0, 5995.0):
        clock = [start]
        ST._now = lambda: clock[0]
        ST.begin("sc_shock_floor_live", mod="GimmeSomeSlack", port=PORT)
        ST.note("jawa/list_things", {}, True, start, start + 0.1, out={"success": True})
        clock[0] += 10
        ST.end("PASS")
    got = live.scene_telemetry(until=6000.0)
    assert got["record"]["ended"] == 5510.0, got["record"]["ended"]
    assert got["match"] == "scene" and got["record"]["scene"] == "sc_shock_floor_live", got.get("match")
    far = JB.LiveEvidence(TMP, "GimmeSomeSlack", FAR, {}, TMP, None, "c", scene="sc_shock_floor_live")
    assert far.scene_telemetry(until=6000.0)["match"] == "none"


def t_a_live_refusal_names_its_fault_source():
    errs = JB.check_fault_source(refusal(), None)
    assert errs and "fault_source" in errs[0], errs
    assert JB.check_fault_source(refusal(fault_source="MOD FAULT", fault_source_why="the floor is powered"), None) == []
    assert JB.check_fault_source(refusal(fault_source="TEST FAULT"), None), "a TEST FAULT names its kind"
    assert JB.check_fault_source(refusal(fault_source="TEST_FAULT", test_fault_kind="staging",
                                         fault_source_why="the floor was not staged"), None) == []
    assert JB.check_fault_source(refusal(fault_source="CANNOT TELL"), None), "CANNOT TELL names the missing fact"
    assert JB.check_fault_source(refusal(fault_source="CANNOT TELL", missing_fact="the site journal",
                                         fault_source_why="no reading in the window"), None) == []
    # validate_verdict asks it of a live look only
    verdict = {"verdict": "REFUSE", "refusals": [refusal()], "passed": []}
    live = JB.validate_verdict(verdict, {"live": True, "criteria": {"SF1": "x"}, "inputs": {}, "optional": [], "sha": "c"})
    blind = JB.validate_verdict(verdict, {"live": False, "criteria": {"SF1": "x"}, "inputs": {}, "optional": [], "sha": "c"})
    assert any("fault_source" in e for e in live), live
    assert not any("fault_source" in e for e in blind), blind


def t_a_mod_fault_against_a_test_fault_reading_names_the_fact():
    staging = planted_run(staging_fault=True)["reading"]
    mod = planted_run(staging_fault=False)["reading"]
    # the judge's input tells them apart
    assert staging["state"] == ST.TEST_FAULT and staging["kind"] == "staging", staging
    assert mod["state"] == ST.NO_TEST_FAULT, mod
    claim = refusal(fault_source="MOD FAULT", fault_source_why="the floor reads dead")
    errs = JB.check_fault_source(claim, staging)
    assert errs and "staged_missing:floor" in errs[0], errs
    assert JB.check_fault_source(dict(claim, fault_source_why="staged_missing:floor is a second floor; the read one "
                                                              "stood at its cell"), staging) == []
    assert JB.check_fault_source(claim, mod) == []
    assert JB.check_fault_source(refusal(fault_source="TEST FAULT", test_fault_kind="staging",
                                         fault_source_why="staged_missing:floor"), staging) == []
    given = JB.live_given({"criteria": {"SF1": "x"}, "inputs": {}, "optional": [], "sha": "c"},
                          True, {"telemetry": {"record": {"reading": staging}}})
    v_errs = JB.validate_verdict({"verdict": "REFUSE", "refusals": [claim], "passed": []}, given)
    assert any("staged_missing:floor" in e for e in v_errs), v_errs
    ok_claim = dict(claim, fault_source_why="staged_missing:floor is a second floor")
    ok_errs = JB.validate_verdict({"verdict": "REFUSE", "refusals": [ok_claim], "passed": []}, given)
    assert not any("staged_missing:floor" in e for e in ok_errs), ok_errs


def t_a_test_fault_spends_no_trial():
    eff = JB.fault_source_effect([refusal(fault_source="TEST FAULT", test_fault_kind="staging"),
                                  refusal(clause="SF2", fault_source="TEST FAULT", test_fault_kind="timing")], True)
    assert eff == {"fault_source": "TEST FAULT", "all_test_fault": True, "instrument_repair": ["SF1", "SF2"]}, eff
    eff = JB.fault_source_effect([refusal(fault_source="TEST FAULT", test_fault_kind="staging"),
                                  refusal(clause="SF2", fault_source="MOD FAULT")], True)
    assert eff["all_test_fault"] is False and eff["fault_source"] == "MOD FAULT" and eff["instrument_repair"] == ["SF1"]
    eff = JB.fault_source_effect([refusal(fault_source="CANNOT TELL", missing_fact="x")], True)
    assert eff["fault_source"] == "CANNOT TELL" and eff["all_test_fault"] is False
    assert JB.fault_source_effect([refusal()], False) == {}
    fixed = []
    out = JB.run_judge_loop(
        root=TMP, mod="GimmeSomeSlack", kind="live_game", initial_commit="c", initial_scope=["SF1"],
        room=TMP, role_file="judge.md", bars=[{"id": "SF1"}],
        look_fn=lambda **kw: dict(verdict="REFUSE", starts_fix=False, all_test_fault=True,
                                  fault_source="TEST FAULT", instrument_repair=["SF1"],
                                  refusals=[refusal(fault_source="TEST FAULT", test_fault_kind="staging")]),
        mod_fixer_fn=lambda *a, **kw: fixed.append(a),
        max_dead_forks=1,
    )
    assert fixed == [], fixed
    assert "TEST FAULT" in out["stopped"].get("SF1", "") and "no trial of the mod" in out["stopped"].get("SF1", ""), out["stopped"]


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    only = argv[argv.index("--only") + 1] if "--only" in argv else None    # one test, for the page's tests file
    tests = (t_the_live_packet_carries_the_telemetry_record,
             t_a_live_refusal_names_its_fault_source,
             t_a_mod_fault_against_a_test_fault_reading_names_the_fact,
             t_a_test_fault_spends_no_trial)
    bad = 0
    for fn in tests:
        if only and fn.__name__ != only:
            continue
        try:
            fn()
            print("ok   " + fn.__name__)
        except Exception as exc:  # noqa: BLE001
            bad += 1
            print("FAIL %s: %s: %s" % (fn.__name__, type(exc).__name__, exc))
    print("%d failed" % bad if bad else "all passed")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
