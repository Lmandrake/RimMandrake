#!/usr/bin/env python3
"""selftest_idle_assets_check.py: the promises of design/specs/2026-12-05-idle-assets-wake/boundary.md (each t_ function
is one promise, by name). Offline: the real code on a fake clock and fake sources, a temporary state folder and a
temporary run-end-wake folder. Written before idle_assets_check.py; seen failing on the base (the module absent).

    python3 src/RimMandrake/rimflow/selftest_idle_assets_check.py
"""
import contextlib
import io
import json
import os
import shutil
import sys
import tempfile
from types import SimpleNamespace as NS
from unittest.mock import patch

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
for _p in (HERE, os.path.join(REPO, "src", "RimMandrake")):
    if _p not in sys.path:
        sys.path.insert(0, _p)
sys.dont_write_bytecode = True
os.environ["RM_UNDER_SELFTEST"] = "1"

# 2026-12-05 4:45 PM PST = 2026-12-06T00:45:00Z
NOW = 1796517900.0
PAUSE_SINCE = "2026-11-27T09:47:00-08:00"


def _ia():
    import idle_assets_check as IA
    return IA


def _item(iid, title, kind="owed", owner="BENCH", state="proposed", created="2026-12-05T22:10:51Z", wait_until=None):
    return NS(id=iid, title=title, kind=kind, owner=owner, state=state, open=state not in ("done", "dropped",
              "superseded"), created_at=created, wait_until=wait_until)


def _world(*items):
    return NS(items={i.id: i for i in items})


FLOWWORKS_OFF = {"scope": "mod:FlowWorks", "layer": "control", "act": "ct_000395", "extra": None,
                 "said": "Lock it in for FlowWorks, but we don't start it until GSS next increment is done.",
                 "why": "his word: FlowWorks 0.2.0 is locked in but does not start until the Gimme Some Slack 0.3.0 "
                        "increment is done; owed item RIMMANDRAKE_START_FLOWWORKS_ZERO_TWO_WHEN_SLACK_ZERO_THREE_IS_DONE"}
CAULDRON_HOLD = {"scope": "mod:Cauldron", "layer": "owner", "act": "ct_000027", "extra": None,
                 "said": "And stop the new biome mods work.", "why": "his hold (mod_owner_hold.json): And stop the new "
                                                                      "biome mods work."}
GRAFFITI_NEED = ("Graffiti: blind cycle 2 ended, exit not met (lane 1 has 1 FAIL row: L1_TRIBUTE_RIVAL_BAND); nothing "
                 "more launches on it: the Conductor reads design/concepts/Graffiti/version/blind_challenge/cycle_2/"
                 "SUMMARY.md and decides (one round per version: maturation.py advance Graffiti --to blind_challenge "
                 "--conductor-decision \"...\" opens cycle 3)")


