#!/usr/bin/env python3
"""selftest_quiet_restart_replay.py - the replay of Conductor transcripts through the real restart decision
(quiet_restart_replay.py; item RIMMANDRAKE_FINISH_CONDUCTOR_REBUILD_MISSING_PARTS_CARD_FREEZE_DIGEST_QUIET, parts 3 and
4). Synthetic transcripts in a temp folder, the frozen schedule fixture; nothing real is read or signalled.
Page: design/specs/2026-12-05-conductor-finish/boundary_quiet_replay.md.
"""
import datetime
import json
import os
import shutil
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import quiet_restart_replay as Q  # noqa: E402  (points the Dispatcher's state at its own temp folder)
import dispatcher as D  # noqa: E402

FIXTURE = os.path.join(HERE, "fixtures", "settings", "rimflow", "dispatcher_schedule.json")
TMP = tempfile.mkdtemp(prefix="selftest_quiet_replay_")
FAILS = []
T0 = datetime.datetime(2026, 12, 5, 10, 0, tzinfo=datetime.timezone.utc).timestamp()
WATCH = ("f=/mnt/d/ClaudeWork/rimmandrake/conductor/log.md; n=$(wc -c <\"$f\"); while true; do m=$(wc -c <\"$f\"); "
         "if [ \"$m\" -gt \"$n\" ]; then tail -c +$((n+1)) \"$f\"; n=$m; fi; sleep 20; done")


def check(ok, msg):
    print(("ok    " if ok else "FAIL  ") + msg)
    if not ok:
        FAILS.append(msg)


