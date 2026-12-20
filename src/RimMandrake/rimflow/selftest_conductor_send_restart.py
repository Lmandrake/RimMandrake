#!/usr/bin/env python3
"""selftest_conductor_send_restart.py — the Conductor restarts at his send past the quiet line
(RIMMANDRAKE_RETUNE_CONDUCTOR_AND_MACHINERY_FOR_SOLO_RUNS; owner 2026-12-20: "you are past your context limit right
now, and I don't know why you aren't resetting"). Page: design/specs/2026-12-20-conductor-for-solo/report.md
§The restart at his send.
  reason    send_restart_reason fires in auto past backstop_quiet_tokens with nothing holding, and never otherwise
  hook      conductor_goodbye.send_restart puts the CONTEXT RESTART steps on his prompt only when the reason fires
  request   `request --ticket CONTEXT` binds the cursor to the START of his last message, so the wake carries it;
            no message of his -> REFUSED; a CONTEXT ticket is a label (no ledger note)
  wake      the fresh window's wake prints that message whole and says to answer it first
  notice    a machine notice delays a soft backstop to the notice turn's end and never cancels it (the miss of
            2026-12-20 18:39Z); his own input still cancels it
"""
import contextlib
import importlib.util
import io
import os
import sys
from pathlib import Path
from unittest.mock import patch

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import selftest_seat_restart as T  # noqa: E402  (sets RM_DISPATCHER_STATE to its temp dir before dispatcher loads)
from selftest_seat_restart import SR, T0, check  # noqa: E402
import reset_mode as RM  # noqa: E402

LINE = 150_000
CFG = {"kind": "conductor", "backstop": True, "backstop_quiet_tokens": LINE}
TX = {"ctx_tokens": LINE + 1}

HOOK_PATH = Path(HERE).parents[2] / ".claude" / "hooks" / "conductor_goodbye.py"
_spec = importlib.util.spec_from_file_location("conductor_goodbye_under_test", HOOK_PATH)
H = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(H)


def t_reason():
    r = SR.send_restart_reason(CFG, TX, RM.AUTO, [], [])
    check(r and "%d" % (LINE + 1) in r and "at his message" in r, "reason: past the line in auto, nothing held (%s)" % r)
    for label, args in (
            ("under the line", (CFG, {"ctx_tokens": LINE - 1}, RM.AUTO, [], [])),
            ("no size reading", (CFG, {"ctx_tokens": None}, RM.AUTO, [], [])),
            ("unreadable transcript", (CFG, None, RM.AUTO, [], [])),
            ("his hold", (CFG, TX, RM.HOLD, [], [])),
            ("ready (it restarts at the turn end itself)", (CFG, TX, RM.READY, [], [])),
            ("a live helper", (CFG, TX, RM.AUTO, [{"alive": True}], [])),
            ("helpers unreadable", (CFG, TX, RM.AUTO, None, [])),
            ("a background command", (CFG, TX, RM.AUTO, [], ["a background command runs (1)"])),
            ("holds unreadable", (CFG, TX, RM.AUTO, [], None)),
            ("the backstop off", (dict(CFG, backstop=False), TX, RM.AUTO, [], [])),
            ("no quiet line", (dict(CFG, backstop_quiet_tokens=0), TX, RM.AUTO, [], [])),
            ("a doorbell seat", (dict(CFG, kind="doorbell"), TX, RM.AUTO, [], []))):
        check(SR.send_restart_reason(*args) is None, "reason: none when %s" % label)
    check(SR.send_restart_reason(CFG, TX, RM.AUTO, [{"alive": False}], []) is not None,
          "reason: a finished helper holds nothing")


