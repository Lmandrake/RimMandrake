#!/usr/bin/env python3
"""log_since.py - Player.log errors since the last call or a named mark, grouped with stack traces, attributed by mod.

Does: reads the log from a saved byte cursor to EOF, groups each error line with its stack trace, guesses the mod
(HEURISTIC: bracket prefix, else first non-engine stack namespace, else a Harmony DMD frame, else vanilla-or-unknown),
then advances the cursor. A shrunk or rewritten log (new game start) restarts at byte 0 and says so.
Refuses: a log that cannot be read (exit 2). It never writes the log. Page: design/specs/2026-12-17-log-since-save-peek/boundary.md
"""
import argparse
import collections
import hashlib
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# Same pattern as live_log_check.ERROR_RE / WARN_RE (copied: that module is a CLI with side effects on import).
ERROR_RE = re.compile(r"errors?\b|exceptions?\b|\bfailed\b|\bcould not\b|\bcouldn't\b", re.I)
WARN_RE = re.compile(r"warn(ing)?s?\b", re.I)
NONE_RE = re.compile(r"\b(0|no|zero|without)\s+(errors?|exceptions?|warnings?)\b", re.I)
TRACE_RE = re.compile(r"^\s+at\s|^\s*\(wrapper|^\s*\[0x|^\s*Rethrow as|^\s*---|^\s*UnityEngine\.\w+:|^\s*\[Ref ", re.I)
FRAME_RE = re.compile(r"^\s*at\s+(?:\(wrapper [^)]*\)\s*)?([\w.<>`+$]+)")
DMD_RE = re.compile(r"DMD<([^>]+)>")
BRACKET_RE = re.compile(r"^\s*\[([^\]\[]{2,60})\]")
ENGINE_ROOTS = {"System", "Verse", "RimWorld", "UnityEngine", "HarmonyLib", "Mono", "Unity", "Steamworks", "Ionic"}
HEAD_BYTES = 256


def cursor_dir():
    d = os.environ.get("RM_LOG_SINCE_DIR")
    if d:
        return d
    if os.path.isdir("/mnt/d"):
        return "/mnt/d/ClaudeWork/rimmandrake/log_since"
    return os.path.expanduser("~/.cache/rimmandrake/log_since")


def _cursor_file():
    return os.path.join(cursor_dir(), "cursors.json")


