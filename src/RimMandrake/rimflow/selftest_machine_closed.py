#!/usr/bin/env python3
"""Unit tests deciding every promise of design/specs/2026-12-12-machine-closed/boundary.md
(RIMMANDRAKE_RECONFIGURE_STEVEDESKTOP_DISKS_TO_STUDY_PICK_A): a closed machine takes no new launch.

Runs the real work_router, machine_closed, control_settings and detached_helper code against fake snapshots and a
throwaway control store (selftest_step_three builds both). Writes no live state and touches no machine.
"""
import copy
import io
import json
import os
import sqlite3
import sys
from contextlib import redirect_stdout
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import selftest_step_three as T3  # noqa: E402  (its import builds the throwaway store and sets the test environment)

import control as C  # noqa: E402
import control_settings as S  # noqa: E402
import detached_helper as DH  # noqa: E402
import host_work_switch as HWS  # noqa: E402
import judge_beside as JB  # noqa: E402
import machine_closed as MC  # noqa: E402
import maturation_autonomy as MA  # noqa: E402
import work_router as R  # noqa: E402

ARCH, STEVE, NOW = T3.ARCH, T3.STEVE, T3.NOW
DB = Path(os.environ["RM_CONTROL_DB"])
HIS = "do NOT launch anything else on SteveDesktop"
REASON = "its disks are being reconfigured to Pick A"
ENDS = "the reconfiguration is checked done and he lifts it"


def _close():
    return MC.close(STEVE, reason=REASON, ends_when=ENDS, said=HIS)


def _open():
    return MC.lift(STEVE, said="the disks are done")


def _clean():
    """Leave the store with SteveDesktop open, whatever a failed case left."""
    try:
        MC.lift(STEVE, said="test cleanup")
    except KeyError:
        pass


def _route(snap, **req):
    base = {"item": "RIMMANDRAKE_CLOSED_MACHINE_CASE", "kind": "hand_launch"}
    base.update(req)
    return R.route_start(base, snapshot=snap, binds=True, holds=lambda _m: None, stops=lambda _s: None,
                         game_lock=lambda _g: None)


def _claude_steve_only():
    return T3._snapshot(claude_arch=False), dict(model="opus", keep_model=True), "Claude"


def _codex_steve_only():
    snap = T3._snapshot(arch_load_open=False)
    snap["machines"][STEVE]["codex"] = {"pool": True, "tools": True}
    return snap, dict(provider_order="codex"), "Codex"


def _gemini_steve_only():
    snap = T3._snapshot()
    snap["machines"][ARCH].update(gemini_account=None, gemini_why="Archmagi Gemini slots are full")
    snap["machines"][STEVE].update(gemini_account="agy", gemini_why=None, gemini_load_open=True)
    return snap, dict(provider_order="gemini"), "Gemini"


def _fresh_reader_steve_only():
    snap, req, provider = _codex_steve_only()
    req.update(kind="fresh_reader", needs="offline", read_only=True, fresh_reader=True, blind_judge=True)
    return snap, req, provider


def _judge_look_steve_only():
    return T3._snapshot(claude_arch=False), dict(kind="judge_look", model="opus", keep_model=True, needs="offline",
                                                 read_only=True, blind_judge=True), "Claude"


