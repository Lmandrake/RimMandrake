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
from selftest_seat_restart import SR, T0, check, dos, obs, run, sess  # noqa: E402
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
    """The frozen schedule fixture supplies test inputs. Live values and their evidence belong to the control store."""
    b = json.loads((Path(HERE) / "fixtures/settings/rimflow/dispatcher_schedule.json").read_text())["seat_restart"]["seats"]["BENCH"]
    soft, hard, q = b.get("backstop_ctx_tokens"), b.get("backstop_hard_tokens"), b.get("backstop_quiet_tokens")
    check(isinstance(q, int) and soft < q < hard, "schedule: soft %s < quiet %s < hard %s" % (soft, q, hard))
    check(b.get("backstop_quiet_idle_s", 0) >= 60 and "_backstop_quiet_tokens" in b,
          "schedule: a quiet wait is set and the line names its danger")
    # part 3 of RIMMANDRAKE_FINISH_CONDUCTOR_REBUILD_MISSING_PARTS_CARD_FREEZE_DIGEST_QUIET: the wait was a guess
    import control_settings as CS
    declaration = CS.DECLARATIONS["role_schedule.seat_restart.bench.backstop_quiet_idle_s"]
    note = "danger=" + declaration.danger + " " + declaration.evidence
    check("danger=" in note and "quiet_restart_replay.py" in note and "MEASURED" in note,
          "control declaration: the quiet wait names its danger and the measurement that set it (%r)" % note[:120])


NOTICE = {"type": "user", "timestamp": "2026-12-05T10:25:04.554Z", "promptSource": "system",
          "origin": {"kind": "task-notification"},
          "message": {"role": "user", "content": "<task-notification>\n<summary>Monitor event</summary>"}}


def _pending_quiet(st, s):
    """A quiet restart, requested at NOW and pending."""
    a = run(s, st, window(QUIET + 1), NOW)
    return "restart_request" in dos(a) and made(st).get("quiet") is True


def t_machine_notice_delays_never_cancels_a_quiet_restart():
    """Part 4 of RIMMANDRAKE_FINISH_CONDUCTOR_REBUILD_MISSING_PARTS_CARD_FREEZE_DIGEST_QUIET. MEASURED 2026-12-05 by
    quiet_restart_replay.py over 25 Conductor windows: of 47 quiet requests, 39 were cancelled by a machine task
    notification (a Monitor event, a run's end). A notice runs one turn; the kill waits for that turn's end."""
    st, s = fresh(), sch()
    check(_pending_quiet(st, s), "notice: a quiet restart is pending")
    scan = T.clean_scan(inputs=[NOTICE], last_at=NOW + 50)
    busy = window(QUIET + 1, kind="assistant_tool", ended_at=NOW + 50, sessions=[sess(status="busy")], cursor=scan)
    for k in range(1, 5):
        a = run(s, st, busy, NOW + 60 * k)
        check(not {"restart_cancel", "restart_kill"}.intersection(dos(a)) and made(st).get("state") == "pending",
              "notice: tick %d of the notice's turn holds, never cancels or fails (%s, %s)" % (k, dos(a), made(st).get("state")))
    done = window(QUIET + 1, ended_at=NOW + 290, cursor=T.clean_scan(inputs=[NOTICE], last_at=NOW + 290))
    a = run(s, st, done, NOW + 330)
    check("restart_kill" in dos(a), "notice: the kill comes at the notice turn's end (%s)" % dos(a))
    rs = {"source": "backstop", "quiet": True, "tx_offset": 0, "ts": NOW, "cancel_after": NOW - 900}
    cfg = {"kind": "conductor", "goodbye_quiet_s": 0}
    v, _ = SR.cursor_verdict(cfg, dict(rs), T.clean_scan(inputs=[NOTICE]), NOW + 60)
    check(v != "cancel", "notice: the cursor verdict does not cancel a quiet restart for a notice (%s)" % v)
    v, _ = SR.cursor_verdict(cfg, dict(rs, quiet=False), T.clean_scan(inputs=[NOTICE]), NOW + 60)
    # 2026-12-20 18:39Z a notice cancelled a soft backstop at 180,947 tokens and none armed again while he talked
    # (selftest_conductor_send_restart.py): the soft line waits out a notice's turn too
    check(v != "cancel", "notice: a soft backstop restart waits out a notice too, never cancelled by it (%s)" % v)