def replay_445(**over):
    """The state of 2026-12-05 4:45 PM PST, as the sources read it."""
    ready = {"FlowWorks": (True, "true: readiness.md reads READY"), "Cauldron": (True, "true: readiness.md reads READY")}
    src = {
        "lane": {"at": NOW - 300, "apply": True, "account": [True, "KEEP lukas"],
                 "idle_room": {"n": 0, "minutes": 0, "free": [], "at": NOW - 300},
                 "machines": {"Archmagi": {"live": 1, "load": 9.8, "machine_line": 21.0, "cores": 14}},
                 "items": {"SUNSHADE_MIGRATE_MOVE_NOT_CHANGE": {"decision": "off", "why": "game work is paused: ..."}}},
        "maturation": {"at": NOW - 120, "needs_conductor": [GRAFFITI_NEED], "idle_owed_mods": [],
                       "mods": {"Graffiti": {"decision": "cycle_limit", "stage": "blind_challenge"},
                                "FlowWorks": {"decision": "owner_hold", "stage": "offline_build"},
                                "Cauldron": {"decision": "owner_hold", "stage": "designer"}}},
        "switches": [FLOWWORKS_OFF, CAULDRON_HOLD],
        "readiness": lambda mod: ready.get(mod, (False, "false: readiness.md does not read READY")),
        "end_check": lambda end: (False, "false"),
        "world": _world(
            _item("RIMMANDRAKE_UPDATE_HELD_GAME_TICKETS_BEFORE_THE_PAUSE_LIFTS", "Bring the 30 hold tickets of the game "
                  "ticket filter up to date before the game-work pause lifts: correct five texts", state="done"),
            _item("RIMMANDRAKE_SWITCH_ON_WRECKED_MACHINES_PARKED_AT_STAGE_THREE", "Owed by the Conductor: switch "
                  "WreckedMachines on; the one-advancing-mod order ends when the game-work pause lifts",
                  created="2026-12-05T22:33:52Z"),
            _item("RIMMANDRAKE_START_FLOWWORKS_ZERO_TWO_WHEN_SLACK_ZERO_THREE_IS_DONE", "Owed by the Conductor: FlowWorks "
                  "0.2.0 is locked in and held OFF (ct_000395)", created="2026-12-01T06:15:43Z"),
            _item("RIMMANDRAKE_BIND_FILLER_TO_GAME_PAUSE_SCARLANDS_RAN_ANYWAY", "The test queue's idle filler does not "
                  "read the game work pause", kind="bug", owner="BENCH", state="proposed",
                  created="2026-11-30T14:50:40Z")),
        "pauses": {"game": {"on": True, "since": PAUSE_SINCE, "advancing_mods": ["Ignition"],
                            "reason": "His ruling of 9:28 AM PST 2026-12-02: only one mod advances at first, Ignition; "
                                      "A mod's game work waits until he or the Conductor adds the mod to the advancing "
                                      "list."},
                   "review": {"on": False, "reason": None}},
        "account": (True, "the Dispatcher's account pick reads KEEP lukas"),
        "assets": ["Archmagi: load 9.8 under its line 21", "ArchSmall: FREE"],
    }
    src.update(over)
    return src


def _kinds(res):
    return sorted("%s %s" % (f["kind"], f["subject"]) for f in res["findings"])


def t_replay_of_four_forty_five_finds_all_three():
    IA = _ia()
    res = IA.findings(replay_445(), NOW)
    want = ["needs_conductor Graffiti", "off_ready mod:FlowWorks", "pause_work_ended game"]
    assert _kinds(res) == want, "the 4:45 PM replay found %s, want %s" % (_kinds(res), want)
    by = {f["kind"]: f for f in res["findings"]}
    assert "./pipe on FlowWorks" in by["off_ready"]["act"], by["off_ready"]
    assert "his words" in by["off_ready"]["line"] and "GSS" in by["off_ready"]["line"], \
        "the off_ready line does not quote the words that the off carries: %s" % by["off_ready"]["line"]
    assert "advance Graffiti --to blind_challenge" in by["needs_conductor"]["act"], by["needs_conductor"]
    assert "RIMMANDRAKE_UPDATE_HELD_GAME_TICKETS_BEFORE_THE_PAUSE_LIFTS" in by["pause_work_ended"]["line"], \
        by["pause_work_ended"]
    assert "pause game off" in by["pause_work_ended"]["act"], by["pause_work_ended"]
    for f in res["findings"]:
        for part in ("idle", "waits", "act"):
            assert f.get(part), "finding %s has no %s: %s" % (f["key"], part, f)
        assert "Archmagi: load 9.8 under its line 21" in f["line"], "the line does not name the idle assets: %s" % f["line"]
    assert not res["blind"], res["blind"]
    lines = IA.verdict_lines(res)
    assert lines[-1].startswith("FOUND 3"), lines


def t_idle_room_idle_owed_and_owed_fired_are_findings():
    IA = _ia()
    ticket = "READY_WORKSHOP_TICKET"
    owed = "CONDUCTOR_DATED_ACT"
    lane = dict(replay_445()["lane"], idle_room={
        "n": 1, "minutes": 31, "free": ["Archmagi"], "at": NOW - 300,
        "tickets": [{"item": ticket, "gate": "slots_full", "waited_min": 31}],
    })
    src = replay_445(
        lane=lane,
        maturation={"at": NOW - 120, "needs_conductor": [], "idle_owed_mods": ["Ignition"],
                    "idle_alarm_min": 60, "mods": {"Ignition": {"stage": "offline_build", "idle_min": 61}}},
        switches=[],
        pauses={"game": {"on": False}, "review": {"on": False}},
        world=_world(_item(owed, "Perform the owed act", wait_until="2026-12-06T00:30:00Z")),
    )
    got = _kinds(IA.findings(src, NOW))
    want = ["idle_owed Ignition", "idle_room Workshop lane", "owed_fired " + owed]
    assert got == want, (got, want)


