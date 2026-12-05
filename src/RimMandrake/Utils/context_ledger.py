#!/usr/bin/env python3
"""Where did a Claude Code window's context go? Read one session transcript (.jsonl) with a program.

Method (tokens are measured, the split inside one step is by characters):
- Each main-thread API call records its usage. Its context is input + cache_read + cache_creation tokens. That is
  a measured token count of everything the window held at that call.
- Between call i and call i+1 the context grows by a measured delta. Everything that arrived between the two calls
  (the window's own output of call i, the tool results, hook text, notifications, his words) shares that delta in
  proportion to its characters. The first call's whole context is split the same way over the system prompt, the
  tool list, the instructions and whatever came before it.
- A step whose delta is zero or negative (the harness drops old thinking, for example) allocates nothing; the sum of
  such steps is printed as `not allocated`.

So a category's token figure is measured in total and estimated (by its share of characters) only inside one step.
The characters are counted exactly. Both are printed.

Usage:
  python3 src/RimMandrake/Utils/context_ledger.py <session.jsonl> [--top N] [--json]
  python3 src/RimMandrake/Utils/context_ledger.py --session <id-prefix> [--project-dir DIR]
"""
from __future__ import annotations

import argparse
import collections
import glob
import json
import os
import re
import sys

PROJECTS = os.path.expanduser("~/.claude/projects")

# Bash command kinds, first match wins. Each is (category, regex over the command text).
BASH_KINDS = [
    ("wake and role file", re.compile(r"seat_restart\.py (wake|words)|CONDUCTOR\.md|roles/conductor")),
    ("role and rule file reads", re.compile(r"roles/|CHARTER\.md|CLAUDE\.md|SKILL\.md|standing_rulings|conductor_cards/")),
    ("item reads", re.compile(r"rimflow show|cli\.py show|state/items/|rimflow history|cli\.py history")),
    ("log reads", re.compile(r"log\.md|journalctl|Player\.log|\.log\b|\.output\b|/tasks/|\.out\.json|fulltext/|series/")),
    ("status reads", re.compile(r"pipe show|pipe why|rimflow next|\bstatus\b|game_lock|maturation\.py|list_dispatch|"
                                r"report_cards|acct|uptime|detached_helper\.py|maturation_dispatch")),
    ("code reads", re.compile(r"sed -n|grep -n|\.py\b.*\bcut\b|git show|git log|git diff")),
    ("publish and git", re.compile(r"\./publish|\bgit\b|\./sync")),
]

READ_ROLE = re.compile(r"roles/|CONDUCTOR\.md|CHARTER\.md|CLAUDE\.md|SKILL\.md|standing_rulings|conductor_cards/")
BRIEF = re.compile(r"brief", re.I)
BRIEF_TEXT = re.compile(r"^# Brief|## Rules for this run", re.M)
LOG_WRITE = re.compile(r"cat >> \S*log\.md|rimflow (note|file|close|wait|drop|block)\b|cli\.py (note|file|close|wait)\b")
# An image block is base64, so its characters say nothing of its tokens. It weighs as this many characters in the
# split of its step (about 1,600 tokens, the size of a full-size image, at about 2.5 characters per token).
IMAGE_CHARS = 4000


def _chars(value) -> int:
    if value is None:
        return 0
    if isinstance(value, str):
        return len(value)
    if isinstance(value, list):
        return sum(_chars(v) for v in value)
    if isinstance(value, dict) and value.get("type") == "image":
        return IMAGE_CHARS
    return len(json.dumps(value, ensure_ascii=False))


def _has_image(value) -> bool:
    return isinstance(value, list) and any(isinstance(v, dict) and v.get("type") == "image" for v in value)


def classify_bash(cmd: str) -> str:
    for cat, rx in BASH_KINDS:
        if rx.search(cmd or ""):
            return cat
    return "other Bash"


def classify_result(name: str, inp: dict) -> str:
    inp = inp or {}
    if name == "Bash":
        return classify_bash(inp.get("command", ""))
    if name == "Read":
        path = inp.get("file_path", "")
        if "roles/conductor" in path or "CONDUCTOR.md" in path:
            return "wake and role file"
        return "role and rule file reads" if READ_ROLE.search(path) else "other file reads"
    if name in ("Skill",):
        return "skill bodies"
    if name in ("Monitor", "TaskOutput", "BashOutput"):
        return "log reads"
    return f"other tool results ({name})"


def classify_tool_input(name: str, inp: dict) -> str:
    inp = inp or {}
    if name in ("Write", "Edit") and BRIEF.search(inp.get("file_path", "")):
        return "briefs written in the window"
    if name == "Bash":
        cmd = inp.get("command", "")
        if BRIEF_TEXT.search(cmd):
            return "briefs written in the window"
        if LOG_WRITE.search(cmd):
            return "log appends and ledger notes written"
        if "python3 - <<" in cmd:
            return "scripts written in the window"
    if name in ("Write", "Edit"):
        return "files written in the window"
    return "the window's other commands"


