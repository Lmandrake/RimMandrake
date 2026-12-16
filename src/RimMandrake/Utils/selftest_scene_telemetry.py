#!/usr/bin/env python3
"""selftest_scene_telemetry.py - the promises of design/specs/2026-12-15-scene-telemetry/boundary.md §Telemetry.

Each t_<name> is one promise. No game: calls, replies, times, the site journal and Player.log are fed by hand.
    python3 src/RimMandrake/Utils/selftest_scene_telemetry.py
"""
import atexit
import contextlib
import io
import json
import os
import shutil
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

TMP = tempfile.mkdtemp(prefix="scene_telemetry_test_")
atexit.register(shutil.rmtree, TMP, True)
os.environ["RM_SITE_WATCH_DIR"] = os.path.join(TMP, "site")
os.environ["RM_SCENE_TELEMETRY_DIR"] = os.path.join(TMP, "store")
import scene_telemetry as ST  # noqa: E402

CLOCK = [1000.0]
ST._now = lambda: CLOCK[0]
LOG = os.path.join(TMP, "Player.log")
with open(LOG, "w") as f:
    f.write("old line\nException in old: before the run\n")
ST.PLAYER_LOG = LOG
PORT = 5999


def journal(rows):
    os.makedirs(os.environ["RM_SITE_WATCH_DIR"], exist_ok=True)
    with open(os.path.join(os.environ["RM_SITE_WATCH_DIR"], "port_%d.jsonl" % PORT), "w") as f:
        for r in rows:
            f.write(json.dumps(r) + "\n")


QUIET = {"source": "site_census", "maps": [{"id": 0, "hostiles": [], "lords": [], "threats": [], "fires": 0,
                                           "colonists": [], "conditions": []}], "storyteller": False, "queued": 0}


class Client(object):
    port = PORT


def feed(run_calls):
    """run_calls: [(tool, params, read_only, t0, t1, out, exc)] through the funnel's hook."""
    for tool, params, ro, t0, t1, out, exc in run_calls:
        ST.note(tool, params, ro, t0, t1, out=out, exc=exc, client=Client())


def mods_reply():
    return {"success": True, "loadedSessionHash": "h1", "activeMods": [
        {"packageId": "Ludeon.RimWorld", "activeLoadOrder": 0}, {"packageId": "RM.GimmeSomeSlack", "activeLoadOrder": 1}]}


