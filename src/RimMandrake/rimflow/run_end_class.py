#!/usr/bin/env python3
"""run_end_class.py - the class of each ended run (quiet, or read with its reasons), written beside today's delivery.

Step 4, first class, of design/specs/2026-12-04-conductor-review/summary_and_plan.md: it runs silently for a week and
changes no delivery. Page: design/specs/2026-12-04-run-end-class/boundary.md. Item
RIMMANDRAKE_BUILD_CONDUCTOR_REBUILD_STEPS_FOUR_A_SIX_AND_SEVEN.

    run_end_class.py report [--since D] [--until D] [--file P]   rows by class and delivery; the two cells that matter

Exit 0 read; 3 no file (UNMEASURED, never 0).
"""
import argparse
import collections
import datetime as dt
import json
import os
import re
import sys
import time

sys.path.append(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "Utils"))  # appended: shadows nothing
import shared_append  # noqa: E402  the one append that loses no record on a Windows drive

RULE = 1
QUIET, READ = "quiet", "read"
LEFT_OPEN = re.compile(r"(?i)\bLEFT OPEN:")
OWED = re.compile(r"\bOWED\b")
FOR_HIM = re.compile(r"(?i)\b(?:for (?:his|the owner['’]?s) (?:look|review|walk|ruling|answer|card|eyes)"
                     r"|ready for (?:his|the owner['’]?s) (?:look|review)|(?:a|the|his) (?:review )?sheet (?:for him|is served)"
                     r"|needs? (?:his|the owner['’]?s) (?:look|ruling|answer|act))")
FOR_HIM_TOO = re.compile(r"(?i)\b(?:bring|show|tell|ask|point) him\b")
NOT_LIVE = re.compile(r"(?i)\b(?:must (?:be )?restart(?:ed)?|needs? a restart|must be (?:deployed|synced)"
                      r"|is not (?:yet )?(?:running|live|deployed)|not yet (?:running|live|deployed)"
                      r"|nothing restarts it|until (?:it|the [\w-]+(?: [\w-]+)?) (?:restarts|is restarted))")
DONE_STATES = ("done", "dropped", "superseded")
UTC = dt.timezone.utc
PST = dt.timezone(dt.timedelta(hours=-8))


def path():
    p = os.environ.get("RM_RUN_END_CLASS_FILE")
    if p:
        return p
    import doorbell
    return os.path.join(doorbell.state_dir(), "run_end_classes.jsonl")


def _success(status):
    s = str(status or "")
    return s == "success" or s.startswith("success (")


def classify(f):
    """-> (class, [reasons]) for the facts `f` of one end (the page's ACCEPTS). Pure."""
    kind = f.get("kind") or "detached"
    why = []
    given = f.get("given")
    if isinstance(given, dict) and given.get("class") in (QUIET, READ):    # classed on the host that ran it
        return given["class"], list(given.get("reasons") or []) or ["classed on the host that ran it"]
    if kind == "slender":
        if str(f.get("status")) != "done":
            why.append("it did not end well: %s" % f.get("status"))
        if f.get("copy_error"):
            why.append("an outside file could not be copied")
        build_mod = str(f.get("build_mod") or "").strip()
        state = f.get("item_state")
        if build_mod:
            if why:
                return READ, why
            return QUIET, ["the Maturation tick reads the ended build of %s" % build_mod]
        if state in DONE_STATES:
            if why:
                return READ, why
            return QUIET, ["the ticket is %s and the job ended done" % state]
        why.append("the clean-up acts after a Codex or Gemini job are still the Conductor's (a later class of step 4)")
        return READ, why
    if kind == "clone_return":
        if f.get("kept"):
            why.append("its clone was KEPT: %s" % f["kept"])
        if f.get("bundle"):
            why.append("leftovers bundled at %s: a continuation or a hand restores them" % f["bundle"])
        why += ["a step failed: %s" % s for s in f.get("steps") or [] if "FAILED" in str(s)]
        return (READ, why) if why else (QUIET, ["its clone came back clean"])
    status = f.get("status")
    rep = f.get("report") or {}
    text = str(rep.get("text") or "")
    if not _success(status):
        why.append("it did not end well: %s" % (status or "no status"))
    if f.get("restart"):
        why.append("a machine restart killed it: %s" % f["restart"])
    if rep.get("status") != "value":
        why.append("its last message could not be read (%s%s)" % (rep.get("status") or "no report",
                                                                   ": " + rep["why"] if rep.get("why") else ""))
    elif not text.strip():
        why.append("its last message is empty")
    if f.get("owed") or OWED.search(text):
        why.append("OWED: %s" % (f.get("owed") or "its last message says OWED"))
    why += ["a filing refusal stands: %s" % r for r in f.get("refusals") or []]
    if f.get("remainder"):
        why.append("it filed a remainder: %s" % f["remainder"])
    m = FOR_HIM.search(text) or FOR_HIM_TOO.search(text)
    if m:
        why.append("its last message names something for the owner (%r)" % m.group(0))
    m = NOT_LIVE.search(text)
    if m:
        why.append("its last message says the change is not live yet (%r)" % m.group(0))
    state, left = f.get("item_state"), bool(LEFT_OPEN.search(text) or f.get("left_open_note"))
    quiet = None
    if _success(status):
        if state is None:
            why.append("its item's state could not be read")
        elif state in DONE_STATES:
            closer = f.get("closer")
            if closer and closer != f.get("unit"):
                why.append("its item was closed by %s, not by this run" % closer)
            elif not closer:
                why.append("its item is %s and the closer could not be read" % state)
            else:
                quiet = "it ended success and closed its own item"
        elif left:
            quiet = "work left: left_open_continue carries it on"
        else:
            why.append("its item is still %s with no LEFT OPEN note" % state)
    if why:
        return READ, why
    return QUIET, [quiet or "it ended well"]


