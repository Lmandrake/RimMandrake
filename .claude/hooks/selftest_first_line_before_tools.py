#!/usr/bin/env python3
"""Selftest for first_line_before_tools.py (RIMMANDRAKE_FINISH_CONDUCTOR_REBUILD_MISSING_PARTS_CARD_FREEZE_DIGEST_QUIET,
part 6). Each promise of design/specs/2026-12-05-conductor-finish/boundary_first_line.md is one check of the same name.

    python3 .claude/hooks/selftest_first_line_before_tools.py
"""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from unittest.mock import patch

import first_line_before_tools as first_line

HERE = os.path.dirname(os.path.abspath(__file__))
HOOK = os.path.join(HERE, "first_line_before_tools.py")
TMP = tempfile.mkdtemp(prefix="selftest_first_line_")
FAILS = []


def check(name, ok, detail=""):
    print("%s  %s%s" % ("PASS" if ok else "FAIL", name, ("  -- " + detail) if not ok and detail else ""))
    if not ok:
        FAILS.append(name)


def typed(ts, text="status?", uuid="u1"):
    return {"type": "user", "uuid": uuid, "timestamp": ts, "origin": {"kind": "human"}, "promptSource": "typed",
            "message": {"role": "user", "content": text}}


def queued(ts, text="and the art?", uuid="q1"):
    return {"type": "attachment", "uuid": uuid, "timestamp": ts, "attachment": {
        "type": "queued_command", "commandMode": "prompt", "origin": {"kind": "human"}, "prompt": text}}


def ring(ts):
    return {"type": "user", "uuid": "r" + ts, "timestamp": ts, "origin": {"kind": "task-notification"},
            "promptSource": "system", "message": {"role": "user", "content": "<task-notification>run ended"}}


def text(ts, words="Two runs live; checking the third."):
    return {"type": "assistant", "timestamp": ts, "message": {"id": "m" + ts, "content": [{"type": "text", "text": words}]}}


def tool(ts, name="Bash"):
    return {"type": "assistant", "timestamp": ts, "message": {"id": "m" + ts, "content": [
        {"type": "tool_use", "id": "toolu_" + ts.replace(":", ""), "name": name, "input": {}}]}}


def result(ts, content="ok"):
    return {"type": "user", "timestamp": ts, "message": {"role": "user", "content": [
        {"type": "tool_result", "tool_use_id": "x", "content": content}]}}