def a_run(staged_found=True, mod_fail=False, quiet=True, pawns=None):
    """One scene: a load, a mod-list read, a stage, a clock advance, two reads (one paused, one after unpausing), a
    capture. pawns: {pawn id: (pawn_need reply or exception, pawn_break_thresholds reply or exception)}, read with
    check_needs before the end. -> the record."""
    CLOCK[0] = 1000.0
    journal([dict(QUIET, at=1001.0, tick=100)] if quiet else [])
    ST.begin("sc_test", mod="GimmeSomeSlack", port=PORT)
    feed([
        ("rimworld/load_game", {"name": "S"}, False, 1000.0, 1004.0, {"success": True}, None),
        ("rimworld/get_mod_configuration_status", {}, True, 1004.0, 1004.1, mods_reply(), None),
        ("jawa/spawn_thing", {"def": "RM_ShockFloor"}, False, 1004.1, 1004.5, {"success": True}, None),
        ("rimworld/pause_game", {}, False, 1004.5, 1004.6, {"success": True}, None),
        ("jawa/safe_advance", {"ticks": 250}, False, 1004.6, 1006.6, {"success": True, "tickFrom": 100, "tickTo": 350}, None),
        ("jawa/list_things", {"rect": "1,1,1,1"}, True, 1008.6, 1008.7, {"success": True, "things": []}, None),
        ("rimworld/set_time_speed", {"speed": "Normal"}, False, 1008.7, 1008.8, {"success": True}, None),
        ("rimbridge/get_bridge_status", {}, True, 1010.8, 1010.9, {"state": {"tick": 470, "paused": False}}, None),
        ("rimworld/take_screenshot", {}, False, 1010.9, 1011.4, {"success": True}, None),
    ])
    with open(LOG, "a") as f:
        f.write("Exception in RM_Thing.Tick: boom\n  at Verse.X()\nordinary line\n")
    queries = []

    def list_things(tool, **params):
        queries.append((tool, params.get("rect")))
        return {"success": True, "things": [
            {"def": "RM_ShockFloor", "position": {"x": 5 if staged_found else 6, "y": 0, "z": 6}},
            {"def": "RM_ShockFloor", "position": {"x": 7, "y": 0, "z": 9}}]}

    ST.check_staged(list_things, [{"name": "floor", "def": "RM_ShockFloor", "cell": [5, 6]},
                                  {"name": "other", "def": "RM_ShockFloor", "cell": [7, 9]}])
    assert queries == [("jawa/list_things", "5,6,3,4")], queries
    if pawns is not None:
        def needs_call(tool, **params):
            got = pawns[params["pawn"]][0 if tool == ST.NEED_TOOL else 1]
            if isinstance(got, Exception):
                raise got
            return got
        ST.check_needs(needs_call, sorted(pawns))
    if mod_fail:
        ST.fault("SF1_live_floor_sparks: live 0 of 4", "MOD", reading={"live": 0, "total": 4})
    CLOCK[0] = 1012.0
    path = ST.end("FAIL" if mod_fail else "PASS")
    with open(path) as f:
        return json.load(f)


def t_each_call_lands_in_its_step():
    rec = a_run()
    s = rec["steps"]
    for step, seconds in {"load": 4.0, "stage": 0.4, "wait": 2.2, "read": 0.3, "capture": 0.5}.items():
        assert abs(s[step]["wall_s"] - seconds) < 1e-6, (step, s[step])
    assert s["load"]["calls"] == 1, s["load"]
    assert s["stage"]["calls"] == 1, s["stage"]
    assert s["wait"]["calls"] == 3 and s["wait"]["ticks"] == 250, s["wait"]
    assert s["capture"]["calls"] == 1, s["capture"]
    assert s["read"]["calls"] == 3, s["read"]      # the mod list and two reads (check_staged's fake call is not the funnel)
    assert rec["ticks"]["first"] == 350 and rec["ticks"]["last"] == 470, rec["ticks"]
    assert [x[1] for x in rec["speeds"]] == ["Paused", "stepped", "Normal"], rec["speeds"]
    assert rec["mods"]["packages"] == ["ludeon.rimworld", "rm.gimmesomeslack"], rec["mods"]


def t_paused_polling_time_is_measured():
    rec = a_run()
    # paused from the pause_game reply (1004.6) to the speed call's end (1008.8), less the 2 s inside safe_advance:
    # 1006.6 -> 1008.6 gap 2.0 + list_things 0.1 + set_time_speed 0.1 = 2.2 s
    assert abs(rec["paused_polling_s"] - 2.2) < 1e-6, rec["paused_polling_s"]
    assert rec["running_s"] > 2.0, rec["running_s"]


def t_reads_carry_their_pause_state():
    rec = a_run()
    assert rec["reads_by_pause"]["paused"] == 1 and rec["reads_by_pause"]["running"] == 1, rec["reads_by_pause"]