def classify_user_text(text: str) -> str:
    if text.startswith("[RimFlow seat restart]"):
        return "wake and role file"
    if "Stop hook blocking error" in text:
        if "run_end_wake" in text or "detached run(s) ended" in text:
            return "run-end wakes (Stop hook)"
        return "other Stop hook messages"
    if text.startswith("<task-notification>"):
        if "Monitor event" in text:
            return "monitor events (Conductor log)"
        return "background-task notices"
    if text.startswith("Base directory for this skill"):
        return "skill bodies"
    return "his words"


ATTACH_CATS = {
    "instructions": "harness: CLAUDE.md files",
    "skill_listing": "harness: skill, agent and tool lists",
    "deferred_tools_record": "harness: skill, agent and tool lists",
    "deferred_tools_delta": "harness: skill, agent and tool lists",
    "agent_listing_delta": "harness: skill, agent and tool lists",
    "mcp_instructions_delta": "harness: skill, agent and tool lists",
    "hook_additional_context": "wake and role file",
}


def attachment_items(att: dict):
    kind = att.get("type")
    if kind == "hook_success":
        event = att.get("hookEvent") or ""
        if event == "UserPromptSubmit":
            yield "hook messages on each prompt", _chars(att.get("stdout") or att.get("content"))
        # Other exit-0 hook output (Stop, PreToolUse) is not shown to the model.
        return
    if kind == "queued_command":
        prompt = att.get("prompt") or ""
        yield classify_user_text(prompt), len(prompt)
        return
    if kind in ATTACH_CATS:
        yield ATTACH_CATS[kind], _chars(att.get("content") if "content" in att else att.get("files"))
        return
    if kind in ("prompt_snapshot", "edited_text_file", "hook_non_blocking_error", "queue"):
        return  # not model-visible as text (snapshot of the system prompt, a file stamp, a user-only warning)
    yield "harness: other attachments", _chars(att)


