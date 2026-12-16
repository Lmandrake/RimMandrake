#!/usr/bin/env python3
"""selftest_red_dispatch_build_live.py: red_dispatch's rerun before a fixer and its deference to a live mod run, over fake
facts in a temp state dir. Fake rerun, close, note and launch: nothing is spawned, published or written outside the
temp tree. Offline, no model.

Item RIMMANDRAKE_SKIP_NIGHTLY_ON_MOD_IN_BUILD_TWO_FOUND_NOTHING. Page: design/specs/2026-11-28-red-dispatch-rerun-and-
live-build/boundary.md (each promise has a t_<name> below). The instance, 2026-11-27 3:29 to 3:59 AM PST: the nightly
ran Pyrelands' tests while its 0.2.0 build run was live; three fixers started, two found their red already fixed by
the build's commit, and the third wrote in the mod while the build held ArchBig."""
import json
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
TMP = tempfile.mkdtemp(prefix="selftest_red_dispatch_build_live_")
os.environ["RM_RED_DISPATCH_DIR"] = TMP
sys.path.insert(0, HERE)
import red_dispatch as RD  # noqa: E402

FAILS = []
NOW = 1795780000.0      # 2026-11-27 ~03:46 PST: night 2026-11-27
MODS = ["FlowWorks", "Pyrelands"]
PYR = "src/RimMandrake/Pyrelands/selftest_pyrelands_wind_burn_rows.py"
PIPE = "src/RimMandrake/rimflow/selftest_alpha.py"
BUILD = {"unit": "rm-detached-bench-rimmandrake-autobuild-pyrelands-seven-ba-1795745935",
         "item": "RIMMANDRAKE_AUTOBUILD_PYRELANDS_SEVEN_BARS_LEFT"}
CFG = dict(RD.load_cfg(), enabled=True, max_live=9, max_launches_per_night=9, sonnet_cap_usd=5, opus_cap_usd=12)


def check(name, ok, got=None):
    print("%s %s" % ("PASS" if ok else "FAIL", name))
    if not ok:
        FAILS.append(name)
        if got is not None:
            print("    got: %r" % (got,))


def reset():
    for p in ("state.json", "reading.json", "ticks.jsonl"):
        if os.path.exists(os.path.join(TMP, p)):
            os.remove(os.path.join(TMP, p))


def alarm(item, tests):
    return {"state": "OPEN", "item": item, "name": item, "title": "Ops alarm NIGHTLY_RED: 1 red: FAIL x",
            "filed": "2026-11-27T11:22:58Z", "noted": ["%s (due 2026-11-30T11:00:00Z)" % t for t in tests]}


def world(reds, mod_runs=None, rerun=None):
    """-> (fx, calls) for one tick over these red groups ({item: [tests]})."""
    calls = {"launch": [], "close": [], "note": [], "rerun": [], "need": []}
    rd = RD.red_alarms({"NIGHTLY_RED:testing.red_%06d" % k: alarm(i, t) for k, (i, t) in enumerate(sorted(reds.items()))})
    facts = {"reds": rd, "items": {i: {"state": "proposed", "blocked": False, "owner": "RUNNER"} for i in reds},
             "runs": {}, "night": {}, "mods": MODS, "mod_runs": {} if mod_runs is None else mod_runs}

    def f_rerun(tests):
        calls["rerun"].append(list(tests))
        return rerun(tests) if rerun else ("red", "abc123", "RESULT: RED")

    fx = {"facts": lambda: facts, "account": lambda: (True, "ok"), "held": lambda: False, "rerun": f_rerun,
          "launch": lambda item, model, cap, brief, seat: (calls["launch"].append(item) or
                                                           (0, "DETACHED u-%s" % item, "u-%s" % item)),
          "close": lambda item, text: (calls["close"].append((item, text)) or (0, "closed")),
          "note": lambda item, text: (calls["note"].append((item, text)) or (0, "noted")),
          "need": lambda text, now: calls["need"].append(text)}
    return fx, calls, facts


def t_a_red_green_on_rerun_starts_no_fixer_and_closes_its_item():
    reset()
    fx, calls, _ = world({"SELFTEST_FIX_PYRELANDS_ROUND6_GAPS_YLCL": [PYR]},
                         rerun=lambda t: ("green", "1c58ae0e15aa", "PASS 1/1; RESULT: GREEN"))
    rd = RD.tick(CFG, apply=True, fx=fx, now=NOW)
    r = rd["items"]["SELFTEST_FIX_PYRELANDS_ROUND6_GAPS_YLCL"]
    check("a-red-green-on-rerun-starts-no-fixer-and-closes-its-item",
          not calls["launch"] and len(calls["close"]) == 1 and calls["rerun"] == [[PYR]]
          and r["decision"] == "closed_by_rerun" and "1c58ae0e15aa" in calls["close"][0][1], (r, calls))