def transcript(name, recs, pad=0):
    p = os.path.join(TMP, name)
    with open(p, "w", encoding="utf-8") as f:
        for r in recs:
            f.write(json.dumps(r) + "\n")
        for i in range(pad):
            f.write(json.dumps(result("2026-12-05T11:%02d:%02dZ" % (i // 60 % 60, i % 60), "x" * 900)) + "\n")
    return p


def append(path, *recs):
    with open(path, "a", encoding="utf-8") as f:
        f.write("".join(json.dumps(r) + "\n" for r in recs))


def last_call(path):
    """The id of the last tool call in the transcript: the call that the hook is asked about, its message written."""
    ids = []
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            for line in f:
                ids += re.findall(r'"id": "(toolu_[^"]+)"', line)
    return ids[-1] if ids else "toolu_not_in_the_file"


def hook(path, tool_name="Bash", session="s1", env_extra=None, drop=("RM_ROLE_UNIT",), call=None):
    env = {k: v for k, v in os.environ.items() if k not in drop}
    env.update(AGENT_SEAT="BENCH", RM_FIRST_LINE_MARKS=os.path.join(TMP, "marks"))
    env.update(env_extra or {})
    pay = {"tool_name": tool_name, "transcript_path": path, "session_id": session, "tool_input": {},
           "tool_use_id": call or last_call(path)}
    r = subprocess.run([sys.executable, HOOK], input=json.dumps(pay), capture_output=True, text=True, env=env,
                       timeout=120)  # budget: danger=a hung hook holds the selftest; evidence=the hook reads one small file; longest=0.3s (one measured run 2026-12-05)
    return r.returncode, r.stderr


def t_tool_before_first_line_is_held_once():
    p = transcript("held.jsonl", [text("2026-12-05T10:00:00Z", "earlier"), typed("2026-12-05T10:01:00Z"),
                                  text("2026-12-05T10:01:02Z", "   \n"), tool("2026-12-05T10:01:05Z")])
    rc, err = hook(p, session="held")
    check("tool-before-first-line-is-held-once", rc == 2 and "first line" in err, "rc=%s %s" % (rc, err))
    rc2, _ = hook(p, session="held")
    check("held-once: the repeated call passes", rc2 == 0, "rc2=%s" % rc2)


def t_second_call_for_the_same_message_passes():
    p = transcript("held2.jsonl", [typed("2026-12-05T10:01:00Z", uuid="a"), tool("2026-12-05T10:01:05Z")])
    rc0, _ = hook(p, session="held2")
    rc, _ = hook(p, session="held2")
    p2 = transcript("held3.jsonl", [typed("2026-12-05T10:01:00Z", uuid="a"), tool("2026-12-05T10:01:05Z"),
                                    result("2026-12-05T10:01:06Z"), typed("2026-12-05T10:02:00Z", "next", uuid="b"),
                                    tool("2026-12-05T10:02:05Z")])
    rc2, _ = hook(p2, session="held2")
    check("second-call-for-the-same-message-passes", rc0 == 2 and rc == 0 and rc2 == 2,
          "first call holds (rc0=%s); the same message passes the second time (rc=%s); his next message is held again (rc2=%s)" % (rc0, rc, rc2))


def t_parallel_calls_hold_once():
    p = transcript("parallel.jsonl", [typed("2026-12-05T10:01:00Z"), tool("2026-12-05T10:01:05Z")])
    marks = os.path.join(TMP, "parallel-marks")
    payload = {"tool_name": "Bash", "transcript_path": p, "session_id": "parallel",
               "tool_use_id": last_call(p)}
    calls = Barrier(2)
    makedirs = os.makedirs

    def together(path, *args, **kwargs):
        if path == marks:
            # Both calls reach the directory setup before either can write the mark.
            calls.wait(timeout=10)  # budget: danger=a thread that never reaches the barrier hangs the selftest; evidence=Barrier.wait with no timeout blocks forever; longest=0s (one measured run)
        return makedirs(path, *args, **kwargs)

    with patch.dict(os.environ, RM_FIRST_LINE_MARKS=marks), patch.object(os, "makedirs", together):
        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(lambda _: first_line.verdict(payload, {"AGENT_SEAT": "BENCH"}), range(2)))
    check("parallel calls for the same unanswered message hold once",
          results.count(first_line.MESSAGE) == 1 and results.count(None) == 1,
          "holds=%d passes=%d" % (results.count(first_line.MESSAGE), results.count(None)))


def t_text_after_his_message_passes():
    p = transcript("answered.jsonl", [typed("2026-12-05T10:01:00Z"), text("2026-12-05T10:01:04Z"),
                                      tool("2026-12-05T10:01:05Z")])
    rc, err = hook(p, session="answered")
    check("text-after-his-message-passes", rc == 0 and not err.strip(), "rc=%s %s" % (rc, err))


def late(name, recs, *arriving, on_wait=1):
    """-> (verdict, waits): the hook asked while the call's own message is not yet in the transcript; the message
    (`arriving`, may be none) is written during the `on_wait`-th wait, as Claude Code writes it when the message ends.
    `waits` is the list of sleep durations in seconds."""
    p = transcript(name + ".jsonl", recs)
    waits = []

    def sleep(seconds):
        if seconds <= 0:
            raise AssertionError("non-positive sleep: %r" % (seconds,))
        if len(waits) + 1 == on_wait and arriving:
            append(p, *arriving)
        waits.append(seconds)

    clock = lambda: sum(waits)   # noqa: E731 - each wait moves the clock, so no real time passes
    payload = {"tool_name": "Bash", "transcript_path": p, "session_id": name, "tool_use_id": "toolu_2026-12-05T100105Z"}
    with patch.dict(os.environ, RM_FIRST_LINE_MARKS=os.path.join(TMP, "late-marks")), \
            patch.object(first_line.time, "sleep", sleep), patch.object(first_line.time, "monotonic", clock):
        return first_line.verdict(payload, {"AGENT_SEAT": "BENCH"}), waits


def t_answer_line_not_yet_in_the_file_passes():
    his, line, call = typed("2026-12-05T10:01:00Z"), text("2026-12-05T10:01:04Z"), tool("2026-12-05T10:01:05Z")
    out, waits = late("late-line", [his], line, call)
    check("answer-line-not-yet-in-the-file-passes",
          out is None and len(waits) == 1 and waits[0] <= first_line.POLL_S,
          "the message (line, then call) is written during the wait: verdict=%r waits=%r" % (out, waits))
    out2, waits2 = late("late-line-multi", [his], line, call, on_wait=3)
    check("answer-line-not-yet-in-the-file-passes: arrives after multiple polls",
          out2 is None and len(waits2) == 3 and all(s <= first_line.POLL_S for s in waits2),
          "verdict=%r waits=%r" % (out2, waits2))
    never, waits = late("never-written", [his])
    check("answer-line-not-yet-in-the-file-passes: a message still being written",
          never is None and len(waits) > 1 and sum(waits) >= first_line.WAIT_S
          and all(s <= first_line.POLL_S for s in waits),
          "the message does not end within the wait: verdict=%r waited=%.3fs (%d polls)" % (never, sum(waits), len(waits)))
    held, _ = late("never-written", [his, call])
    check("a call let through unread spends no hold", held == first_line.MESSAGE, "verdict=%r" % held)
    earlier, _ = late("earlier-call", [his, tool("2026-12-05T10:01:02Z"), result("2026-12-05T10:01:03Z")])
    check("an earlier call with no line does not hold a call whose message is unread", earlier is None,
          "verdict=%r" % earlier)


def t_late_call_with_no_line_is_held():
    out, waits = late("late-call", [typed("2026-12-05T10:01:00Z")], tool("2026-12-05T10:01:05Z"), on_wait=3)
    check("late-call-with-no-line-is-held",
          out == first_line.MESSAGE and len(waits) == 3 and all(s <= first_line.POLL_S for s in waits),
          "verdict=%r waits=%r" % (out, waits))


def t_answered_call_never_waits():
    out, waits = late("no-wait", [typed("2026-12-05T10:01:00Z"), text("2026-12-05T10:01:01Z")])
    check("answered-call-never-waits", out is None and not waits, "verdict=%r waits=%r" % (out, waits))


def t_payload_with_no_call_id_passes():
    p = transcript("noid.jsonl", [typed("2026-12-05T10:01:00Z"), tool("2026-12-05T10:01:05Z")])
    with patch.dict(os.environ, RM_FIRST_LINE_MARKS=os.path.join(TMP, "noid-marks")):
        out = first_line.verdict({"tool_name": "Bash", "transcript_path": p, "session_id": "noid"}, {"AGENT_SEAT": "BENCH"})
    check("payload-with-no-call-id-passes", out is None, "verdict=%r" % out)


def t_queued_message_is_his_message():
    p = transcript("queued.jsonl", [typed("2026-12-05T10:01:00Z"), text("2026-12-05T10:01:04Z"),
                                    tool("2026-12-05T10:01:05Z"), queued("2026-12-05T10:01:30Z"),
                                    result("2026-12-05T10:01:40Z"), tool("2026-12-05T10:01:45Z")])
    rc, _ = hook(p, session="queued")
    check("queued-message-is-his-message", rc == 2, "a message typed during the turn is held for (rc=%s)" % rc)


def t_machine_input_is_not_his():
    p = transcript("ring.jsonl", [typed("2026-12-05T10:01:00Z"), text("2026-12-05T10:01:04Z"),
                                  ring("2026-12-05T10:20:00Z"), tool("2026-12-05T10:20:05Z")])
    rc, _ = hook(p, session="ring")
    check("machine-input-is-not-his", rc == 0, "a ring after the answered message holds nothing (rc=%s)" % rc)


def t_card_passes():
    p = transcript("card.jsonl", [typed("2026-12-05T10:01:00Z"), tool("2026-12-05T10:01:05Z", "AskUserQuestion")])
    rc, _ = hook(p, tool_name="AskUserQuestion", session="card")
    check("card-passes", rc == 0, "a card is itself an answer surface (rc=%s)" % rc)


def t_only_the_conductor_window():
    p = transcript("other.jsonl", [typed("2026-12-05T10:01:00Z"), tool("2026-12-05T10:01:05Z")])
    rc, _ = hook(p, session="o1", env_extra={"RM_ROLE_UNIT": "rm-detached-x"}, drop=())
    rc2, _ = hook(p, session="o2", env_extra={"AGENT_SEAT": "FOUNDRY"})
    check("only-the-conductor-window", rc == 0 and rc2 == 0, "rc=%s rc2=%s" % (rc, rc2))


def t_could_not_look_passes():
    rc, err = hook(os.path.join(TMP, "missing.jsonl"), session="missing")
    p = transcript("torn.jsonl", [typed("2026-12-05T10:01:00Z"), tool("2026-12-05T10:01:05Z")])
    with open(p, "a") as f:
        f.write('{"type": "assistant", "timest')
    rc2, _ = hook(p, session="torn")
    check("could-not-look-passes", rc == 0 and rc2 == 2,
          "a missing transcript passes (rc=%s %s); a torn last line hides nothing else (rc2=%s)" % (rc, err, rc2))


def t_old_message_beyond_the_tail_passes():
    message = typed("2026-12-05T09:00:00Z")
    near = transcript("near.jsonl", [message], pad=1)
    far = transcript("long.jsonl", [message], pad=5000)
    for path in (near, far):
        append(path, tool("2026-12-05T12:59:00Z"))
    near_rc, _ = hook(near, session="near")
    far_rc, _ = hook(far, session="long")
    check("old-message-beyond-the-tail-passes", near_rc == 2 and far_rc == 0,
          "unanswered message within the tail: rc=%s, beyond the tail: rc=%s" % (near_rc, far_rc))


def t_peer_list_loaded_only_for_a_peer_message():
    """Waste read 324 (2026-12-16): the peer list (a schedule load from the control store, about 40 ms measured) is
    read only when a cross-session message has to be judged, not on every tool call."""
    sys.path.append(first_line.RIMFLOW)
    import seat_restart as SR
    calls = []

    def peers(*a, **k):
        calls.append(1)
        return ["CONDUCTOR"]

    plain = transcript("lazy.jsonl", [typed("2026-12-05T10:01:00Z"), text("2026-12-05T10:01:04Z"),
                                      tool("2026-12-05T10:01:05Z"), result("2026-12-05T10:01:06Z")])
    peer = {"type": "user", "uuid": "p1", "timestamp": "2026-12-05T10:02:00Z", "origin": {"kind": "peer",
            "name": "CONDUCTOR"}, "message": {"role": "user", "content": "from CONDUCTOR: done"}}
    peered = transcript("lazy_peer.jsonl", [typed("2026-12-05T10:01:00Z"), text("2026-12-05T10:01:04Z"), peer,
                                            tool("2026-12-05T10:02:05Z")])
    env = {"AGENT_SEAT": "BENCH"}
    with patch.dict(os.environ, RM_FIRST_LINE_MARKS=os.path.join(TMP, "lazy-marks")), \
            patch.object(SR, "peer_names", peers):
        a = first_line.verdict({"tool_name": "Bash", "transcript_path": plain, "session_id": "lazy",
                                 "tool_use_id": last_call(plain)}, env)
        n_plain = len(calls)
        b = first_line.verdict({"tool_name": "Bash", "transcript_path": peered, "session_id": "lazy2",
                                 "tool_use_id": last_call(peered)}, env)
    check("peer list loaded only for a peer message", a is None and n_plain == 0 and b is None and len(calls) == 1,
          "plain turn: verdict=%r loads=%d; seat peer message: verdict=%r loads=%d" % (a, n_plain, b, len(calls)))


def main():
    try:
        for fn in (t_tool_before_first_line_is_held_once, t_second_call_for_the_same_message_passes,
                   t_parallel_calls_hold_once, t_text_after_his_message_passes,
                   t_answer_line_not_yet_in_the_file_passes, t_late_call_with_no_line_is_held,
                   t_answered_call_never_waits, t_payload_with_no_call_id_passes,
                   t_queued_message_is_his_message, t_machine_input_is_not_his,
                   t_card_passes, t_only_the_conductor_window, t_could_not_look_passes,
                   t_old_message_beyond_the_tail_passes, t_peer_list_loaded_only_for_a_peer_message):
            try:
                fn()
            except Exception as e:  # noqa: BLE001 - a crash is a failure with its cause
                check(fn.__name__, False, "raised %s: %s" % (type(e).__name__, e))
    finally:
        shutil.rmtree(TMP, ignore_errors=True)
    print("\n%d FAIL" % len(FAILS) if FAILS else "\nALL PASS")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