def t_owner_holds_are_not_findings():
    IA = _ia()
    w = _world(_item("RIMMANDRAKE_START_FLOWWORKS_ZERO_TWO_WHEN_SLACK_ZERO_THREE_IS_DONE", "Owed: start FlowWorks"))
    graffiti_hold = dict(CAULDRON_HOLD, scope="mod:Graffiti", act="ct_000030")
    flow_hold = dict(CAULDRON_HOLD, scope="mod:FlowWorks", act="ct_000031")
    src = replay_445(
        switches=[CAULDRON_HOLD, graffiti_hold, flow_hold, dict(FLOWWORKS_OFF)],   # FlowWorks also under his hold
        world=w, pauses={"game": {"on": False}, "review": {"on": False}},
        lane={"at": NOW - 300, "account": [True, "KEEP"], "idle_room": {"n": 0},
              "items": {"A_TICKET": {"decision": "owner", "why": "his hold"}, "B_TICKET": {"decision": "off",
                                                                                         "why": "HELD BY OWNER"}}},
        maturation={"at": NOW - 120, "needs_conductor": [GRAFFITI_NEED], "idle_owed_mods": ["Cauldron"],
                    "mods": {"Graffiti": {"decision": "cycle_limit"}, "Cauldron": {"decision": "owner_hold"}}})
    res = IA.findings(src, NOW)
    assert res["findings"] == [], "work that waits on his holds was found: %s" % _kinds(res)
    assert IA.verdict_lines(res)[-1].startswith("NOTHING FOUND"), IA.verdict_lines(res)
    # the same state with no hold on FlowWorks and Graffiti: the check does see them (the hold is what silenced it)
    res2 = IA.findings(dict(src, switches=[CAULDRON_HOLD, dict(FLOWWORKS_OFF)]), NOW)
    assert _kinds(res2) == ["needs_conductor Graffiti", "off_ready mod:FlowWorks"], _kinds(res2)


def t_owner_hold_suppresses_a_true_control_end():
    IA = _ia()
    control = dict(FLOWWORKS_OFF, extra=json.dumps({"end": {"kind": "closed", "item": "FLOWWORKS_GATE"}}))
    owner = dict(CAULDRON_HOLD, scope=control["scope"])
    src = replay_445(switches=[control, owner], end_check=lambda end: (True, "the gate closed"))
    assert "off_end_holds mod:FlowWorks" not in _kinds(IA.findings(src, NOW)), IA.verdict_lines(IA.findings(src, NOW))
    assert "off_end_holds mod:FlowWorks" in _kinds(IA.findings(dict(src, switches=[control]), NOW))


def t_an_account_at_its_leave_line_is_quiet():
    IA = _ia()
    res = IA.findings(replay_445(account=(False, "every account is at its leave line (steven 100%, lukas 97%)")), NOW)
    assert res["findings"] == [], "findings with every account at its leave line: %s" % _kinds(res)
    last = IA.verdict_lines(res)[-1]
    assert last.startswith("NOTHING FOUND") and "leave line" in last, last


def _tick(IA, root, src, now, post=None):
    posted = []

    def fake_post(text, keys, now=None):
        posted.append((text, list(keys)))
        return "posted"
    rc, lines = IA.tick(sources=src, now=now, root=root, post=post or fake_post)
    return rc, lines, posted