def t_a_failed_call_is_printed_at_once_and_recorded():
    CLOCK[0] = 2000.0
    ST.begin("sc_fail", port=PORT)
    failures = [
        (("jawa/thing_read", {}, True, 2000.0, 2060.0, None, TimeoutError("timed out after 60 s")), "timeout", "timed out after 60 s"),
        (("jawa/spawn_thing", {}, False, 2060.0, 2060.1, {"success": False, "message": "cell blocked"}, None), "refused", "cell blocked"),
        (("jawa/x", {}, True, 2060.1, 2060.2, None, ConnectionResetError("reset")), "error", "reset"),
    ]
    for call, outcome, reason in failures:
        with contextlib.redirect_stderr(io.StringIO()) as err:
            feed([call])
        lines = err.getvalue().splitlines()
        assert len(lines) == 1 and "CALL %s %s" % (outcome.upper(), call[0]) in lines[0] and reason in lines[0], lines
    CLOCK[0] = 2061.0
    with contextlib.redirect_stderr(io.StringIO()):
        rec = json.load(open(ST.end()))
    outs = [(c["tool"], c["outcome"]) for c in rec["calls_failed"]]
    assert outs == [("jawa/thing_read", "timeout"), ("jawa/spawn_thing", "refused"), ("jawa/x", "error")], outs
    assert rec["reading"]["state"] == ST.TEST_FAULT and "timing" in rec["reading"]["kind"], rec["reading"]


def t_failed_clock_controls_do_not_invent_measurements():
    CLOCK[0] = 2100.0
    with contextlib.redirect_stderr(io.StringIO()):
        ST.begin("sc_clock", port=PORT)
        feed([
            ("rimbridge/get_bridge_status", {}, True, 2100, 2101, {"paused": False}, None),
            ("rimworld/pause_game", {}, False, 2101, 2102, None, TimeoutError()),
            ("jawa/list_things", {}, True, 2103, 2104, {"things": []}, None),
            ("rimworld/step_game_ticks", {"ticks": 600}, False, 2104, 2105, None, TimeoutError()),
            ("jawa/set_game_speed", {"speed": "Paused"}, False, 2105, 2106, {"success": False}, None),
        ])
        CLOCK[0] = 2107.0
        with open(ST.end()) as f:
            rec = json.load(f)
    wait = rec["steps"]["wait"]
    assert (rec["reads_by_pause"]["running"], rec["paused_polling_s"], rec["speeds"],
            wait["ticks"], wait["ticks_unread"]) == (1, 0, [], 0, 1), (rec["reads_by_pause"], rec["speeds"], wait)
    assert rec["calls_failed_total"] == 3


def t_a_fault_is_printed_at_once_with_its_reason():
    CLOCK[0] = 3000.0
    ST.begin("sc_f", port=PORT)
    err = io.StringIO()
    with contextlib.redirect_stderr(err):
        ST.fault("pawn b walked off during pawn a's order", "SCENE", reading={"pawn": "b", "job": "Wander"})
        ST.fault("second", "MOD")
    assert "FAULT sc_f | SCENE" in err.getvalue() and "walked off" in err.getvalue() and '"job": "Wander"' in err.getvalue()
    feed([("jawa/x", {}, True, 3000.0, 3000.1, {"success": True}, None)])
    with contextlib.redirect_stderr(io.StringIO()):
        rec = json.load(open(ST.end()))
    assert rec["first_fault"]["class"] == "SCENE" and len(rec["faults"]) == 2, rec["faults"]


def t_a_missing_staged_thing_is_a_staging_fault():
    err = io.StringIO()
    with contextlib.redirect_stderr(err):
        rec = a_run(staged_found=False)
    assert "FAULT sc_test | STAGING" in err.getvalue(), err.getvalue()
    assert [(r["name"], r["found"]) for r in rec["staged"]] == [("floor", False), ("other", True)], rec["staged"]
    assert rec["reading"]["state"] == ST.TEST_FAULT and rec["reading"]["kind"] == "staging", rec["reading"]
    assert rec["reading"]["facts"][0]["key"] == "staged_missing:floor"