def t_a_closed_machine_takes_no_new_launch():
    """With SteveDesktop closed a request with room there only is refused with the reason; room on Archmagi goes to
    Archmagi; with the list empty the same requests place as today. Every provider and class."""
    _clean()
    try:
        cases = (_claude_steve_only, _codex_steve_only, _gemini_steve_only, _fresh_reader_steve_only,
                 _judge_look_steve_only)
        for make in cases:
            snap, req, provider = make()
            before = _route(copy.deepcopy(snap), **req)
            assert (before["provider"], before["machine"]) == (provider, STEVE), (provider, "red before: no closure", before)
        _close()
        for make in cases:
            snap, req, provider = make()
            got = _route(snap, **req)
            assert got["provider"] is None and got["machine"] is None, (provider, got)
            for word in (STEVE, REASON, ENDS, MC.CLOSED_MARK):
                assert word in got["why"], (provider, word, got["why"])
        with patch.object(JB, "_local_machine", return_value=ARCH):
            try:
                JB.route_judge_look("GimmeSomeSlack", "live_game", model="opus", game="Steve1", binds=True,
                                    snapshot=T3._snapshot(claude_arch=False), holds={}, stops="", game_lock={})
                raise AssertionError("judge look with room on closed SteveDesktop only must wait")
            except JB.RouteWait as exc:
                for word in (STEVE, REASON, ENDS, MC.CLOSED_MARK):
                    assert word in str(exc), (word, str(exc))
        # room on Archmagi: an unpinned offline request goes there, though it prefers SteveDesktop when both are open
        both = _route(T3._snapshot(), model="opus", keep_model=True)
        assert (both["provider"], both["machine"]) == ("Claude", ARCH), both
        fr_arch = _route(T3._snapshot(), kind="fresh_reader", provider_order="codex", needs="offline",
                         read_only=True, fresh_reader=True, blind_judge=True)
        assert (fr_arch["provider"], fr_arch["machine"]) == ("Codex", ARCH), fr_arch
        _open()
        for make in cases:
            snap, req, provider = make()
            got = _route(snap, **req)
            assert (got["provider"], got["machine"]) == (provider, STEVE), (provider, "lifted", got)
        reopened = _route(T3._snapshot(), model="opus", keep_model=True)
        assert reopened["machine"] == STEVE, reopened
    finally:
        _clean()


def t_a_pin_on_a_closed_machine_waits():
    """A machine pin and a game pin on SteveDesktop wait; Archmagi's room is never used; a look that prefers SteveDesktop
    moves to Archmagi as it does for a load line."""
    _clean()
    try:
        _close()
        snap = T3._snapshot()
        pinned = _route(snap, model="opus", keep_model=True, pins={"machine": STEVE})
        assert pinned["provider"] is None and pinned["machine"] is None, pinned
        for word in (STEVE, REASON, ENDS):
            assert word in pinned["why"], (word, pinned["why"])
        for steve_game in ("Steve1", "Steve2"):
            game = _route(snap, kind="mod_stage", mod="Pyrelands", needs="bridge", pins={"game": steve_game})
            assert game["provider"] is None and game["machine"] is None, (steve_game, game)
            assert STEVE in game["why"] and MC.CLOSED_MARK in game["why"], (steve_game, game)
        arch_game = _route(snap, kind="mod_stage", mod="Pyrelands", needs="bridge", pins={"game": "ArchSmall"})
        assert arch_game["machine"] == ARCH and arch_game["provider"], arch_game
        with patch.object(JB, "_local_machine", return_value=ARCH):
            look = JB.route_judge_look("GimmeSomeSlack", "live_game", model="opus", game="Steve1", binds=True,
                                       snapshot=T3._snapshot(), holds={}, stops="", game_lock={})
        assert look["machine"] == ARCH and look["provider"] == "Claude", look
    finally:
        _clean()


def t_the_refusal_reads_as_a_wait():
    """The refusal text is one maturation_autonomy reads as a wait (no try spent, no repair filed)."""
    _clean()
    try:
        _close()
        snap = T3._snapshot()
        why = _route(snap, model="opus", keep_model=True, pins={"machine": STEVE})["why"]
        assert MA.wait_refusal(why), why
        assert MA.wait_refusal("REFUSED: " + why), why
        assert MA.WAIT_REFUSAL.search(MC.CLOSED_MARK), "WAIT_REFUSAL must carry the mark"
        assert not MA.wait_refusal("pinned machine SteveDesktop is gone"), "an unrelated refusal stays a fault"
    finally:
        _clean()


