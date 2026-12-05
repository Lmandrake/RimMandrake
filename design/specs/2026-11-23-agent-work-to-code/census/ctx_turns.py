#!/usr/bin/env python3
"""ctx_turns.py: one row per main-thread turn of a window's transcripts, with what entered the context since the turn
before, by block kind. No model, no tokens. Item RIMMANDRAKE_FIND_CONDUCTOR_CONTEXT_GREW_EIGHTY_ONE_K.

    python3 census/ctx_turns.py --start <ISO> --end <ISO> --out ROWS.jsonl [--projects DIR]

Run it on the machine that holds the transcripts (the Conductor's: Archmagi, `-home-mandrake-rm-bench`), with
window.py and src/RimMandrake/Utils/context_ledger.py beside it or in their repo places. Each row:
session, segment (a compaction starts a new one), index in the segment, time, model, the usage fields, the weighted cost
(window.cost) and `enter`: {kind: characters} of the blocks that entered the context since the turn before (for a
segment's first turn: everything in the transcript before it). The first api-request of each session also gives the
characters of the system prompt and the tool list (`shape`) and of each block of its first message (`first_msg`).
ctx_split.py reads the rows. Exit 0: rows written (maybe none); 2: could not look.
"""
import argparse
import glob
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import window as W  # noqa: E402
# the kinds of a Bash call or a Read are context_ledger.py's (the one-session ledger of 2026-12-04), so the two pages
# name the same kinds; on a machine where it sits beside this file (a copy), that copy is used
sys.path.insert(1, os.path.join(W.REPO, "src", "RimMandrake", "Utils"))
import context_ledger as CL  # noqa: E402

IMAGE_CHARS = 6000          # an image is about 1.5k tokens; its base64 says nothing of that
# attachments that never reach the model: hook output of a passing tool or stop hook, the harness's own records
NOT_SENT = {"prompt_snapshot", "deferred_tools_record", "model", "remote_session_change", "hook_non_blocking_error",
            "hook_cancelled", "command_permissions", "hook_system_message"}
SENT_HOOKS = {"UserPromptSubmit", "SessionStart"}


def user_kind(text, meta=False, compact=False):
    t = text or ""
    if compact:
        return "compact_summary"
    if "detached run(s) ended (run_end_wake.py)" in t:
        return "wake_run_end"
    if "HIS WORDS THROUGH THE DOOR" in t:
        return "wake_owner_door"
    if "Stop hook blocking error" in t:
        return "wake_other_stop_hook"
    if t.lstrip().startswith("<task-notification>") or "[SYSTEM NOTIFICATION - NOT USER INPUT]" in t:
        return "task_notification"
    if t.startswith("[RimFlow seat restart]") or t.startswith("wake. Fresh CONDUCTOR"):
        return "restart_prompt"
    if t.startswith("Base directory for this skill"):
        return "skill_body"
    if meta:
        return "meta_text"
    if t.startswith("<system-reminder>"):
        return "system_reminder"
    return "owner_typed"


def tool_group(name):
    n = name or "?"
    if n.startswith("mcp__"):
        return "tool:mcp"
    return "tool:" + n


def label(name, inp):
    """-> "<kind>|<what>" of a Read or a Bash call: context_ledger's kind (a Read of an output that overflowed into
    tool-results/ is its own kind), then the file of a Read or the program and verb of a Bash command; "" for others."""
    if name == "Read":
        path = inp.get("file_path") or "?"
        kind = "overflowed output read back" if "/tool-results/" in path else CL.classify_result(name, inp)
        return kind + "|" + path.replace("/home/mandrake/rm/bench/", "")
    if name != "Bash":
        return ""
    return CL.classify_result(name, inp) + "|" + _bash_short(inp)


def _bash_short(inp):
    """-> the program and its verb of a Bash command, past `cd ... &&`, env settings, `timeout N` and `python3`."""
    cmd = (inp.get("command") or "").strip()
    cmd = re.sub(r"^(cd [^;&]+(&&|;)\s*)+", "", cmd)
    cmd = re.sub(r"^([A-Z_]+=\S+\s+)+", "", cmd)
    t = cmd.split()
    if not t:
        return "?"
    if t[0] in ("python3", "python", "timeout") and len(t) > 1:
        t = t[1:] if t[0] != "timeout" else t[2:]
        if t and t[0] in ("python3", "python"):
            t = t[1:]
    if not t:
        return "?"
    head = os.path.basename(t[0])
    verb = next((x for x in t[1:3] if not x.startswith("-") and "/" not in x and len(x) < 30), "")
    return (head + " " + verb).strip()


def size_of(content):
    """-> characters of a content list or string; an image counts IMAGE_CHARS."""
    if isinstance(content, str):
        return len(content)
    n = 0
    for x in content or ():
        if not isinstance(x, dict):
            continue
        if x.get("type") == "image":
            n += IMAGE_CHARS
        elif x.get("type") == "text":
            n += len(x.get("text") or "")
        elif x.get("type") == "tool_result":
            n += size_of(x.get("content"))
        else:
            n += len(json.dumps(x))
    return n


def attachment_kind_size(a):
    t = a.get("type")
    if t in NOT_SENT:
        return None, 0
    if t in ("hook_success", "hook_blocking_error", "hook_additional_context"):
        ev = a.get("hookEvent") or "?"
        if t == "hook_success" and ev not in SENT_HOOKS:
            return None, 0
        body = a.get("content") or a.get("additionalContext") or a.get("stdout") or ""
        if isinstance(body, list):
            body = " ".join(str(x) for x in body)
        return "hook:%s" % ev, len(str(body))
    if t == "instructions":
        return "att:instructions", sum(len(f.get("content") or "") for f in a.get("files") or [])
    if t == "queued_command":
        p = a.get("prompt")
        txt = p if isinstance(p, str) else json.dumps(p)
        k = user_kind(txt)
        return (k if k != "owner_typed" else "queued_owner"), len(txt)
    body = {k: v for k, v in a.items() if k != "type"}
    return "att:" + str(t), len(json.dumps(body))


