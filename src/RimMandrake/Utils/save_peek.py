#!/usr/bin/env python3
"""save_peek.py - grep a RimWorld .rws save for a def, a field or a ThingID without loading it.

Does: streams the file line by line (plain XML, or gzip when the magic bytes say so), never holds it in memory, and
prints lines_read= and hits= on every report. Accepts a path or a bare save name resolved under game_paths.SAVES
(or --saves-dir). Refuses: a missing save (exit 2), an invalid --grep regex (exit 2). Read-only.
Page: design/specs/2026-12-17-log-since-save-peek/boundary.md
"""
import argparse
import collections
import gzip
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

TAG_RE = re.compile(r"<(\w+)(?:\s[^>]*)?>")
OPEN_THING_RE = re.compile(r"<(thing|li)\s+Class=\"[^\"]*\"")


def resolve_save(name, saves_dir=None):
    if os.path.isfile(name):
        return name
    if os.sep in name or name.endswith(".rws"):
        cand = [name]
    else:
        cand = []
    if saves_dir is None:
        from game_paths import SAVES
        saves_dir = SAVES
    base = name if name.endswith(".rws") else name + ".rws"
    cand.append(os.path.join(saves_dir, base))
    for c in cand:
        if os.path.isfile(c):
            return c
    raise FileNotFoundError("no save %r (tried %s)" % (name, ", ".join(cand)))


def open_text(path):
    with open(path, "rb") as f:
        magic = f.read(2)
    if magic == b"\x1f\x8b":
        return gzip.open(path, "rt", encoding="utf-8", errors="replace")
    return open(path, "r", encoding="utf-8", errors="replace")


def enclosing_tag(line, name):
    """Tag on the same line that wraps `name` as its text, else the line's first tag."""
    m = re.search(r"<(\w+)(?:\s[^>]*)?>\s*" + re.escape(name) + r"\s*</", line)
    if m:
        return m.group(1)
    m = TAG_RE.search(line)
    return m.group(1) if m else "(none)"


def do_def(f, name, mx):
    rx = re.compile(r">\s*" + re.escape(name) + r"\s*<")
    by = collections.Counter()
    hits = []
    n = total = 0
    for n, line in enumerate(f, 1):
        if rx.search(line):
            total += 1
            by[enclosing_tag(line, name)] += 1
            if len(hits) < mx:
                hits.append({"line": n, "text": line.strip()})
    return n, {"hits": total, "by_tag": dict(by.most_common()), "first": hits}


def do_field(f, name, mx):
    rx = re.compile(r"<" + re.escape(name) + r"(?:\s[^>]*)?(/?)>(?:([^<]*)</" + re.escape(name) + r">)?")
    vals = collections.Counter()
    n = total = 0
    for n, line in enumerate(f, 1):
        for m in rx.finditer(line):
            total += 1
            if m.group(2) is not None:
                vals[m.group(2)] += 1
    return n, {"hits": total, "single_line": sum(vals.values()), "distinct": len(vals),
               "top": vals.most_common(20)}


def do_grep(f, rx, mx):
    hits = []
    n = total = 0
    for n, line in enumerate(f, 1):
        if rx.search(line):
            total += 1
            if len(hits) < mx:
                hits.append({"line": n, "text": line.rstrip()})
    return n, {"hits": total, "first": hits}


def do_thing(f, tid, ctx, mx):
    """One pass. Keeps the lines since the last opening <thing|li Class=...> (bounded), and on an <id>tid</id> hit
    prints that opening line through up to ctx lines after the id line, or the matching close."""
    idrx = re.compile(r"<id>\s*" + re.escape(tid) + r"\s*</id>")
    refrx = re.compile(r">\s*" + re.escape(tid) + r"\s*<")
    window = collections.deque(maxlen=400)  # (n, line) since the last opener; bounded so memory stays flat
    start = None
    pending = []  # [hit dict, lines still wanted]
    hits, refs = [], 0
    n = 0
    for n, line in enumerate(f, 1):
        for p in pending:
            if p[1] > 0:
                p[0]["lines"].append((n, line.rstrip()))
                p[1] -= 1
        pending = [p for p in pending if p[1] > 0]
        if OPEN_THING_RE.search(line):
            window.clear()
        window.append((n, line.rstrip()))
        if idrx.search(line):
            if len(hits) < mx:
                h = {"line": n, "lines": list(window)}
                hits.append(h)
                pending.append([h, ctx])
        elif refrx.search(line):
            refs += 1
    return n, {"hits": len(hits), "id_hits": len(hits), "other_refs": refs,
               "elements": [{"line": h["line"], "lines": h["lines"]} for h in hits]}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("save")
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--def", dest="def_")
    g.add_argument("--field")
    g.add_argument("--thing")
    g.add_argument("--grep")
    ap.add_argument("--context", type=int, default=40)
    ap.add_argument("--max", type=int, default=None)
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--saves-dir")
    a = ap.parse_args(argv)
    try:
        path = resolve_save(a.save, a.saves_dir)
        rx = re.compile(a.grep) if a.grep else None
    except (OSError, re.error) as ex:
        print("save_peek: %s" % ex, file=sys.stderr)
        return 2
    mx = a.max if a.max is not None else (50 if a.grep else 20)
    with open_text(path) as f:
        if a.def_:
            kind, (n, r) = "def", do_def(f, a.def_, mx)
        elif a.field:
            kind, (n, r) = "field", do_field(f, a.field, mx)
        elif a.thing:
            kind, (n, r) = "thing", do_thing(f, a.thing, a.context, mx)
        else:
            kind, (n, r) = "grep", do_grep(f, rx, mx)
    r = dict(r, kind=kind, save=path, lines_read=n)
    if a.json:
        print(json.dumps(r))
        return 0
    print("save_peek %s of %s: lines_read=%d hits=%d" % (kind, path, n, r["hits"]))
    for k in ("by_tag",):
        for t, c in r.get(k, {}).items():
            print("  %6d  <%s>" % (c, t))
    for h in r.get("first", []):
        print("%d: %s" % (h["line"], h["text"]))
    if kind == "field":
        print("  single_line=%d distinct=%d" % (r["single_line"], r["distinct"]))
        for v, c in r["top"]:
            print("  %6d  %s" % (c, v))
    if kind == "thing":
        print("  other_refs=%d" % r["other_refs"])
        for e in r["elements"]:
            print("--- id hit at line %d" % e["line"])
            for ln, t in e["lines"]:
                print("%d: %s" % (ln, t))
    return 0


if __name__ == "__main__":
    sys.exit(main())