def t_his_pass_does_not_open_it():
    """--despite-load and --despite-off pass neither a program's nor a hand's launch onto a closed machine."""
    _clean()
    try:
        _close()
        snap = T3._snapshot(steve_load_open=False)
        snap["machines"][STEVE].update(load=30.0, load_line=24.0,
                                       load_why="load 30 is at or over the machine's line of 24")
        got = _route(snap, model="opus", keep_model=True, pins={"machine": STEVE},
                     despite_load="the Conductor's troubleshooter", despite_off="the Conductor's pass")
        assert got["provider"] is None and MC.CLOSED_MARK in got["why"], got
        # red-first control: with the machine open the same load pass places it
        _open()
        snap = T3._snapshot(steve_load_open=False)
        snap["machines"][STEVE].update(load=30.0, load_line=24.0,
                                       load_why="load 30 is at or over the machine's line of 24")
        passed = _route(snap, model="opus", keep_model=True, pins={"machine": STEVE},
                        despite_load="the Conductor's troubleshooter")
        assert passed["provider"] == "Claude" and passed["machine"] == STEVE, passed
        _close()
        args = SimpleNamespace(item="RIMMANDRAKE_HAND_CLOSED", model="opus", effort=None, host="stevedesktop",
                               resume=None, despite_off="x", ordered_fix=None, by_program=None, despite_load="x")
        snap = T3._snapshot(steve_load_open=False)
        snap["machines"][STEVE].update(load=30.0, load_line=24.0, load_why="over its line")
        hand = DH.route_hand_launch(args, {}, model_stated=True, router_fx={
            "router_binds": lambda: True, "router_snapshot": snap, "holds": lambda _m: None, "stops": lambda _s: None,
            "game_lock": lambda _g: None})
        assert hand and hand["ok"] is False and MC.CLOSED_MARK in hand["why"], hand
    finally:
        _clean()


def t_runs_already_live_are_not_touched():
    """The router changes no snapshot row or run; closing writes only its own setting; a Workshop ticket placement
    leaves the closed host out and places on Archmagi."""
    _clean()
    try:
        snap = T3._snapshot()
        snap["runs"] = R.run_rows([dict(unit="rm-live-on-steve", item="RIMMANDRAKE_LIVE_ON_STEVE", status="running",
                                        observed="live", machine=STEVE, provider="Claude", at=NOW - 600, env={})],
                                  {}, NOW, {})
        db = sqlite3.connect(str(DB))
        names = "SELECT name, value FROM settings WHERE name != ? ORDER BY name"
        others = db.execute(names, (S.MACHINE_CLOSED,)).fetchall()
        _close()
        assert db.execute(names, (S.MACHINE_CLOSED,)).fetchall() == others, "closing wrote a setting beyond its own"
        frozen = copy.deepcopy(snap)
        _route(snap, model="opus", keep_model=True)
        _route(snap, model="opus", keep_model=True, pins={"machine": STEVE})
        assert snap == frozen, "the router changed the snapshot it read"
        assert snap["runs"] and snap["runs"][0]["machine"] == STEVE
        db.close()
        cfg_both = {"hosts": {ARCH: {}, STEVE: {}}}
        cfg_steve = {"hosts": {STEVE: {}}}
        seen = []

        def host_first(cfg_, facts, placed, offer):
            hosts = sorted(cfg_.get("hosts") or {})
            seen.append(hosts)
            if STEVE in hosts:
                return STEVE, None
            if ARCH in hosts:
                return ARCH, None
            return None, None
        with patch.object(R.LD, "host_first", host_first):
            host, _ = R.workshop_host("claude", cfg_both, {"hosts": {ARCH: {}, STEVE: {}}}, {"needs": "offline"})
            assert host == ARCH and seen[-1] == [ARCH], (host, seen)
            host, _ = R.workshop_host("claude", cfg_steve, {"hosts": {STEVE: {}}}, {"needs": "offline"})
            assert host is None and seen[-1] == [], (host, seen)
            _open()
            host, _ = R.workshop_host("claude", cfg_both, {"hosts": {ARCH: {}, STEVE: {}}}, {"needs": "offline"})
            assert host == STEVE and seen[-1] == sorted([ARCH, STEVE]), (host, seen)
    finally:
        _clean()


