#!/usr/bin/env python3
"""selftest_desktop_session_launch_guard.py - promises of design/specs/2026-12-13-desktop-session-launch-guard/boundary.md.

Exercises game_instance.py launch / session-check / games / procs and infrastructure/stevedesktop/rw_game.sh up on
fake_two_games.py (real Linux processes, shimmed powershell.exe, no Windows touched).
"""
import os
import shutil
import sys
from types import SimpleNamespace

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
sys.path.insert(0, HERE)
sys.dont_write_bytecode = True
import fake_two_games as F  # noqa: E402
import game_instance as G  # noqa: E402

FAILS = []


def check(ok, msg):
    print(("ok   " if ok else "FAIL ") + msg)
    if not ok:
        FAILS.append(msg)


def t_launch_refuses_session_zero(w):
    for label, sess in (("session0-admin", "0|True"), ("session0-nonadmin", "0|False")):
        for game in ("a", "b"):
            w.clear()
            if game == "b" and os.path.exists(w.b_dir):
                shutil.rmtree(w.b_dir)
            r = w.gi("launch", game, FAKE_NO_STEAM="1", FAKE_PS_SESSION=sess)
            err = r.stderr
            starts = w.log_lines("START")
            copies = w.log_lines("robocopy")
            prepared = (game == "b" and os.path.exists(w.b_dir))
            check(r.returncode == G.EX_REFUSED and "session 0" in err.lower()
                  and "ssh mandrake@stevedesktop-wsl" in err and "steam is not running" not in err.lower()
                  and "steam not running" not in err.lower()
                  and not starts and not copies and not prepared and w.gi("pid", game).stdout.strip() == "",
                  "launch-refuses-session-zero (%s, game %s): rc=%s starts=%d copies=%d prepared=%s err=%r"
                  % (label, game, r.returncode, len(starts), len(copies), prepared, err.strip()[-200:]))


def t_launch_refuses_elevated_desktop_session(w):
    for game in ("a", "b"):
        w.clear()
        r = w.gi("launch", game, FAKE_PS_SESSION="1|True")
        err = r.stderr
        starts = w.log_lines("START")
        check(r.returncode == G.EX_REFUSED and "administrator" in err.lower()
              and not starts and w.gi("pid", game).stdout.strip() == "",
              "launch-refuses-elevated-desktop-session (game %s): rc=%s starts=%d err=%r"
              % (game, r.returncode, len(starts), err.strip()[-200:]))
    # stays-green: non-elevated desktop sessions (Session 1 and RDP Session 2) are allowed
    w.clear()
    r1 = w.gi("session-check", "b", FAKE_PS_SESSION="1|False")
    r2 = w.gi("session-check", "b", FAKE_PS_SESSION="2|False")
    check(r1.returncode == 0 and r2.returncode == 0,
          "stays-green: non-elevated session 1 and session 2 pass session-check (rc1=%s rc2=%s)"
          % (r1.returncode, r2.returncode))


def t_launch_blind_when_session_unreadable(w):
    for mode in ("fail", "no_marker", "bad_line"):
        w.clear()
        r_chk = w.gi("session-check", "b", FAKE_PS_SESSION=mode)
        check(r_chk.returncode == G.EX_BLIND and "BLIND:" in r_chk.stderr,
              "session-check is blind (%s): rc=%s err=%r" % (mode, r_chk.returncode, r_chk.stderr.strip()[-180:]))
        for game in ("a", "b"):
            w.clear()
            r_ln = w.gi("launch", game, FAKE_PS_SESSION=mode)
            starts = w.log_lines("START")
            check(r_ln.returncode == G.EX_BLIND and "BLIND:" in r_ln.stderr and not starts,
                  "launch-blind-when-session-unreadable (%s, game %s): rc=%s starts=%d err=%r"
                  % (mode, game, r_ln.returncode, len(starts), r_ln.stderr.strip()[-180:]))


def t_rw_game_up_refuses_session_zero_and_elevated(w):
    sh = os.path.join(REPO, "infrastructure", "stevedesktop", "rw_game.sh")
    for inst in (None, "b"):
        for sess in ("0|True", "0|False", "1|True"):
            w.clear()
            r = w.run([sh, "up"], instance=inst, RW_GAME_GUARDED="1", FAKE_NO_STEAM="1", FAKE_PS_SESSION=sess)
            out = r.stdout + r.stderr
            starts = w.log_lines("START")
            check(r.returncode == G.EX_REFUSED and "REFUSED:" in out and "Steam not running" not in out
                  and "audio route:" not in out and not starts and w.gi("pid", inst or "a").stdout.strip() == "",
                  "rw-game-up-refuses-session-zero-and-elevated (inst=%s, sess=%s): rc=%s starts=%d out=%r"
                  % (inst or "a", sess, r.returncode, len(starts), out.strip()[-200:]))
    # stays-green: non-elevated Session 1 still launches through rw_game.sh up
    w.clear()
    r_ok = w.run([sh, "up"], instance="b", RW_GAME_GUARDED="1", FAKE_PS_SESSION="1|False")
    pid_b = w.gi("pid", "b").stdout.strip()
    check(r_ok.returncode == 0 and pid_b.isdigit(),
          "stays-green: rw_game.sh up launches game b in non-elevated session 1 (rc=%s pid=%r err=%r)"
          % (r_ok.returncode, pid_b, r_ok.stderr.strip()[-180:]))
    w.clear()