def t_a_red_in_a_mod_with_a_live_build_run_starts_no_fixer_and_notes_the_run():
    reset()
    fx, calls, _ = world({"SELFTEST_FIX_PYRELANDS_WIND_BURN_ROWS_GKLH": [PYR]}, mod_runs={"Pyrelands": [BUILD]})
    rd = RD.tick(CFG, apply=True, fx=fx, now=NOW)
    r = rd["items"]["SELFTEST_FIX_PYRELANDS_WIND_BURN_ROWS_GKLH"]
    check("a-red-in-a-mod-with-a-live-build-run-starts-no-fixer-and-notes-the-run",
          not calls["launch"] and not calls["rerun"] and r["decision"] == "in_build"
          and len(calls["note"]) == 1 and calls["note"][0][0] == BUILD["item"]
          and "SELFTEST_FIX_PYRELANDS_WIND_BURN_ROWS_GKLH" in calls["note"][0][1] and PYR in calls["note"][0][1],
          (r, calls))


def t_the_run_is_noted_once_not_once_per_tick():
    reset()
    fx, calls, _ = world({"SELFTEST_FIX_PYRELANDS_WIND_BURN_ROWS_GKLH": [PYR]}, mod_runs={"Pyrelands": [BUILD]})
    for k in range(3):
        RD.tick(CFG, apply=True, fx=fx, now=NOW + 600 * k)
    check("the-run-is-noted-once-not-once-per-tick", len(calls["note"]) == 1 and not calls["launch"], calls["note"])


def t_a_red_in_a_finished_mod_with_no_live_run_still_starts_its_fixer():
    reset()
    fx, calls, _ = world({"SELFTEST_FIX_PYRELANDS_WIND_BURN_ROWS_GKLH": [PYR]},
                         mod_runs={"FlowWorks": [{"unit": "u-fw", "item": "RIMMANDRAKE_AUTOBUILD_FLOWWORKS_TWO_BARS_LEFT"}]})
    rd = RD.tick(CFG, apply=True, fx=fx, now=NOW)
    r = rd["items"]["SELFTEST_FIX_PYRELANDS_WIND_BURN_ROWS_GKLH"]
    check("a-red-in-a-finished-mod-with-no-live-run-still-starts-its-fixer",
          calls["launch"] == ["SELFTEST_FIX_PYRELANDS_WIND_BURN_ROWS_GKLH"] and r["decision"] == "launched"
          and not calls["note"] and calls["rerun"] == [[PYR]], (r, calls))


def t_the_run_ended_the_fixer_starts():
    reset()
    fx, calls, facts = world({"SELFTEST_FIX_PYRELANDS_WIND_BURN_ROWS_GKLH": [PYR]}, mod_runs={"Pyrelands": [BUILD]})
    RD.tick(CFG, apply=True, fx=fx, now=NOW)
    facts["mod_runs"] = {}
    rd = RD.tick(CFG, apply=True, fx=fx, now=NOW + 600)
    check("the-run-ended-the-fixer-starts",
          calls["launch"] == ["SELFTEST_FIX_PYRELANDS_WIND_BURN_ROWS_GKLH"]
          and rd["items"]["SELFTEST_FIX_PYRELANDS_WIND_BURN_ROWS_GKLH"]["decision"] == "launched", calls)


def t_a_red_or_unmeasured_rerun_still_launches():
    out = []
    for v in ("red", "unmeasured"):
        reset()
        fx, calls, _ = world({"SELFTEST_FIX_ALPHA_AAAA": [PIPE]}, rerun=lambda t, v=v: (v, "abc", "said %s" % v))
        rd = RD.tick(CFG, apply=True, fx=fx, now=NOW)
        r = rd["items"]["SELFTEST_FIX_ALPHA_AAAA"]
        out.append(calls["launch"] == ["SELFTEST_FIX_ALPHA_AAAA"] and not calls["close"]
                   and r["rerun"]["verdict"] == v)
    check("a-red-or-unmeasured-rerun-still-launches", all(out), out)


