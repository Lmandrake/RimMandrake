#!/usr/bin/env python3
"""Acceptance for census/ctx_turns.py and census/ctx_split.py (item RIMMANDRAKE_FIND_CONDUCTOR_CONTEXT_GREW_EIGHTY_ONE_K):
the split of a window's mean context by block.

Contract:
  ctx_turns.scan(path, start, end, weights, seen) -> {"rows": [...], "shape", "first_msg", "sess"}: one row per main-thread
  assistant message id in the window; row["enter"] = {kind: characters} of what entered since the turn before (a tool
  result is keyed by its tool and what it read, a run-end wake is `wake_run_end`); a compaction starts a new segment.
  ctx_split.split(rows, heads): start and grow of each block, as tokens a turn; the blocks sum to the mean context; a block
  that enters at turn j of an n-turn segment stands in its n - j + 1 turns; the turn before's output_tokens take their
  share of a step first, and the rest is shared by characters.
Expected when built: PASS 5/5."""
import json
import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _harness as H  # noqa: E402

sys.path.insert(0, os.path.join(H.REPO, "design/specs/2026-11-23-agent-work-to-code/census"))
CT, CT_WHY = H.load("ctx_turns")
CS, CS_WHY = H.load("ctx_split")


def row(idx, ctx, out, enter, seg=0):
    return {"sess": "s", "seg": seg, "idx": idx, "ts": "2026-11-25T00:00:%02d" % idx, "model": "m", "enter": enter,
            "u": {"input_tokens": 0, "cache_creation_input_tokens": 0, "cache_read_input_tokens": ctx, "output_tokens": out},
            "cost": 1.0}


# one segment of 4 turns: start 1000; turn 2 adds 100 own output + 400 Bash; turn 3 adds 0 output + 200 Read; turn 4 a
# context edit of -50
ROWS = [row(0, 1000, 100, {"att:instructions": 10}), row(1, 1500, 0, {"assistant:text": 5, "tool:Bash|other Bash|ls": 40}),
        row(2, 1700, 0, {"tool:Read|other file reads|a.md": 7}), row(3, 1650, 0, {})]


def t_sum():
    r = H.need((CS, CS_WHY)).split(ROWS, {})
    total = sum(r["start"].values()) + sum(r["grow"].values())
    return abs(total - r["mean_ctx"]) < 1e-6 and abs(r["mean_ctx"] - (1000 + 1500 + 1700 + 1650) / 4) < 1e-6


def t_stay():
    r = H.need((CS, CS_WHY)).split(ROWS, {})
    # Bash: 400 tokens from turn 2 stand in turns 2, 3, 4 -> 1200 / 4; Read: 200 in turns 3, 4 -> 400 / 4
    return abs(r["grow"]["tool:Bash"] - 300) < 1e-6 and abs(r["grow"]["tool:Read"] - 100) < 1e-6


def t_output_first():
    r = H.need((CS, CS_WHY)).split(ROWS, {})
    k = "assistant output (text, tool calls, thinking)"
    return abs(r["grow"][k] - 75) < 1e-6 and abs(r["grow"]["context_edit (removed)"] + 12.5) < 1e-6


def t_detail():
    r = H.need((CS, CS_WHY)).split(ROWS, {})
    return abs(r["detail"]["tool:Bash|other Bash|ls"] - 300) < 1e-6 and abs(r["detail"]["tool:Read|other file reads|a.md"] - 100) < 1e-6


def t_scan():
    ct = H.need((CT, CT_WHY))
    u = {"input_tokens": 1, "cache_creation_input_tokens": 0, "cache_read_input_tokens": 0, "output_tokens": 1}
    lines = [
        {"type": "attachment", "attachment": {"type": "instructions", "files": [{"content": "x" * 30}]}},
        {"type": "assistant", "timestamp": "2026-11-25T00:00:01Z", "message": {"id": "a1", "model": "m", "usage": u, "content": [
            {"type": "tool_use", "id": "t1", "name": "Bash", "input": {"command": "cd /x && ./pipe show"}}]}},
        {"type": "user", "message": {"content": [{"type": "tool_result", "tool_use_id": "t1", "content": "y" * 50}]}},
        {"type": "user", "message": {"content": "Stop hook blocking error: [RimFlow] 1 detached run(s) ended "
                                                "(run_end_wake.py): z"}},
        {"type": "assistant", "timestamp": "2026-11-25T00:00:02Z", "message": {"id": "a2", "model": "m", "usage": u,
                                                                               "content": [{"type": "text", "text": "ok"}]}},
        {"type": "system", "subtype": "compact_boundary"},
        {"type": "assistant", "timestamp": "2026-11-25T00:00:03Z", "message": {"id": "a3", "model": "m", "usage": u,
                                                                               "content": [{"type": "text", "text": "b"}]}},
    ]
    with tempfile.TemporaryDirectory() as d:
        p = os.path.join(d, "s.jsonl")
        with open(p, "w") as fh:
            fh.write("\n".join(json.dumps(x) for x in lines) + "\n")
        w = {"m": {"input_tokens": 1.0, "cache_write_5m": 1.0, "cache_write_1h": 1.0, "cache_read_input_tokens": 0.1,
                   "output_tokens": 5.0}}
        r = ct.scan(p, "2026-11-25T00:00:00", "2026-11-26T00:00:00", w, set())
    rs = r["rows"]
    return (len(rs) == 3 and rs[0]["enter"] == {"att:instructions": 30}
            and rs[1]["enter"].get("tool:Bash|status reads|pipe show") == 50 and "wake_run_end" in rs[1]["enter"]
            and rs[2]["seg"] == 1 and rs[2]["idx"] == 0)


H.check("the blocks sum to the mean context", t_sum)
H.check("a block stands in every later turn of its segment", t_stay)
H.check("the turn before's output takes its share first; a context edit is its own negative block", t_output_first)
H.check("a Bash call and a Read file keep their detail", t_detail)
H.check("ctx_turns: one row per message id, tool and wake kinds, a compaction starts a segment", t_scan)
H.done(5)
