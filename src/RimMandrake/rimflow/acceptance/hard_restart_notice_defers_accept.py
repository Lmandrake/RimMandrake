#!/usr/bin/env python3
"""Acceptance test for RIMMANDRAKE_DEFER_HARD_RESTART_ON_HELPER_NOTICE_NOT_CANCEL.

Measured 2026-11-22 to 2026-11-29 (design/specs/2026-11-29-dispatcher-grill/one_page.md section 2.7): of 184 restarts of
the Conductor at the hard context limit, 78 were cancelled by a helper's completion notice (a user record of origin
task-notification) and 21 by an attachment record (the queued_command, mode task-notification, that a notice delivered
mid-turn is). Each re-armed and waited its grace again: median 27 min from the first request, peak 521,918 tokens.

Passes when, on a real transcript file read by the real seat_restart.cursor_scan and judged by the real cursor_verdict
for a pending hard-limit restart of a Conductor seat:
  - a helper's notice after the cursor, in both shapes, does not cancel (a hold or ok: the kill waits for the turn's
    end in _pending);
  - his typed input after the cursor still cancels;
  - a peer's message after the cursor still cancels (only a helper's notice is let through).

    python3 src/RimMandrake/rimflow/acceptance/hard_restart_notice_defers_accept.py     exit 0 = pass, 1 = fail, 2 = could not look

The builder does not edit this file. The decide()-level case (the kill at the notice turn's end) is
t_hard_limit_defers_on_a_helper_notice in selftest_seat_restart.py.
"""
import json
import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import seat_restart as SR  # noqa: E402

T0 = 1_000_000.0
CFG = dict(SR.DEFAULTS, kind="conductor", goodbye_quiet_s=0)
NOTICE_USER = {"type": "user", "timestamp": SR._iso(T0 + 5), "origin": {"kind": "task-notification"},
               "message": {"role": "user", "content": "<task-notification>helper done</task-notification>"}}
NOTICE_ATTACH = {"type": "attachment", "timestamp": SR._iso(T0 + 6), "attachment": {
    "type": "queued_command", "commandMode": "task-notification", "origin": {"kind": "task-notification"},
    "prompt": "<task-notification>another helper done</task-notification>"}}
HIS = {"type": "user", "timestamp": SR._iso(T0 + 7), "origin": {"kind": "human"}, "promptSource": "typed",
       "message": {"role": "user", "content": "wait, one more thing"}}
PEER = {"type": "user", "timestamp": SR._iso(T0 + 8), "origin": {"kind": "peer", "name": "AGENT FOUNDRY"},
        "message": {"role": "user", "content": "peer says hi"}}
BEFORE = [{"type": "assistant", "timestamp": SR._iso(T0 - 100),
           "message": {"role": "assistant", "stop_reason": "end_turn", "content": [{"type": "text", "text": "x"}],
                       "usage": {"input_tokens": 10}}}]


def verdict(after):
    d = tempfile.mkdtemp(prefix="hard_notice_accept_")
    p = os.path.join(d, "t.jsonl")
    with open(p, "w", encoding="utf-8") as f:
        for r in BEFORE:
            f.write(json.dumps(r) + "\n")
    cursor = os.path.getsize(p)
    with open(p, "a", encoding="utf-8") as f:
        for r in after:
            f.write(json.dumps(r) + "\n")
    sc = SR.cursor_scan(p, cursor, ["AGENT FOUNDRY"])
    rs = {"source": "backstop_hard", "hard": True, "ts": T0, "cancel_after": T0 - 100, "tx_offset": cursor,
          "state": "pending"}
    return sc, SR.cursor_verdict(CFG, rs, sc, T0 + 60)


cases = [("a helper's notice (user record) does not cancel", [NOTICE_USER], False),
         ("a helper's notice (mid-turn attachment) does not cancel", [NOTICE_ATTACH], False),
         ("two notices in both shapes do not cancel", [NOTICE_USER, NOTICE_ATTACH], False),
         ("his typed input after a notice still cancels", [NOTICE_USER, HIS], True),
         ("a peer's message still cancels", [PEER], True)]
bad = 0
for name, after, want_cancel in cases:
    sc, (v, why) = verdict(after)
    if sc is None or sc.get("malformed") or sc.get("torn"):
        print("UNMEASURED %s: the scan read nothing whole (%s)" % (name, sc))
        sys.exit(2)
    ok = (v == "cancel") == want_cancel
    bad += not ok
    print("%s  %s -> %s %s" % ("ok  " if ok else "FAIL", name, v, why or ""))
print("%s %d of %d" % ("PASS" if not bad else "FAIL", len(cases) - bad, len(cases)))
sys.exit(1 if bad else 0)
