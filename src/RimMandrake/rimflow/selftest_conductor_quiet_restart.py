#!/usr/bin/env python3
"""selftest_conductor_quiet_restart.py — the soft restart at a quiet moment
(RIMMANDRAKE_BUILD_CONDUCTOR_REBUILD_STEPS_THREE_TO_SEVEN_AND_SOFT_RESTART; his card answer of about 9:17 AM PST
2026-12-04: "Soft restart at a quiet moment", the 400,000 line kept). Simulated windows through the real decide();
nothing real is signalled. Page: design/specs/2026-12-04-conductor-review/boundary_quiet_restart.md.
  quiet     over backstop_quiet_tokens, the turn ended backstop_quiet_idle_s ago and his last message answered: restart,
            with no 4-hour wait for his silence
  waits     a message of his that waits, a reply in flight, a turn that just ended, a live helper, his hold: no restart
  under     under the quiet line, today's soft rule (4 h of his silence) stands
  off       no key, no quiet restart
  schedule  the schedule's fixture keys the line between the soft line and the hard line
"""
import json
import os
import sys
from pathlib import Path

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import selftest_seat_restart as T  # noqa: E402  (sets RM_DISPATCHER_STATE to its temp dir before dispatcher loads)
from selftest_seat_restart import T0, check, dos, obs, run, sess  # noqa: E402
import reset_mode as RM  # noqa: E402

SOFT, QUIET, HARD = 110_000, 250_000, 400_000
NOW = T0 + 5000


def sch(**kw):
    return T.sched(**dict({"kind": "conductor", "backstop_busy": True, "backstop_ctx_tokens": SOFT,
                           "backstop_hard_tokens": HARD, "backstop_human_idle_s": 14400, "grace_s": 20, "quiet_s": 20,
                           "hold_ceiling_tokens": 600_000, "hold_max_s": 14400, "backstop_idle_s": 1800,
                           "backstop_quiet_tokens": QUIET, "backstop_quiet_idle_s": 600}, **kw))


def window(ctx, human_at=NOW - 900, ended_at=NOW - 700, kind="assistant_end", mode=None, **kw):
    a = dict(tx={"ctx_tokens": ctx, "last_kind": kind, "last_at": ended_at, "last_user_at": human_at, "size": 0},
             last_human=(human_at, None, None, 0))
    a.update(kw)
    o = obs(**a)
    if mode is not None:
        o["seat_restart"]["mode"] = lambda seat, s: {"mode": mode, "at": NOW - 60}
    return o


def made(st):
    return (st["seat_restart"].get("FOUNDRY") or {})


def fresh():
    return {"seats": {}, "seat_restart": {}}


def t_quiet_fires_without_his_four_hours():
    st, s = fresh(), sch()
    a = run(s, st, window(QUIET + 1), NOW)
    rs = made(st)
    check("restart_request" in dos(a) and rs.get("state") == "pending" and rs.get("quiet") is True,
          "quiet: over the quiet line, turn ended 700 s ago, his message 900 s ago and answered: pending (%s)" % dos(a))
    check("quiet" in (rs.get("reason") or ""), "quiet: the reason names the quiet restart (%s)" % rs.get("reason"))
    a = run(s, st, window(QUIET + 1), NOW + 60)
    check("restart_kill" in dos(a), "quiet: and the kill follows at grace (%s)" % dos(a))


def t_no_quiet_restart_when_he_waits_or_a_reply_runs():
    cases = (
        ("his message waits (last record is his)", window(QUIET + 1, kind="user")),
        ("a reply in flight (tool call open)", window(QUIET + 1, kind="assistant_tool")),
        ("the window is busy", window(QUIET + 1, sessions=[sess(status="busy")])),
        ("the turn ended 60 s ago", window(QUIET + 1, ended_at=NOW - 60)),
        ("his last message is later than the ended turn", window(QUIET + 1, human_at=NOW - 650, ended_at=NOW - 700)),
        ("no reading of his last message", window(QUIET + 1, last_human=None)),
        ("a live helper", window(QUIET + 1, helpers=[{"alive": True, "name": "h"}])),
        ("his hold", window(QUIET + 1, mode=RM.HOLD)),
    )
    for label, o in cases:
        st, s = fresh(), sch()
        a = run(s, st, o, NOW)
        check("restart_request" not in dos(a) and not made(st).get("state"), "no quiet restart: %s (%s)" % (label, dos(a)))


    st = fresh()
    a = run(sch(backstop_quiet_idle_s=900), st, window(QUIET + 1), NOW)
    check("restart_request" not in dos(a) and not made(st).get("state"),
          "no quiet restart: 700 s of a configured 900 s wait (%s)" % dos(a))


def t_under_the_quiet_line_today_rule_stands():
    st, s = fresh(), sch()
    a = run(s, st, window(QUIET - 1), NOW)
    check("restart_request" not in dos(a), "under the quiet line, his word 900 s ago: no restart (%s)" % dos(a))
    st = fresh()
    a = run(s, st, window(QUIET - 1, human_at=NOW - 20000, ended_at=NOW - 2000), NOW)
    check("restart_request" in dos(a) and not made(st).get("quiet"), "under it, 4 h of silence: today's soft rule (%s)" % dos(a))


def t_off_without_the_key():
    st, s = fresh(), sch(backstop_quiet_tokens=0)
    a = run(s, st, window(QUIET + 1), NOW)
    check("restart_request" not in dos(a), "no key: no quiet restart (%s)" % dos(a))


def t_schedule_keys_the_line():
    """The two keys live in the schedule JSON (not the control store). This reads its frozen fixture, the named
    settings input of the test suite; the live file carries the same keys (checked at the change, not here)."""
    b = json.loads((Path(HERE) / "fixtures/settings/rimflow/dispatcher_schedule.json").read_text())["seat_restart"]["seats"]["BENCH"]
    soft, hard, q = b.get("backstop_ctx_tokens"), b.get("backstop_hard_tokens"), b.get("backstop_quiet_tokens")
    check(isinstance(q, int) and soft < q < hard, "schedule: soft %s < quiet %s < hard %s" % (soft, q, hard))
    check(b.get("backstop_quiet_idle_s", 0) >= 60 and "_backstop_quiet_tokens" in b,
          "schedule: a quiet wait is set and the line names its danger")


def main():
    for fn in (t_quiet_fires_without_his_four_hours,
               t_no_quiet_restart_when_he_waits_or_a_reply_runs,
               t_under_the_quiet_line_today_rule_stands,
               t_off_without_the_key,
               t_schedule_keys_the_line):
        try:
            fn()
        except Exception as e:  # noqa: BLE001
            import traceback
            traceback.print_exc()
            check(False, "%s raised %s: %s" % (fn.__name__, type(e).__name__, e))
    print("\n%s: %d failure(s)" % ("FAIL" if T.FAILS else "PASS", len(T.FAILS)))
    return 1 if T.FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
