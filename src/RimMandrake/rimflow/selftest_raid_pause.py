#!/usr/bin/env python3
"""selftest_raid_pause: the promises of design/specs/2026-11-23-raid-tests-paused/boundary.md, one test per promise, each
named as the promise is; then planted faults, each of which must turn a test red. No game, no network; temp files only."""
import contextlib
import io
import json
import os
import shutil
import sys
import tempfile
import types
from unittest.mock import patch

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
TMP = tempfile.mkdtemp(prefix="raid_pause_")
os.environ["RIMBRIDGE_EVIDENCE_LOG"] = os.path.join(TMP, "ev.jsonl")
os.environ["RIMBRIDGE_SESSION_LOG"] = os.path.join(TMP, "sess.jsonl")
for k in ("RM_RAID_FOR", "RM_ROLE_UNIT"):
    os.environ.pop(k, None)
for p in (os.path.join(REPO, "src", "RimMandrake", "Utils", "testq"), os.path.join(REPO, "src", "RimMandrake", "Utils", "modcheck"),
          os.path.join(REPO, "src", "RimMandrake", "Utils"), HERE):
    sys.path.insert(0, p)
import raid_pause as RP  # noqa: E402
import rimbridge_client as RC  # noqa: E402

REAL_SWITCH = RP.SWITCH
FIXTURE_SWITCH = os.path.join(HERE, "fixtures/settings/rimflow/raid_pause.json")    # a test names its fixture; the live switch is the fleet's
RAIDS = [("jawa/fire_raid", {"dryRun": False}), ("jawa/raid_shape_fire", {"dryRun": "false"}),
         ("jawa/fire_incident", {"incidentDef": "RaidEnemy"}), ("jawa/storyteller_fire", {"incidentDef": "RaidEnemy", "dryRun": False}),
         ("jawa/incident_schedule", {"incidentDef": "RaidEnemy"}), ("jawa/spawn_mech_cluster", {}),
         ("jawa/lord_assault_spawn", {"pawns": "Human1"}), ("jawa/lord_set_job", {"lordJob": "LordJob_Siege"}),
         ("jawa/lord_set_job", {"lordJob": "LordJob_AssaultColony"}),
         ("rimworld/execute_debug_action", {"path": "Incidents\\Execute raid..."})]
OTHERS = [("jawa/fire_raid", {}), ("jawa/fire_raid", {"dryRun": True}), ("jawa/spawn_pawn", {"faction": "Pirate"}),
          ("jawa/fire_incident", {"incidentDef": "TraderCaravanArrival"}), ("jawa/fire_incident", {"incidentDef": "RaidEnemy", "dryRun": True}),
          ("jawa/lord_set_job", {"lordJob": "LordJob_DefendPoint"}), ("jawa/ordered_job", {"jobDef": "Goto"}), ("jawa/kill_hostiles", {})]


def switch(**kw):
    p = os.path.join(TMP, "switch_%d.json" % switch.n)
    switch.n += 1
    with open(p, "w", encoding="utf-8") as f:
        json.dump(dict({"paused": True, "why": "w", "allow": [], "chains": {}}, **kw), f)
    RP.SWITCH = p
    return p


switch.n = 0


class Sent(Exception):
    """The call passed the raid refusal and went on towards the game."""


def client(tool, params):
    """-> "refused" | "sent": what the production client does with one call, no byte leaving this process."""
    rb = RC.RimBridge.__new__(RC.RimBridge)
    rb.host, rb.port, rb.timeout, rb.connect_timeout, rb.client_name, rb._session_calls = "127.0.0.1", 1, 5, 5, "t", 0
    rb.check_params = lambda *a: None

    def stop(*a, **k):
        raise Sent()
    old, RC._driver_crossing, rb._request = RC._driver_crossing, stop, stop
    try:
        RC.RimBridge._call_one(rb, tool, params)
    except Sent:
        return "sent"
    except RC.RimBridgeError as e:
        return "refused" if RP.WORD in str(e) else "error %s" % e
    finally:
        RC._driver_crossing = old
    return "?"


