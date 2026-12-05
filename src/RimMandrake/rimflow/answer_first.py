#!/usr/bin/env python3
"""answer_first.py: how long the owner waits for the first line of an answer, apart from the finished work (step 3 of
the Conductor rebuild; his card answer of about 9:17 AM PST 2026-12-04: "Answer first, always").

WHAT. Reads Conductor window transcripts. For each message that he typed (seat_restart._is_human_input, a message
queued while a turn ran included), it measures:
  first   the time from his message to the first assistant text line after it (the first line of the answer);
  done    the time from his message to the first ended turn after it (the finished work).
A message with no assistant text after it in its transcript is counted as "no answer in the transcript", never as a
time. It is a measure, never a gate: nothing blocks a reply. Page:
design/specs/2026-12-04-conductor-review/boundary_answer_first.md.

    answer_first.py report [--date YYYY-MM-DD] [--dir <transcript dir>]   one line for that Pacific day (default today)
    answer_first.py file <transcript.jsonl>...                            one row per message, then the line

The daily digest (delegated_digest.py) carries the line of the day before it: digest_fields() gives the closed fields
(contracts.blind.project_answer).
"""
import argparse
import datetime
import glob
import json
import os
import statistics
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import seat_restart as SR  # noqa: E402

PACIFIC = "America/Los_Angeles"
CONDUCTOR_CWD = "/home/mandrake/rm/bench"


def default_dir():
    return os.path.join(SR.claude_home(), "projects", CONDUCTOR_CWD.replace("/", "-").replace(".", "-"))


def _assistant_text(rec):
    if rec.get("type") != "assistant":
        return False
    c = (rec.get("message") or {}).get("content")
    if isinstance(c, str):
        return bool(c.strip())
    return any(isinstance(b, dict) and b.get("type") == "text" and (b.get("text") or "").strip() for b in c or [])


def _ended(rec):
    return rec.get("type") == "assistant" and (rec.get("message") or {}).get("stop_reason") == "end_turn"


def measure(path, peers=()):
    """-> (rows, unreadable lines). A row: {at, first_s, done_s, words}; first_s/done_s None = no such line after it."""
    recs, bad = [], 0
    with open(path, "rb") as f:
        for raw in f:
            try:
                r = SR._parse_line(raw)
            except SR.Malformed:
                bad += 1
                continue
            if r is None or r.get("isSidechain"):
                continue
            recs.append(r)
    rows = []
    for i, r in enumerate(recs):
        u = SR._queued_as_user(r) or (r if r.get("type") == "user" else None)
        if not u or not SR._is_human_input(u, list(peers)):
            continue
        t = SR._ts(u.get("timestamp"))
        if t is None:
            continue
        first = done = None
        for later in recs[i + 1:]:
            lt = SR._ts(later.get("timestamp"))
            if lt is None or lt < t:
                continue
            if first is None and _assistant_text(later):
                first = lt - t
            if done is None and _ended(later):
                done = lt - t
            if first is not None and done is not None:
                break
        rows.append({"at": t, "first_s": first, "done_s": done, "words": SR._text(u)[:80]})
    return rows, bad


def _day(t):
    os.environ["TZ"] = PACIFIC
    import time as _t
    _t.tzset()
    return _t.strftime("%Y-%m-%d", _t.localtime(t))


def _min(s):
    return "%.1f min" % (s / 60.0)