def t_blind_diagnostic_names_session_zero_pid(w):
    w.clear()
    pid = w.start_b()
    orig_ps = G._ps
    try:
        r = w.gi("pid", "b", FAKE_PS_MODE="unreadable_session0")
        check(r.returncode == G.EX_BLIND
              and ("cannot read the command line of game pid [%d]" % pid) in r.stderr
              and "session 0" in r.stderr.lower(),
              "blind-diagnostic-names-session-zero-pid: rc=%s err=%r" % (r.returncode, r.stderr.strip()[-240:]))
        # legacy 3-field pid|start|cmd format (no s<session>) still parses and raises Blind without crashing
        r_leg = w.gi("pid", "b", FAKE_PS_MODE="unreadable")
        check(r_leg.returncode == G.EX_BLIND
              and ("cannot read the command line of game pid [%d]" % pid) in r_leg.stderr
              and "session 0" not in r_leg.stderr.lower(),
              "stays-green: legacy unreadable pid|start|cmd raises Blind cleanly (rc=%s err=%r)"
              % (r_leg.returncode, r_leg.stderr.strip()[-200:]))
        # readable legacy 3-field pid|start|cmd keeps cmd intact with session=None
        leg_cmd = '"C:\\Game\\RimWorldWin64.exe" -savedatafolder=C:\\instances\\b'
        G._ps = lambda _script, timeout=60: SimpleNamespace(
            returncode=0, stdout="%d|1700000000000|%s\n%s\n" % (pid, leg_cmd, G.LIST_OK), stderr="")
        leg_rows = G.games()
        check(len(leg_rows) == 1 and leg_rows[0]["pid"] == pid and leg_rows[0]["session"] is None
              and leg_rows[0]["cmd"] == leg_cmd and leg_rows[0]["instance"] == "b",
              "stays-green: legacy readable pid|start|cmd keeps cmd with session=None (rows=%r)" % (leg_rows,))
        # 4-field non-zero-session unreadable row parses session=1 and raises Blind without naming session 0; its own
        # creation time makes it a process never read with its command line (the one above keeps its owner: _SEEN)
        G._ps = lambda _script, timeout=60: SimpleNamespace(
            returncode=0, stdout="%d|1700000001000|s1|\n%s\n" % (pid, G.LIST_OK), stderr="")
        s1_rows = G.games()
        s1_err = None
        try:
            G.procs("b")
        except G.Blind as e:
            s1_err = str(e)
        check(len(s1_rows) == 1 and s1_rows[0]["session"] == 1 and s1_rows[0]["instance"] is None
              and s1_err is not None
              and ("cannot read the command line of game pid [%d]" % pid) in s1_err
              and "session 0" not in s1_err.lower(),
              "stays-green: unreadable session 1 row parses session=1 and omits session 0 (rows=%r err=%r)"
              % (s1_rows, s1_err))
    finally:
        G._ps = orig_ps
        w.clear()


def _other_closing(promise, cases):
    """The cases live in selftest_game_instance_other_closing.py (the outcome check of HARNESS_REPAIR_CAUSE_8B4ECB27 and
    HARNESS_REPAIR_CAUSE_0B3F6FA7)."""
    import selftest_game_instance_other_closing as OC
    before = len(OC.FAILS)
    getattr(OC, cases)()
    check(len(OC.FAILS) == before, "%s: %s" % (promise, OC.FAILS[before:] or "all cases pass"))


def t_another_instances_closing_game_keeps_its_owner(w):
    _other_closing("another-instances-closing-game-keeps-its-owner", "same_process")


def t_fresh_process_reads_a_closing_games_owner_in_its_log(w):
    _other_closing("fresh-process-reads-a-closing-games-owner-in-its-log", "fresh_process")


def main():
    w = F.World(REPO)
    try:
        for fn in (t_launch_refuses_session_zero,
                   t_launch_refuses_elevated_desktop_session,
                   t_launch_blind_when_session_unreadable,
                   t_rw_game_up_refuses_session_zero_and_elevated,
                   t_blind_diagnostic_names_session_zero_pid,
                   t_another_instances_closing_game_keeps_its_owner,
                   t_fresh_process_reads_a_closing_games_owner_in_its_log):
            fn(w)
    finally:
        w.close()
    print("\n%s (%d failed)" % ("FAIL" if FAILS else "PASS", len(FAILS)))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