def t_raid_call_refused():
    switch()
    assert all(client(t, p) == "refused" for t, p in RAIDS), [(t, client(t, p)) for t, p in RAIDS]
    switch(paused=False)
    assert all(client(t, p) == "sent" for t, p in RAIDS), [(t, client(t, p)) for t, p in RAIDS]


def t_other_calls_pass():
    switch()
    assert all(client(t, p) == "sent" for t, p in OTHERS), [(t, client(t, p)) for t, p in OTHERS]


def t_allowed_item_may_stage():
    switch(allow=["RIMMANDRAKE_BUILD_RAID_TOOL"])
    for item, want in (("RIMMANDRAKE_BUILD_RAID_TOOL", "sent"), ("RIMMANDRAKE_OTHER", "refused"), ("", "refused")):
        os.environ[RP.FOR_ENV] = item
        try:
            assert client("jawa/fire_raid", {"dryRun": False}) == want, (item, want)
        finally:
            os.environ.pop(RP.FOR_ENV, None)


def t_switch_unreadable_is_paused():
    for body in (None, "{", "[]", '{"paused": "no"}'):
        p = os.path.join(TMP, "bad_%d.json" % switch.n)
        switch.n += 1
        if body is not None:
            with open(p, "w") as f:
                f.write(body)
        RP.SWITCH = p
        s = RP.switch()
        assert s["paused"] and s["unreadable"] and p in s["unreadable"], (body, s)
        assert client("jawa/fire_raid", {"dryRun": False}) == "refused"
    assert json.load(open(FIXTURE_SWITCH))["paused"] in (True, False)
    # the store cannot be read (Windows python on SteveDesktop sees no copy of it): still a pause, and a chain that the
    # file lists is still not run (HARNESS_REPAIR_CAUSE_4E52E202_3)
    import control_settings as CS
    from runner import run_suite
    from suite import Suite

    def unreadable(*a, **k):
        raise CS.SettingUnreadable("control snapshot missing: C:/Users/x/snapshot.json")
    RP.SWITCH = RP._DEFAULT_SWITCH
    with patch.object(CS, "overlay_step", unreadable), \
            patch.object(RP, "_read_switch_file", lambda p: {"paused": False, "chains": {"Visibility": {"c_raid": "a raid"}}}):
        s = RP.switch()
        assert s["paused"] and "snapshot missing" in (s["unreadable"] or ""), s
        assert RP.chain_paused("Visibility", "c_raid") == "a raid" and not RP.chain_paused("Visibility", "c_other"), s
        seen = []
        fixture = Suite("Visibility")
        fixture.chains = [("c_raid", lambda ctx: seen.append("c_raid"))]
        session = types.SimpleNamespace(call=lambda *args, **kwargs: {}, sweep=lambda: None)
        summary = run_suite(fixture, session, anchor=(0, 0))
        assert not seen, seen
        row, = summary["chains"][0]["components"]
        assert RP.WORD in row["detail"] and row["execution"] == "not_run", row