def t_unreadable_run_records_launch_nothing():
    reset()
    fx, calls, facts = world({"SELFTEST_FIX_ALPHA_AAAA": [PIPE]})
    facts.update(mods=None, mod_runs=None, mod_runs_why="OSError: no folder")
    rd = RD.tick(CFG, apply=True, fx=fx, now=NOW)
    r = rd["items"]["SELFTEST_FIX_ALPHA_AAAA"]
    # the real gather, over run records that cannot be listed: detached_runs reads them first, so its OSError must not
    # crash the tick (a crashed tick writes no reading, and `status` then shows the last one as if it were now)
    import detached_helper as DH
    import ops_watch as OW
    ops = os.path.join(TMP, "ops")
    os.makedirs(ops, exist_ok=True)
    with open(os.path.join(ops, "alarms.json"), "w", encoding="utf-8") as f:
        f.write(__import__("json").dumps({"NIGHTLY_RED:testing.red_000001": alarm("SELFTEST_FIX_ALPHA_AAAA", [PIPE])}))

    def unlistable(*a, **k):
        raise OSError("the run records folder cannot be listed")
        yield None
    saved = (OW.ops_dir, DH.all_records, RD.ledger_items, RD.night_details)
    OW.ops_dir, DH.all_records = (lambda: ops), unlistable
    RD.ledger_items = lambda ids: {i: {"state": "proposed", "blocked": False, "owner": "RUNNER"} for i in ids}
    RD.night_details = lambda: {}
    reset()
    fx2 = {k: v for k, v in world({"SELFTEST_FIX_ALPHA_AAAA": [PIPE]})[0].items() if k != "facts"}
    try:
        rd2 = RD.tick(CFG, apply=True, fx=fx2, now=NOW)
        r2 = rd2["items"].get("SELFTEST_FIX_ALPHA_AAAA") or {}
    except Exception as e:  # noqa: BLE001  the defect: the tick dies, no reading
        r2 = {"decision": "crashed", "why": "%s: %s" % (type(e).__name__, e)}
    finally:
        OW.ops_dir, DH.all_records, RD.ledger_items, RD.night_details = saved
    check("unreadable-run-records-launch-nothing", not calls["launch"] and r["decision"] == "blind"
          and "OSError" in r["why"] and r2.get("decision") == "blind" and "OSError" in (r2.get("why") or ""), (r, r2))
    # one record that cannot be parsed, beside readable ones, is an unreadable set too: its run may be live on the mod
    def one_torn(root=None, unreadable=None, **k):
        yield {"unit": "u-ok", "item": "RIMMANDRAKE_AUTOBUILD_FLOWWORKS_TWO_BARS_LEFT"}
        unreadable("rm-detached-torn.json")
    saved_all = DH.all_records
    DH.all_records = one_torn
    try:
        RD.mod_runs(MODS)
        torn = None
    except OSError as e:
        torn = str(e)
    finally:
        DH.all_records = saved_all
    check("unreadable-run-records-launch-nothing: one torn record", torn and "rm-detached-torn.json" in torn, torn)


def t_one_rerun_a_tick():
    reset()
    fx, calls, _ = world({"SELFTEST_FIX_ALPHA_AAAA": [PIPE], "SELFTEST_FIX_BETA_BBBB": [PIPE.replace("alpha", "beta")]})
    rd = RD.tick(CFG, apply=True, fx=fx, now=NOW)
    dec = sorted(v["decision"] for v in rd["items"].values())
    rd2 = RD.tick(CFG, apply=True, fx=fx, now=NOW + 600)
    check("one-rerun-a-tick", len(calls["rerun"]) == 2 and dec == ["launched", "rerun_next"]
          and calls["launch"] == ["SELFTEST_FIX_ALPHA_AAAA", "SELFTEST_FIX_BETA_BBBB"]
          and rd2["items"]["SELFTEST_FIX_BETA_BBBB"]["decision"] == "launched", (dec, calls))


def t_a_refused_close_is_not_sent_again():
    reset()
    fx, calls, _ = world({"SELFTEST_FIX_ALPHA_AAAA": [PIPE]}, rerun=lambda t: ("green", "abc", "PASS 1/1"))
    fx["close"] = lambda item, text: (calls["close"].append(item) or (2, "close refused (a guard): x"))
    rd = RD.tick(CFG, apply=True, fx=fx, now=NOW)
    first = rd["items"]["SELFTEST_FIX_ALPHA_AAAA"]["decision"]
    rd = RD.tick(CFG, apply=True, fx=fx, now=NOW + 600)
    check("a-refused-close-is-not-sent-again", first == "close_refused" and len(calls["close"]) == 1
          and len(calls["rerun"]) == 1 and calls["launch"] == ["SELFTEST_FIX_ALPHA_AAAA"], (first, calls))