def line(rows, label, source):
    """-> one report line. No message reads 'no typed message (looked)', never a time of 0."""
    firsts = sorted(r["first_s"] for r in rows if r["first_s"] is not None)
    dones = sorted(r["done_s"] for r in rows if r["done_s"] is not None)
    none = sum(1 for r in rows if r["first_s"] is None)
    if not rows:
        return "answer-first %s: no typed message of his (looked: %s)" % (label, source)
    out = "answer-first %s: %d typed message(s)" % (label, len(rows))
    if firsts:
        p90 = firsts[min(len(firsts) - 1, int(round(0.9 * (len(firsts) - 1))))]
        over = sum(1 for x in firsts if x > 60)
        out += "; first line median %s, p90 %s, over 1 min %d" % (_min(statistics.median(firsts)), _min(p90), over)
    else:
        out += ", none with an answer in the transcript"
    out += "; finished work median %s" % _min(statistics.median(dones)) if dones else "; finished work: no ended turn"
    if firsts and none:
        out += "; %d with no answer in the transcript" % none
    return out + " (%s)" % source


def day_rows(date, d=None, peers=None):
    """-> (rows of the Pacific day, source text) or None when the folder cannot be read (COULD NOT LOOK)."""
    d = d or default_dir()
    if not os.path.isdir(d):
        return None
    files = sorted(glob.glob(os.path.join(d, "*.jsonl")))
    peers = SR.peer_names() if peers is None else peers
    rows, bad = [], 0
    lo = datetime.datetime.strptime(date, "%Y-%m-%d").timestamp() - 2 * 86400
    for p in files:
        if os.path.getmtime(p) < lo:          # a transcript last written two days before the day holds none of it
            continue
        r, b = measure(p, peers)
        rows += [x for x in r if _day(x["at"]) == date]
        bad += b
    src = "%d transcript(s) in %s" % (len(files), d) + (", %d unreadable line(s)" % bad if bad else "")
    return rows, src


def report(date=None, d=None, peers=None):
    d = d or default_dir()
    date = date or _day(__import__("time").time())
    got = day_rows(date, d, peers)
    if got is None:
        return "answer-first %s: COULD NOT LOOK (no transcript folder %s)" % (date, d)
    return line(got[0], date, got[1])


def digest_day(digest_date):
    """The day that the digest of digest_date reports: the Pacific day before it, a whole day."""
    return (datetime.date.fromisoformat(digest_date) - datetime.timedelta(days=1)).isoformat()


def digest_fields(date, d=None, peers=None):
    """-> the closed fields of one day for the daily digest's line (contracts.blind.project_answer): whole seconds and
    counts only, never his words. {"state": "unmeasured"} when the transcripts cannot be read; a day with no message of
    his is measured, with messages 0."""
    try:
        got = day_rows(date, d, peers)
    except Exception:  # noqa: BLE001 - could not look: the digest line says UNMEASURED
        got = None
    if got is None:
        return {"state": "unmeasured"}
    rows = got[0]
    firsts = sorted(r["first_s"] for r in rows if r["first_s"] is not None)
    dones = sorted(r["done_s"] for r in rows if r["done_s"] is not None)
    out = {"state": "measured", "date": date, "messages": len(rows),
           "no_answer": sum(1 for r in rows if r["first_s"] is None)}
    if firsts:
        out.update(first_median_s=int(round(statistics.median(firsts))),
                   first_p90_s=int(round(firsts[min(len(firsts) - 1, int(round(0.9 * (len(firsts) - 1))))])),
                   over_one_min=sum(1 for x in firsts if x > 60))
    if dones:
        out["done_median_s"] = int(round(statistics.median(dones)))
    return out


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = p.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("report")
    r.add_argument("--date")
    r.add_argument("--dir")
    f = sub.add_parser("file")
    f.add_argument("paths", nargs="+")
    a = p.parse_args(argv)
    if a.cmd == "report":
        print(report(a.date, a.dir))
        return 0
    peers = SR.peer_names()
    rows = []
    for path in a.paths:
        got, _ = measure(path, peers)
        rows += got
    for x in rows:
        print("%s  first %s  done %s  %s" % (_day(x["at"]), "-" if x["first_s"] is None else _min(x["first_s"]),
                                            "-" if x["done_s"] is None else _min(x["done_s"]), x["words"].replace("\n", " ")))
    print(line(rows, "files", "%d file(s)" % len(a.paths)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
