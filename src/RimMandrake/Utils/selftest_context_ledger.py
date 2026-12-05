#!/usr/bin/env python3
"""selftest_context_ledger.py - context_ledger.py splits a window's measured context growth over what arrived.

A fake transcript of three API calls, with known usage. Item: RIMMANDRAKE_MEASURE_WHY_CONDUCTOR_CONTEXT_GROWS_PAST_ITS_LINE."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import context_ledger as L  # noqa: E402

FAILS = []


def check(ok, what):
    print(("ok    " if ok else "FAIL  ") + what)
    if not ok:
        FAILS.append(what)


def usage(ctx, out=0, think=0):
    return {"input_tokens": 0, "cache_read_input_tokens": ctx, "cache_creation_input_tokens": 0,
            "output_tokens": out, "output_tokens_details": {"thinking_tokens": think}}


def transcript():
    return [
        {"type": "api-request-shape", "shape": {"system": "s" * 100, "tools": "t" * 300}},
        {"type": "user", "message": {"content": "[RimFlow seat restart] wake"}},
        {"type": "assistant", "message": {"id": "m1", "usage": usage(1000, out=150, think=100), "content": [
            {"type": "thinking", "thinking": ""},
            {"type": "tool_use", "id": "u1", "name": "Bash", "input": {"command": "rimflow show X"}}]}},
        {"type": "user", "message": {"content": [{"type": "tool_result", "tool_use_id": "u1", "content": "r" * 600}]}},
        {"type": "assistant", "isSidechain": True, "message": {"id": "side", "usage": usage(99999), "content": []}},
        {"type": "assistant", "message": {"id": "m2", "usage": usage(1550, out=10), "content": [
            {"type": "text", "text": "done"}]}},
        {"type": "attachment", "attachment": {"type": "hook_success", "hookEvent": "UserPromptSubmit", "stdout": "h" * 40}},
        {"type": "attachment", "attachment": {"type": "hook_success", "hookEvent": "Stop", "stdout": "z" * 999}},
        {"type": "assistant", "message": {"id": "m3", "usage": usage(1600), "content": []}},
    ]


def t_growth_is_split_and_sums_to_the_last_context():
    rows, totals, items = L.ledger(transcript())
    tok = {k: v[1] for k, v in rows.items()}
    check(totals["api_calls"] == 3 and totals["last_context"] == 1600, "three main-thread calls; a sidechain is skipped")
    check(abs(sum(tok.values()) - 1600) < 1e-6, "the categories sum to the last measured context (%s)" % sum(tok.values()))
    check(abs(tok["the window's own thinking"] - 100) < 1e-6, "thinking takes its measured thinking tokens")
    # step 2 grew 550: 150 of the call's own output (100 thinking, 50 the command), 400 to the 600-char result
    check(abs(tok["item reads"] - 400) < 1e-6, "a tool result takes the step's growth less the output (%s)" % tok["item reads"])
    check(abs(tok["the window's other commands"] - 50) < 1e-6, "the command takes output less thinking")
    # step 3 grew 50: 10 to the text, 40 to the prompt hook; the Stop hook's exit-0 text is not in the context
    check(abs(tok["hook messages on each prompt"] - 40) < 1e-6 and rows["hook messages on each prompt"][0] == 40,
          "a prompt hook counts, an exit-0 Stop hook does not (%s)" % tok.get("hook messages on each prompt"))
    check(rows["item reads"][0] == 600, "characters are counted exactly")


def t_thinking_without_a_token_breakdown_keeps_chars_and_output_tokens():
    thinking = "working through the result"
    tr = [
        {"type": "assistant", "message": {"id": "a", "usage": {"input_tokens": 100, "output_tokens": 60},
         "content": [{"type": "thinking", "thinking": thinking}]}},
        {"type": "user", "message": {"content": [
            {"type": "tool_result", "tool_use_id": "u", "content": "r" * 100}]}},
        {"type": "assistant", "message": {"id": "b", "usage": usage(200), "content": []}},
    ]
    rows, _, _ = L.ledger(tr)
    check(rows.get("the window's own thinking") == [len(thinking), 60],
          "thinking retains its characters and the thinking-only call's 60 output tokens")
    check(rows.get("other tool results (?)") == [100, 40],
          "the tool result gets the 40 tokens left after measured output")


def t_images_weigh_as_a_fixed_size():
    tr = [{"type": "assistant", "message": {"id": "a", "usage": usage(100), "content": [
              {"type": "tool_use", "id": "u", "name": "Read", "input": {"file_path": "/x.png"}}]}},
          {"type": "user", "message": {"content": [{"type": "tool_result", "tool_use_id": "u", "content": [
              {"type": "image", "source": {"data": "A" * 500000}}]}]}},
          {"type": "user", "message": {"content": "<task-notification> Monitor event x"}},
          {"type": "assistant", "message": {"id": "b", "usage": usage(200), "content": []}}]
    rows, _, _ = L.ledger(tr)
    check(rows["images read"][0] == L.IMAGE_CHARS, "an image weighs IMAGE_CHARS, not its base64 length")
    check(rows["monitor events (Conductor log)"][1] > 0, "a text beside an image still gets a share")


def main():
    for t in (t_growth_is_split_and_sums_to_the_last_context,
              t_thinking_without_a_token_breakdown_keeps_chars_and_output_tokens, t_images_weigh_as_a_fixed_size):
        t()
    print("%s: %d failure(s)" % ("FAIL" if FAILS else "PASS", len(FAILS)))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