def t_a_dry_or_held_pass_reruns_nothing():
    reset()
    fx, calls, _ = world({"SELFTEST_FIX_ALPHA_AAAA": [PIPE]}, rerun=lambda t: ("green", "abc", "PASS 1/1"))
    RD.tick(CFG, apply=False, fx=fx, now=NOW)
    fx["held"] = lambda: True
    RD.tick(CFG, apply=True, fx=fx, now=NOW)
    check("a-dry-or-held-pass-reruns-nothing", not calls["rerun"] and not calls["close"] and not calls["launch"], calls)


def t_a_red_fix_run_is_no_mods_run():
    by_item = {"unit": "u-item", "item": "RIMMANDRAKE_AUTOBUILD_PYRELANDS_ONE_BAR_LEFT"}
    recs = [dict(BUILD, env={"RM_CONTROL_MOD": "Pyrelands", "RM_CONTROL_STAGE": "build"}),
            by_item,
            {"unit": "u-fix", "item": "SELFTEST_FIX_PYRELANDS_FIREFOAM_SCENE_CTWJ"},
            {"unit": "u-cop", "item": "NIGHTLY_COP_FIX_PYRELANDS_WIND_BURN_ABCD"},
            {"unit": "u-lane", "item": "RIMMANDRAKE_FIX_PYRELANDS_PAGE_TYPO", "next_act_owner": "list_dispatch"},
            {"unit": "u-said", "item": "RIMMANDRAKE_ODD_NAME", "env": {"RM_CONTROL_MOD": "FlowWorks",
                                                                      "RM_CONTROL_STAGE": "blind"}},
            {"unit": "u-ended", "item": "RIMMANDRAKE_AUTOBUILD_FLOWWORKS_ONE_BAR_LEFT"}]
    got = RD.mod_runs(MODS, records=recs, status=lambda r: "finished" if r["unit"] == "u-ended" else "running")
    check("a-red-fix-run-is-no-mods-run",
          got == {"Pyrelands": [BUILD, by_item], "FlowWorks": [{"unit": "u-said", "item": "RIMMANDRAKE_ODD_NAME"}]}, got)


def t_a_test_belongs_to_the_mod_nightly_scope_names():
    got = [RD.test_mod(t, MODS) for t in (PYR, "src/RimMandrake/Pyrelands/deep/selftest_x.py", PIPE,
                                          "src/RimMandrake/Utils/selftest_flowworks_lint.py",
                                          "src/RimMandrake/Utils/selftest_flowworks.py",
                                          "src/RimMandrake/Utils/selftest_flowworksx.py",
                                          "src/RimMandrake/Utils/selftest_run_selftests.py")]
    check("a-test-belongs-to-the-mod-nightly-scope-names",
          got == ["Pyrelands", "Pyrelands", None, "FlowWorks", "FlowWorks", None, None], got)


class _R:
    def __init__(self, rc, out):
        self.returncode, self.stdout, self.stderr = rc, out, ""


def fake_runner(head, main, rc, out):
    def run(argv, **kw):
        if argv[0] == "git":
            return _R(0, (head if argv[-1] == "HEAD" else main) + "\n")
        return _R(rc, out)
    return run


def t_a_rerun_green_needs_every_test_pass_on_origin_main():
    two = ["a.py", "b.py"]
    cases = [
        (fake_runner("s1", "s1", 0, "PASS 2/2  FAIL 0/2  (wall 3s)\nRESULT: GREEN (green = FAIL 0 and CRASH 0)"), "green"),
        (fake_runner("s1", "s1", 0, "PASS 1/2  FAIL 0/2  UNMEASURED 1/2\nRESULT: GREEN (green = FAIL 0 and CRASH 0)"),
         "unmeasured"),
        (fake_runner("s0", "s1", 0, "PASS 2/2\nRESULT: GREEN (green = FAIL 0 and CRASH 0)"), "unmeasured"),
        (fake_runner("s1", "s1", 1, "PASS 1/2  FAIL 1/2\nRESULT: RED (green = FAIL 0 and CRASH 0)"), "red"),
        (fake_runner("s1", "s1", 2, "usage"), "unmeasured"),
    ]
    got = [RD.rerun(two, root="/nowhere", runner=r)[0] for r, _ in cases]

    def hang(argv, **kw):
        if argv[0] == "git":
            return _R(0, "s1\n")
        raise subprocess.TimeoutExpired(argv, kw.get("timeout"))
    got.append(RD.rerun(two, root="/nowhere", runner=hang)[0])
    check("a-rerun-green-needs-every-test-pass-on-origin-main",
          got == [w for _, w in cases] + ["unmeasured"], got)