def t_the_reading_tells_staging_from_mod():
    with contextlib.redirect_stderr(io.StringIO()):
        staging = a_run(staged_found=False, mod_fail=True)
        mod = a_run(staged_found=True, mod_fail=True)
        blind = a_run(staged_found=True, mod_fail=True, quiet=False)
        saved_log = ST.PLAYER_LOG
        ST.PLAYER_LOG = os.path.join(TMP, "no_such_player.log")
        try:
            log_blind = a_run(staged_found=True, mod_fail=True, quiet=True)
        finally:
            ST.PLAYER_LOG = saved_log
    assert staging["reading"]["state"] == ST.TEST_FAULT and staging["reading"]["kind"] == "staging"
    assert mod["reading"]["state"] == ST.NO_TEST_FAULT, mod["reading"]
    assert mod["log_errors"]["count"] == 1 and "RM_Thing.Tick" in mod["log_errors"]["first"][0], mod["log_errors"]
    assert blind["reading"]["state"] == ST.CANNOT_TELL and any(u.startswith("site:") for u in blind["reading"]["unread"])
    reading = log_blind["reading"]
    assert reading["state"] == ST.CANNOT_TELL, reading
    assert any(u.startswith("log:") and "Player.log" in u for u in reading["unread"]), reading
    assert mod["first_fault"]["class"] == "MOD"


def need_reply(food_pct, mood=0.6):
    rows = [{"need": "Food", "level": food_pct * 1.2, "pct": food_pct}, {"need": "Rest", "level": 0.9, "pct": 0.9}]
    if mood is not None:
        rows.append({"need": "Mood", "level": mood, "pct": mood})
    return {"success": True, "action": "list", "needs": rows, "ticksGame": 500}


def break_reply(mood, minor=0.35):
    return {"success": True, "curMood": mood, "thresholdMinor": minor, "thresholdMajor": minor - 0.15,
            "thresholdExtreme": minor - 0.3, "marginToMinor": mood - minor, "minorIsImminent": mood < minor,
            "majorIsImminent": False, "extremeIsImminent": False, "ticksGame": 500}


