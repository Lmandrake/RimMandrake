#!/usr/bin/env python3
"""Unit tests deciding every promise of design/specs/2026-12-12-machine-closed/boundary.md
(RIMMANDRAKE_RECONFIGURE_STEVEDESKTOP_DISKS_TO_STUDY_PICK_A): a closed machine takes no new launch.

Runs the real machine_closed, control_settings, control, game_lock and detached_helper code against a throwaway control
store. Writes no live state and touches no machine.
"""
import io
import json
import os
import sqlite3
import sys
import tempfile
from contextlib import redirect_stdout
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

_TMP = tempfile.TemporaryDirectory(prefix="machine_closed_test_")
DB = Path(_TMP.name) / "control.db"
os.environ["RM_CONTROL_DB"] = str(DB)

import control as C  # noqa: E402
import control_settings as S  # noqa: E402
import detached_helper as DH  # noqa: E402
import host_work_switch as HWS  # noqa: E402
import machine_closed as MC  # noqa: E402
DH.CLAUDE_LIMIT_READER = lambda: (None, [], 0.0)     # the live limit of Claude runs is no fixture

C.init(p=DB)
ARCH, STEVE = "Archmagi", "SteveDesktop"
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


def _launch(host=None, here=ARCH, **flags):
    """-> the refusal of one hand launch, asked on the machine `here`."""
    args = SimpleNamespace(host=host, item="RIMMANDRAKE_CLOSED_MACHINE_CASE", model="opus", seat="BENCH", **flags)
    extra = {"despite_off": flags["despite_off"]} if flags.get("despite_off") else {}
    with patch.dict(os.environ, {"RM_HOST": here}), patch.object(DH, "SWITCH_READER", lambda _spec: None):
        return DH.switch_refusal(args, {}, extra)


def _main_launch(argv, here=ARCH):
    """Run DH.main(argv) offline from the Conductor window on `here`; -> (rc, out, dispatch, local_launch, opener)."""
    env = {k: v for k, v in os.environ.items() if k != "RM_ROLE_UNIT"}
    env["RM_HOST"] = here
    out = io.StringIO()
    with patch.dict(os.environ, env, clear=True), redirect_stdout(out), \
            patch.object(DH, "caller_faults", return_value=(0, "", "", None)), \
            patch.object(DH, "order_hold", return_value=(None, None)), \
            patch.object(DH, "hand_park_hold", return_value=(None, {}, {})), \
            patch.object(DH, "hand_order_pass", return_value=(None, {"launch_order": {"why": "fixture"}})), \
            patch.object(DH, "brief_off_note", return_value=(None, [])), \
            patch.object(DH, "hand_game_mods", return_value=(None, {})), \
            patch.object(DH, "hand_load_hold", return_value=(None, "", {})), \
            patch.object(DH, "PARK_READER", lambda: {}), \
            patch.object(DH, "SWITCH_READER", return_value=None), \
            patch.object(DH, "DIRECT_OPENER", return_value=(0, "direct line RIMMANDRAKE_CLOSED_DIRECT (mine): x")) as opener, \
            patch.object(DH, "launch_on_host", return_value=0) as dispatch, \
            patch.object(DH, "launch", return_value=(0, "DETACHED fixture")) as local_launch:
        rc = DH.main(argv)
    return rc, out.getvalue(), dispatch, local_launch, opener


def t_a_closed_machine_takes_no_new_launch():
    """A launch for closed SteveDesktop is refused with the reason, from Archmagi and on the machine itself, under its
    stored name and its shown name; Archmagi takes its own launches; after the lift every launch goes again."""
    _clean()
    try:
        assert _launch(STEVE) is None and _launch(here=STEVE) is None, "open: no refusal"
        _close()
        for got in (_launch(STEVE), _launch("Guardian"), _launch(here=STEVE)):
            assert got and got.startswith("REFUSED"), got
            for word in (REASON, ENDS, MC.CLOSED_MARK):
                assert word in got, (word, got)
        assert _launch() is None and _launch(ARCH) is None, "Archmagi stays open"
        _open()
        assert _launch(STEVE) is None and _launch(here=STEVE) is None, "lifted"
    finally:
        _clean()


def t_remote_launch_command_refuses_before_dispatch():
    _clean()
    try:
        _close()
        base = ["launch", "--host", "Guardian", "--seat", "BENCH", "--brief", "fixture", "--budget-usd", "0"]
        for extra_argv in (["--item", "RIMMANDRAKE_CLOSED_MACHINE_CASE"], ["--direct", "fix closed host case"]):
            rc, out, dispatch, local_launch, opener = _main_launch(base + extra_argv, here=ARCH)
            dispatch.assert_not_called()
            local_launch.assert_not_called()
            opener.assert_not_called()
            assert rc == 2 and all(word in out for word in ("Guardian", REASON, ENDS, MC.CLOSED_MARK)), (extra_argv, rc, out)
    finally:
        _clean()


def t_his_pass_does_not_open_it():
    """--despite-load and --despite-off pass a load line and an off control, never a closed machine."""
    _clean()
    try:
        _close()
        for flags in ({"despite_load": "why"}, {"despite_off": "why"}, {"despite_load": "why", "despite_off": "why"}):
            for host, here in ((STEVE, ARCH), (None, STEVE)):
                got = _launch(host, here=here, **flags)
                assert got and MC.CLOSED_MARK in got, (host, here, flags, got)
        base = ["launch", "--seat", "BENCH", "--item", "RIMMANDRAKE_CLOSED_MACHINE_CASE",
                "--brief", "fixture", "--budget-usd", "0"]
        for pass_argv in (["--despite-load", "why"], ["--despite-off", "why"],
                          ["--despite-load", "why", "--despite-off", "why"]):
            for host_argv, here in ((["--host", "Guardian"], ARCH), ([], STEVE)):
                rc, out, dispatch, local_launch, opener = _main_launch(base + host_argv + pass_argv, here=here)
                dispatch.assert_not_called()
                local_launch.assert_not_called()
                opener.assert_not_called()
                assert rc == 2 and MC.CLOSED_MARK in out, (host_argv, here, pass_argv, rc, out)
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
        (fake_root / "src" / "RimMandrake" / "rimflow" / "steering_numbers.seed.json").write_text('{"machine_closed.machines": []}\n', encoding="utf-8")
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
        refused = _launch(STEVE)
    assert refused and "COULD NOT LOOK" in refused, refused
    # A malformed row in the store (missing required reason/ends_when) also reads as COULD NOT LOOK and closes SteveDesktop
    bad = DB.with_name("corrupt_row.db")
    if bad.exists():
        bad.unlink()
    C.init(p=bad)
    db = sqlite3.connect(str(bad))
    db.execute("UPDATE settings SET value = ? WHERE name = ?", ('[{"machine": "SteveDesktop"}]', MC.NAME))
    db.commit()
    db.close()
    bad_got = MC.closed_texts(p=bad)
    assert set(bad_got) == {STEVE} and "COULD NOT LOOK" in bad_got[STEVE] and MC.CLOSED_MARK in bad_got[STEVE], bad_got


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


def main():
    tests = [
        t_a_closed_machine_takes_no_new_launch,
        t_remote_launch_command_refuses_before_dispatch,
        t_his_pass_does_not_open_it,
        t_closing_and_lifting_are_one_line_commands,
        t_a_closed_machine_shows_in_pipe_show,
        t_a_store_that_cannot_be_read_closes_it,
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