def t_closing_and_lifting_are_one_line_commands():
    """The two commands: one authority each, a refusal that names its repair, the lifted row kept in the act record."""
    _clean()
    try:
        def run(*argv):
            out = io.StringIO()
            with redirect_stdout(out):
                rc = MC.main(list(argv))
            return rc, out.getvalue()

        rc, out = run("close", STEVE, "--reason", REASON, "--ends-when", ENDS)
        assert rc == 1 and "REFUSED" in out and "--said" in out, (rc, out)
        rc, out = run("close", STEVE, "--reason", REASON, "--ends-when", ENDS, "--per-ruling", "x", "--why", "y")
        assert rc == 1 and "REFUSED" in out, (rc, out)
        rc, out = run("show")
        assert rc == 0 and "no machine is closed" in out, (rc, out)
        rc, out = run("close", STEVE, "--reason", REASON, "--ends-when", ENDS, "--said", HIS)
        assert rc == 0 and "CLOSED" in out and len(out.strip().splitlines()) <= 2, (rc, out)
        rc, out = run("show")
        assert rc == 0 and "Guardian" in out and REASON in out and ENDS in out and HIS in out and "open Guardian" in out, out
        rc, out = run("close", "Archmagi", "--reason", REASON, "--ends-when", ENDS, "--said", HIS)
        assert rc == 1 and "REFUSED" in out, "only SteveDesktop closes: " + out
        rc, out = run("open", STEVE)
        assert rc == 1 and "REFUSED" in out and "--said" in out, (rc, out)
        rc, out = run("open", STEVE, "--per-ruling", "x", "--why", "y")
        assert rc == 1 and "REFUSED" in out, (rc, out)
        non_conductor = {"AGENT_SEAT": "BENCH", "RM_ROLE_UNIT": "rm-worker-not-conductor"}
        with patch.dict(os.environ, non_conductor, clear=False):
            rc, out = run("open", STEVE, "--per-ruling", HWS.CONDUCTOR_ACT, "--why", "not conductor")
        assert rc == 1 and "REFUSED" in out and "Conductor window" in out, (rc, out)
        assert STEVE in MC.closed_texts(), "open without authority must leave SteveDesktop closed"
        rc, out = run("open", STEVE, "--said", "the disks are done")
        assert rc == 0 and "OPENED" in out, (rc, out)
        rc, out = run("open", STEVE, "--said", "again")
        assert rc == 1 and "REFUSED" in out and "is not closed" in out, (rc, out)
        db = sqlite3.connect(str(DB))
        acts = db.execute("SELECT before, after FROM acts WHERE scope LIKE ? ORDER BY rev DESC LIMIT 2",
                          ("%settings%",)).fetchall()
        db.close()
        assert REASON in acts[0][0] and REASON not in acts[0][1], "the lift keeps the closed row in the act record"
        assert REASON in acts[1][1], "the close wrote its row"
        # Conductor --per-ruling path: refused outside Conductor window, accepted inside it
        with patch.dict(os.environ, non_conductor, clear=False):
            rc, out = run("close", STEVE, "--reason", REASON, "--ends-when", ENDS,
                          "--per-ruling", HWS.CONDUCTOR_ACT, "--why", "not conductor")
        assert rc == 1 and "REFUSED" in out and "Conductor window" in out, (rc, out)
        conductor_env = {k: v for k, v in os.environ.items() if k != "RM_ROLE_UNIT"}
        conductor_env["AGENT_SEAT"] = "BENCH"
        with patch.dict(os.environ, conductor_env, clear=True):
            rc, out = run("close", STEVE, "--reason", REASON, "--ends-when", ENDS,
                          "--per-ruling", HWS.CONDUCTOR_ACT, "--why", "conductor hold")
            assert rc == 0 and "CLOSED" in out, (rc, out)
            rc, out = run("show")
            assert rc == 0 and "the Conductor" in out and HWS.CONDUCTOR_ACT in out and "conductor hold" in out, (rc, out)
            rc, out = run("open", STEVE, "--per-ruling", HWS.CONDUCTOR_ACT, "--why", "conductor lift")
            assert rc == 0 and "OPENED" in out, (rc, out)
        # Display name ("Guardian") printed by show / pipe show works for both close and open
        rc, out = run("close", "Guardian", "--reason", REASON, "--ends-when", ENDS, "--said", HIS)
        assert rc == 0 and "CLOSED Guardian" in out and STEVE in MC.closed_texts(), (rc, out)
        rc, out = run("open", "Guardian", "--said", "the disks are done")
        assert rc == 0 and "OPENED Guardian" in out and STEVE not in MC.closed_texts(), (rc, out)
        # First close on a store with no machine_closed.machines row writes the setting's first row itself
        first_db = DB.with_name("first_close_without_row.db")
        C.init(p=first_db, seed_settings=False)
        fake_root = DB.parent / "first_close_root"
        (fake_root / "src" / "RimMandrake" / "rimflow").mkdir(parents=True, exist_ok=True)
        (fake_root / "src" / "RimMandrake" / "rimflow" / "list_dispatch.json").write_text("{}\n", encoding="utf-8")
        with patch.object(S, "REPO", str(fake_root)):
            first_row = MC.close(STEVE, reason=REASON, ends_when=ENDS, said=HIS, p=first_db)
        assert first_row["machine"] == STEVE and STEVE in MC.closed_texts(p=first_db), first_row
    finally:
        _clean()