def load_cursors():
    try:
        with open(_cursor_file(), encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def save_cursors(c):
    os.makedirs(cursor_dir(), exist_ok=True)
    tmp = _cursor_file() + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(c, f, indent=1)
    os.replace(tmp, _cursor_file())


def head_id(path, n=HEAD_BYTES):
    with open(path, "rb") as f:
        return hashlib.sha1(f.read(n)).hexdigest()


def attribute(first, stack):
    """-> mod guess for an entry (heuristic)."""
    m = BRACKET_RE.match(first)
    if m:
        return m.group(1).strip()
    dmd = None
    for ln in stack:
        fm = FRAME_RE.match(ln)
        if not fm:
            continue
        name = fm.group(1)
        d = DMD_RE.search(ln)
        if d and dmd is None:
            dmd = d.group(1)
        root = re.split(r"[.:<`+]", name)[0]
        if root and root not in ENGINE_ROOTS and "." in name and not name.startswith("DMD"):
            return root
    if dmd:
        return "harmony-patched " + dmd
    return "vanilla-or-unknown"


def parse(text, warnings=False):
    """-> list of entries {kind, first, stack, mod}."""
    lines = text.splitlines()
    out = []
    i = 0
    while i < len(lines):
        ln = lines[i]
        kind = None
        if not TRACE_RE.match(ln) and not NONE_RE.search(ln):
            if ERROR_RE.search(ln):
                kind = "error"
            elif warnings and WARN_RE.search(ln):
                kind = "warning"
        i += 1
        if not kind:
            continue
        stack = []
        while i < len(lines) and lines[i].strip() and TRACE_RE.match(lines[i]):
            stack.append(lines[i].rstrip())
            i += 1
        out.append({"kind": kind, "first": ln.rstrip(), "stack": stack, "mod": attribute(ln, stack)})
    return out


def run(log, mark=None, set_mark=None, all_=False, warnings=False):
    """-> result dict; raises OSError when the log cannot be read."""
    size = os.path.getsize(log)
    ident = head_id(log)  # hash of first min(256,size) bytes; head_n records how many
    cur = load_cursors()
    prev = cur.get(mark or "last")
    start, restarted = 0, False
    if all_:
        pass
    elif prev and prev.get("log") == os.path.abspath(log):
        if size < prev["offset"] or not _head_same(log, prev):
            restarted = True
        else:
            start = prev["offset"]
    elif prev:
        restarted = True
    with open(log, "rb") as f:
        f.seek(start)
        data = f.read()
    end = start + len(data)
    # Only whole lines: leave a partial last line for the next call.
    if data and not data.endswith(b"\n"):
        cut = data.rfind(b"\n") + 1
        end = start + cut
        data = data[:cut]
    entries = parse(data.decode("utf-8", "replace"), warnings)
    state = {"log": os.path.abspath(log), "offset": end, "head": ident, "head_n": min(HEAD_BYTES, size)}
    if set_mark:
        state = dict(state, offset=size)
        cur[set_mark] = state
    else:
        cur["last"] = dict(state)
    save_cursors(cur)
    return {"log": log, "from": start, "to": end, "restarted": restarted, "entries": entries, "mark_set": set_mark}


def _head_same(log, prev):
    """The cursor's head hash covers its first head_n bytes; a rewritten log changes them."""
    with open(log, "rb") as f:
        return hashlib.sha1(f.read(prev.get("head_n", 0))).hexdigest() == prev.get("head")


def dedupe(entries):
    groups = collections.OrderedDict()
    for e in entries:
        k = (e["kind"], e["first"], tuple(e["stack"][:6]))
        if k in groups:
            groups[k]["count"] += 1
        else:
            groups[k] = dict(e, count=1)
    return list(groups.values())


def render(res):
    ents = res["entries"]
    e = sum(1 for x in ents if x["kind"] == "error")
    w = len(ents) - e
    out = ["log_since: %d entries (%d errors, %d warnings) from byte %d to %d of %s%s" % (
        len(ents), e, w, res["from"], res["to"], res["log"], ", log restarted" if res["restarted"] else "")]
    mods = collections.Counter(x["mod"] for x in ents)
    for m, n in mods.most_common():
        out.append("  %5d  %s" % (n, m))
    for g in dedupe(ents):
        out.append("%s%s  [%s]%s" % ("" if g["kind"] == "error" else "WARN ", g["first"], g["mod"],
                                     "  x%d" % g["count"] if g["count"] > 1 else ""))
        out.extend("    " + s.strip() for s in g["stack"][:6])
    return "\n".join(out)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--log")
    ap.add_argument("--mark", help="report since this mark (does not move it; moves 'last')")
    ap.add_argument("--set-mark", help="record the current EOF under this name")
    ap.add_argument("--all", action="store_true", help="report from byte 0")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--warnings", action="store_true")
    a = ap.parse_args(argv)
    log = a.log
    if not log:
        from game_paths import PLAYER_LOG
        log = PLAYER_LOG
    try:
        if a.set_mark:
            res = run(log, set_mark=a.set_mark, mark=None, all_=False, warnings=a.warnings)
            # --set-mark only records; show nothing newer than the mark itself.
            print("mark %s set at byte %d of %s" % (a.set_mark, os.path.getsize(log), log))
            return 0
        res = run(log, mark=a.mark, all_=a.all, warnings=a.warnings)
    except OSError as ex:
        print("log_since: cannot read %s: %s" % (log, ex), file=sys.stderr)
        return 2
    if a.json:
        mods = collections.Counter(x["mod"] for x in res["entries"])
        print(json.dumps(dict(res, mods=dict(mods), entries=dedupe(res["entries"]))))
    else:
        print(render(res))
    return 0


if __name__ == "__main__":
    sys.exit(main())