def scan(path, start, end, w, seen):
    rows, shape, first_msg = [], None, None
    shapes, blobs = {}, {}
    names = {}
    enter = {}
    seg, idx, last_id = 0, 0, None
    sess = os.path.basename(path)[:-6]
    cur = None

    def add(k, n):
        if k and n:
            enter[k] = enter.get(k, 0) + n

    try:
        fh = open(path, errors="replace")
    except OSError as e:
        return {"unread": str(e)}
    with fh:
        for line in fh:
            try:
                d = json.loads(line)
            except ValueError:
                continue
            t = d.get("type")
            if t == "api-request-shape":
                shapes[d.get("shapeHash")] = d.get("shape") or {}
                continue
            if t == "api-request-blob":
                blobs[d.get("hash")] = d.get("message") or {}
                continue
            if t == "api-request":
                if first_msg is None and not d.get("keep") and d.get("querySource") == "repl_main_thread":
                    s = shapes.get(d.get("shapeHash")) or {}
                    shape = {"system": len(json.dumps(s.get("system") or [])), "tools": len(json.dumps(s.get("tools") or [])),
                             "ts": d.get("timestamp"), "tool_sizes": {x.get("name"): len(json.dumps(x))
                                                                     for x in s.get("tools") or [] if isinstance(x, dict)}}
                    first_msg = []
                    for h in d.get("tail") or []:
                        m = blobs.get(h)
                        if not m:
                            first_msg.append(["missing", 0])
                            continue
                        c = m.get("content")
                        for x in ([{"type": "text", "text": c}] if isinstance(c, str) else c or []):
                            tx = x.get("text") if isinstance(x, dict) else str(x)
                            first_msg.append([(tx or "")[:70], len(tx or "")])
                continue
            if d.get("isSidechain"):
                continue
            if t == "system" and d.get("subtype") == "compact_boundary":
                seg += 1
                idx = 0
                enter.clear()
                continue
            if t == "attachment":
                k, n = attachment_kind_size(d.get("attachment") or {})
                add(k, n)
                continue
            m = d.get("message") or {}
            if t == "user":
                c = m.get("content")
                if isinstance(c, str):
                    add(user_kind(c, d.get("isMeta"), d.get("isCompactSummary")), len(c))
                    continue
                for x in c or []:
                    if not isinstance(x, dict):
                        continue
                    if x.get("type") == "tool_result":
                        nm, lb = names.get(x.get("tool_use_id")) or (None, "")
                        add(tool_group(nm) + ("|" + lb if lb else ""), size_of(x.get("content")))
                    elif x.get("type") == "text":
                        add(user_kind(x.get("text"), d.get("isMeta"), d.get("isCompactSummary")), len(x.get("text") or ""))
                    elif x.get("type") == "image":
                        add("image", IMAGE_CHARS)
                continue
            if t != "assistant":
                continue
            i = m.get("id")
            u = m.get("usage") or {}
            if i != last_id:
                last_id = i
                ts = d.get("timestamp") or ""
                model = m.get("model")
                cur = None
                if model not in (None, "<synthetic>") and start <= ts < end and i not in seen:
                    seen.add(i)
                    cur = {"sess": sess, "seg": seg, "idx": idx, "ts": ts, "model": model, "enter": dict(enter)}
                    rows.append(cur)
                if model not in (None, "<synthetic>"):
                    idx += 1
                    enter.clear()
            if cur is not None:
                cur["u"] = {k: u.get(k) or 0 for k in ("input_tokens", "cache_creation_input_tokens",
                                                      "cache_read_input_tokens", "output_tokens")}
                cur["cost"] = W.cost(w, cur["model"], u)
            for x in m.get("content") or []:
                if not isinstance(x, dict):
                    continue
                if x.get("type") == "tool_use":
                    names[x.get("id")] = (x.get("name"), label(x.get("name"), x.get("input") or {}))
                    add("assistant:tool_use", len(json.dumps(x.get("input") or {})))
                elif x.get("type") == "text":
                    add("assistant:text", len(x.get("text") or ""))
                elif x.get("type") in ("thinking", "redacted_thinking"):
                    add("assistant:thinking", len(x.get("thinking") or x.get("data") or ""))
    return {"rows": rows, "shape": shape, "first_msg": first_msg, "sess": sess}


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--start", required=True)
    ap.add_argument("--end", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--projects", default=os.path.expanduser("~/.claude/projects/-home-mandrake-rm-bench"))
    a = ap.parse_args(argv)
    files = sorted(glob.glob(os.path.join(a.projects, "*.jsonl")), key=os.path.getmtime)
    if not files:
        print("COULD NOT LOOK: no transcripts under %s" % a.projects)
        return 2
    w = W.weights()
    seen, n, unread = set(), 0, 0
    with open(a.out, "w") as out:
        for f in files:
            if os.path.getmtime(f) < W.datetime.datetime.fromisoformat(a.start).timestamp() - 86400:
                continue
            r = scan(f, a.start, a.end, w, seen)
            if "unread" in r:
                unread += 1
                continue
            if r["rows"]:
                out.write(json.dumps({"session": r["sess"], "shape": r["shape"], "first_msg": r["first_msg"]}) + "\n")
                for row in r["rows"]:
                    out.write(json.dumps(row) + "\n")
                    n += 1
    print("rows=%d unread_files=%d out=%s" % (n, unread, a.out))
    return 0


if __name__ == "__main__":
    sys.exit(main())