def t_hook():
    sch = T.bsched(backstop_quiet_tokens=LINE)
    read = {"tx": {"ctx_tokens": 205_627}, "mode": RM.AUTO, "helpers": [], "holds": []}
    out = H.send_restart({"prompt": "hi"}, sch, reading=read)
    check(out and "--ticket CONTEXT" in out and "--fresh" in out and "--now" in out and "205,627" in out
          and "Do NOT work on his message" in out, "hook: past the line his prompt carries the CONTEXT steps (%r)"
          % (out or "")[:160])
    check(H.send_restart({"prompt": "hi"}, sch, reading=dict(read, tx={"ctx_tokens": 1000})) is None,
          "hook: under the line nothing is added")
    check(H.send_restart({"prompt": "hi"}, sch, reading=dict(read, helpers=[{"alive": True}])) is None,
          "hook: a live helper adds nothing")
    check(H.send_restart({"prompt": "hi"}, sch, reading={"tx": None}) is None,
          "hook: a broken reading adds nothing and never raises")


MSG = "how are the solo runs doing?"


def _request(recs, ticket="CONTEXT"):
    """cmd_request in the BENCH window over a REAL transcript (identity and git faked, as selftest_seat_restart H1)."""
    T._bt("sid-old", recs)
    sch = T.bsched()
    saved = {k: getattr(SR, k) for k in ("unpublished_shard", "_schedule", "session_file", "helpers_of", "reg_start",
                                         "proc_start", "_tick_soon")}
    try:
        SR.unpublished_shard = lambda seat, clone: None
        SR._schedule = lambda: sch
        SR.session_file = lambda pid: {"pid": pid, "sessionId": "sid-old", "name": "CONDUCTOR", "cwd": T.BCLONE,
                                       "procStart": "77"}
        SR.helpers_of = lambda path, now=None, stale_s=None: []
        SR.reg_start = lambda sf: 77
        SR.proc_start = lambda pid: 77
        SR._tick_soon = lambda *d: None
        rp = SR.request_path("BENCH")
        if os.path.exists(rp):
            os.remove(rp)
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            rc = SR.main(["request", "--seat", "BENCH", "--ticket", ticket, "--reason", "context", "--pid", "4242",
                          "--note", "n", "--fresh"])
        return rc, out.getvalue(), SR._read_json(rp)
    finally:
        for k, v in saved.items():
            setattr(SR, k, v)


def t_request_and_wake():
    recs = [T._hu("1970-01-12T13:40:00Z", "first"), T._ha("1970-01-12T13:41:00Z"),
            T._hu("1970-01-12T13:45:00Z", MSG), T._ha("1970-01-12T13:45:05Z", "tool_use")]
    p, ends = T._bt("sid-old", recs)
    check(SR.last_human_start(p) == ends[1], "request: last_human_start is the start of his last message (%s, want %s)"
          % (SR.last_human_start(p), ends[1]))
    rc, out, rq = _request(recs)
    check(rc == 0 and rq and rq.get("tx_offset") == ends[1] and rq.get("ticket") == "CONTEXT" and rq.get("now") is None,
          "request: written, cursor before his message (%s, %s)" % (rc, out.strip()[-160:]))
    hs = SR.human_since_offset(p, (rq or {}).get("tx_offset") or 0)
    check(hs and len(hs) == 1 and SR._text(hs[0]) == MSG, "request: from the cursor the scan finds exactly his message")
    check("closeout" not in (rq or {}), "request: a CONTEXT restart owes no goodbye close-out")
    check(SR.unfiled_ticket("CONTEXT") is None and not SR.takes_note("CONTEXT"), "request: CONTEXT is a label ticket")
    rc, out, rq = _request([T._ha("1970-01-12T13:41:00Z")])
    check(rc == 3 and rq is None and "REFUSED" in out, "request: no message of his to carry -> REFUSED (%s)"
          % out.strip()[-120:])
    # the wake of the fresh window reads it whole and answers it first (the refusal case above rewrote the file)
    p, ends = T._bt("sid-old", recs)
    sch = T.bsched()
    saved = SR._schedule
    try:
        SR._schedule = lambda: sch
        SR.write_killed("BENCH", {"seat": "BENCH", "session_id": "sid-old", "killed_at": T0 + 300, "req_ts": T0,
                                  "input_ts": SR._ts("1970-01-12T13:45:00Z"), "tx_offset": ends[1],
                                  "ticket": "CONTEXT", "gen": "gctx", "tx_path": p, "source": "request"})
        o = io.StringIO()
        with contextlib.redirect_stdout(o), patch.object(SR, "_live_jobs", return_value=[]):
            SR.main(["wake", "--seat", "BENCH", "--gen", "gctx"])
        o = o.getvalue()
    finally:
        SR._schedule = saved
    check(MSG in o and "Answer these FIRST" in o and "after the context line" in o and "after his goodbye" not in o,
          "wake: his message is carried whole and answered first (%r)" % o[o.find("== his messages"):][:900])