def t_the_older_decisions_hold():
    # budget: danger=a hung selftest_red_dispatch.py holds this test with no end; longest=0.3s (its row in Utils/pipeline_tests.d/)
    r = subprocess.run([sys.executable, os.path.join(HERE, "selftest_red_dispatch.py")], capture_output=True, text=True,
                       timeout=600, stdin=subprocess.DEVNULL)
    check("the-older-decisions-hold", r.returncode == 0, (r.stdout or "")[-400:])


# ---- a Dispatcher role run that works the red (RIMMANDRAKE_CLAIM_ALARM_AT_ONCE_LANE_FIXED_IT_TWICE) -------------------
# The instance, 2026-11-30: the Operations alarm run rm-role-operations-1796042361 (launched 12:39Z on 8 nightly-red
# alarms, its record naming only the first) fixed and closed SELFTEST_FIX_SCENARIOS_MAP_JJBZ at 12:56Z; its ledger
# reached origin at 13:01Z; red_dispatch launched an Opus fixer on the same item at 13:00Z (452 s, no code changed).
OPS_A, OPS_B = "SELFTEST_FIX_BATCH_READS_KKOK", "SELFTEST_FIX_SCENARIOS_MAP_JJBZ"


def ops_alarm_registry(state_after=None):
    """-> (the Dispatcher's runs.json registry after a real Operations alarm launch on OPS_A and OPS_B, launch time).
    The real role_launch.decide_roles and dispatcher.execute, with a fake systemd-run; state_after(run) may edit the run
    record before the registry is taken (an ended run, a planted fault)."""
    import selftest_dispatcher as SD
    import role_launch as RL
    import dispatcher as D
    t = SD.at_local("12:00")
    op = SD.operations(runs_local=["07:30"], economy_pass_local=None)
    al = {"a1": {"state": "OPEN", "item": OPS_A}, "a2": {"state": "OPEN", "item": OPS_B}}
    st = {"roles": {"Operations": {"done": {}, "runs": []}}, "seats": {}, "wakes": [], "recovers": [], "alarms": {}}
    acts = []
    RL.decide_roles({"roles": [op]}, st, SD.robs(SD.ops_status(t, alarms=al)), t, lambda **kw: acts.append(kw), set(),
                    None)
    acts = [a for a in acts if a.get("do") == "role_launch"]
    if len(acts) != 1 or acts[0].get("mode") != "alarm":
        raise AssertionError("the fixture made no Operations alarm launch: %r" % [(a.get("do"), a.get("why"))
                                                                               for a in acts])
    fx = {"role_launch": lambda *a, **k: (True, "unit started", {}), "off": lambda p: None, "paused": lambda: None,
          "lock": lambda: None, "note": lambda i, x: (True, ""), "publish": lambda n: "p", "persist": lambda: None}
    D.execute(acts, SD.sched(roles=[op]), st, os.path.join(TMP, "dispatcher_root"), True, t, fx)
    runs = st["roles"]["Operations"]["runs"]
    if len(runs) != 1:
        raise AssertionError("the fixture's launch left %d run records" % len(runs))
    if state_after:
        state_after(runs[0])
    return {"roles": D.running_runs(st), "saved_at": t}, t


def role_world(registry, now):
    fx, calls, facts = world({OPS_A: [PIPE], OPS_B: [PIPE.replace("alpha", "scenarios_map")]})
    facts["role_runs"] = RD.role_works(registry, [OPS_A, OPS_B], now)
    return fx, calls, facts


def t_a_red_that_a_live_role_run_works_starts_no_fixer():
    reset()
    reg, t = ops_alarm_registry()
    fx, calls, _ = role_world(reg, t + 1200)
    rd = RD.tick(CFG, apply=True, fx=fx, now=t + 1200)
    dec = {i: rd["items"][i]["decision"] for i in (OPS_A, OPS_B)}
    check("a-red-that-a-live-role-run-works-starts-no-fixer",
          not calls["launch"] and not calls["rerun"] and dec == {OPS_A: "role_live", OPS_B: "role_live"}
          and "rm-role-operations-" in rd["items"][OPS_B]["why"], (dec, rd["items"].get(OPS_B), calls))


def t_the_role_run_ended_the_fixer_starts():
    out = []
    for plant in (lambda r: r.update(state="done"),          # the run ended: the registry drops it
                  lambda r: r.pop("seen", None)):            # planted fault: the record names only its first key
        reset()
        reg, t = ops_alarm_registry(plant)
        fx, calls, _ = role_world(reg, t + 1200)
        for k in range(2):      # one rerun a tick: the second red reruns and launches on the next tick
            RD.tick(CFG, apply=True, fx=fx, now=t + 1200 + 600 * k)
        out.append(sorted(calls["launch"]))
    check("the-role-run-ended-the-fixer-starts", out == [[OPS_A, OPS_B], [OPS_B]], out)