def t_one_reading_alone_delivers_nothing():
    IA = _ia()
    root = tempfile.mkdtemp(prefix="ia_streak_")
    try:
        src = replay_445()
        _r, _l, p1 = _tick(IA, root, src, NOW)
        assert p1 == [], "one reading delivered: %s" % p1
        _r, _l, p2 = _tick(IA, root, src, NOW + 1800)
        assert len(p2) == 1 and sorted(p2[0][1]) == sorted(f["key"] for f in IA.findings(src, NOW)["findings"]), \
            "the second reading did not deliver the three findings once: %s" % p2
        _r, _l, p3 = _tick(IA, root, src, NOW + 3600)
        assert p3 == [], "a delivered finding was delivered again: %s" % p3
        cleared = replay_445(switches=[CAULDRON_HOLD])                    # FlowWorks switched on: off_ready clears
        _r, _l, p4 = _tick(IA, root, cleared, NOW + 5400)
        assert p4 == [], p4
        _r, _l, p5 = _tick(IA, root, src, NOW + 7200)
        assert p5 == [], "a returned finding was delivered on its first reading: %s" % p5
        _r, _l, p6 = _tick(IA, root, src, NOW + 9000)
        assert len(p6) == 1 and p6[0][1] == ["off_ready:mod:FlowWorks:ct_000395"], \
            "the returned finding was not delivered once at its second reading: %s" % p6
    finally:
        shutil.rmtree(root, ignore_errors=True)


def t_a_blind_source_reads_could_not_look():
    IA = _ia()
    quiet = replay_445(switches=[CAULDRON_HOLD], maturation={"at": NOW, "needs_conductor": [], "idle_owed_mods": [],
                                                             "mods": {}},
                       pauses={"game": {"on": False}, "review": {"on": False}})
    assert IA.findings(quiet, NOW)["findings"] == [], _kinds(IA.findings(quiet, NOW))
    res = IA.findings(dict(quiet, lane=IA.Blind("the lane reading is 412 min old")), NOW)
    lines = IA.verdict_lines(res)
    assert any("could not look" in ln and "lane" in ln and "412 min old" in ln for ln in lines), lines
    assert lines[-1].startswith("COULD NOT LOOK"), "a blind source with no finding reads %r" % lines[-1]
    res = IA.findings(dict(quiet, world=None), NOW)                        # a reader that returned nothing
    assert IA.verdict_lines(res)[-1].startswith("COULD NOT LOOK"), IA.verdict_lines(res)
    stale = dict(quiet, maturation={"at": NOW - 4 * 3600, "needs_conductor": [GRAFFITI_NEED], "idle_owed_mods": [],
                                    "mods": {"Graffiti": {"decision": "cycle_limit"}}})
    res = IA.findings(stale, NOW)
    assert res["findings"] == [] and any(b[0] == "maturation" for b in res["blind"]), \
        "a stale Maturation reading gave a finding or no could-not-look: %s %s" % (_kinds(res), res["blind"])
    # a finding whose source cannot be read keeps its streak: neither cleared nor counted
    root = tempfile.mkdtemp(prefix="ia_blind_")
    try:
        _tick(IA, root, replay_445(), NOW)
        _r, _l, p = _tick(IA, root, replay_445(maturation=IA.Blind("unreadable")), NOW + 1800)
        assert [k for _t, ks in p for k in ks if k.startswith("needs_conductor")] == [], p
        _r, _l, p = _tick(IA, root, replay_445(), NOW + 3600)
        assert [k for _t, ks in p for k in ks if k.startswith("needs_conductor")] == \
            ["needs_conductor:Graffiti:cycle_limit"], "a streak was lost or counted on a blind reading: %s" % p
    finally:
        shutil.rmtree(root, ignore_errors=True)


def t_condition_reader_exception_preserves_other_findings_and_the_streak():
    IA = _ia()

    def unavailable(_):
        raise OSError("reader disk unavailable")

    control = dict(FLOWWORKS_OFF, extra=json.dumps({"end": {"kind": "closed", "item": "FLOWWORKS_GATE"}}))
    for name, src, broken, key in (
        ("readiness", replay_445(), unavailable, "off_ready:mod:FlowWorks:ct_000395"),
        ("end_check", replay_445(switches=[control], end_check=lambda end: (True, "the gate closed")),
         unavailable, "off_end:mod:FlowWorks:ct_000395"),
        ("end_check", replay_445(switches=[control], end_check=lambda end: (True, "the gate closed")),
         lambda end: None, "off_end:mod:FlowWorks:ct_000395"),
    ):
        with tempfile.TemporaryDirectory(prefix="ia_condition_") as root:
            _tick(IA, root, src, NOW)
            rc, lines, posted = _tick(IA, root, dict(src, **{name: broken}), NOW + 1800)
            assert rc == 0 and any(ln.startswith("needs_conductor Graffiti") for ln in lines), lines
            cause = "reader disk unavailable" if broken is unavailable else "returned no reading"
            assert any(ln.startswith("could not look: " + name) and cause in ln for ln in lines), lines
            assert IA.load_state(root)["findings"][key]["n"] == 1, lines
            assert all(key not in keys for _, keys in posted), posted
            _, _, posted = _tick(IA, root, src, NOW + 3600)
            assert any(key in keys for _, keys in posted), posted