def iso(s):
    return datetime.datetime.fromtimestamp(T0 + s, datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.000Z")


def his(s, text="status?"):
    return {"type": "user", "uuid": "h%d" % s, "timestamp": iso(s), "origin": {"kind": "human"},
            "promptSource": "typed", "message": {"role": "user", "content": text}}


def notice(s, tool_id="toolu_x"):
    return {"type": "user", "timestamp": iso(s), "origin": {"kind": "task-notification"}, "promptSource": "system",
            "message": {"role": "user", "content": "<task-notification>\n<tool-use-id>%s</tool-use-id>" % tool_id}}


def turn_end(s, ctx=260_000):
    return {"type": "assistant", "timestamp": iso(s), "message": {"id": "m%d" % s, "stop_reason": "end_turn",
            "usage": {"input_tokens": 10, "cache_read_input_tokens": ctx - 10},
            "content": [{"type": "text", "text": "done"}]}}


def background(s, tool_id, name="Bash", command="sleep 9999"):
    return {"type": "assistant", "timestamp": iso(s), "message": {"id": "b%d" % s, "stop_reason": "tool_use",
            "usage": {"input_tokens": 10, "cache_read_input_tokens": 259_990},
            "content": [{"type": "tool_use", "id": tool_id, "name": name,
                         "input": {"command": command, "run_in_background": name == "Bash"}}]}}


def tool_result(s):
    return {"type": "user", "timestamp": iso(s), "message": {"role": "user", "content": [
        {"type": "tool_result", "tool_use_id": "x", "content": "running in background"}]}}


def window(name, recs):
    p = os.path.join(TMP, name + ".jsonl")
    with open(p, "w") as f:
        for r in recs:
            f.write(json.dumps(r) + "\n")
    return p


def go(recs, name, idle=600):
    sch = D.load_schedule(FIXTURE)
    return Q.replay(window(name, recs), sch, [], idle, 250_000)


def t_quiet_window_is_killed_at_the_quiet_wait():
    r = go([his(0), turn_end(60), turn_end(7200, 1)], "quiet")
    check(r["fire_at"] is not None and r["kind"] == "quiet" and 660 <= r["fire_at"] - T0 <= 660 + 3 * Q.TICK_S,
          "quiet: a window over the line, answered and idle, is killed one quiet wait after its turn ended (%s)"
          % ({k: r[k] for k in ("kind", "fire_at")} if r else r))
    r = go([his(0), turn_end(60), turn_end(7200, 1)], "quiet900", idle=900)
    # The 900-second wait ends at tick 960. The fixture's 20-second grace puts the kill on the next tick.
    check(r["kind"] == "quiet" and r["fire_at"] == T0 + 960 + Q.TICK_S,
          "quiet: the 900-second wait produces a quiet kill at tick 1080 (kind=%s, elapsed=%s)"
          % (r["kind"], r["fire_at"] - T0 if r["fire_at"] is not None else None))


def t_his_waiting_message_is_never_killed():
    r = go([his(0), turn_end(60), his(300)], "waits")
    check(r["fire_at"] is None, "waits: his message as the last record is never killed (%s)" % r["fire_at"])


def t_machine_notice_delays_the_kill():
    # the request goes at the tick of T0+720 (the turn ended at 60, the wait is 600); the notice lands 10 s later
    recs = [his(0), turn_end(60), notice(730), turn_end(790), turn_end(7200, 1)]
    r = go(recs, "notice")
    check(r["fire_at"] is not None and 790 <= r["fire_at"] - T0 <= 790 + 2 * Q.TICK_S and r["cancels"] == 0,
          "notice: a notice after the request delays the kill to its turn's end, never cancels it (%s, cancels %s)"
          % (r["fire_at"] - T0 if r["fire_at"] else None, r["cancels"]))


def t_log_watcher_holds_nothing_other_commands_hold():
    recs = [his(0), background(30, "toolu_w", "Monitor", WATCH), tool_result(31), turn_end(60), turn_end(7200, 1)]
    r = go(recs, "watcher")
    check(r["fire_at"] is not None, "watcher: the Conductor log watcher holds no kill (%s)" % r["fire_at"])
    recs = [his(0), background(30, "toolu_b"), tool_result(31), turn_end(60), turn_end(7200, 1)]
    r = go(recs, "bg")
    check(r["fire_at"] is None, "watcher: another background command still holds the kill (%s)" % r["fire_at"])
    recs = [his(0), background(30, "toolu_c"), tool_result(31), turn_end(60), notice(400, "toolu_c"), turn_end(420),
            turn_end(7200, 1)]
    r = go(recs, "bg_ends")
    check(r["fire_at"] is not None and r["fire_at"] - T0 >= 420,
          "watcher: a command ends at its notice, then the kill comes (%s)" % (r["fire_at"] - T0 if r["fire_at"] else None))


def t_summary_counts_kills_inside_the_window_only():
    rows = [{"fire_at": 100.0, "end_at": 200.0, "kind": "quiet", "his_next_s": 60, "cancels": 0},
            {"fire_at": 290.0, "end_at": 200.0, "kind": "quiet", "his_next_s": None, "cancels": 1},
            {"fire_at": None, "end_at": 200.0, "kind": None, "cancels": 2}, None]
    line = Q.summary(rows, 600)
    check("fires in 1," in line and "1 kill(s) after the window's last record not counted" in line
          and "3 request(s) cancelled" in line and "3 window(s) replayed" in line,
          "summary: a kill after the window's last record is not counted as a fire, and is named (%s)" % line)


def main():
    for fn in (t_quiet_window_is_killed_at_the_quiet_wait, t_his_waiting_message_is_never_killed,
               t_machine_notice_delays_the_kill, t_log_watcher_holds_nothing_other_commands_hold,
               t_summary_counts_kills_inside_the_window_only):
        try:
            fn()
        except Exception as e:  # noqa: BLE001
            import traceback
            traceback.print_exc()
            check(False, "%s raised %s: %s" % (fn.__name__, type(e).__name__, e))
    shutil.rmtree(TMP, ignore_errors=True)
    shutil.rmtree(Q.TMP, ignore_errors=True)
    print("\n%s: %d failure(s)" % ("FAIL" if FAILS else "PASS", len(FAILS)))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