def t_a_starving_or_breaking_pawn_is_a_site_fault():
    fed = {"P1": (need_reply(0.8), break_reply(0.6)),
           "Boomalope7": (need_reply(0.5, mood=None), {"success": False, "message": "Pawn has no mental breaker (animals and mechs may not)."})}
    starving = dict(fed, P1=(need_reply(0.0), break_reply(0.6)))
    breaking = dict(fed, P1=(need_reply(0.8), break_reply(0.2)))
    blind = dict(fed, P1=(TimeoutError("timed out after 60 s"), TimeoutError("timed out after 60 s")))
    break_blind = dict(fed, P1=(need_reply(0.8), {"success": False, "message": "Pawn not spawned"}))
    with contextlib.redirect_stderr(io.StringIO()):
        quiet = a_run(mod_fail=True, pawns=fed)
        cannot = a_run(mod_fail=True, pawns=blind)
        cannot_break = a_run(mod_fail=True, pawns=break_blind)
    with contextlib.redirect_stderr(io.StringIO()) as hungry_err:
        hungry = a_run(mod_fail=True, pawns=starving)
    with contextlib.redirect_stderr(io.StringIO()) as broken_err:
        broken = a_run(mod_fail=True, pawns=breaking)
    for err, condition in ((hungry_err, "starving"), (broken_err, "breaking")):
        lines = [line for line in err.getvalue().splitlines() if "HUNGER" in line]
        assert len(lines) == 1 and "P1 " + condition in lines[0], lines
    assert quiet["hunger"]["state"] == "READ" and quiet["reading"]["state"] == ST.NO_TEST_FAULT, (quiet["hunger"], quiet["reading"])
    rows = {r["pawn"]: r for r in quiet["hunger"]["pawns"]}
    assert rows["P1"]["food_pct"] == 0.8 and rows["P1"]["break_minor"] == 0.35 and rows["P1"]["breaking"] is False, rows
    assert rows["Boomalope7"]["break"] == "n/a" and "unread" not in rows["Boomalope7"], rows   # an animal has no break line
    for rec, key in ((hungry, "hunger:starving:P1"), (broken, "hunger:breaking:P1")):
        r = rec["reading"]
        assert r["state"] == ST.TEST_FAULT and r["kind"] == "site", r
        assert [f["key"] for f in r["facts"]] == [key], r["facts"]
    r = cannot["reading"]
    assert r["state"] == ST.CANNOT_TELL and any(u.startswith("hunger: P1") for u in r["unread"]), r
    rb = cannot_break["reading"]
    assert rb["state"] == ST.CANNOT_TELL and any(u.startswith("hunger: P1") for u in rb["unread"]), rb
    # the funnel's own need replies are read too, and the newest reading of a pawn decides: a starving colonist that the
    # calm fed (site_calm -> bland_world.feed_colonists: a list, then a set whose reply holds the needs after) reads fed
    CLOCK[0] = 5500.0   # before t_the_store_is_bounded's starts (6000+), after t_the_look_finds_the_scene_record's cut (5000)
    with contextlib.redirect_stderr(io.StringIO()) as calm_err:
        ST.begin("sc_fed_by_calm", port=PORT)
        feed([("jawa/pawn_need", {"pawn": "C1", "action": "list"}, True, 5500.0, 5500.1, need_reply(0.0), None),
              ("jawa/pawn_need", {"pawn": "C1", "action": "list"}, True, 5500.1, 5500.2, need_reply(0.0), None),
              ("jawa/pawn_need", {"pawn": "C1", "action": "need", "need": "Food", "level": 1.0}, False, 5500.2, 5500.3,
               need_reply(1.0), None)])
        CLOCK[0] = 5501.0
        with open(ST.end()) as f:
            fed_by_calm = json.load(f)
    # Repeated polls of the same starving pawn should print only the transition.
    lines = [line for line in calm_err.getvalue().splitlines() if "HUNGER" in line and "C1 starving" in line]
    assert len(lines) == 1, lines
    assert [r["pawn"] for r in fed_by_calm["hunger"]["pawns"]] == ["C1"], fed_by_calm["hunger"]
    assert fed_by_calm["hunger"]["pawns"][0]["starving"] is False, fed_by_calm["hunger"]
    assert not any(f["key"].startswith("hunger:") for f in fed_by_calm["reading"]["facts"]), fed_by_calm["reading"]
    # A break-line reply through the bridge hook alone must also reach the site reading.
    CLOCK[0] = 5502.0
    with contextlib.redirect_stderr(io.StringIO()):
        ST.begin("sc_break_from_hook", port=PORT)
        feed([("jawa/pawn_break_thresholds", {"pawn": "P1"}, True, 5502.0, 5502.1, break_reply(0.2), None)])
        CLOCK[0] = 5503.0
        with open(ST.end()) as f:
            reading = json.load(f)["reading"]
    assert "hunger:breaking:P1" in [fact["key"] for fact in reading["facts"]], reading
    # a run that names no pawn has no hunger fact to need: UNREAD in the record, not a reason for CANNOT TELL
    with contextlib.redirect_stderr(io.StringIO()):
        plain = a_run(mod_fail=True)
    assert plain["hunger"]["state"] == "UNREAD" and plain["reading"]["state"] == ST.NO_TEST_FAULT, plain["reading"]


def t_the_record_is_written_by_the_program_once_per_run():
    folder = os.path.join(os.environ["RM_SCENE_TELEMETRY_DIR"], "port_%d" % PORT)
    before = len(os.listdir(folder)) if os.path.isdir(folder) else 0
    with contextlib.redirect_stderr(io.StringIO()):
        a_run()
        ST.begin("sc_no_call", port=PORT)
        assert ST.end() is None             # a run with no call and no fault writes nothing
    assert len(os.listdir(folder)) == before + 1