def t_stale_lane_does_not_supply_asset_counts():
    IA = _ia()
    import game_lock as GL
    import machine_line as ML

    lane = dict(replay_445()["lane"], machines={"SteveDesktop": {"live": 0, "max_live": 2}})
    with patch.object(IA, "_lane", return_value=lane), patch.object(ML, "read_local", return_value={
        "cores": 14, "load1": 9.8, "load5": 9.0,
    }), patch.object(ML, "line_of", return_value=(21, None, "")), patch.object(GL, "query_all", return_value=[]):
        assets = IA._assets()

    src = replay_445(lane=lane, assets=assets)
    fresh = IA.findings(src, NOW)
    assert any("SteveDesktop lane room: 0 of 2" in f["line"] for f in fresh["findings"]), fresh
    stale = IA.findings(dict(src, lane=dict(lane, at=NOW - 4 * 3600)), NOW)
    assert stale["findings"] and any(name == "lane" for name, _ in stale["blind"]), stale
    assert all("SteveDesktop lane room: 0 of 2" not in f["line"] for f in stale["findings"]), stale["findings"][0]["line"]


def t_four_answers_stay_apart():
    IA = _ia()
    cases = [(replay_445(), 1, "FOUND 3"),
             (replay_445(switches=[CAULDRON_HOLD], maturation={"at": NOW, "needs_conductor": [], "idle_owed_mods": [],
                                                               "mods": {}},
                         pauses={"game": {"on": False}, "review": {"on": False}}), 0, "NOTHING FOUND"),
             (replay_445(lane=IA.Blind("no lane reading"), switches=[CAULDRON_HOLD],
                         maturation={"at": NOW, "needs_conductor": [], "idle_owed_mods": [], "mods": {}},
                         pauses={"game": {"on": False}, "review": {"on": False}}), 2, "COULD NOT LOOK")]
    for src, want_rc, head in cases:
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            rc = IA.main(["read"], sources=src, now=NOW)
        last = out.getvalue().strip().splitlines()[-1]
        assert rc == want_rc and last.startswith(head), "read gave rc %s, last line %r; want %s %s" % (
            rc, last, want_rc, head)
    real = IA.findings
    try:
        def boom(src, now):
            raise RuntimeError("planted: the check itself broke")
        IA.findings = boom
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            rc = IA.main(["read"], sources=replay_445(), now=NOW)
    finally:
        IA.findings = real
    last = out.getvalue().strip().splitlines()[-1]
    assert rc == 3 and last.startswith("FAILED") and "planted" in last, (rc, last)


def t_nothing_found_prints_nothing_to_the_window():
    IA = _ia()
    root = tempfile.mkdtemp(prefix="ia_quiet_")
    try:
        quiet = replay_445(switches=[CAULDRON_HOLD], maturation={"at": NOW, "needs_conductor": [],
                                                                 "idle_owed_mods": [], "mods": {}},
                           pauses={"game": {"on": False}, "review": {"on": False}})
        for k in range(3):
            _r, _l, p = _tick(IA, root, quiet, NOW + k * 1800)
            assert p == [], "a quiet reading posted to the window: %s" % p
    finally:
        shutil.rmtree(root, ignore_errors=True)


