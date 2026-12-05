#!/usr/bin/env python3
"""measure_context.py <transcript.jsonl>... - what each kind of input put into a Claude Code window, largest first.

Item: RIMMANDRAKE_MEASURE_WHY_CONDUCTOR_CONTEXT_GROWS_PAST_ITS_LINE. Page: where_the_context_went.md beside this file.
Reads the transcript with a program, never by eye. Sizes are CHARACTERS of the text that enters the model (a stand-in for
tokens); the true context size is read from the API usage of each assistant message (input + cache read + cache write).
Only records after the last compaction boundary are the live window; both spans are printed."""
import collections
import json
import re
import sys

BASH_KINDS = [  # (kind, regex on the command) - first match wins
    ("brief written (heredoc / python write of a brief)", r"brief[^ ]*\.md\s*<<|cat\s*>\s*\S*brief|open\([^)]*brief[^)]*['\"]w"),
    ("item reads (rimflow show / item prose)", r"\b(cli\.py|rimflow)\s+show\b|state/items/"),
    ("status reads (status / next / query / pipe show / waitalive)",
     r"\bstatus\b|\bnext\b|game_lock\.py\s+query|\bpipe\s+(show|why)|\bwho\b|accounts?\.py|\./acct|waitalive"),
    ("log reads (log.md / journalctl / Player.log / tail / grep of logs)", r"log\.md|journalctl|Player\.log|\.log\b|\btail\b"),
    ("launches (detached_helper launch / spawn)", r"detached_helper\.py\s+launch|\bspawn\b"),
    ("git / publish", r"\bgit\b|\./publish"),
    ("rimflow writes (file / note / close / block / wait)", r"\b(cli\.py|rimflow)\s+(file|note|close|block|wait|drop|claim)\b"),
]


def bash_kind(cmd):
    for kind, rx in BASH_KINDS:
        if re.search(rx, cmd):
            return kind
    return "other Bash"


def text_of(content):
    if isinstance(content, str):
        return content
    out = []
    for b in content or []:
        if isinstance(b, dict):
            if b.get("type") == "text":
                out.append(b.get("text", ""))
            elif b.get("type") == "image":
                out.append("[image]")
        elif isinstance(b, str):
            out.append(b)
    return "\n".join(out)


def measure(path):
    recs = [json.loads(l) for l in open(path) if l.strip()]
    last_compact = max([i for i, r in enumerate(recs) if r.get("type") == "system"
                        and r.get("subtype") == "compact_boundary"] or [-1])
    uses = {}
    sizes = collections.Counter()
    counts = collections.Counter()
    first_user = True
    peak = (0, None)
    curve = []
    for i, r in enumerate(recs):
        if i <= last_compact:
            continue
        t = r.get("type")
        msg = r.get("message") or {}
        if t == "assistant":
            u = msg.get("usage") or {}
            ctx = (u.get("input_tokens") or 0) + (u.get("cache_read_input_tokens") or 0) + \
                (u.get("cache_creation_input_tokens") or 0)
            if ctx:
                curve.append((r.get("timestamp"), ctx))
                if ctx > peak[0]:
                    peak = (ctx, r.get("timestamp"))
            for b in msg.get("content") or []:
                bt = b.get("type")
                if bt == "text":
                    k, n = "window's own text", len(b.get("text", ""))
                elif bt == "thinking":
                    k, n = "window's thinking", len(b.get("thinking", ""))
                elif bt == "tool_use":
                    inp = b.get("input") or {}
                    uses[b.get("id")] = (b.get("name"), inp)
                    cmd = inp.get("command", "") if b.get("name") == "Bash" else ""
                    if b.get("name") == "Bash" and bash_kind(cmd).startswith("brief"):
                        k = "briefs written in the window (tool input)"
                    elif b.get("name") in ("Write", "Edit"):
                        k = "file writes in the window (Write/Edit input)"
                    else:
                        k = "tool call inputs (other)"
                    n = len(json.dumps(inp))
                else:
                    continue
                sizes[k] += n
                counts[k] += 1
        elif t == "user":
            c = msg.get("content")
            origin = (r.get("origin") or {}).get("kind") if isinstance(r.get("origin"), dict) else None
            if isinstance(c, str) or (isinstance(c, list) and not any(isinstance(b, dict) and b.get("type") == "tool_result" for b in c)):
                s = text_of(c)
                if first_user:
                    k = "the wake prompt (first user message)"
                    first_user = False
                elif origin == "task-notification":
                    k = "helper / background notices (task-notification)"
                elif origin == "human":
                    k = "owner's typed prompts"
                elif "<run-end" in s or "run ended" in s.lower() or "RUN-END" in s:
                    k = "run-end wakes with state block"
                elif r.get("isMeta"):
                    k = "meta user records (skill bodies, command output)"
                else:
                    k = "other user records (origin %s)" % origin
                sizes[k] += len(s)
                counts[k] += 1
                continue
            for b in c:
                if not (isinstance(b, dict) and b.get("type") == "tool_result"):
                    continue
                s = text_of(b.get("content"))
                name, inp = uses.get(b.get("tool_use_id"), ("?", {}))
                if name == "Bash":
                    k = "result: " + bash_kind(inp.get("command", ""))
                elif name == "Read":
                    fp = inp.get("file_path", "")
                    k = "result: Read of role/rule file" if re.search(r"CONDUCTOR\.md|CHARTER|standing_rulings|SKILL\.md|roles/", fp) \
                        else "result: Read (other files)"
                else:
                    k = "result: %s" % name
                sizes[k] += len(s)
                counts[k] += 1
        elif t == "attachment":
            a = r.get("attachment") or {}
            at = a.get("type")
            if at == "prompt_snapshot":
                continue                     # a record of the prompt, not text sent again
            if at in ("hook_success", "hook_additional_context", "hook_non_blocking_error", "hook_blocking_error"):
                k = "hook messages (%s)" % at
                s = a.get("content") or a.get("stdout") or a.get("additionalContext") or json.dumps(a)
                if isinstance(s, list):
                    s = "\n".join(map(str, s))
            elif at == "instructions":
                k = "instruction files (CLAUDE.md and the like)"
                s = json.dumps(a)
            else:
                k = "attachment: %s" % at
                s = json.dumps(a)
            sizes[k] += len(s)
            counts[k] += 1
    return sizes, counts, peak, curve, last_compact, len(recs)


def main():
    for p in sys.argv[1:]:
        sizes, counts, peak, curve, lc, n = measure(p)
        total = sum(sizes.values())
        print("== %s" % p)
        print("records %d, live window from record %d (last compaction boundary %s)" % (n, lc + 1, "none" if lc < 0 else lc))
        print("peak context (API usage, tokens): %d at %s; first %s; last %s" % (
            peak[0], peak[1], curve[0] if curve else None, curve[-1] if curve else None))
        print("characters measured: %d" % total)
        for k, v in sizes.most_common():
            print("%10d chars %5.1f%%  n=%-4d %s" % (v, 100.0 * v / total if total else 0, counts[k], k))


if __name__ == "__main__":
    main()