def t_the_hook_never_raises():
    class Bad(object):
        @property
        def port(self):
            raise RuntimeError("no")
    ST.note("jawa/x", object(), True, "not a time", None, out=object(), client=Bad())   # must not raise
    with contextlib.redirect_stderr(io.StringIO()):
        ST.end()


def t_the_mod_list_is_read_once_per_run():
    CLOCK[0] = 4000.0
    asked = []

    class Live(Client):
        def call(self, tool, params):
            asked.append(tool)
            out = mods_reply()
            ST.note(tool, params, True, 4000.2, 4000.3, out=out, client=self)    # the funnel notes the read itself
            return out
    with contextlib.redirect_stderr(io.StringIO()):
        ST.begin("sc_mods", port=PORT)
        ST.note("rimworld/load_game", {}, False, 4000.0, 4000.1, out={"success": True}, client=Live())
        assert asked == [], "no read right after a load"
        for _ in range(3):
            ST.note("jawa/list_things", {}, True, 4000.1, 4000.2, out={"success": True}, client=Live())
        rec = json.load(open(ST.end()))
    assert asked == ["rimworld/get_mod_configuration_status"], asked
    assert rec["mods"]["state"] == "READ" and rec["mods"]["session_hash"] == "h1", rec["mods"]

    asked.clear()
    with contextlib.redirect_stderr(io.StringIO()):
        ST.begin("sc_explicit_mods", port=PORT)
        client = Live()
        ST.note("rimworld/get_mod_configuration_status", {}, True, 4000.0, 4000.1, out=mods_reply(), client=client)
        ST.note("jawa/list_things", {}, True, 4000.1, 4000.2, out={"success": True}, client=client)
        with open(ST.end()) as f:
            rec = json.load(f)
    assert asked == [], asked
    assert rec["mods"]["session_hash"] == "h1", rec["mods"]


def t_the_player_log_is_searched_once_per_process():
    # selftest_range_maps.py ran 118 scene runs; a candidate search each (43 ms) cost it 5 s of its 10 s base.
    import rimbridge_client as RC
    searched = []
    old_find, old_log, old_found = RC._player_log_candidates, ST.PLAYER_LOG, list(ST._LOG_FOUND)

    def candidates():
        searched.append(1)
        return [LOG]
    RC._player_log_candidates, ST.PLAYER_LOG = candidates, None
    del ST._LOG_FOUND[:]
    try:
        with contextlib.redirect_stderr(io.StringIO()):
            for _ in range(5):
                ST.begin("sc_logonce", port=PORT)
                assert ST.current().log == LOG, ST.current().log
                ST.end()
    finally:
        RC._player_log_candidates, ST.PLAYER_LOG = old_find, old_log
        ST._LOG_FOUND[:] = old_found
    assert len(searched) == 1, "the candidates were searched %d times in 5 runs" % len(searched)


def t_the_store_is_bounded():
    old = ST.KEEP_RECORDS
    assert old == 400, old
    ST.KEEP_RECORDS = 3
    try:
        paths = []
        with contextlib.redirect_stderr(io.StringIO()):
            for start in range(6000, 6005):
                CLOCK[0] = start
                ST.begin("sc_retention", port=PORT)
                feed([("jawa/list_things", {}, True, start, start + 0.1, {"success": True}, None)])
                CLOCK[0] = start + 0.1
                paths.append(ST.end())
        folder = os.path.dirname(paths[-1])
        kept = {os.path.join(folder, n) for n in os.listdir(folder) if n.endswith(".json")}
        assert kept == set(paths[-3:]), kept
    finally:
        ST.KEEP_RECORDS = old


def t_a_selftest_writes_no_record_to_the_default_store():
    saved = os.environ.pop("RM_SCENE_TELEMETRY_DIR")
    try:
        assert ST._out_dir() == "", ST._out_dir()     # this process's script is selftest_*
    finally:
        os.environ["RM_SCENE_TELEMETRY_DIR"] = saved