def t_delivery_uses_the_run_end_wake():
    IA = _ia()
    import run_end_wake as W
    root = tempfile.mkdtemp(prefix="ia_wake_")
    wake_root = os.path.join(root, "dispatcher")
    try:
        os.makedirs(W.wake_dir(wake_root))
        # no live window: nothing is posted and nothing is marked delivered
        p = lambda text, keys, now=None: IA.post_to_window(text, keys, now=now, root=wake_root,  # noqa: E731
                                                           alive=lambda pid: False)
        IA.tick(sources=replay_445(), now=NOW, root=root, post=p)
        IA.tick(sources=replay_445(), now=NOW + 1800, root=root, post=p)
        assert not W.has_pending(wake_root), "a finding was posted with no live window"
        with open(W.armed_path(wake_root), "w") as f:
            json.dump({"pid": 1, "window_pid": 4242, "session_id": "s"}, f)
        p = lambda text, keys, now=None: IA.post_to_window(text, keys, now=now, root=wake_root,  # noqa: E731
                                                           alive=lambda pid: pid == 4242)
        IA.tick(sources=replay_445(), now=NOW + 3600, root=root, post=p)
        assert W.has_pending(wake_root), "the due findings were not posted once a live window was armed"
        recs = W.take(wake_root)
        assert len(recs) == 1 and recs[0].get("kind") == W.FINDINGS_KIND, recs
        text = W.render(recs)
        assert "detached run" not in text and "IDLE ASSETS" in text, "the wake renders the findings as a run:\n" + text
        assert "./pipe on FlowWorks" in text and "advance Graffiti" in text, text
        IA.tick(sources=replay_445(), now=NOW + 5400, root=root, post=p)
        assert not W.has_pending(wake_root), "a delivered finding was posted again"
    finally:
        shutil.rmtree(root, ignore_errors=True)


def t_restart_wake_shows_the_findings():
    IA = _ia()
    import seat_restart as SR
    root = tempfile.mkdtemp(prefix="ia_restart_")
    try:
        line = IA.wake_line(root=root, now=NOW)
        assert "could not look" in line.lower() and "\n" not in line, line
        _tick(IA, root, replay_445(), NOW)
        line = IA.wake_line(root=root, now=NOW + 60)
        assert "\n" not in line and "3 finding" in line and "FlowWorks" in line and "Graffiti" in line, line
        assert "STALE" not in line, line
        assert "STALE" in IA.wake_line(root=root, now=NOW + 2 * 3600), IA.wake_line(root=root, now=NOW + 2 * 3600)
        quiet = replay_445(switches=[CAULDRON_HOLD], maturation={"at": NOW, "needs_conductor": [],
                                                                 "idle_owed_mods": [], "mods": {}},
                           pauses={"game": {"on": False}, "review": {"on": False}})
        _tick(IA, root, quiet, NOW + 1800)
        assert "nothing found" in IA.wake_line(root=root, now=NOW + 1900).lower()
        out = io.StringIO()
        os.environ["RM_IDLE_ASSETS_DIR"] = root
        try:
            with contextlib.redirect_stdout(out):
                SR._wake_idle()
        finally:
            del os.environ["RM_IDLE_ASSETS_DIR"]
        got = [ln for ln in out.getvalue().splitlines() if ln.strip()]
        assert len(got) == 1 and "nothing found" in got[0].lower(), "seat_restart's wake line: %r" % got
    finally:
        shutil.rmtree(root, ignore_errors=True)


def main():
    failed = 0
    tests = [t_replay_of_four_forty_five_finds_all_three, t_idle_room_idle_owed_and_owed_fired_are_findings,
             t_owner_holds_are_not_findings,
             t_owner_hold_suppresses_a_true_control_end,
             t_an_account_at_its_leave_line_is_quiet, t_one_reading_alone_delivers_nothing,
             t_a_blind_source_reads_could_not_look, t_condition_reader_exception_preserves_other_findings_and_the_streak,
             t_stale_lane_does_not_supply_asset_counts, t_four_answers_stay_apart,
             t_nothing_found_prints_nothing_to_the_window, t_delivery_uses_the_run_end_wake,
             t_restart_wake_shows_the_findings]
    for t in tests:
        try:
            t()
            print("PASS", t.__name__)
        except Exception as e:  # noqa: BLE001 - a promise whose test cannot run is a FAIL, never a crash
            failed += 1
            print("FAIL", t.__name__, "%s: %s" % (type(e).__name__, str(e)[:600]))
    print("FAILED %d of %d" % (failed, len(tests)) if failed else "ALL PASS (%d)" % len(tests))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
