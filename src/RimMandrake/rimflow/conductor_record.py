#!/usr/bin/env python3
"""conductor_record.py: the Conductor's small judgment records, written during the work (step 5 of the Conductor
rebuild; his card answer of about 9:17 AM PST 2026-12-04: "Small records during the work").

WHY. On 2026-12-04 the Conductor window wrote its state note by hand twice, each over 4,000 characters, at the
restart line, and twice wrote a clock time from memory that was wrong. Judgment written last is judgment lost.

WHAT. One command, about a second, writes one record: the decision, its reason, what is not yet read, the next act.
The time comes from the clock in this command, never from the window. The wake screen (`wake_screen.py`) shows the
newest records. Page: design/specs/2026-12-04-conductor-review/boundary_wake_screen.md.

    conductor_record.py add --decision "<what>" --reason "<why>" [--not-read "<what>"] [--next "<act>"] [--item <ID>]
    conductor_record.py list [-n 5]
"""
import argparse
import json
import os
import sys
import time
from datetime import datetime
from zoneinfo import ZoneInfo

HERE = os.path.dirname(os.path.abspath(__file__))
FIELD_N = 600   # a cut of one field at write: a record is small by design; the cut says so in the record


def records_path():
    """The records file: RM_CONDUCTOR_RECORDS, else beside the Conductor log (the agent storage root)."""
    p = os.environ.get("RM_CONDUCTOR_RECORDS")
    if p:
        return p
    sys.path.insert(0, os.path.expanduser("~/dev/Lodestar/bin/lib"))
    import agent_storage   # noqa: E402  - fails by name when the root is unset; no fallback
    return os.path.join(agent_storage.root(), "rimmandrake", "conductor", "records.jsonl")


def pacific(t):
    return datetime.fromtimestamp(t, ZoneInfo("America/Los_Angeles")).strftime("%Y-%m-%d %-I:%M %p %Z")


def _cut(s):
    s = (s or "").strip()
    return s if len(s) <= FIELD_N else s[:FIELD_N] + " [cut at %d chars]" % FIELD_N


def add(decision, reason, not_read="", next_act="", item="", path=None, clock=time.time):
    if not (decision or "").strip() or not (reason or "").strip():
        raise ValueError("a record needs --decision and --reason")
    t = clock()
    rec = {"t": t, "at": pacific(t), "decision": _cut(decision), "reason": _cut(reason),
           "not_read": _cut(not_read), "next": _cut(next_act), "item": (item or "").strip()}
    path = path or records_path()
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "a", encoding="utf-8") as f:
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")
    return rec


def read(path=None):
    """-> (records oldest first, torn line count). A missing file is no records (looked); an unreadable one raises."""
    path = path or records_path()
    try:
        with open(path, encoding="utf-8") as f:
            raw = [x for x in f if x.strip()]
    except FileNotFoundError:
        return [], 0
    recs, torn = [], 0
    for x in raw:
        try:
            recs.append(json.loads(x))
        except ValueError:
            torn += 1
    return recs, torn


def render(rec):
    parts = ["%s: %s" % (rec.get("at"), rec.get("decision")), "because " + (rec.get("reason") or "")]
    if rec.get("not_read"):
        parts.append("not read: " + rec["not_read"])
    if rec.get("next"):
        parts.append("next: " + rec["next"])
    if rec.get("item"):
        parts.append("item " + rec["item"])
    return " | ".join(parts)


def newest_rows(n=5, path=None):
    """Return the rendered records and their notices separately."""
    recs, torn = read(path)
    rows = [render(r) for r in reversed(recs[-n:])] if n else []
    notices = []
    if len(recs) > n:
        notices.append("(%d older record(s): conductor_record.py list -n %d)" % (len(recs) - n, len(recs)))
    if torn:
        notices.append("(%d record line(s) did not parse: %s)" % (torn, path or records_path()))
    return rows, notices


def newest(n=5, path=None):
    rows, notices = newest_rows(n, path)
    return "\n".join(rows + notices)


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = p.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("add", help="write one record; the time is the clock's")
    a.add_argument("--decision", required=True)
    a.add_argument("--reason", required=True)
    a.add_argument("--not-read", default="")
    a.add_argument("--next", default="")
    a.add_argument("--item", default="")
    ls = sub.add_parser("list", help="the newest records, newest first")
    ls.add_argument("-n", type=int, default=5)
    args = p.parse_args(argv)
    if args.cmd == "add":
        try:
            rec = add(args.decision, args.reason, args.not_read, args.next, args.item)
        except ValueError as e:
            print("conductor_record: %s" % e, file=sys.stderr)
            return 2
        print("RECORDED %s" % rec["at"])
        return 0
    text = newest(args.n)
    print(text or "none (looked): no record in %s" % records_path())
    return 0


if __name__ == "__main__":
    sys.exit(main())