def t_the_look_finds_the_scene_record():
    with contextlib.redirect_stderr(io.StringIO()):
        a_run()
    got = ST.for_look(PORT, "sc_test", 5000.0)
    assert got["match"] == "scene" and got["record"]["scene"] == "sc_test", got.get("match")
    other = ST.for_look(PORT, "sc_never_run", 5000.0)
    assert other["match"] == "last run on this game", other["match"]
    assert ST.for_look(4242, "sc_test", 5000.0)["match"] == "none"


# ---- the page's other promises: each runs in its own test file, in its own process (each file sets its own stores)
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
# budget: danger=a sibling test that hangs holds the selftest run with no end; ends no work: each runs in about 1 s
SIBLING_S = 600


def _sibling(rel, name):
    import subprocess
    r = subprocess.run([sys.executable, os.path.join(REPO, rel), "--only", name], capture_output=True, text=True,
                       timeout=SIBLING_S)
    lines = r.stdout.splitlines()
    if rel.endswith(("/selftest_suite_independent_rows.py", "/selftest_split_read.py",
                     "/selftest_pyrelands_comp_independent.py")):
        # The suite prints the selected name, then one indented result per check.
        passed = any(line == name and following.startswith("  ok   ") for line, following in zip(lines, lines[1:]))
    else:
        passed = "ok   " + name in lines
    assert r.returncode == 0 and passed, (r.returncode, r.stdout[-1500:], r.stderr[-800:])  # cut-ok: a failing test's tail; run the file for the whole


def t_a_scene_that_stages_a_pawn_reads_its_hunger():
    _sibling("src/RimMandrake/Utils/selftest_scene_needs_at_close.py", "t_a_scene_that_stages_a_pawn_reads_its_hunger")


def t_each_range_fault_prints_as_it_happens():
    _sibling("src/RimMandrake/Utils/selftest_range_fast_diagnosis.py", "t_each_range_fault_prints_as_it_happens")


def t_each_phase_prints_a_step_line():
    _sibling("src/RimMandrake/Utils/selftest_range_fast_diagnosis.py", "t_each_phase_prints_a_step_line")


def t_a_refusal_carries_its_cause_reading():
    _sibling("src/RimMandrake/Utils/selftest_range_fast_diagnosis.py", "t_a_refusal_carries_its_cause_reading")


def t_a_full_pass_after_faults_needs_a_probe():
    _sibling("src/RimMandrake/Utils/selftest_range_fast_diagnosis.py", "t_a_full_pass_after_faults_needs_a_probe")


def t_an_independent_row_is_scored_after_a_failed_row():
    _sibling("src/RimMandrake/Utils/modcheck/selftest_suite_independent_rows.py", "t_an_independent_row_is_scored_after_a_failed_row")


def t_an_independent_row_stays_unmeasured_after_a_harness_fault():
    _sibling("src/RimMandrake/Utils/modcheck/selftest_suite_independent_rows.py", "t_an_independent_row_stays_unmeasured_after_a_harness_fault")


def t_a_forwarding_wrapper_counts_and_a_kept_flag_does_not():
    _sibling("src/RimMandrake/Utils/selftest_split_read.py", "t_a_forwarding_wrapper_counts_and_a_kept_flag_does_not")


def t_an_independent_row_after_a_fail_gets_its_pre_row_work():
    _sibling("src/RimMandrake/Pyrelands/selftest_pyrelands_comp_independent.py", "t_an_independent_row_after_a_fail_gets_its_pre_row_work")


def t_a_death_stops_independent_rows():
    _sibling("src/RimMandrake/Pyrelands/selftest_pyrelands_comp_independent.py", "t_a_death_stops_independent_rows")


def t_a_step_that_raises_is_its_own():
    _sibling("src/RimMandrake/Utils/selftest_split_read.py", "t_a_step_that_raises_is_its_own")


