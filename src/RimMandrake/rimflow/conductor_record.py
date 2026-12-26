#!/usr/bin/env python3
"""conductor_record.py: the Conductor's small judgment records, written during the work (step 5 of the Conductor
rebuild; his card answer of about 9:17 AM PST 2026-12-04: "Small records during the work").

WHY. On 2026-12-04 the Conductor window wrote its state note by hand twice, each over 4,000 characters, at the
restart line, and twice wrote a clock time from memory that was wrong. Judgment written last is judgment lost.

WHAT. One command, about a second, writes one record: the decision, its reason, what is not yet read, the next act.
The time comes from the clock in this command, never from the window. The wake screen (`wake_screen.py`) shows the
newest records. The window's own ledger decisions (a filing, a close, a note, his words, each with its reason) are
records too, with no hand step (ledger_decisions). Page: design/specs/2026-12-04-conductor-review/boundary_wake_screen.md.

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
sys.path.append(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "Utils"))  # appended: shadows nothing
import shared_append  # noqa: E402  the one append that loses no record on a Windows drive
FIELD_N = 600   # a cut of one field where it is SHOWN, never where it is stored: the list stays small for the window's
                # context, and the store keeps the whole text (a cut at write lost a next-steps list on 2026-12-12)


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
    rec = {"t": t, "at": pacific(t), "decision": (decision or "").strip(), "reason": (reason or "").strip(),
           "not_read": (not_read or "").strip(), "next": (next_act or "").strip(), "item": (item or "").strip()}
    path = path or records_path()
    os.makedirs(os.path.dirname(path), exist_ok=True)
    shared_append.append(path, json.dumps(rec, ensure_ascii=False) + "\n")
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


def _show(s, full):
    s = s or ""
    if full or len(s) <= FIELD_N:
        return s
    return s[:FIELD_N] + " [cut at %d of %d chars; whole: conductor_record.py list -n <N> --full]" % (FIELD_N, len(s))


def render(rec, full=False):
    parts = ["%s: %s" % (rec.get("at"), _show(rec.get("decision"), full)),
             "because " + _show(rec.get("reason"), full)]
    if rec.get("not_read"):
        parts.append("not read: " + _show(rec["not_read"], full))
    if rec.get("next"):
        parts.append("next: " + _show(rec["next"], full))
    if rec.get("item"):
        parts.append("item " + rec["item"])
    return " | ".join(parts)


LEDGER_TAIL = 1 << 20      # bytes read from the end of each shard: a cut of what is read, never of what is shown
MECHANICAL = ("lease", "claim", "start", "seat", "release")
# reasons that programs write on the Conductor's shard with no role_unit (detached_helper.py's clone return and launch
# notes, the findings judge): not the window's decisions
MACHINE_WHY = ("detached run", "detached launch", "findings judge")


def ledger_dir():
    """The ledger shards of this clone (RM_CONDUCTOR_LEDGER_DIR: a selftest's own folder)."""
    return os.environ.get("RM_CONDUCTOR_LEDGER_DIR") or os.path.join(
        HERE, "..", "..", "..", "infrastructure", "state", "ledger", "events")


def _iso_t(s):
    try:
        return datetime.fromisoformat(str(s).replace("Z", "+00:00")).timestamp()
    except ValueError:
        return None


def ledger_decisions(d, tail=LEDGER_TAIL):
    """-> [(t, rendered)] of the Conductor window's own decisions in the ledger (part 5 of
    RIMMANDRAKE_FINISH_CONDUCTOR_REBUILD_MISSING_PARTS_CARD_FREEZE_DIGEST_QUIET): an event with no role_unit (a launched
    run carries one) on the BENCH shard, or on the OWNER shard with ranBy BENCH, that carries a reason or his words. The
    ledger write is the record: no hand step. Raises OSError when the folder cannot be read."""
    if not os.path.isdir(d):
        raise OSError("no ledger folder %s" % d)
    out = []
    for shard in ("BENCH", "OWNER"):
        p = os.path.join(d, shard + ".jsonl")
        if not os.path.exists(p):
            continue
        with open(p, "rb") as f:
            f.seek(0, os.SEEK_END)
            start = max(0, f.tell() - tail)
            f.seek(start)
            lines = f.read().split(b"\n")
        if start:
            lines = lines[1:]            # the first line of a tail is a fragment
        for raw in lines:
            try:
                e = json.loads(raw)
            except ValueError:
                continue                 # a cut first line or a torn last line: no decision is guessed from it
            if not isinstance(e, dict) or e.get("role_unit") or e.get("event") in MECHANICAL \
                    or str(e.get("why") or "").startswith(MACHINE_WHY):
                continue
            if shard == "OWNER" and e.get("ranBy") not in ("BENCH", "CONDUCTOR"):
                continue
            words = e.get("ownerSaid") or e.get("byCard") or ""
            why = e.get("why") or ("per ruling " + e["perRuling"] if e.get("perRuling") else "")
            t = _iso_t(e.get("ts"))
            if t is None or not (why or words):
                continue
            what = e.get("title") or e.get("text") or e.get("reason") or e.get("result") or ""
            parts = ["%s: %s %s: %s" % (pacific(t), e.get("event"), e.get("id"), _cut(str(what)))]
            if why:
                parts.append("because " + _cut(str(why)))
            if words:
                parts.append("his words: " + _cut(str(words)))
            out.append((t, " | ".join(parts) + " [ledger]"))
    return out


def newest_rows(n=5, path=None, ledger=None, full=False):
    """Return the rendered records and their notices separately: the hand records and, when ledger names a folder
    (by default when no records file is named), the window's ledger decisions, merged newest first."""
    recs, torn = read(path)
    rows = [(r.get("t") or 0, render(r, full)) for r in recs]
    notices = []
    if ledger is None and path is None:
        ledger = ledger_dir()
    if ledger:
        try:
            rows += ledger_decisions(ledger)
        except OSError as e:
            notices.append("(ledger decisions: COULD NOT LOOK (%s))" % e)
    rows.sort(key=lambda x: x[0], reverse=True)
    shown = [r for _, r in rows[:n]] if n else []
    if len(rows) > n:
        notices.append("(%d older record(s): conductor_record.py list -n %d)" % (len(rows) - n, len(rows)))
    if torn:
        notices.append("(%d record line(s) did not parse: %s)" % (torn, path or records_path()))
    return shown, notices


def newest(n=5, path=None, full=False):
    rows, notices = newest_rows(n, path, full=full)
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
    ls.add_argument("--full", action="store_true", help="show each hand record whole (the list cuts a long field)")
    args = p.parse_args(argv)
    if args.cmd == "add":
        try:
            rec = add(args.decision, args.reason, args.not_read, args.next, args.item)
        except ValueError as e:
            print("conductor_record: %s" % e, file=sys.stderr)
            return 2
        print("RECORDED %s" % rec["at"])
        long = [k for k in ("decision", "reason", "not_read", "next") if len(rec[k]) > FIELD_N]
        if long:
            print("kept whole; the list shows the first %d chars of: %s (whole: list -n 1 --full)"
                  % (FIELD_N, ", ".join(long)))
        return 0
    text = newest(args.n, full=args.full)
    print(text or "none (looked): no record in %s" % records_path())
    return 0


if __name__ == "__main__":
    sys.exit(main())