def t_a_role_run_past_its_longest_run_holds_nothing():
    reset()
    reg, t = ops_alarm_registry()
    run = reg["roles"]["Operations"]["runs"][0]
    late = t + float(run.get("run_max_s") or 0) + RD.ROLE_STALE_GRACE_S + 1
    got = RD.role_works(reg, [OPS_A, OPS_B], late)
    held = RD.role_works(reg, [OPS_A, OPS_B], t + 60)
    check("a-role-run-past-its-longest-run-holds-nothing",
          got == {} and sorted(held) == [OPS_A, OPS_B], (got, held))


def t_an_unreadable_role_registry_launches_nothing():
    reset()
    fx, calls, facts = world({OPS_B: [PIPE]})
    facts.update(role_runs=None, role_runs_why="OSError: runs.json is not JSON")
    rd = RD.tick(CFG, apply=True, fx=fx, now=NOW)
    r = rd["items"][OPS_B]
    d = tempfile.mkdtemp(prefix="role_registry_", dir=TMP)
    absent = RD.read_role_registry(d)
    with open(os.path.join(d, "runs.json"), "w", encoding="utf-8") as f:
        f.write("{not json")
    try:
        RD.read_role_registry(d)
        bad = "read"
    except OSError as e:
        bad = "OSError: %s" % e
    check("an-unreadable-role-registry-launches-nothing",
          not calls["launch"] and r["decision"] == "blind" and "runs.json is not JSON" in r["why"]
          and absent == {"roles": {}} and bad.startswith("OSError"), (r, absent, bad))


def bundle_store(state, members):
    """-> {id: record} as work_bundle.all_bundles reads it: one real new_record, in `state`."""
    import work_bundle as WB
    rec = WB.new_record("cause:RIMMANDRAKE_KEEP_ROLE_NOTES_ON_ONE_LIVE_ITEM", list(members), "test", "workshop", NOW - 60)
    rec["state"] = state
    rec["units"] = [{"kind": "launch", "unit": "rm-detached-bench-the-bundle-lead-1797258465", "at": NOW - 50}]
    return {rec["id"]: rec}


def bundle_tick(reds, read_bundles):
    """Run a tick through the real gatherer with an offline bundle reader and fake acts."""
    from unittest import mock
    import ops_watch as OW
    import work_bundle as WB
    import detached_helper as DH

    fx, calls, facts = world(reds)
    del fx["facts"]
    ops = os.path.join(TMP, "bundle_ops")
    os.makedirs(ops, exist_ok=True)
    alarms = {"NIGHTLY_RED:testing.red_%06d" % k: alarm(item, tests)
              for k, (item, tests) in enumerate(sorted(reds.items()))}
    with open(os.path.join(ops, "alarms.json"), "w", encoding="utf-8") as f:
        json.dump(alarms, f)

    with mock.patch.object(OW, "ops_dir", return_value=ops), mock.patch.object(WB, "all_bundles", read_bundles), \
            mock.patch.object(DH, "all_records", lambda **kwargs: iter(())):
        with mock.patch.multiple(RD, ledger_items=lambda ids: facts["items"], night_details=lambda: {},
                                 detached_runs=lambda ids, records=None: {}, concept_mods=lambda: MODS,
                                 mod_runs=lambda mods, records=None: {},
                                 game_pause_fact=lambda: {"on": False}, read_role_registry=lambda: {"roles": {}}):
            return RD.tick(CFG, apply=True, fx=fx, now=NOW), calls


def t_a_red_that_a_live_work_bundle_holds_starts_no_fixer():
    out = {}
    for state in ("launching", "live", "restarting"):
        reset()
        rd, calls = bundle_tick({OPS_A: [PIPE], OPS_B: [PIPE.replace("alpha", "scenarios_map")]},
                                lambda: bundle_store(state, ["SOME_LEAD", OPS_A]))
        row = rd["items"][OPS_A]
        out[state] = (row["decision"], rd["items"][OPS_B]["decision"], calls["launch"], calls["rerun"], row.get("why", ""))
    held = all(decision == "bundle" and other == "launched" and launches == [OPS_B]
               and reruns == [[PIPE.replace("alpha", "scenarios_map")]]
               and "WB-cause-RIMMANDRAKE-KEEP-ROLE-NOTES-ON-ONE-LIVE-ITEM-" in why
               and "rm-detached-bench-the-bundle-lead-1797258465" in why
               for decision, other, launches, reruns, why in out.values())

    reset()
    rd, calls = bundle_tick({OPS_A: [PIPE]}, lambda: bundle_store("done", ["SOME_LEAD", OPS_A]))
    ended = rd["items"][OPS_A]["decision"] == "launched" and calls["launch"] == [OPS_A] and calls["rerun"] == [[PIPE]]
    check("a-red-that-a-live-work-bundle-holds-starts-no-fixer", held and ended, (out, rd["items"], calls))