def t_a_closed_machine_shows_in_pipe_show():
    """`./pipe show` carries one line while SteveDesktop is closed and none otherwise."""
    _clean()
    try:
        def lines():
            return [x for x in C.show() if MC.CLOSED_MARK in x]
        assert lines() == [], lines()
        _close()
        got = lines()
        assert len(got) == 1, got
        for word in ("Guardian", REASON, ENDS, HIS, "open Guardian"):
            assert word in got[0], (word, got[0])
        _open()
        assert lines() == [], lines()
    finally:
        _clean()


def t_a_store_that_cannot_be_read_closes_it():
    """An unreadable store closes SteveDesktop with a COULD NOT LOOK wording; a store with no row yet also reads as COULD NOT LOOK (no reader falls back to a default)."""
    _clean()
    fresh = DB.with_name("fresh_without_row.db")
    C.init(p=fresh, seed_settings=False)
    got_fresh = MC.closed_texts(p=fresh)
    assert set(got_fresh) == {STEVE} and "COULD NOT LOOK" in got_fresh[STEVE], got_fresh
    with patch.object(S, "setting", side_effect=S.SettingUnreadable("machine_closed.machines: the store is locked")):
        got = MC.closed_texts()
    assert set(got) == {STEVE} and "COULD NOT LOOK" in got[STEVE] and MC.CLOSED_MARK in got[STEVE], got
    with patch.object(S, "setting", side_effect=S.SettingUnreadable("locked")):
        snap = T3._snapshot(claude_arch=False)
        refused = _route(snap, model="opus", keep_model=True)
    assert refused["provider"] is None and "COULD NOT LOOK" in refused["why"], refused
    # A malformed row in the store (missing required reason/ends_when) also reads as COULD NOT LOOK and closes SteveDesktop
    bad = DB.with_name("corrupt_row.db")
    if bad.exists():
        bad.unlink()
    C.init(p=bad)
    db = sqlite3.connect(str(bad))
    db.execute("UPDATE settings SET value = ? WHERE name = ?", ('[{"machine": "SteveDesktop"}]', S.MACHINE_CLOSED))
    db.commit()
    db.close()
    bad_got = MC.closed_texts(p=bad)
    assert set(bad_got) == {STEVE} and "COULD NOT LOOK" in bad_got[STEVE] and MC.CLOSED_MARK in bad_got[STEVE], bad_got


def _slots(n=None):
    """Read, or set, the Claude slot count of SteveDesktop in the test store."""
    import control_settings as S
    if n is None:
        return S.setting(MC.SLOTS)
    try:
        S.migrate(MC.SLOTS_STEP)
    except Exception:  # noqa: BLE001  the row is there already
        pass
    S.set_values({MC.SLOTS: n}, "test: the slot count", per_ruling=HWS.CONDUCTOR_ACT)


def t_a_closed_machine_refuses_a_new_claim():
    """The game lock asks the closure for its own machine before a new take (the claim and run cases with a real lock
    are in selftest_game_lock.py, t_a_closed_machine_refuses_a_new_claim)."""
    import game_lock as GL
    _clean()
    was = os.environ.get("RM_HOST")
    try:
        _close()
        os.environ["RM_HOST"] = "stevedesktop"
        got = GL.machine_closed_text()
        assert got and MC.CLOSED_MARK in got and HIS in got, got
        os.environ["RM_HOST"] = "archmagi"
        assert GL.machine_closed_text() is None, "Archmagi is never asked"
        os.environ["RM_HOST"] = "stevedesktop"
        _open()
        assert GL.machine_closed_text() is None, "after the lift the lock takes a claim again"
    finally:
        os.environ.pop("RM_HOST", None) if was is None else os.environ.__setitem__("RM_HOST", was)
        _clean()