def t_a_poisoning_fault_still_stops():
    _sibling("src/RimMandrake/Utils/selftest_split_read.py", "t_a_poisoning_fault_still_stops")


def t_a_site_stop_keeps_the_finished_steps():
    _sibling("src/RimMandrake/Utils/selftest_split_read.py", "t_a_site_stop_keeps_the_finished_steps")


def t_an_unread_bar_carries_its_error():
    _sibling("src/RimMandrake/Utils/selftest_split_read.py", "t_an_unread_bar_carries_its_error")


def t_a_step_error_is_a_rehearsal_fault():
    _sibling("src/RimMandrake/Utils/selftest_split_read.py", "t_a_step_error_is_a_rehearsal_fault")


def t_each_split_reader_loses_only_the_raised_steps_bars():
    _sibling("src/RimMandrake/Utils/selftest_split_read.py", "t_each_split_reader_loses_only_the_raised_steps_bars")


def t_the_census_reads_split_declarations():
    _sibling("src/RimMandrake/Utils/selftest_split_read.py", "t_the_census_reads_split_declarations")


def t_the_live_packet_carries_the_telemetry_record():
    _sibling("src/RimMandrake/rimflow/selftest_judge_fault_source.py", "t_the_live_packet_carries_the_telemetry_record")


def t_a_live_refusal_names_its_fault_source():
    _sibling("src/RimMandrake/rimflow/selftest_judge_fault_source.py", "t_a_live_refusal_names_its_fault_source")


def t_a_mod_fault_against_a_test_fault_reading_names_the_fact():
    _sibling("src/RimMandrake/rimflow/selftest_judge_fault_source.py", "t_a_mod_fault_against_a_test_fault_reading_names_the_fact")


def t_a_test_fault_spends_no_trial():
    _sibling("src/RimMandrake/rimflow/selftest_judge_fault_source.py", "t_a_test_fault_spends_no_trial")


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    only = argv[argv.index("--only") + 1] if "--only" in argv else None    # one test, for the page's tests file
    tests = (t_each_call_lands_in_its_step,
             t_paused_polling_time_is_measured,
             t_reads_carry_their_pause_state,
             t_a_failed_call_is_printed_at_once_and_recorded,
             t_failed_clock_controls_do_not_invent_measurements,
             t_a_fault_is_printed_at_once_with_its_reason,
             t_a_missing_staged_thing_is_a_staging_fault,
             t_the_reading_tells_staging_from_mod,
             t_a_starving_or_breaking_pawn_is_a_site_fault,
             t_a_scene_that_stages_a_pawn_reads_its_hunger,
             t_the_record_is_written_by_the_program_once_per_run,
             t_the_hook_never_raises,
             t_the_mod_list_is_read_once_per_run,
             t_the_player_log_is_searched_once_per_process,
             t_the_store_is_bounded,
             t_a_selftest_writes_no_record_to_the_default_store,
             t_the_look_finds_the_scene_record,
             t_each_range_fault_prints_as_it_happens,
             t_each_phase_prints_a_step_line,
             t_a_refusal_carries_its_cause_reading,
             t_a_full_pass_after_faults_needs_a_probe,
             t_an_independent_row_is_scored_after_a_failed_row,
             t_an_independent_row_stays_unmeasured_after_a_harness_fault,
             t_a_forwarding_wrapper_counts_and_a_kept_flag_does_not,
             t_an_independent_row_after_a_fail_gets_its_pre_row_work,
             t_a_death_stops_independent_rows,
             t_a_step_that_raises_is_its_own,
             t_a_poisoning_fault_still_stops, t_a_site_stop_keeps_the_finished_steps,
             t_an_unread_bar_carries_its_error,
             t_a_step_error_is_a_rehearsal_fault,
             t_each_split_reader_loses_only_the_raised_steps_bars,
             t_the_census_reads_split_declarations,
             t_the_live_packet_carries_the_telemetry_record,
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