NOTICE = {"type": "user", "timestamp": "2026-12-20T18:39:20Z", "promptSource": "system",
          "origin": {"kind": "task-notification"},
          "message": {"role": "user", "content": "<task-notification>\n<summary>Stop hook feedback</summary>"}}


def t_notice_never_cancels_a_soft_backstop():
    sch, st = T.bsched(grace_s=20, quiet_s=20, goodbye_quiet_s=0, backstop_quiet_tokens=LINE), T.fresh()

    def tick(now, status, kind, at, inputs):
        tx = {"ctx_tokens": LINE - 1, "last_kind": kind, "last_at": at, "last_user_at": T0 - 15000}
        o = T.obs(sessions=[T.bsess(status=status)], tx=tx, last_human=(T0 - 15000, {}, 10, 100),
                  cursor=T.clean_scan(inputs=inputs, last_at=at))
        return T.dos(T.run(sch, st, o, now))

    actions = tick(T0, "idle", "assistant_end", T0 - 4000, [])
    pending = st["seat_restart"]["BENCH"]
    check("restart_request" in actions and pending.get("source") == "backstop" and not pending.get("quiet"),
          "notice: ordinary soft backstop armed below the quiet line")
    for k in range(1, 5):
        actions = tick(T0 + 60 * k, "busy", "assistant_tool", T0 + 45, [NOTICE])
        check(T.bstate(st) == "pending" and "restart_kill" not in actions and "restart_cancel" not in actions,
              "notice: soft restart stays pending through busy tick %d (%s)" % (k, actions))
    actions = tick(T0 + 300, "idle", "assistant_end", T0 + 260, [NOTICE])
    check("restart_kill" in actions, "notice: soft restart fires at the first quiet boundary (%s)" % actions)

    rs = {"source": "backstop", "quiet": False, "tx_offset": 0, "ts": T0, "cancel_after": T0 - 900}
    cfg = {"kind": "conductor", "goodbye_quiet_s": 0}
    v, why = SR.cursor_verdict(cfg, dict(rs), T.clean_scan(inputs=[NOTICE]), T0 + 60)
    check(v != "cancel", "notice: a soft backstop is not cancelled by a machine notice (%s: %s)" % (v, why))
    human = {"type": "user", "timestamp": "2026-12-20T18:39:20Z", "origin": {"kind": "human"}, "promptSource": "typed",
             "message": {"role": "user", "content": "wait"}}
    v, _ = SR.cursor_verdict(cfg, dict(rs), T.clean_scan(human=[human], inputs=[human]), T0 + 60)
    check(v == "cancel", "notice: his own input still cancels a soft backstop (%s)" % v)
    v, _ = SR.cursor_verdict(cfg, dict(rs, source="request", ticket="X"), T.clean_scan(inputs=[NOTICE]), T0 + 60)
    check(v == "ok", "notice: a goodbye reads nothing after its request (%s)" % v)


def main():
    for fn in (t_reason, t_hook, t_request_and_wake, t_notice_never_cancels_a_soft_backstop):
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