def read_records(path):
    with open(path, encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if line:
                try:
                    yield json.loads(line)
                except json.JSONDecodeError:
                    continue


def _label(name, inp) -> str:
    inp = inp or {}
    text = inp.get("command") or inp.get("file_path") or inp.get("skill") or json.dumps(inp, ensure_ascii=False)
    text = re.sub(r"^cd /\S+;\s*", "", text.strip())
    return f"{name}: " + " ".join(text.split())[:110]  # cut-ok: a row label of the context measurement; the whole text stays in the session transcript it reads


def ledger(records):
    """Return (rows, totals, items). rows: {category: [chars, tokens]}; items: [(tokens, chars, category, label)]."""
    tool_uses = {}
    pending = []  # (category, label, chars, measured tokens or None) since the last API call
    calls = []  # (context tokens, [those entries] that arrived before this call)
    cur = {"id": None, "usage": None, "out": []}

    def close_call():
        if cur["id"] is None:
            return
        u = cur["usage"] or {}
        ctx = u.get("input_tokens", 0) + u.get("cache_read_input_tokens", 0) + u.get("cache_creation_input_tokens", 0)
        calls.append((ctx, list(pending)))
        pending.clear()
        # Keep the measured thinking split when available. Otherwise split the measured output among all blocks.
        out_tok = u.get("output_tokens", 0)
        think_tok = (u.get("output_tokens_details") or {}).get("thinking_tokens")
        thinking = "the window's own thinking"
        output = cur["out"]
        if think_tok is not None:
            think_chars = sum(n for cat, _, n in output if cat == thinking)
            if think_chars or think_tok:
                pending.append((thinking, "thinking", think_chars, float(think_tok)))
            output = [it for it in output if it[0] != thinking]
            out_tok = max(0, out_tok - think_tok)
        out_chars = sum(n for _, _, n in output)
        for cat, label, n in output:
            pending.append((cat, label, n, out_tok * n / out_chars if out_chars else 0.0))
        cur.update(id=None, usage=None, out=[])

    for d in records:
        if d.get("isSidechain"):
            continue
        t = d.get("type")
        if t == "api-request-shape" and not calls and cur["id"] is None:
            shape = d.get("shape") or {}
            if not any(it[0] == "harness: system prompt" for it in pending):
                pending.append(("harness: system prompt", "system prompt", _chars(shape.get("system")), None))
                pending.append(("harness: tool definitions", "tool definitions", _chars(shape.get("tools")), None))
            continue
        msg = d.get("message") or {}
        if t == "assistant":
            mid = msg.get("id")
            if mid != cur["id"]:
                close_call()
                cur["id"] = mid
            if msg.get("usage"):
                cur["usage"] = msg["usage"]
            for b in msg.get("content") or []:
                bt = b.get("type")
                if bt == "text":
                    cur["out"].append(("the window's own text", "text", len(b.get("text", ""))))
                elif bt == "thinking":
                    cur["out"].append(("the window's own thinking", "thinking", len(b.get("thinking", ""))))
                elif bt == "tool_use":
                    name, inp = b.get("name"), b.get("input")
                    tool_uses[b.get("id")] = (name, inp)
                    cur["out"].append((classify_tool_input(name, inp), "input of " + _label(name, inp), _chars(inp)))
            continue
        if t == "user":
            close_call()
            content = msg.get("content")
            if isinstance(content, str):
                pending.append((classify_user_text(content), " ".join(content.split())[:110], len(content), None))  # cut-ok: a row label of the context measurement; the whole text stays in the session transcript it reads
            elif isinstance(content, list):
                for b in content:
                    if b.get("type") == "tool_result":
                        name, inp = tool_uses.get(b.get("tool_use_id"), ("?", {}))
                        cat = "images read" if _has_image(b.get("content")) else classify_result(name, inp)
                        pending.append((cat, "result of " + _label(name, inp), _chars(b.get("content")), None))
                    elif b.get("type") == "text":
                        text = b.get("text", "")
                        pending.append((classify_user_text(text), " ".join(text.split())[:110], len(text), None))  # cut-ok: a row label of the context measurement; the whole text stays in the session transcript it reads
            continue
        if t == "attachment":
            close_call()
            att = d.get("attachment") or {}
            for cat, n in attachment_items(att):
                pending.append((cat, f"attachment {att.get('type')} {att.get('hookEvent') or ''}".strip(), n, None))
    close_call()

    rows = collections.defaultdict(lambda: [0, 0.0])
    items = []
    prev = 0
    unallocated = 0
    for ctx, arrived in calls:
        delta = ctx - prev
        prev = ctx
        if delta <= 0:
            unallocated += delta
        grow = max(delta, 0)
        fixed = sum(it[3] for it in arrived if it[3] is not None)
        free_chars = sum(it[2] for it in arrived if it[3] is None)
        # Output tokens are measured; if the step grew less than they (old thinking dropped), scale them down.
        scale = min(1.0, grow / fixed) if fixed else 0.0
        rest = max(0.0, grow - fixed)
        for cat, label, n, fix in arrived:
            tok = fix * scale if fix is not None else (rest * n / free_chars if free_chars else 0.0)
            rows[cat][0] += n
            rows[cat][1] += tok
            items.append((tok, n, cat, label))
        if rest > 0 and not free_chars:
            rows["(growth with no input seen)"][1] += rest
    totals = {
        "api_calls": len(calls),
        "first_context": calls[0][0] if calls else 0,
        "last_context": calls[-1][0] if calls else 0,
        "max_context": max((c for c, _ in calls), default=0),
        "not_allocated": unallocated,
    }
    return dict(rows), totals, items


def find_session(prefix, project_dir=None):
    pattern = os.path.join(project_dir or os.path.join(PROJECTS, "*"), f"{prefix}*.jsonl")
    hits = sorted(glob.glob(pattern))
    if len(hits) != 1:
        raise SystemExit(f"COULD NOT LOOK: {len(hits)} transcripts match {pattern}")
    return hits[0]


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("path", nargs="?")
    ap.add_argument("--session")
    ap.add_argument("--project-dir")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--items", type=int, default=0, help="also print the N largest single inputs")
    a = ap.parse_args(argv)
    path = a.path or (find_session(a.session, a.project_dir) if a.session else None)
    if not path:
        ap.error("give a transcript path or --session")
    rows, totals, items = ledger(read_records(path))
    if totals["api_calls"] == 0:
        print(f"COULD NOT LOOK: no main-thread API call with usage in {path}")
        return 5
    if a.json:
        print(json.dumps({"path": path, "totals": totals,
                          "rows": {k: {"chars": v[0], "tokens": round(v[1])} for k, v in rows.items()}}, indent=1))
        return 0
    print(f"transcript: {path}")
    print(f"main-thread API calls: {totals['api_calls']}; context (tokens, measured): first {totals['first_context']}, "
          f"last {totals['last_context']}, max {totals['max_context']}; not allocated {totals['not_allocated']}")
    print(f"{'tokens':>8} {'share':>6} {'chars':>9}  category")
    total_tok = sum(v[1] for v in rows.values()) or 1
    for cat, (chars, tok) in sorted(rows.items(), key=lambda kv: -kv[1][1]):
        print(f"{round(tok):>8} {100 * tok / total_tok:>5.1f}% {chars:>9}  {cat}")
    print(f"{round(total_tok):>8} 100.0%            sum (equals the last context minus not allocated)")
    if a.items:
        print(f"\nthe {a.items} largest single inputs (tokens, chars, category, what):")
        for tok, chars, cat, label in sorted(items, key=lambda x: -x[0])[: a.items]:
            print(f"{round(tok):>8} {chars:>9}  {cat} | {label}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