def t_the_closure_has_one_door():
    """The danger: 2026-12-12. A Conductor closed SteveDesktop by hand with ticket_lane.steve_slots 0 at 2:44 PM, the
    switch machine_closed.machines closed it again that evening, and the lift at 11:43 PM opened only the switch: a hand
    launch was refused three times at 12:15 AM ('SteveDesktop: no free Claude slots') until a person found the 0."""
    _clean()
    try:
        _slots(4)
        row = _close()
        assert row.get("slots_before") == 4, "close keeps the slot count that it found: %s" % row
        _slots(0)                      # a hand closes the second switch too
        _open()
        assert _slots() == 4, "the lift puts the slot count back: %s" % _slots()
        _slots(0)                      # the machine is open and the count stands at 0: a closure nobody sees
        got = [x for x in C.show() if MC.SLOTS in x]
        assert len(got) == 1 and "0" in got[0] and "Guardian" in got[0] and "pipe set" in got[0] and "6" in got[0], got
        assert not [x for x in got if MC.CLOSED_MARK in x], "it is not worded as the user's closure: %s" % got
        # The 2026-12-12 case: slots were ALREADY 0 before close -> slots_before is not saved, and open restores 6.
        row0 = _close()
        assert "slots_before" not in row0, "a 0 count is not kept in slots_before: %s" % row0
        _open()
        assert _slots() == 6, "with no slots_before, lift puts 0 back to 6 (the declared usual count): %s" % _slots()
        # Non-zero slots at lift time are left alone (open restores only when the count stands at 0).
        _slots(4)
        _close()
        _slots(2)
        _open()
        assert _slots() == 2, "lift leaves a non-zero slot count alone: %s" % _slots()
        _slots(4)
        assert [x for x in C.show() if MC.SLOTS in x] == [], "no line when the machine has slots"
        _close()
        _slots(0)
        assert [x for x in C.show() if MC.SLOTS in x] == [], "while the machine is closed the closure's own line says it"
        _open()
        assert _slots() == 4
        # The Conductor's authority (--per-ruling, no --said) restores the count too, by both paths.
        conductor_env = {k: v for k, v in os.environ.items() if k != "RM_ROLE_UNIT"}
        conductor_env["AGENT_SEAT"] = "BENCH"
        with patch.dict(os.environ, conductor_env, clear=True):
            _slots(5)
            MC.close(STEVE, reason=REASON, ends_when=ENDS, per_ruling=HWS.CONDUCTOR_ACT, why="conductor hold")
            _slots(0)
            MC.lift(STEVE, per_ruling=HWS.CONDUCTOR_ACT, why="conductor lift")
            assert _slots() == 5, "a Conductor lift puts slots_before back: %s" % _slots()
            _slots(0)
            MC.close(STEVE, reason=REASON, ends_when=ENDS, per_ruling=HWS.CONDUCTOR_ACT, why="conductor hold")
            assert "slots_before" not in MC.rows()[0][0], MC.rows()
            MC.lift(STEVE, per_ruling=HWS.CONDUCTOR_ACT, why="conductor lift")
            assert _slots() == MC.SLOTS_USUAL, "a Conductor lift with no slots_before puts back the usual count: %s" % _slots()
            db = sqlite3.connect(str(DB))
            last = db.execute("SELECT per_ruling, owner_said FROM acts WHERE scope LIKE ? ORDER BY rev DESC LIMIT 1",
                              ("%settings%",)).fetchone()
            db.close()
            assert last == (HWS.CONDUCTOR_ACT, None), "the slot restore is recorded as the Conductor's act: %s" % (last,)
    finally:
        _clean()
        _slots(6)


def main():
    tests = [
        t_a_closed_machine_takes_no_new_launch,
        t_a_pin_on_a_closed_machine_waits,
        t_the_refusal_reads_as_a_wait,
        t_his_pass_does_not_open_it,
        t_runs_already_live_are_not_touched,
        t_closing_and_lifting_are_one_line_commands,
        t_a_closed_machine_shows_in_pipe_show,
        t_a_store_that_cannot_be_read_closes_it,
        t_the_closure_has_one_door,
        t_a_closed_machine_refuses_a_new_claim,
    ]
    failed = 0
    for fn in tests:
        try:
            fn()
            print("PASS %s" % fn.__name__)
        except Exception as exc:  # noqa: BLE001
            failed += 1
            print("FAIL %s: %s: %s" % (fn.__name__, type(exc).__name__, exc))
    print("\n%d/%d passed" % (len(tests) - failed, len(tests)))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