def t_census_lists_every_call():
    root = os.path.join(TMP, "cen")
    shutil.rmtree(root, ignore_errors=True)
    vd = os.path.join(root, "design", "concepts", "Mx", "version")
    os.makedirs(os.path.join(vd, "in_game", "visit_2"))
    os.makedirs(os.path.join(root, "src", "a"))
    tt = {"tests": {"s": {"kind": "live_minimal", "stage": "6", "stages_raid": "a raid"}}, "bars": [{"id": "b", "decides": ["s"]}]}
    json.dump(tt, open(os.path.join(vd, "test_table.json"), "w"))
    open(os.path.join(vd, "in_game", "visit_2", "rows.jsonl"), "w").write(json.dumps({"test": "s", "verdict": "PASS"}) + "\n")
    open(os.path.join(root, "src", "a", "live.py"), "w").write("x\nB.call('jawa/fire_raid', dryRun=False)\n")
    open(os.path.join(root, "src", "a", "calm.py"), "w").write("B.call('jawa/spawn_pawn')\n")
    tagged, scripts, unread = RP.census(root)
    assert tagged == [("Mx", "s", "a raid", ["b"], "PASS (visit 2)")] and list(scripts.values()) == [[2]] and not unread, (tagged, scripts)
    # a raid incident passed as a dict (map_awareness_proof.py A9: p = {"incidentDef": "RaidEnemy"}; L.call(..., **p))
    open(os.path.join(root, "src", "a", "dict.py"), "w").write('p = {"incidentDef": "RaidEnemy", "points": 1}\nL.call("jawa/fire_incident", **p)\n')
    scripts = RP.census(root)[1]
    assert scripts.get(os.path.join("src", "a", "dict.py")) == [1], scripts
    bad_py = os.path.join(root, "src", "a", "unreadable.py")
    os.symlink(os.path.join(root, "missing_target.py"), bad_py)
    assert bad_py in RP.census(root)[2], RP.census(root)[2]
    os.unlink(bad_py)
    open(os.path.join(vd, "test_table.json"), "w").write("{")
    assert RP.census(root)[2]


def run_all(tests, first_red=False):
    """-> [(test name, why)] of the red tests; with first_red, stop at the first red one (a plant needs only one)."""
    red = []
    for t in tests:
        keep = dict(RP.__dict__)
        try:
            t()
        except Exception as e:  # noqa: BLE001
            red.append((t.__name__, "%s: %s" % (type(e).__name__, e)))
        RP.SWITCH = keep["SWITCH"]
        if red and first_red:
            break
    return red


PLANTS = [      # (what, module attribute, the broken stand-in): each must turn a test red
    ("a raid call is never seen", "raid_call", lambda tool, params=None: None),
    ("the switch never reads paused", "switch", lambda path=None: {"paused": False, "why": "", "allow": [], "chains": {}, "unreadable": None}),
    ("no chain is paused", "chain_paused", lambda mod, chain, path=None: None)]


def missed_plants(tests):
    missed = []
    for what, name, bad in PLANTS:
        old = getattr(RP, name)
        setattr(RP, name, bad)
        got = run_all(tests, first_red=True)
        setattr(RP, name, old)
        print("plant %-34s %s" % (what, "red: " + ", ".join(x for x, _ in got) if got else "NOT SEEN"))
        if not got:
            missed.append(what)
    return missed


def plants_stop_at_first_red():
    """-> the test calls made after the first red one, over all plants: 0 when the plant loop stops at the first red."""
    after = []

    def red():
        raise AssertionError("red")

    def later():
        after.append(1)
    with contextlib.redirect_stdout(io.StringIO()):
        missed = missed_plants([red, later])
    assert not missed, missed
    return len(after)


def main():
    tests = [t_raid_call_refused,
             t_other_calls_pass,
             t_allowed_item_may_stage,
             t_switch_unreadable_is_paused,
             t_census_lists_every_call]
    red = run_all(tests)
    extra = plants_stop_at_first_red()
    if extra:
        red.append(("plants_stop_at_first_red", "%d test calls ran after a plant was already red" % extra))
    for n, why in red:
        print("FAIL %s: %s" % (n, why[:400]))
    missed = []
    if not red:
        missed = missed_plants(tests)
    RP.SWITCH = REAL_SWITCH
    shutil.rmtree(TMP, ignore_errors=True)
    print("selftest_raid_pause: %d of %d tests pass%s" % (len(tests) - len(red), len(tests), "" if not missed else
                                                        "; planted faults not seen: %s" % ", ".join(missed)))
    return 1 if red or missed else 0


if __name__ == "__main__":
    sys.exit(main())