def t_his_message_still_cancels_a_quiet_restart():
    st, s = fresh(), sch()
    check(_pending_quiet(st, s), "his message: a quiet restart is pending")
    his = window(QUIET + 1, human_at=NOW + 30, ended_at=NOW - 700)
    his["seat_restart"]["tx"] = lambda seat, ss: {"ctx_tokens": QUIET + 1, "last_kind": "user", "last_at": NOW + 30,
                                                  "last_user_at": NOW + 30, "size": 0}
    a = run(s, st, his, NOW + 60)
    check("restart_cancel" in dos(a), "his message: his message after the request cancels it (%s)" % dos(a))
    rs = {"source": "backstop", "quiet": True, "tx_offset": 0, "ts": NOW, "cancel_after": NOW - 900}
    human = {"type": "user", "timestamp": "2026-12-05T10:25:04Z", "origin": {"kind": "human"}, "promptSource": "typed",
             "message": {"role": "user", "content": "wait"}}
    v, _ = SR.cursor_verdict({"kind": "conductor"}, rs, T.clean_scan(human=[human], inputs=[human]), NOW + 60)
    check(v == "cancel", "his message: the cursor verdict cancels for his input (%s)" % v)

    st = fresh()
    check(_pending_quiet(st, s), "cursor only: a quiet restart is pending")
    stale = window(QUIET + 1, cursor=T.clean_scan(human=[human], inputs=[human], last_at=NOW + 30))
    actions = dos(run(s, st, stale, NOW + 60))
    check("restart_cancel" in actions and "restart_kill" not in actions and made(st).get("state") == "cancelled",
          "cursor only: his message cancels despite the stale transcript summary (%s)" % actions)


WATCHER = ("f=/mnt/d/ClaudeWork/rimmandrake/conductor/log.md; n=$(wc -c <\"$f\"); while true; do m=$(wc -c <\"$f\" "
           "2>/dev/null || echo \"$n\"); if [ \"$m\" -gt \"$n\" ]; then tail -c +$((n+1)) \"$f\" | grep -E "
           "'(DISPATCHER ESCALATION|NEEDS CONDUCTOR)' | cut -c1-600; n=$m; fi; sleep 20; done")


def t_log_watcher_ends_with_the_window():
    """MEASURED 2026-12-05 over the Conductor transcripts of 2026-11-21..12-05: the Conductor log watcher of the
    diagnosis card was open to the window's end in 332 windows (median 96 min), and it held every restart but a
    goodbye. It ends with the window; the fresh window starts its own. Any other command still holds."""
    import shlex
    import selftest_restart_hold_not_mcp as H
    root = os.path.join(T.TMP, "proc-watcher")
    proc = H._fake_proc(root)
    proc(500, 1, "claude", env="HOME=/home/x\0")
    proc(501, 500, "/usr/bin/zsh -c " + shlex.quote("source /h/.claude/shell-snapshots/s.sh && eval " + WATCHER),
         env="HOME=/home/x\0")
    empty = os.path.join(T.TMP, "empty_tx.jsonl")
    open(empty, "w").close()
    held = SR.conductor_holds(500, empty, proc=root)
    check(held == [], "watcher: the Conductor log watcher holds no Conductor restart (%s)" % held)
    check(SR.background_holds(500, root) != [], "watcher: a doorbell seat's restart still waits for it")
    tailf = ("f=/mnt/d/ClaudeWork/rimmandrake/conductor/log.md; tail -n 0 -F \"$f\" 2>/dev/null | grep --line-buffered "
             "-E '(DISPATCHER ESCALATION|NEEDS CONDUCTOR)'")
    proc(503, 500, "/usr/bin/zsh -c " + shlex.quote("source /h/.claude/shell-snapshots/s.sh && eval " + tailf),
         env="HOME=/home/x\0")
    held = SR.conductor_holds(500, empty, proc=root)
    check(held == [], "watcher: the tail -F form of the same watcher holds nothing either (%s)" % held)
    check(not SR.is_conductor_log_watcher("cat /mnt/d/ClaudeWork/rimmandrake/conductor/log.md | grep x")
          and not SR.is_conductor_log_watcher("while true; do ./pipe show; sleep 60; done"),
          "watcher: a one-off read of the log, or a loop on anything else, is no watcher")
    proc(502, 500, "./publish -m x", env=H.BASH_ENV)
    held = SR.conductor_holds(500, empty, proc=root)
    check(len(held) == 1 and "./publish" in held[0] and "conductor/log.md" not in held[0],
          "watcher: any other command still holds, and the line names only it (%s)" % held)


def main():
    for fn in (t_quiet_fires_without_his_four_hours,
               t_no_quiet_restart_when_he_waits_or_a_reply_runs,
               t_under_the_quiet_line_today_rule_stands,
               t_off_without_the_key,
               t_schedule_keys_the_line,
               t_machine_notice_delays_never_cancels_a_quiet_restart,
               t_his_message_still_cancels_a_quiet_restart,
               t_log_watcher_ends_with_the_window):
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