def t_an_unreadable_bundle_store_launches_nothing():
    reset()

    def unreadable():
        raise json.JSONDecodeError("WB-x.json is not JSON", "", 0)

    rd, calls = bundle_tick({OPS_B: [PIPE]}, unreadable)
    r = rd["items"][OPS_B]
    check("an-unreadable-bundle-store-launches-nothing",
          not calls["launch"] and not calls["rerun"] and r["decision"] == "blind" and "WB-x.json is not JSON" in r["why"], r)


def t_a_red_in_a_mod_the_game_work_pause_holds_starts_no_fixer():
    """His game work pause holds the fixer of a red whose tests are in a mod outside its advancing list (that is the mod's
    game work); a pipeline red and a red of an advancing mod still launch; a pause that cannot be read launches no fixer
    for a mod's red. Read through the ticket lane's reader and rule (list_dispatch._game_pause_setting, game_work). The
    nightly set holds ExplosiveKnockback and GimmeSomeSlack, which do not advance (2026-11-30,
    RIMMANDRAKE_CENSUS_WORK_STARTERS_EACH_READS_WHAT_BINDS_IT)."""
    gss = "src/RimMandrake/GimmeSomeSlack/selftest_gss_cord.py"
    on = {"on": True, "reason": "one mod at a time", "advancing_mods": ["Pyrelands"]}
    reds = {"SELFTEST_FIX_GSS_CORD_ROWS_ABCD": [gss], "SELFTEST_FIX_ALPHA_PIPE_EFGH": [PIPE],
            "SELFTEST_FIX_PYRELANDS_WIND_BURN_ROWS_GKLH": [PYR]}
    reset()
    fx, calls, facts = world(reds)
    facts["mods"] = MODS + ["GimmeSomeSlack"]
    facts["game_pause"] = on
    rd = RD.tick(CFG, apply=True, fx=fx, now=NOW)
    r = rd["items"]["SELFTEST_FIX_GSS_CORD_ROWS_ABCD"]
    pyr = rd["items"]["SELFTEST_FIX_PYRELANDS_WIND_BURN_ROWS_GKLH"]["decision"]    # one rerun a tick: it may wait
    ok = (r["decision"] == "game_paused" and "GimmeSomeSlack" in r["why"]
          and "SELFTEST_FIX_ALPHA_PIPE_EFGH" in calls["launch"] and pyr in ("launched", "rerun_next")
          and [gss] not in calls["rerun"])
    reset()
    fx, calls2, facts = world({"SELFTEST_FIX_GSS_CORD_ROWS_ABCD": [gss]})
    facts["mods"] = MODS + ["GimmeSomeSlack"]
    facts["game_pause"] = {"could_not_look": "could not look whether game work is paused: bad json"}
    r2 = RD.tick(CFG, apply=True, fx=fx, now=NOW)["items"]["SELFTEST_FIX_GSS_CORD_ROWS_ABCD"]
    ok = ok and r2["decision"] == "game_paused" and "could not look" in r2["why"] and not calls2["launch"]
    reset()
    fx, calls3, facts = world({"SELFTEST_FIX_GSS_CORD_ROWS_ABCD": [gss]})
    facts["mods"] = MODS + ["GimmeSomeSlack"]
    facts["game_pause"] = dict(on, on=False)
    RD.tick(CFG, apply=True, fx=fx, now=NOW)
    ok = ok and calls3["launch"] == ["SELFTEST_FIX_GSS_CORD_ROWS_ABCD"]
    # gather reads the pause through the lane's reader; a raise is could-not-look, never off
    import list_dispatch as LD
    from unittest import mock
    with mock.patch.object(LD, "_game_pause_setting", lambda path=None: on):
        g1 = RD.game_pause_fact()
    with mock.patch.object(LD, "_game_pause_setting", lambda path=None: (_ for _ in ()).throw(ValueError("bad"))):
        g2 = RD.game_pause_fact()
    ok = ok and g1 == on and "could_not_look" in g2
    check("a-red-in-a-mod-the-game-work-pause-holds-starts-no-fixer", ok, (r, calls, r2, g1, g2))