def facts_of_finish(rec, st, got, owed, refused, left, restart, report, left_open):
    """-> the facts of a detached run's finish, from detached_helper.finish's own values (`left_open`: a LEFT OPEN note
    of this run on its item, detached_helper.left_open_noted). Pure."""
    got = got if isinstance(got, dict) else None
    return {"kind": "detached", "unit": rec.get("unit"), "item": rec.get("item"), "status": st,
            "item_state": got.get("state") if got else None, "closer": ((got or {}).get("rest") or {}).get("unit"),
            "left_open_note": bool(left_open), "owed": owed, "refusals": list(refused or []), "remainder": left,
            "restart": restart, "report": report}


def note_end(facts, delivered, now=None, file=None):
    """Append the row of one end. Never raises: a row that cannot be written is lost and the end goes on.
    -> the row, or None when it could not be written."""
    try:
        klass, reasons = classify(facts)
        row = {"at": dt.datetime.fromtimestamp(time.time() if now is None else now, UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
               "kind": facts.get("kind") or "detached", "unit": facts.get("unit"), "item": facts.get("item"),
               "class": klass, "reasons": reasons, "delivered": bool(delivered), "rule": RULE}
        p = file or path()
        if file is None and not os.environ.get("RM_RUN_END_CLASS_FILE"):
            import conductor_log_guard as G     # a test process never writes the real file (the log's own guard)
            if G.under_test():
                return None
        shared_append.append(p, json.dumps(row, ensure_ascii=False) + "\n")
        return row
    except Exception:  # noqa: BLE001 - classing changes no delivery
        return None


def _bound(s, end=False):
    if s is None:
        return None
    if re.fullmatch(r"\d{4}-\d\d-\d\d", s):
        d = dt.datetime.strptime(s, "%Y-%m-%d").replace(tzinfo=PST)
        return (d + dt.timedelta(days=1) if end else d).astimezone(UTC)
    t = dt.datetime.fromisoformat(s.replace("Z", "+00:00"))
    return (t if t.tzinfo else t.replace(tzinfo=UTC)).astimezone(UTC)


def report(p, since=None, until=None):
    """-> (exit, lines). 3 with one line when the file is absent (UNMEASURED)."""
    if not os.path.exists(p):
        return 3, ["UNMEASURED: no run-end class file at %s (no end has been classed there yet)" % p]
    rows, bad = [], 0
    with open(p, encoding="utf-8", errors="replace") as f:
        for line in f:
            if not line.strip():
                continue
            try:
                r = json.loads(line)
                t = dt.datetime.strptime(r["at"], "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=UTC)
            except (ValueError, KeyError, TypeError):
                bad += 1
                continue
            if (since is None or t >= since) and (until is None or t < until):
                rows.append(r)
    c = collections.Counter((r.get("class"), bool(r.get("delivered"))) for r in rows)
    out = ["%d run ends classed in the range (%d unreadable line(s) in %s)" % (len(rows), bad, p)]
    for (k, d), n in sorted(c.items(), key=lambda kv: (str(kv[0][0]), kv[0][1])):
        out.append("  %4d %s, %s" % (n, k, "delivered" if d else "not delivered"))
    hid = [r for r in rows if r.get("class") == READ and not r.get("delivered")]
    extra = [r for r in rows if r.get("class") == QUIET and r.get("delivered")]
    out.append("read and NOT delivered (today's rule hid an end that needs reading): %d" % len(hid))
    out += ["  %s %s %s: %s" % (r["at"], r.get("unit"), r.get("item"), "; ".join(r.get("reasons") or [])) for r in hid]
    out.append("quiet and delivered (the window read an end that it need not): %d" % len(extra))
    out += ["  %s %s %s: %s" % (r["at"], r.get("unit"), r.get("item"), "; ".join(r.get("reasons") or [])) for r in extra]
    return 0, out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("report")
    r.add_argument("--since")
    r.add_argument("--until")
    r.add_argument("--file")
    a = ap.parse_args(argv)
    code, lines = report(a.file or path(), _bound(a.since), _bound(a.until, end=True))
    print("\n".join(lines))
    return code


if __name__ == "__main__":
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    sys.exit(main())