def t_gather_reads_run_records_once():
    from pathlib import Path
    from contextlib import ExitStack
    from unittest import mock
    import copy
    import hashlib
    import control as C
    import detached_helper as DH
    import ops_watch as OW
    import run_void as RV
    import work_bundle as WB
    saved = json.loads((Path(HERE) / "fixtures/red_dispatch_gather_records.json").read_text())
    records = saved["records"]
    iid = records[0]["item"]
    current = records
    calls = []
    torn = []

    def read_records(root=None, unreadable=None, **kwargs):
        calls.append(1)
        def gen():
            yield from copy.deepcopy(current)
            if unreadable:
                for name in torn:
                    unreadable(name)
        return gen()

    with tempfile.TemporaryDirectory() as directory, ExitStack() as stack:
        Path(directory, "alarms.json").write_text(json.dumps({"NIGHTLY_RED:testing.red_recorded": alarm(iid, [PIPE])}))
        for obj, name, value in (
            (OW, "ops_dir", lambda: directory),
            (DH, "all_records", read_records),
            (DH, "live_status", lambda r: r["status"]),
            (RV, "active", lambda: {}),
            (RV, "system_cause", lambda r: None),
            (C, "run_stop", lambda unit: None),
            (RD, "ledger_items", lambda ids: {i: {"state": "proposed"} for i in ids}),
            (RD, "concept_mods", lambda: list(MODS)),
            (RD, "night_details", lambda: {}),
            (RD, "game_pause_fact", lambda: None),
            (RD, "read_role_registry", lambda: {"roles": {}}),
            (WB, "all_bundles", lambda: {}),
        ):
            stack.enter_context(mock.patch.object(obj, name, value))
        got = RD.gather()
        digest = hashlib.sha256(json.dumps(got, sort_keys=True).encode()).hexdigest()
        check("gather-reads-run-records-once: recorded facts preserved",
              digest == saved["expected_facts_sha256"], (digest, got))
        check("gather-reads-run-records-once: exactly one scan", len(calls) == 1, len(calls))
        # A single-use all_records iterator must feed both red ownership and live mod ownership in one scan.
        calls.clear()
        current = copy.deepcopy(records)
        current[1]["status"] = "running"
        live = RD.gather()
        want_mod = {"Pyrelands": [{"unit": records[1]["unit"], "item": records[1]["item"]}]}
        check("gather-reads-run-records-once: single scan feeds both runs and mod_runs",
              live["runs"] == got["runs"] and live["mod_runs"] == want_mod and len(calls) == 1,
              (live["runs"], live["mod_runs"], len(calls)))
        # The next gather sees fresh input, including a torn record: no persistent snapshot.
        calls.clear()
        torn.append("rm-detached-torn.json")
        bad = RD.gather()
        check("gather-reads-run-records-once: torn record remains blind",
              bad["mods"] is None and bad["mod_runs"] is None
              and "rm-detached-torn.json" in bad["mod_runs_why"] and len(calls) == 1, bad)


def main():
    tests = (t_gather_reads_run_records_once,
             t_a_red_green_on_rerun_starts_no_fixer_and_closes_its_item,
             t_a_red_in_a_mod_with_a_live_build_run_starts_no_fixer_and_notes_the_run,
             t_the_run_is_noted_once_not_once_per_tick,
             t_a_red_in_a_finished_mod_with_no_live_run_still_starts_its_fixer,
             t_the_run_ended_the_fixer_starts,
             t_a_red_or_unmeasured_rerun_still_launches,
             t_unreadable_run_records_launch_nothing,
             t_one_rerun_a_tick,
             t_a_refused_close_is_not_sent_again,
             t_a_dry_or_held_pass_reruns_nothing,
             t_a_red_fix_run_is_no_mods_run,
             t_a_test_belongs_to_the_mod_nightly_scope_names,
             t_a_rerun_green_needs_every_test_pass_on_origin_main,
             t_the_older_decisions_hold,
             t_a_red_that_a_live_role_run_works_starts_no_fixer,
             t_the_role_run_ended_the_fixer_starts,
             t_a_role_run_past_its_longest_run_holds_nothing,
             t_an_unreadable_role_registry_launches_nothing,
             t_a_red_in_a_mod_the_game_work_pause_holds_starts_no_fixer,
             t_a_red_that_a_live_work_bundle_holds_starts_no_fixer,
             t_an_unreadable_bundle_store_launches_nothing)
    for t in tests:
        try:
            t()
        except Exception as e:  # noqa: BLE001  a test that raises is a FAIL, named
            check(t.__name__[2:].replace("_", "-"), False, "%s: %s" % (type(e).__name__, e))
    print("RESULT: %s (%d fail)" % ("GREEN" if not FAILS else "RED", len(FAILS)))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
