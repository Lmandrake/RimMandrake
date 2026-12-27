#!/usr/bin/env python3
"""handoff_record.py - the hand-off record: one small fixed form for each program's result, one journal, one router.

    python3 src/RimMandrake/rimflow/handoff_record.py write --writer W --kind K --outcome O [--reason R] [--ticket ID |
            --about A] [--next-act TEXT] [--evidence P] [--text TEXT] [--ticket-state S]
    python3 src/RimMandrake/rimflow/handoff_record.py route --json '<record>'      route one record, write nothing
    python3 src/RimMandrake/rimflow/handoff_record.py inbox <program> [--json]     the unsettled records to <program>
    python3 src/RimMandrake/rimflow/handoff_record.py settle <key> --by <program> --act "<what it did>"
    python3 src/RimMandrake/rimflow/handoff_record.py census [--days N] [--check] [--retired]
    python3 src/RimMandrake/rimflow/handoff_record.py assess [--apply] [--json]   each writer: switch, hold or wait
    python3 src/RimMandrake/rimflow/handoff_record.py assess --writer <writer> --check   0: not held (a repair's check)
    python3 src/RimMandrake/rimflow/handoff_record.py writer <writer> shadow|live --why "<why>"   switch one writer
    python3 src/RimMandrake/rimflow/handoff_record.py replay [--check] [--json]

Design: design/specs/2026-12-06-pipeline-integration/design.md (the form §3, the router §4, the journal and its keys
§4.1). Promises and their tests: boundary.md beside it; selftest_handoff_record.py. Item
RIMMANDRAKE_BUILD_HANDOFF_FORM_ONE_WRITER_ONE_TABLE.

The module is named handoff_record, not handoff: src/RimMandrake/Utils/handoff.py is the session handoff tool, and
rimflow programs put Utils on sys.path, so a rimflow/handoff.py would shadow it (or be shadowed by it) at `import handoff`.

The journal is append-only JSON lines, one event per line: `record` (a new record, its fields whole), `repeat` (the
same unsettled case written again) and `settle` (the receiver acted, or nothing more is needed). The state of a record
is the replay of its events. Every write and settle holds an exclusive lock on `<journal>.lock`, so the read that finds
an unsettled twin and the append that follows are one step.

Exit codes of the command line: 0 done (or, for --check, the check holds); 1 the check does not hold; 2 refused (the
line names the field and its repair); 3 could not look (the journal, the ledger or the Conductor log could not be read).
"""
import argparse
import contextlib
import datetime as dt
import fcntl
import hashlib
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
ROUTES = os.path.join(HERE, "handoff_routes.json")
sys.path.append(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "Utils"))  # appended: shadows nothing
import shared_append  # noqa: E402  the one append that loses no record on a Windows drive
LIVE_JOURNAL = "/mnt/d/ClaudeWork/rimmandrake/dispatcher/handoffs.jsonl"
ENV_JOURNAL = "RM_HANDOFF_JOURNAL"
WRITERS_FILE = "handoff_writers.json"      # beside the journal: each writer's switch since the table's start state
ENV_WRITERS = "RM_HANDOFF_WRITERS"
ASSESS_READING = "handoff_assess_reading.json"   # beside the journal: the daily assessment's last reading
ASSESS_WRITER = "handoff_assess"            # the writer of the switch, hold and back-to-shadow records
REFUSED_ACT = "refused:"                   # a receiver that cannot act on a record settles it with an act that starts so
KEEPS_OLD_LINE = ("Conductor", "owner")     # a live writer still writes its old line for a record to these (§7 step 3)

CLOSED = ("done", "dropped", "superseded")
OUTCOMES = ("done", "refused", "failed", "alarm", "info")
NEEDS_REASON = ("refused", "failed")          # these outcomes name why the writer could not finish
ABOUT_KINDS = ("incident", "run", "clone", "seat", "mod", "branch", "role")
FIELDS = ("writer", "ticket", "kind", "to", "next_act", "outcome", "reason", "about", "ticket_state", "try", "repeats",
          "at", "evidence", "text")
SPECIAL_RECEIVERS = ("Conductor", "owner", "nobody")
RESOURCE_ABOUT = ("clone", "branch", "role") # a subject that outlives its ticket: a closed ticket does not silence it
WRITER_ITSELF = "writer"                      # a route row whose receiver is the record's own writer
CLONE_KEEP_KIND = "clone kept, not returned"


class Refused(ValueError):
    """A record that cannot be repaired: the message names the field and what it takes."""


class CouldNotLook(OSError):
    """A source (the journal, the routes table, the ledger, the Conductor log) could not be read."""


class TestWroteLiveJournal(OSError):
    """A test process tried to write the real journal."""


# ---- time ------------------------------------------------------------------------------------------------------------

def utcnow():
    return dt.datetime.now(dt.timezone.utc)


def iso(t):
    return t.astimezone(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def parse_iso(s):
    try:
        t = dt.datetime.fromisoformat(str(s).replace("Z", "+00:00"))
    except (TypeError, ValueError):
        return None
    return t if t.tzinfo else t.replace(tzinfo=dt.timezone.utc)


# ---- the table -------------------------------------------------------------------------------------------------------

def load_routes(path=None):
    try:
        with open(path or ROUTES, encoding="utf-8") as f:
            t = json.load(f)
    except (OSError, ValueError) as e:
        raise CouldNotLook("the routes table %s could not be read: %s" % (path or ROUTES, e))
    for k in ("reasons", "kinds", "writers", "receivers", "rows", "inbox_limit_h"):
        if k not in t:
            raise CouldNotLook("the routes table %s has no %r" % (path or ROUTES, k))
    return t


def match(row, rec):
    """True when every condition of the row's `match` holds for the record. An absent condition matches anything."""
    m = row.get("match", {})
    for f in ("outcome", "reason", "kind", "writer"):
        if f in m and rec.get(f) not in m[f]:
            return False
    t = int(rec.get("try") or 1)
    if "try_min" in m and t < m["try_min"]:
        return False
    if "try_max" in m and t > m["try_max"]:
        return False
    if "ticket" in m:
        has = rec.get("ticket") not in (None, "", "none")
        if m["ticket"] == "none" and has:
            return False
        if m["ticket"] == "any" and not has:
            return False
        if m["ticket"] == "open" and not (has and rec.get("ticket_state") == "open"):
            return False
    return True


def row_of(table, row_id):
    return next((r for r in table["rows"] if r["id"] == row_id), None)


def closed_ticket(rec):
    return (rec.get("ticket_state") in CLOSED
            and str(rec.get("about") or "").split(":", 1)[0] not in RESOURCE_ABOUT)


def route(rec, table=None):
    """-> (to, act, row id) for a record. The record is not changed and nothing is written.

    Before the table: a record about a closed ticket goes to `nobody` (row id `closed-ticket`), unless its subject is a
    resource that outlives the ticket (`about` clone:, branch: or role:, RESOURCE_ABOUT). Then the first row of the table that
    matches gives the receiver and the start of the next act. A record that matches no row goes to the Conductor as a
    gap in the table (row id `gap`)."""
    table = table or load_routes()
    if closed_ticket(rec):
        return "nobody", "none: the ticket is %s" % rec["ticket_state"], "closed-ticket"
    for row in table["rows"]:
        if match(row, rec):
            to = rec.get("writer") if row["to"] == WRITER_ITSELF else row["to"]
            return to, row["act"], row["id"]
    return "Conductor", "a gap in the router table: add a row for kind %r, reason %r" % (rec.get("kind"),
                                                                                      rec.get("reason")), "gap"


# ---- the form: repair what a program can repair, refuse the rest by name -----------------------------------------------

def ledger_state(iid):
    """-> `open`, `done`, `dropped`, `superseded` or None (no such item) from the ledger of this checkout (or
    RIMFLOW_LEDGER). Raises CouldNotLook when the ledger cannot be read."""
    sys.path.insert(0, HERE)
    try:
        import model as LM
        if os.environ.get("RIMFLOW_LEDGER"):
            LM.EVENTS = os.environ["RIMFLOW_LEDGER"]
        it = LM.replay(LM.read()).items.get(iid)
    except Exception as e:                       # noqa: BLE001  any failure to read is a could-not-look, never "open"
        raise CouldNotLook("the ledger could not be read for %s: %s" % (iid, e))
    if it is None:
        return None
    return it.state if it.state in CLOSED else "open"


def normalise(raw, table, now=None, state_of=ledger_state):
    """-> (record, notes). Repairs a fault of form where a program can (each repair is one note); raises Refused, naming
    the field and what it takes, where it cannot. The router's own fields (`to`, `try`, `repeats`) are never taken from
    the writer."""
    rec = {k: raw.get(k) for k in FIELDS}
    notes = []
    for k in ("writer", "kind", "outcome"):
        if not str(rec.get(k) or "").strip():
            raise Refused("%s is missing: give --%s (%s)" % (k, k.replace("_", "-"), {
                "writer": "the program's file name without .py, from the writer list of handoff_routes.json",
                "kind": "one name from the kind list of handoff_routes.json; a new kind comes with its router row",
                "outcome": "one of " + ", ".join(OUTCOMES)}[k]))
    if rec["writer"] not in table["writers"]:
        raise Refused("writer %r is not in the writer list of handoff_routes.json: add it there with its first router "
                      "row" % rec["writer"])
    if rec["kind"] not in table["kinds"]:
        raise Refused("kind %r is not in the kind list of handoff_routes.json: add it there with its router row"
                      % rec["kind"])
    if rec["outcome"] not in OUTCOMES:
        raise Refused("outcome %r is not one of %s" % (rec["outcome"], ", ".join(OUTCOMES)))
    reason = str(rec.get("reason") or "").strip()
    if not reason or reason == "-":
        if rec["outcome"] in NEEDS_REASON:
            raise Refused("reason is missing: a %s record names why the writer could not finish: one of %s"
                          % (rec["outcome"], ", ".join(sorted(table["reasons"]))))
        reason = "-"
    elif reason not in table["reasons"]:
        raise Refused("reason %r is not in the reason list: one of %s" % (reason, ", ".join(sorted(table["reasons"]))))
    rec["reason"] = reason
    ticket = str(rec.get("ticket") or "").strip() or "none"
    rec["ticket"] = ticket
    about = str(rec.get("about") or "").strip()
    if ticket == "none":
        if not about:
            raise Refused("ticket and about are both missing: give --ticket <ID>, or --about <%s>:<value>"
                          % "|".join(ABOUT_KINDS))
        rec["ticket_state"] = "none"
    else:
        if rec.get("ticket_state") not in ("open",) + CLOSED:
            st = state_of(ticket)
            if st is None:
                raise Refused("ticket %s is not in the ledger: give the item's ID, or --ticket none with --about" % ticket)
            notes.append("ticket_state read from the ledger: %s" % st)
            rec["ticket_state"] = st
    if about and about.split(":", 1)[0] not in ABOUT_KINDS:
        raise Refused("about %r: the form is <%s>:<value>" % (about, "|".join(ABOUT_KINDS)))
    rec["about"] = about or None
    if not parse_iso(rec.get("at")):
        if rec.get("at"):
            notes.append("at %r was not an ISO time: replaced by the time of writing" % rec["at"])
        rec["at"] = iso(now or utcnow())
    rec["next_act"] = str(rec.get("next_act") or "").strip() or None
    rec["evidence"] = str(rec.get("evidence") or "").strip() or None
    for k in ("to", "try", "repeats"):
        if raw.get(k) not in (None, ""):
            notes.append("%s given by the writer was ignored: the router fills it" % k)
    rec["to"], rec["try"], rec["repeats"] = None, None, 0
    return rec, notes


def subject(rec):
    """The subject of a record: its ticket and its about together (two clones of one ticket are two subjects)."""
    return "%s/%s" % (rec.get("ticket") or "none", rec.get("about") or "-")


def case_of(rec):
    """The case: what one record stands for while it is unsettled. One case, one record (design.md §4)."""
    return "%s|%s|%s" % (subject(rec), rec["kind"], rec["reason"])


def _clone_return_failure(rec):
    return (rec["writer"] == "detached_helper" and rec["kind"] == CLONE_KEEP_KIND and rec["reason"] == "clone-kept"
            and (rec["about"] or "").startswith("clone:"))


def attempt_of(rec):
    """The attempt a record reports: its run when the evidence names one (`run:<unit>`), else the record itself. Two
    reports of one run are one attempt (design.md §4, `try`)."""
    ev = str(rec.get("evidence") or "")
    return ev if ev.startswith("run:") else None


def try_of(rec, recs):
    """-> `try` for a new record: 1 + the distinct attempts among the earlier records of the same subject and reason in
    this work episode. An episode starts after the subject's last record that was written on a closed ticket or with
    outcome done. A record whose run is already counted takes that attempt's try."""
    sub, reason = subject(rec), rec["reason"]
    mine = sorted((r for r in recs.values() if subject(r) == sub), key=lambda r: (r.get("at") or "", r.get("seq") or 0))
    start = 0
    for n, r in enumerate(mine):
        if r.get("ticket_state") in CLOSED or r.get("outcome") == "done":
            start = n + 1
    seen = {}
    for r in mine[start:]:
        if r["reason"] != reason:
            continue
        a = attempt_of(r) or r["key"]
        seen.setdefault(a, r.get("try") or len(seen) + 1)
    a = attempt_of(rec)
    if a and a in seen:
        return seen[a]
    return len(seen) + 1


def key_of(rec, seq):
    """A record's key: unique in the journal (its case, its try and its place in the journal), returned by write and
    inbox; settle takes it, never a case."""
    return hashlib.sha1(("%s#%d#%d" % (case_of(rec), rec["try"], seq)).encode("utf-8")).hexdigest()[:12]


# ---- the journal -----------------------------------------------------------------------------------------------------

def journal_path(path=None):
    return path or os.environ.get(ENV_JOURNAL) or LIVE_JOURNAL


def _guard(path):
    sys.path.insert(0, HERE)
    from test_process import under_test
    if under_test() and os.path.realpath(path) == os.path.realpath(LIVE_JOURNAL):
        raise TestWroteLiveJournal("a test process may not write the real hand-off journal: set %s to a temp path: %s"
                                   % (ENV_JOURNAL, path))


@contextlib.contextmanager
def _locked(path):
    os.makedirs(os.path.dirname(os.path.abspath(path)) or ".", exist_ok=True)
    with open(path + ".lock", "a") as lk:
        fcntl.flock(lk, fcntl.LOCK_EX)
        try:
            yield
        finally:
            fcntl.flock(lk, fcntl.LOCK_UN)


def read_events(path=None):
    """-> list of events. An absent journal is an empty one (no record was ever written). A line that does not parse
    raises CouldNotLook: a reader never skips a record. Inside a tick scope (tick_scope.py) the journal is parsed once
    while its size and time stay the same (the ticket lane read it 5 times a tick, 2026-12-11); the list is shared, and
    a reader does not change it."""
    p = journal_path(path)
    import tick_scope as TS
    return TS.kept(("handoffs", os.path.abspath(p)), [p], lambda: _read_events(p))


def _read_events(p):
    if not os.path.exists(p):
        return []
    out = []
    try:
        with open(p, encoding="utf-8") as f:
            for n, line in enumerate(f, 1):
                if not line.strip():
                    continue
                try:
                    out.append(json.loads(line))
                except ValueError:
                    raise CouldNotLook("the journal %s line %d does not parse" % (p, n))
    except OSError as e:
        raise CouldNotLook("the journal %s could not be read: %s" % (p, e))
    return out


def _apply_repeat(r, ev):
    r["repeats"] += 1
    r["last_at"] = ev.get("at")
    for f in ("evidence", "ticket_state", "to", "route_row", "try"):
        if ev.get(f):
            r[f] = ev[f]
    if ev.get("act"):
        r["next_act"] = ev["act"]
    if ev.get("text"):
        r["texts"].append(ev["text"])


def closes_ticket(rec):
    return rec["writer"] == "rimflow_close" and rec["kind"] == "ticket closed" and rec["outcome"] == "done"


def state(events):
    """Replay the journal -> {key: record}. A record carries `repeats`, `settled` (None or {by, act, at})."""
    recs = {}
    answered_by_close = {}
    for ev in events:
        k = ev.get("key")
        if ev.get("ev") == "record":
            r = {f: ev.get(f) for f in FIELDS}
            r.update(key=k, settled=None, repeats=0, route_row=ev.get("route_row"), seq=len(recs) + 1,
                     texts=[ev["text"]] if ev.get("text") else [])
            recs[k] = r
            if closes_ticket(r):
                for pending in answered_by_close.pop(r["ticket"], []):
                    if not pending["settled"]:
                        pending["settled"] = {"by": "rimflow_close", "act": "ticket closed", "at": r["at"]}
            elif r["to"] == "list_dispatch" and (
                    (r["writer"] == "rimflow_close" and r["outcome"] == "refused")
                    or (r["writer"] == "rimflow_file" and r["reason"] == "no-check")):
                answered_by_close.setdefault(r["ticket"], []).append(r)
        elif ev.get("ev") == "repeat" and k in recs:
            _apply_repeat(recs[k], ev)
        elif ev.get("ev") == "settle" and k in recs and not recs[k]["settled"]:
            recs[k]["settled"] = {"by": ev.get("by"), "act": ev.get("act"), "at": ev.get("at")}
    return recs


def _append(path, ev):
    shared_append.append(path, json.dumps(ev, sort_keys=True, ensure_ascii=False) + "\n", sync=True)


def write(raw, path=None, table=None, now=None, state_of=ledger_state, conductor_log=None, *, once_per_run=False):
    """Write one hand-off record. -> (record, what) where what is `new` or `repeat`.

    The router fills `to`, `try` and `repeats`. A record whose case (subject, kind, reason) has an unsettled record
    already adds one to that record's `repeats`, and its newest evidence and next act replace the old ones; no new
    record is written (one record for each case). A new record to the Conductor from a live writer that wrote no old
    line is also written to the Conductor log while the Conductor does not read the journal (the bridge).
    A writer retrying delivery can opt to keep the first record of the same case, writer and run."""
    table = table or load_routes()
    rec, notes = normalise(raw, table, now=now, state_of=state_of)
    p = journal_path(path)
    _guard(p)
    with _locked(p):
        recs = state(read_events(p))
        case = case_of(rec)
        if once_per_run and attempt_of(rec):
            for r in recs.values():
                if (r["writer"] == rec["writer"] and case_of(r) == case and attempt_of(r) == attempt_of(rec)):
                    return r, "already"
        # Every successful close ends an episode, including another close after a regression reopened the item.
        for r in (() if closes_ticket(rec) else recs.values()):
            if not r["settled"] and case_of(r) == case:
                row = row_of(table, r.get("route_row") or "")
                act = row["act"] if row else None
                ev = {"ev": "repeat", "key": r["key"], "at": rec["at"], "evidence": rec["evidence"],
                      "ticket_state": rec["ticket_state"], "text": rec.get("text")}
                if _clone_return_failure(rec):
                    ev["try"] = r["try"] + 1
                    to, act, row_id = route({**rec, "try": ev["try"]}, table)
                    ev.update(to=to, route_row=row_id, act=act)
                elif closed_ticket(rec) or r.get("route_row") == "closed-ticket":
                    to, act, row_id = route(dict(r, ticket_state=rec["ticket_state"]), table)
                    ev.update(to=to, route_row=row_id, act=act)
                if rec["next_act"]:
                    ev["act"] = "%s: %s" % (act, rec["next_act"]) if act else rec["next_act"]
                _append(p, ev)
                _apply_repeat(r, ev)
                return r, "repeat"
        rec["try"] = 1 if _clone_return_failure(rec) else try_of(rec, recs)
        to, act, row = route(rec, table)
        rec["to"] = to
        rec["next_act"] = act if not rec["next_act"] else "%s: %s" % (act, rec["next_act"])
        rec["key"] = key_of(rec, len(recs) + 1)
        ev = dict(rec, ev="record", route_row=row, notes=(notes + _language_notes(rec)) or None)
        _append(p, ev)
        rec.update(settled=None, route_row=row, seq=len(recs) + 1)
    if (to == "Conductor" and not rec.get("text") and live(table, rec["writer"], journal=path)
            and not table.get("conductor_reads_journal")):
        bridge_line(rec, conductor_log)
    return rec, "new"


def shadow_write(raw, now=None, path=None, table=None, state_of=ledger_state, *, once_per_run=False):
    """Best-effort shadow write beside an old Conductor log line (design.md §7 step 1).
    Normalises epoch or ISO `now`, falls back to `about` when a ticket id is absent from the ledger, skips silently
    under a test process pointing at the real journal, and logs other errors to stderr without raising."""
    rec = dict(raw)
    if isinstance(now, (int, float)) and not isinstance(now, bool):
        now = dt.datetime.fromtimestamp(now, dt.timezone.utc)
    elif isinstance(now, str):
        now = parse_iso(now)
    ticket = str(rec.get("ticket") or "").strip()
    if ticket and ticket != "none" and rec.get("ticket_state") not in ("open",) + CLOSED:
        try:
            st = state_of(ticket)
        except CouldNotLook:
            st = None
        if st is None:
            rec["ticket"] = "none"
            rec["ticket_state"] = "none"
            if not str(rec.get("about") or "").strip():
                rec["about"] = "run:%s" % (rec.get("writer") or "unknown")
        else:
            rec["ticket_state"] = st
    try:
        return write(rec, path=path, table=table, now=now, state_of=state_of, once_per_run=once_per_run)
    except TestWroteLiveJournal:
        return None, "test-skip"
    except (OSError, Refused) as e:
        print("handoff_record shadow_write (%s): %s" % (rec.get("writer") or "?", e), file=sys.stderr)
        return None, "error"


# ---- the writer list: each writer's state is data (design.md §7, Design Version 0.1.1) ----------------------------------

def writers_path(path=None, journal=None):
    """The writer state file: `path`, else RM_HANDOFF_WRITERS, else beside the journal (a test's temporary journal gets
    its own)."""
    return path or os.environ.get(ENV_WRITERS) or os.path.join(
        os.path.dirname(os.path.abspath(journal_path(journal))), WRITERS_FILE)


def read_writer_states(path=None, journal=None):
    """-> {"writers": {writer: {state, since, why, by}}, "last": {writer: the faults its last hold named}}.
    An absent file: no switch yet (each writer has the table's start state). A test process that would read the live
    file reads an empty one. Raises CouldNotLook when the file does not parse."""
    p = writers_path(path, journal)
    sys.path.insert(0, HERE)
    from test_process import under_test
    if (not os.path.exists(p) or (under_test() and os.path.realpath(p) == os.path.realpath(
            os.path.join(os.path.dirname(LIVE_JOURNAL), WRITERS_FILE)))):
        return {"writers": {}, "last": {}}
    try:
        with open(p, encoding="utf-8") as f:
            d = json.load(f)
    except (OSError, ValueError) as e:
        raise CouldNotLook("the writer state file %s could not be read: %s" % (p, e))
    d.setdefault("writers", {})
    d.setdefault("last", {})
    return d


def _states_or_table(journal=None):
    try:
        return read_writer_states(journal=journal)
    except CouldNotLook as e:          # a torn state file: every writer keeps the table's start state (old lines stay)
        print("handoff_record: %s; the table's start states stand" % e, file=sys.stderr)
        return {"writers": {}, "last": {}}


def writer_state(table, writer, states=None, journal=None):
    """-> (state, since): the writer's state (`shadow` or `live`) and the time it began. The state file's entry (a switch
    made since) wins over the table's start state and its `writers_since`."""
    states = _states_or_table(journal) if states is None else states
    e = (states.get("writers") or {}).get(writer)
    if isinstance(e, dict) and e.get("state") in ("shadow", "live"):
        return e["state"], parse_iso(e.get("since"))
    return table["writers"].get(writer), parse_iso((table.get("writers_since") or {}).get(writer))


def live(table, writer, states=None, journal=None):
    return writer_state(table, writer, states, journal)[0] == "live"


def old_line_owed(rec, table=None, journal=None):
    """True when the writer still writes its old Conductor log line beside this record (design.md §7 step 3): the record
    could not be written (None), its writer is not live, or it goes to the Conductor or the user, whose readers move to
    the journal only with ticket 10. Each §7 writer writes its record first and its old line only when this is True, so
    a switch of the writer list switches the writer: no code commit."""
    if not rec:
        return True
    try:
        table = table or load_routes()
    except CouldNotLook:
        return True
    if not live(table, rec.get("writer"), journal=journal):
        return True
    return rec.get("to") in KEEPS_OLD_LINE


def _write_states(p, d):
    os.makedirs(os.path.dirname(os.path.abspath(p)) or ".", exist_ok=True)
    tmp = p + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(d, f, indent=1, sort_keys=True)
        f.write("\n")
    os.replace(tmp, p)


SWITCH_KIND = {"live": "writer switched to live", "shadow": "writer back to shadow"}


def set_writer(writer, to_state, why, by, now=None, table=None, path=None, journal=None):
    """Switch one writer to `live` or back to `shadow` (its count starts again at `now`). -> (changed, record).
    Writes the state file and one hand-off record (the switch's own record, writer handoff_assess). Raises Refused for
    an unknown writer or state, or no why."""
    table = table or load_routes()
    now = now or utcnow()
    if writer not in table["writers"] or writer == ASSESS_WRITER:
        raise Refused("writer %r is not a writer of the writer list of handoff_routes.json" % writer)
    if to_state not in ("shadow", "live"):
        raise Refused("state %r: give shadow or live" % to_state)
    if not str(why or "").strip():
        raise Refused("why is missing: say why the writer switches (--why)")
    p = writers_path(path, journal)
    _guard(journal_path(journal))
    with _locked(p):
        d = read_writer_states(path=p)
        cur, _ = writer_state(table, writer, d)
        d["writers"][writer] = {"state": to_state, "since": iso(now), "why": why, "by": by}
        d.setdefault("log", []).append({"at": iso(now), "writer": writer, "from": cur, "to": to_state, "why": why,
                                        "by": by})
        d["last"].pop(writer, None)
        _write_states(p, d)
    back = to_state == "shadow"
    # no `text`: handoff_assess writes no old line, so a record to the Conductor reaches it by the bridge (§7)
    rec, _ = write({"writer": ASSESS_WRITER, "ticket": "none", "about": "run:%s/%s" % (ASSESS_WRITER, writer),
                    "kind": SWITCH_KIND[to_state], "outcome": "failed" if back else "info",
                    "reason": "fix-unknown" if back else "-", "evidence": _clip("%s: %s" % (by, why), 300),
                    "next_act": ("the writer's fault: %s" % _clip(why, 600)) if back else None},
                   path=journal, table=table, now=now)
    return cur != to_state, rec


HOLD_KIND = "writer held in shadow"                       # the repair ticket could not be filed: to the Conductor
HOLD_FILED_KIND = "writer held in shadow, repair filed"     # the repair ticket carries the work: the record to nobody
REPAIR_STEM = "RIMMANDRAKE_REPAIR_HANDOFF_WRITER_HELD_%s"   # one repair ticket per writer; _2, _3 after a close
REPAIR_CLOSED = ("done", "dropped", "superseded")


def _rimflow(*args):
    """One rimflow call from a program (RM_FILING_PROGRAM: filing_gate lets a program file). -> (ok, output)."""
    import subprocess
    env = dict(os.environ, RM_FILING_PROGRAM="handoff_record.assess")
    for k in ("CLAUDE_SESSION_ID", "CLAUDE_CODE_SESSION_ID"):     # never a window's session
        env.pop(k, None)
    try:
        r = subprocess.run([sys.executable, os.path.join(HERE, "cli.py")] + list(args), cwd=REPO, env=env,
                           capture_output=True, text=True, errors="replace", stdin=subprocess.DEVNULL,
                           timeout=21600)  # budget: class=publish (a rimflow write with --publish waits for the push lock)
    except (OSError, subprocess.TimeoutExpired) as e:
        return False, "%s: %s" % (type(e).__name__, e)
    return r.returncode == 0, ((r.stdout or "") + (r.stderr or "")).strip()


def file_repair(writer, why, rf=None):
    """Start the repair of a held writer (design.md §7 rule 4): one Workshop ticket per writer, filed with the check
    `assess --writer <writer> --check`, so the list lane works it and list_effect closes it once the writer is no longer
    held. An open ticket of the writer gets a note instead; after a close, the next fault files <stem>_2, _3, ...
    -> (item or None, what): what is `filed`, `noted`, or `could not file: <cause>`."""
    if rf is None:
        from test_process import under_test
        if under_test() and not os.environ.get("RIMFLOW_LEDGER"):
            return None, "could not file: a test files no ticket on the real ledger"
        rf = _rimflow
    base = REPAIR_STEM % re.sub(r"[^A-Z0-9]+", "_", writer.upper()).strip("_")
    n = 1
    while True:
        iid = base if n == 1 else "%s_%d" % (base, n)
        ok, out = rf("show", iid)
        if not ok and "never been filed" in out:
            ok, out = rf("file", iid, "--for", "BENCH", "--kind", "bug", "--needs", "offline", "--seat", "BENCH",
                         "--title", _clip("Hand-off writer %s is held in shadow: %s" % (writer, why), 300),
                         "--effect", "cmd:python3 src/RimMandrake/rimflow/handoff_record.py assess --writer %s --check"
                         % writer,
                         "--independent", "one writer's own fault; no other ticket orders it",
                         "--why", "the daily hand-off writer assessment (no AI) held %s: %s. Repair the fault (its "
                         "shadow call, its kind rules or a router row), then `handoff_record.py writer %s shadow --why "
                         "\"repaired at <sha>\"` starts its count again" % (writer, _clip(why, 600), writer),
                         "--publish")
            return (iid, "filed") if ok else (None, "could not file: %s" % _clip(out, 300))
        if not ok:
            return None, "could not file: show %s: %s" % (iid, _clip(out, 300))
        words = out.split()
        if len(words) > 1 and words[1] in REPAIR_CLOSED:
            n += 1
            continue
        ok, out = rf("note", iid, "--seat", "BENCH", "--text", _clip("held again: %s" % why, 900),
                     "--why", "the daily hand-off writer assessment (no AI)", "--publish")
        return (iid, "noted") if ok else (iid, "could not note: %s" % _clip(out, 300))


def bridge_line(rec, path=None):
    """Write a record to the Conductor as one line of the Conductor log (until ticket 10 moves its readers)."""
    sys.path.insert(0, HERE)
    import conductor_log_guard
    path = path or os.environ.get("RM_CONDUCTOR_LOG") or conductor_log_guard.LIVE
    conductor_log_guard.refuse_if_test(path)
    conductor_log_guard.append(path, "\n%s — NEEDS CONDUCTOR (handoff %s): %s %s: %s | %s | evidence %s\n" % (
        rec["at"], rec["writer"], rec["ticket"] if rec["ticket"] != "none" else rec.get("about"), rec["kind"],
        rec["reason"], rec.get("next_act"), rec.get("evidence") or "-"))
    return path


def settle(key, by, act, path=None, now=None):
    """Mark a record settled. -> (record, what): `settled`, or `already` when it was settled before (nothing is written).
    Raises Refused for a key that is not in the journal, or when `by` is not the record's receiver (a program settles
    only its own inbox; the Conductor may settle any record)."""
    if not str(act or "").strip():
        raise Refused("act is missing: say what the receiver did (--act)")
    p = journal_path(path)
    _guard(p)
    with _locked(p):
        recs = state(read_events(p))
        r = recs.get(key)
        if r is None:
            raise Refused("no record has key %s in %s" % (key, p))
        if r["settled"]:
            return r, "already"
        if by not in (r["to"], "Conductor"):
            raise Refused("record %s is in the inbox of %s, not %s: only its receiver (or the Conductor) settles it"
                          % (key, r["to"], by))
        _settle(p, r, by, act, now)
        return r, "settled"


def _settle(path, record, by, act, now):
    receipt = {"by": by, "act": act, "at": iso(now or utcnow())}
    _append(path, dict(receipt, ev="settle", key=record["key"]))
    record["settled"] = receipt


def settle_returned_clone(clone, now=None):
    """The return step resolved this clone's failure, including after escalation to Operations."""
    path = journal_path()
    if not os.path.exists(path):
        return
    _guard(path)
    with _locked(path):
        for record in state(read_events(path)).values():
            if not record["settled"] and record["about"] == "clone:" + clone and _clone_return_failure(record):
                _settle(path, record, "detached_helper", "returned the clone", now)


def limit_of(table, r):
    """-> the inbox limit in hours for a record, or None when its row sets no limit (its act is a wait)."""
    row = row_of(table, r.get("route_row") or "")
    if row is not None and "limit_h" in row:
        return row["limit_h"]
    lim = table["inbox_limit_h"]
    return lim.get(r["to"], lim["default"]) if isinstance(lim, dict) else lim


def overdue(r, now, limit):
    t = parse_iso(r.get("at"))
    return bool(limit is not None and t and (now - t).total_seconds() / 3600.0 > limit)


def inbox(program, path=None, now=None, table=None):
    """-> the unsettled records whose receiver is `program`, oldest first. Only records of live writers are delivered:
    a shadow writer's records are journal-only (design.md §7). A record past its inbox limit stays in its own inbox
    (marked `overdue`), and the Conductor's inbox holds one entry for each receiver that has such records
    ("the receiver did not act"), never one for each record."""
    table = table or load_routes()
    now = now or utcnow()
    recs = sorted(state(read_events(path)).values(), key=lambda r: (r.get("at") or "", r.get("seq") or 0))
    out, late = [], {}
    states = _states_or_table(path)
    for r in recs:
        if r["settled"] or r["to"] == "nobody":
            continue
        if not live(table, r.get("writer"), states):
            continue                  # a shadow writer's record: its old line told the Conductor
        switched = (states["writers"].get(r.get("writer")) or {}).get("since")
        if switched and (parse_iso(r.get("at")) or now) < parse_iso(switched):
            continue                  # written while its writer was still shadow: its old line told the Conductor
        lt = r["to"] not in SPECIAL_RECEIVERS and overdue(r, now, limit_of(table, r))
        if r["to"] == program:
            out.append(dict(r, overdue=lt))
        if lt:
            g = late.setdefault(r["to"], {"count": 0, "oldest_at": r["at"], "keys": []})
            g["count"] += 1
            g["keys"].append(r["key"])
    if program == "Conductor":
        for rcv, g in sorted(late.items()):
            out.append({"key": "receiver-late:%s" % rcv, "to": "Conductor", "overdue": True, "receiver": rcv,
                        "count": g["count"], "oldest_at": g["oldest_at"], "keys": g["keys"],
                        "next_act": "the receiver %s did not act on %d record(s) past the inbox limit, the oldest "
                                    "written %s: repair that program" % (rcv, g["count"], g["oldest_at"])})
    return out


# ---- the old Conductor log lines: which writer wrote each (census and replay) ------------------------------------------

MEASURE = os.path.join(REPO, "design", "specs", "2026-12-06-pipeline-integration", "measure.py")


def _measure():
    """The measurement's own line rules (measure.py): the one classifier of the Conductor log's lines."""
    import importlib.util
    spec = importlib.util.spec_from_file_location("handoff_measure", MEASURE)
    m = importlib.util.module_from_spec(spec)
    sys.path.insert(0, HERE)
    try:
        spec.loader.exec_module(m)
    except OSError as e:
        raise CouldNotLook("the measurement's rules %s could not be read: %s" % (MEASURE, e))
    return m


# component (measure.py) -> writer (the program whose result the line is). A component whose lines come from more than
# one writer is split by the line's origin (the program whose output failed or asked).
WRITER_OF_COMPONENT = {
    "ticket lane (list_dispatch.py)": "list_dispatch",
    "outcome checker (list_effect.py)": "list_effect",
    "launcher (detached_helper.py)": "detached_helper",
    "run end step (run_end_class.py)": "detached_helper",
    "work bundle": "work_bundle",
    "Gemini/Codex job runner (conductor jobs)": "whole_jobs",
    "outside-review lander": "outside_review_lander",
    "Work Desktop door": "work_desktop_door",
    "publish watchdog": "publish_watchdog",
    "ops_watch (ops_watch.py)": "ops_watch",
    "account plan (account_plan.py)": "account_plan",
    "pager (pager.py)": "pager",
    "over-measure (overmeasure.py)": "overmeasure",
    "hand-written ask (no program)": "hand",
    "repairs-told (repairs_told)": "repairs_told",
    "red dispatch (red_dispatch.py)": "red_dispatch",
    "incident ladder (incident.py)": "incident",
    "left-open continuation": "left_open_continue",
    "lane look (run_alive.py)": "run_alive",
}
WRITER_OF_OPS_ORIGIN = {
    "incident ladder (incident.py)": "incident",
    "seat restart": "seat_restart",
}
NOT_WRITERS = ("Conductor window", "Conductor role (headless runs)")   # the Conductor's own acts, not results


def writer_of(row):
    """-> the writer of a classified log line (measure.classify_log row), or None for the Conductor's own lines."""
    comp = row.get("component")
    if comp in NOT_WRITERS:
        return None
    if comp == "Ops dispatcher tick (dispatcher.py)":
        return WRITER_OF_OPS_ORIGIN.get(row.get("origin"), "dispatcher")
    if comp == "Dispatch tick (maturation_dispatch.py)":
        return "maturation_rescue" if row.get("kind") == "rescue proposed" else "maturation_dispatch"
    return WRITER_OF_COMPONENT.get(comp)


def conductor_lines(since, until, M=None, tagged=False):
    """-> the classified lines of the Conductor log in [since, until) that went to the Conductor or the owner and are
    not the Conductor's own acts, each with its writer. Raises CouldNotLook when the log cannot be read.
    tagged: also a line that measure.py leaves unclassified but whose `NEEDS CONDUCTOR (<writer>)` tag names a writer of
    the table (census and assess: a new wording of a writer must not leave its line out of the count; the replay keeps
    the measurement's own lines)."""
    M = M or _measure()
    try:
        rows = M.classify_log(M.log_entries(since, until))
    except OSError as e:
        raise CouldNotLook("the Conductor log could not be read: %s" % e)
    tags = _writer_tags() if tagged else {}
    out = []
    for r in rows:
        if r["receiver"] not in ("Conductor", "owner") or r["outcome"] == "act":
            continue
        w = writer_of(r)
        if not w and tags and r.get("component") == "unclassified":
            m = re.match(r"NEEDS CONDUCTOR \(([^)]+)\)", r.get("first") or "")
            w = tags.get(m.group(1)) if m else None
        if w:
            out.append(dict(r, writer=w))
    return out


def _writer_tags():
    """-> {the tag of a NEEDS CONDUCTOR line: writer}: each writer of the table by its own name, and the Work Desktop
    door by the words its lines carry."""
    try:
        t = load_routes()
    except CouldNotLook:
        return {}
    tags = {w: w for w in t["writers"]}
    tags["work desktop door"] = "work_desktop_door"
    return tags


# ---- census: has each writer moved to the form? --------------------------------------------------------------------------

def _norm(t):
    return " ".join(str(t or "").split())


def _clip(t, n=160):
    t = _norm(t)
    return t if len(t) <= n else t[:n - 1] + "…"


def census(days=None, path=None, now=None, table=None, lines=None, states=None):
    """-> {writer: {old, records, matched, old_not_conductor, verdict, state, since, events, unmatched, gaps, refused}}.

    Each writer is counted from its own start: the time its present state began (the state file's switch, else the
    table's `writers_since`), never a fixed window; `days` only cuts the count shorter. Lines that the writer wrote before
    that start are not evidence. An old line is matched when a record or a repeat of a record of the writer, written
    since the start, carries its text (`text`). verdict: `none` (no line, no record); `old` (lines, no record);
    `partial` (some lines with no record); `both` (each old line has its record); `cutover` (records, and old lines
    only beside records to the Conductor or the user: design.md §7 step 3); `form` (records, no old line).
    events: the writer's record and repeat events since its start, and each old line with no record. unmatched, gaps,
    refused: the faults that hold a writer (assess): an old line with no record, a record that the table cannot route
    (a gap), a record that its receiver refused (settled with an act that starts `refused:`). `lines` and `states` let a
    test give the classified lines and the writer states."""
    table = table or load_routes()
    now = now or utcnow()
    states = _states_or_table(path) if states is None else states
    floor = now - dt.timedelta(days=days) if days is not None else None
    starts = {}
    for w in table["writers"]:
        st, since = writer_state(table, w, states)
        start = max(x for x in (since, floor) if x) if (since or floor) else None
        starts[w] = (st, since, start)
    if lines is None:
        known = [x[2] for x in starts.values() if x[2]]
        lines = conductor_lines(min(known) if known else now - dt.timedelta(days=7), now, tagged=True)
    events = read_events(path)
    recs = state(events)

    def inside(t, start):
        return start is None or (t is not None and t >= start)

    out = {}
    for w in table["writers"]:
        st, since, start = starts[w]
        old = [ln for ln in lines if ln["writer"] == w and inside(ln.get("ts"), start)]
        evs = [ev for ev in events if ev.get("ev") in ("record", "repeat")
               and (recs.get(ev.get("key")) or {}).get("writer") == w and inside(parse_iso(ev.get("at")), start)]
        mine = {}
        for ev in evs:
            mine.setdefault(ev["key"], recs[ev["key"]])
        to_of = {}
        for ev in evs:
            if ev.get("text"):
                to_of.setdefault(_norm(ev["text"]), recs[ev["key"]]["to"])
        hits = [to_of.get(_norm(ln["first"])) for ln in old]
        matched = sum(1 for h in hits if h)
        not_cond = sum(1 for h in hits if h and h not in KEEPS_OLD_LINE)
        unmatched = ["%s %s" % (iso(ln["ts"]) if ln.get("ts") else "-", _clip(ln["first"]))
                     for ln, h in zip(old, hits) if not h]
        gaps = sorted(k for k, r in mine.items() if r.get("route_row") == "gap")
        refused = sorted(k for k, r in mine.items() if r.get("settled")
                         and str(r["settled"].get("act") or "").startswith(REFUSED_ACT))
        if not old and not mine:
            verdict = "none"
        elif old and not mine:
            verdict = "old"
        elif not old:
            verdict = "form"
        elif matched < len(old):
            verdict = "partial"
        elif not_cond == 0:
            verdict = "cutover"
        else:
            verdict = "both"
        out[w] = {"old": len(old), "records": len(mine), "matched": matched, "old_not_conductor": not_cond,
                  "verdict": verdict, "state": st, "since": iso(since) if since else None, "start": iso(start) if start
                  else None, "events": len(evs) + len(unmatched), "unmatched": unmatched, "gaps": gaps,
                  "refused": refused}
    return out


def census_check(res, retired=False):
    """-> the writers that keep `census --check` from holding, each with why: a verdict other than form, cutover or none
    (with retired: form or none), or a writer still in shadow (ticket 9 is done when every writer has moved)."""
    ok = ("form", "none") if retired else ("form", "cutover", "none")
    bad = []
    for wr, v in sorted(res.items()):
        why = [v["verdict"]] if v["verdict"] not in ok else []
        if v.get("state") != "live":
            why.append(str(v.get("state")))
        if why:
            bad.append("%s (%s)" % (wr, ", ".join(why)))
    return bad


# ---- assess: each writer switches on its own evidence (design.md §7, Design Version 0.1.1) ---------------------------------

def replay_evidence():
    """-> function(writer) -> (holds, why): the replay of §8 (the measured two weeks through the real router) holds its
    checks and routed none of the writer's lines to a gap. Run once, on first use (about 20 s)."""
    import tempfile
    import shutil
    memo = {}

    def run():
        d = tempfile.mkdtemp(prefix="handoff_assess_replay_")
        try:
            rows = replay(os.path.join(d, "handoffs.jsonl"))
        finally:
            shutil.rmtree(d, ignore_errors=True)
        memo["bad"] = replay_check(replay_counts(rows))
        memo["gaps"] = {}
        memo["lines"] = {}
        for ln, rec, what in rows:
            memo["lines"][rec["writer"]] = memo["lines"].get(rec["writer"], 0) + 1
            if rec.get("route_row") == "gap":
                memo["gaps"].setdefault(rec["writer"], set()).add(rec["kind"])

    def ev(writer):
        if "bad" not in memo:
            try:
                run()
            except CouldNotLook as e:
                return False, "the replay could not look: %s" % e
        if memo["bad"]:
            return False, "the replay's checks fail: %s" % "; ".join(memo["bad"])
        if memo["gaps"].get(writer):
            return False, "the replay routed its kinds to a gap: %s" % ", ".join(sorted(memo["gaps"][writer]))
        return True, "the replay holds; its %d measured line(s) all routed" % memo["lines"].get(writer, 0)
    return ev


def assess_one(v, rule, now, evidence):
    """-> (verdict, why) for one writer's census row. verdict: `live` (stays live), `back` (a live writer's records
    failed: back to shadow), `switch` (shadow -> live), `hold` (a fault holds it in shadow), `wait` (too little yet)."""
    faults = (["old line with no record: %s" % u for u in v["unmatched"]]
              + ["record %s routes to a gap" % k for k in v["gaps"]]
              + ["record %s refused by its receiver" % k for k in v["refused"]])
    if v["state"] == "live":
        return ("back", "; ".join(faults)) if faults else ("live", "no fault since %s" % (v["start"] or "its start"))
    if v["state"] != "shadow":
        return "wait", "state %r is neither shadow nor live" % v["state"]
    if faults:
        return "hold", "; ".join(faults)
    n = v["events"]
    if n >= rule["events"]:
        return "switch", "%d events since %s, none unmatched" % (n, v["start"])
    since = parse_iso(v["since"])
    days = (now - since).total_seconds() / 86400.0 if since else None
    if days is None or days < rule["rare_after_days"]:
        return "wait", "%d of %d events since %s" % (n, rule["events"], v["start"] or "its start")
    if n:
        return "switch", "rare: %d event(s) in %.1f days of shadow, none unmatched" % (n, days)
    ok, why = evidence(v["writer"])
    return ("switch", "silent %.1f days; %s" % (days, why)) if ok else ("hold", "silent %.1f days; %s" % (days, why))


def assess(now=None, path=None, table=None, lines=None, apply=False, evidence=None, states_path=None, reading=None,
           repair=None):
    """The daily assessment of every writer (design.md §7, Design Version 0.1.1). -> list of rows {writer, state, since,
    events, verdict, why, acted}. With apply: each `switch` and `back` switches the writer (set_writer: the state file
    and one record), and a `back` files the writer's repair ticket as a hold does; each `hold` files the writer's repair ticket (file_repair; `repair` stands in for it in a test) and
    writes one record, when its faults differ from the last hold's (so a second run with nothing new writes nothing);
    the reading is written beside the journal."""
    table = table or load_routes()
    now = now or utcnow()
    rule = table["switch_rule"]
    evidence = evidence or replay_evidence()
    sp = writers_path(states_path, path)
    states = read_writer_states(path=sp)
    c = census(path=path, now=now, table=table, lines=lines, states=states)
    rows = []
    for w in sorted(table["writers"]):
        if w == ASSESS_WRITER:
            continue
        v = dict(c[w], writer=w)
        verdict, why = assess_one(v, rule, now, evidence)
        acted = None
        if apply and verdict in ("switch", "back"):
            set_writer(w, "live" if verdict == "switch" else "shadow", "%s: %s" % (verdict, why), ASSESS_WRITER,
                       now=now, table=table, path=sp, journal=path)
            acted = "switched to %s" % ("live" if verdict == "switch" else "shadow")
            if verdict == "back":
                # a fault seen on a live writer starts its repair as a hold does (design.md §7 rule 4): before this, a
                # back filed no ticket and the writer waited on a hand repair (incident, 2026-12-08)
                item, filed = (repair or file_repair)(w, why)
                acted += "; repair %s%s" % (filed, " " + item if item else "")
        elif apply and verdict == "hold":
            sig = why
            if read_writer_states(path=sp)["last"].get(w) != sig:
                item, filed = (repair or file_repair)(w, why)
                hr = {"writer": ASSESS_WRITER, "ticket": item or "none", "about": "run:%s/%s" % (ASSESS_WRITER, w),
                      "kind": HOLD_FILED_KIND if item else HOLD_KIND, "outcome": "failed", "reason": "fix-unknown",
                      "evidence": ASSESS_WRITER, "next_act": "%s; the writer's fault: %s" % (filed, _clip(why, 600))}
                if item:
                    hr["ticket_state"] = "open"
                write(hr, path=path, table=table, now=now)
                with _locked(sp):
                    d = read_writer_states(path=sp)
                    d["last"][w] = sig
                    _write_states(sp, d)
                acted = "hold recorded"
        elif apply and read_writer_states(path=sp)["last"].get(w):
            with _locked(sp):
                d = read_writer_states(path=sp)
                d["last"].pop(w, None)
                _write_states(sp, d)
        rows.append({"writer": w, "state": v["state"], "start": v["start"], "events": v["events"],
                     "old": v["old"], "records": v["records"], "verdict": verdict, "why": why, "acted": acted})
    if apply:
        rp = reading or os.path.join(os.path.dirname(os.path.abspath(journal_path(path))), ASSESS_READING)
        _write_states(rp, {"at": iso(now), "rule": {k: rule[k] for k in ("events", "rare_after_days")}, "rows": rows})
    return rows


# ---- replay: the measured two weeks through the real router (design.md §8) ------------------------------------------------

OUTCOME_OF = {"success": "done", "failure": "failed", "refusal": "refused", "alarm": "alarm", "info": "info"}
CLOSERS = ("close", "drop", "supersede")
OPENERS = ("file", "raise", "claim", "start", "reclaim")
SETTLERS = ("close", "drop", "supersede", "wait", "block", "shape", "effect")   # a ledger act that answers a record

# The reason an old line stands for. The old lines carry no reason field, so the replay reads it from the line's kind,
# and for the kinds whose real cause is in the text, from the text (first match wins). Only the replay uses this table:
# a writer that has moved writes its reason itself.
REASON_BY_TEXT = (
    (r"launches? in a row never started|LAUNCH FAILED|never started", "launch-failed"),
    (r"ended with no LEFT OPEN|ended and the check still fails|the check still fails", "fix-unknown"),
    (r"game work pause|raid tests are paused|full-list only|full ~?\d+-mod list|parked|integration phase|"
     r"(?:the )?owner holds|mod_owner_hold", "held"),
    (r"next version|0\.2\.0 work|not FlowWorks 0\.1\.0 work|classed it next version", "next-version"),
    (r"not about this unit", "other-unit"),
    (r"needs a Mac|cannot be built or proven now|cannot be proven in this run|needs a live|lacks? (?:a |the )?tool",
     "no-tool"),
    (r"fix is unknown|is still unknown", "fix-unknown"),
)
REASON_BY_KIND = {
    "bundle refused or stopped": "fix-unknown",
    "work bundle refused the ticket": "fix-unknown",
    "bundle not restarted (alarm)": "launch-failed",
    "no outcome check and no route": "no-check",
    "shape run ended, still no check and no route": "fix-unknown",
    "run ended with no LEFT OPEN note, check fails": "fix-unknown",
    "work runs ended, check still fails": "fix-unknown",
    "launches in a row never started": "launch-failed",
    "check holds, close refused: nothing to publish (already closed)": "close-refused",
    "check holds, close refused: owed criterion": "close-refused",
    "check holds, close refused: operational item needs a live line": "close-refused",
    "check holds, close refused: other refusal": "close-refused",
    "check holds, close refused (cause not on the line)": "close-refused",
    "close-fix run ended, close still refused (guard)": "close-refused",
    "close-fix run ended, close still refused (owed criterion)": "close-refused",
    "close-fix run ended, close still refused (other)": "close-refused",
    "run ended: killed by a pipe stop": "killed-by-stop",
    "run ended: killed, exit code": "killed-system",
    "run ended: killed, cause unknown, no result": "killed-system",
    "run ended: launch failed, the unit never ran": "launch-failed",
    "run ended: killed (other cause)": "killed-system",
    "run ended: timeout": "killed-system",
    "run ended: claude error": "killed-system",
    "run ended: exit code": "fix-unknown",
    "run ended: outcome unknown (no exit read)": "no-result",
    "clone kept, not returned": "clone-kept",
    "continue limit reached": "fix-unknown",
    "fix attempt ended, red item still ready": "fix-unknown",
    "outside-review branch not landed": "independent",
    "seat restart held: background command running": "files-held",
    "seat restart held: helper alive": "files-held",
    "seat restart held: quiet window": "files-held",
    "seat restart held: other": "files-held",
    "seat over the hard token line, no safe boundary": "files-held",
    "job ended: void": "killed-system",
    "job ended: stalled": "killed-system",
    "job ended: failed": "fix-unknown",
    "provider job failed, no fallback": "no-tool",
    "night watch RED on main": "fix-unknown",
    "a timer unit failed, no safe repair": "fix-unknown",
    "scratch cleaner left dirt (end of run)": "fix-unknown",
    "role run failed": "fix-unknown",
    "role run void (system fault)": "killed-system",
    "window ended, helpers or reports lost": "no-result",
    "seat has no window": "launch-failed",
    "ledger publish stuck": "fix-unknown",
    "login dead": "owner-act",
    "origin/main cannot be read": "no-tool",
}


def reason_of(row):
    """-> the reason an old line stands for (replay only), or '-' for a done, info or alarm line with no failure."""
    import re
    if row["kind"].startswith("incident unacked"):
        return "unacked"
    if row["outcome"] in ("success", "info", "alarm"):
        return "-"
    if row["kind"] in ("bundle refused or stopped", "work bundle refused the ticket", "no outcome check and no route"):
        for rx, reason in REASON_BY_TEXT:
            if re.search(rx, row["first"]):
                return reason
    return REASON_BY_KIND.get(row["kind"], "fix-unknown")


def about_of(ln):
    """The subject of an old line that names no item (replay only): its incident, seat, mod or clone, else its writer."""
    import re
    if ln.get("incident"):
        return "incident:%s" % ln["incident"]
    for rx, kind in ((r"restart:(\w+):", "seat"), (r"^RESCUE PROPOSED: (\w+)", "mod"), (r"clone (\S+) (?:KEPT|kept)", "clone")):
        m = re.search(rx, ln["first"])
        if m:
            return "%s:%s" % (kind, m.group(1))
    return "run:%s" % ln["writer"]


def _timelines(M, since, until):
    """-> ({item: [(t, event, hand)]}, {incident: [(t, ev, hand, by)]}) from the whole ledger up to `until`."""
    try:
        led, _ = M.read_ledger(dt.datetime(2020, 1, 1, tzinfo=dt.timezone.utc), until)
        inc = M.incident_timelines(since - dt.timedelta(days=30), until)
    except OSError as e:
        raise CouldNotLook("the ledger or the incident store could not be read: %s" % e)
    return led, inc


def state_at(tl, t):
    """The ticket's state just before time t: `done`/`dropped`/`superseded` after a close/drop/supersede that no
    later file, raise, claim, start or reclaim undid; else `open`."""
    st = "open"
    for x in tl:
        if x[0] >= t:
            break
        if x[1] in CLOSERS:
            st = {"close": "done", "drop": "dropped", "supersede": "superseded"}[x[1]]
        elif x[1] in OPENERS:
            st = "open"
    return st


def replay(path, since=None, until=None, M=None, table=None):
    """Route every Conductor-bound line of the period through the real write() and route() into the journal at `path`
    (a scratch file). A record is settled, before each later line, when the ledger (or the incident store) shows an act
    on its ticket (or incident) after the record was written. -> list of (line, record, what)."""
    M = M or _measure()
    table = table or load_routes()
    since = since or M.ts_of(M.SINCE + "T08:00:00Z")
    until = until or M.ts_of(M.UNTIL)
    lines = conductor_lines(since, until, M)
    led, inc = _timelines(M, since, until)
    open_recs = {}            # key -> (record, timeline)
    last_at = {}              # item -> the time of its last line
    out = []
    for ln in lines:
        t = ln["ts"]
        for k, (r, tl) in list(open_recs.items()):
            rt = parse_iso(r["at"])
            hit = next((x for x in tl if rt < x[0] <= t and (x[1] in SETTLERS or x[1] in ("acked",) or x[2])), None)
            if hit:
                settle(k, "Conductor", "replay: the record shows %s at %s" % (hit[1], iso(hit[0])), path=path, now=hit[0])
                del open_recs[k]
        item = ln["item"] if ln["item"] in led else None
        if item:                      # a close since the ticket's last record: rimflow close writes `done` (§5.3)
            for x in led[item]:
                if last_at.get(item, since) < x[0] <= t and x[1] == "close":
                    write({"writer": "rimflow_close", "kind": "ticket closed", "outcome": "done", "ticket": item,
                           "ticket_state": "done", "at": iso(x[0]), "evidence": "ledger close %s" % iso(x[0])},
                          path=path, table=table, now=x[0], state_of=lambda i: None)
            last_at[item] = t
        writer, kind = ln["writer"], ln["kind"]
        if kind == "work bundle refused the ticket":     # the lane's copy of the bundle's own refusal: one writer each
            writer, kind = "work_bundle", "bundle refused or stopped"
        raw = {"writer": writer, "kind": kind, "outcome": OUTCOME_OF[ln["outcome"]],
               "reason": reason_of(ln), "at": iso(t), "text": ln["first"],
               "ticket": item or "none", "evidence": "conductor log %s" % iso(t)}
        if item:
            raw["ticket_state"] = state_at(led[item], t)
        else:
            raw["about"] = about_of(ln)
        rec, what = write(raw, path=path, table=table, now=t, state_of=lambda i: None)
        if what == "new" and not rec.get("settled"):
            tl = led.get(item, []) if item else inc.get(ln["incident"], [])
            open_recs[rec["key"]] = (rec, tl)
        out.append((ln, rec, what))
    return out


# ---- the replay's checks (design.md §5, each "Replay:" line) -------------------------------------------------------------

def replay_counts(rows):
    """-> the counts that the replay checks of §5 read, plus the totals by receiver."""
    by_to = {}
    for ln, rec, what in rows:
        if what == "new":
            by_to[rec["to"]] = by_to.get(rec["to"], 0) + 1

    def tickets(pred):
        return {rec["ticket"] for ln, rec, what in rows if rec["ticket"] != "none" and pred(ln, rec)}

    def to_cond(pred):
        return {rec["ticket"] for ln, rec, what in rows
                if what == "new" and rec["ticket"] != "none" and rec["to"] == "Conductor" and pred(ln, rec)}

    def lines_to_cond(pred):
        return sum(1 for ln, rec, what in rows if what == "new" and rec["to"] == "Conductor" and pred(ln, rec))

    closed_told = lambda ln, rec: rec["ticket_state"] in CLOSED                                  # noqa: E731
    bundle = lambda ln, rec: ln["kind"] in ("bundle refused or stopped", "work bundle refused the ticket")  # noqa
    close_kinds = lambda ln, rec: ln["origin"] == "rimflow close"                               # noqa: E731
    fix_failed = tickets(lambda ln, rec: ln["kind"].startswith("close-fix run ended"))
    shape = lambda ln, rec: ln["kind"] in ("no outcome check and no route",                      # noqa: E731
                                           "shape run ended, still no check and no route")
    return {
        "records_by_receiver": dict(sorted(by_to.items())),
        "lines": len(rows),
        "new_records": sum(1 for r in rows if r[2] == "new"),
        "repeats": sum(1 for r in rows if r[2] == "repeat"),
        "5.1 lines about a closed ticket": sum(1 for ln, rec, w in rows if closed_told(ln, rec)),
        "5.1 of them to the Conductor": lines_to_cond(closed_told),
        "5.2 bundle-refused tickets": len(tickets(bundle)),
        "5.2 of them to the Conductor": len(to_cond(bundle)),
        "5.3 close-refused tickets": len(tickets(close_kinds)),
        "5.3 of them to the Conductor": sorted(to_cond(close_kinds)),
        "5.3 tickets whose close-fix run failed": sorted(fix_failed),
        "5.5 unshaped tickets": len(tickets(shape)),
        "5.5 of them to the Conductor": sorted(to_cond(shape)),
    }


def replay_check(c):
    """-> list of failed checks (empty when the §5 replay checks hold)."""
    bad = []
    if c["5.1 of them to the Conductor"]:
        bad.append("5.1: %d records about a closed ticket went to the Conductor (want 0)" % c["5.1 of them to the Conductor"])
    if c["5.2 of them to the Conductor"]:
        bad.append("5.2: %d bundle-refused tickets went to the Conductor (want 0)" % c["5.2 of them to the Conductor"])
    extra = set(c["5.3 of them to the Conductor"]) - set(c["5.3 tickets whose close-fix run failed"])
    if extra:
        bad.append("5.3: close-refused tickets went to the Conductor with no failed close-fix run: %s" % sorted(extra))
    if c["5.5 of them to the Conductor"]:
        bad.append("5.5: unshaped tickets went to the Conductor (want 0): %s" % c["5.5 of them to the Conductor"])
    return bad


# ---- the command line --------------------------------------------------------------------------------------------------

def _print_rec(r):
    if "receiver" in r:
        print("%s  %s" % (r["key"], r["next_act"]))
        return
    print("%s  %-14s %-28s %-9s %-15s try %s, repeats %s  %s" % (
        r["key"], r["to"], (r["ticket"] if r["ticket"] != "none" else r.get("about") or "")[:28], r["outcome"],
        r["reason"], r["try"], r["repeats"], (r.get("next_act") or "")[:120]))   # cut-ok: one display line; inbox --json prints the whole record


def check_record(raw, table=None):
    """Strict writer check for a hand-off record: fixed lists, NOT READ: <plain cause>, and guiding_prose on free text."""
    sys.path.insert(0, HERE)
    import job_result as JR
    return JR.check_handoff_record(raw, table=table or load_routes())


def _language_notes(rec):
    """Non-refusing binding-language notes for free text of a hand-off record. Never raises, never refuses."""
    out = []
    try:
        sys.path.insert(0, HERE)
        import job_result as JR
        if rec.get("next_act"):
            out.extend("binding-language: " + e for e in JR.check_not_read_text("next_act", rec["next_act"], check_prose=False))
            out.extend("binding-language: " + e for e in JR.check_free_text(rec["next_act"], label="next_act"))
        if rec.get("text"):
            out.extend("binding-language: " + e for e in JR.check_not_read_text("text", rec["text"], check_prose=False))
            out.extend("binding-language: " + e for e in JR.check_free_text(rec["text"], label="text"))
    except Exception as e:  # noqa: BLE001  language check is a note at write, never a gate
        return ["binding-language: NOT READ: binding-language check failed (%s: %s)" % (type(e).__name__, e)]
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    w = sub.add_parser("write", help="write one record (the router fills to, try, repeats)")
    for f in ("writer", "kind", "outcome", "reason", "ticket", "about", "next-act", "evidence", "text", "ticket-state"):
        w.add_argument("--" + f)
    w.add_argument("--journal")
    r = sub.add_parser("route", help="route one record given as JSON; write nothing")
    r.add_argument("--json", required=True)
    chk = sub.add_parser("check", help="strict writer check: fixed lists, NOT READ: <plain cause>, and guiding_prose")
    chk.add_argument("--json", required=True)
    i = sub.add_parser("inbox", help="the unsettled records to one receiver")
    i.add_argument("program")
    i.add_argument("--json", action="store_true")
    i.add_argument("--journal")
    s = sub.add_parser("settle", help="settle one record")
    s.add_argument("key")
    s.add_argument("--by", required=True)
    s.add_argument("--act", required=True)
    s.add_argument("--journal")
    c = sub.add_parser("census", help="has each writer moved to the form")
    c.add_argument("--days", type=int, default=None,
                   help="count at most the last N days (default: each writer from its own start)")
    c.add_argument("--check", action="store_true",
                   help="exit 0 only when every writer reads form, cutover or none, and is live (ticket 9)")
    c.add_argument("--retired", action="store_true", help="with --check: only form or none: no old line is left (ticket 10)")
    c.add_argument("--journal")
    a_ = sub.add_parser("assess", help="each writer: switch, hold or wait, on its own evidence (daily)")
    a_.add_argument("--apply", action="store_true", help="switch the writers that meet the rule; write the records")
    a_.add_argument("--json", action="store_true")
    a_.add_argument("--journal")
    a_.add_argument("--writer", help="one writer only (with --check: the check of its repair ticket)")
    a_.add_argument("--check", action="store_true",
                    help="exit 0 when no writer (or --writer) is held or put back; 1 when one is (dry run only)")
    wr = sub.add_parser("writer", help="switch one writer to shadow (its count starts again) or to live")
    wr.add_argument("name")
    wr.add_argument("state", choices=("shadow", "live"))
    wr.add_argument("--why", required=True)
    wr.add_argument("--by", default="hand")
    wr.add_argument("--journal")
    p = sub.add_parser("replay", help="the measured two weeks through the real router (scratch journal)")
    p.add_argument("--check", action="store_true", help="exit 0 only when the replay checks of design.md §5 hold")
    p.add_argument("--json", action="store_true")
    p.add_argument("--keep", help="write the scratch journal here and keep it")
    a = ap.parse_args(argv)
    try:
        if a.cmd == "write":
            raw = {k.replace("-", "_"): getattr(a, k.replace("-", "_")) for k in (
                "writer", "kind", "outcome", "reason", "ticket", "about", "next-act", "evidence", "text", "ticket-state")}
            rec, what = write(raw, path=a.journal)
            print("%s %s -> %s (try %s, repeats %s): %s" % (what.upper(), rec["key"], rec["to"], rec["try"],
                                                           rec["repeats"], rec.get("next_act")))
            return 0
        if a.cmd == "route":
            table = load_routes()
            rec, notes = normalise(json.loads(a.json), table)
            rec["try"] = int(json.loads(a.json).get("try") or 1)
            to, act, row = route(rec, table)
            print(json.dumps({"to": to, "act": act, "row": row, "notes": notes}))
            return 0
        if a.cmd == "check":
            try:
                raw_obj = json.loads(a.json)
            except ValueError as e:
                print("MALFORMED handoff: invalid JSON (%s); repair: pass a valid JSON object" % e)
                return 1
            errors = check_record(raw_obj, table=load_routes())
            if errors:
                for err in errors:
                    print(err)
                return 1
            print("OK: handoff")
            return 0
        if a.cmd == "inbox":
            recs = inbox(a.program, path=a.journal)
            if a.json:
                print(json.dumps(recs, indent=1, sort_keys=True))
            else:
                table = load_routes()
                held = sum(1 for r in state(read_events(a.journal)).values()
                           if r["to"] == a.program and not r["settled"]
                           and not live(table, r.get("writer"), journal=a.journal))
                print("%d unsettled record(s) to %s; %d more from shadow writers, not delivered (design.md §7)"
                      % (len(recs), a.program, held))
                for rr in recs:
                    _print_rec(rr)
            return 0
        if a.cmd == "settle":
            rec, what = settle(a.key, a.by, a.act, path=a.journal)
            print("%s %s" % (what.upper(), a.key))
            return 0
        if a.cmd == "census":
            res = census(days=a.days, path=a.journal)
            for wr, v in sorted(res.items()):
                print("%-22s %-8s %-6s since %-20s old lines %4d, records %4d, matched %4d, old line kept on a record "
                      "not to the Conductor %d" % (wr, v["verdict"], v["state"], v["start"] or "-", v["old"],
                                                   v["records"], v["matched"], v["old_not_conductor"]))
            if not a.check:
                return 0
            bad = census_check(res, retired=a.retired)
            print("CENSUS %s%s" % ("HOLDS" if not bad else "FAILS: ", ", ".join(bad)))
            return 0 if not bad else 1
        if a.cmd == "assess":
            if a.writer and a.writer not in load_routes()["writers"]:
                raise Refused("writer %r is not a writer of the writer list of handoff_routes.json" % a.writer)
            if a.check and a.apply:
                raise Refused("--check reads, --apply writes: give one")
            rows = [r for r in assess(path=a.journal, apply=a.apply) if not a.writer or r["writer"] == a.writer]
            if a.check:
                bad = [r for r in rows if r["verdict"] in ("hold", "back")]
                for r in bad:
                    print("%s %s: %s" % (r["writer"], r["verdict"].upper(), r["why"]))
                print("ASSESS CHECK %s" % ("HOLDS: %s held" % (a.writer + " not" if a.writer else "no writer") if not bad
                                           else "FAILS: %d writer(s) held" % len(bad)))
                return 1 if bad else 0
            if a.json:
                print(json.dumps(rows, indent=1))
            else:
                for r in rows:
                    print("%-22s %-6s since %-20s events %3d  %-6s %s%s" % (
                        r["writer"], r["state"], r["start"] or "-", r["events"], r["verdict"].upper(), r["why"],
                        "  [%s]" % r["acted"] if r["acted"] else ""))
                print("ASSESS %s: %d switch, %d back, %d hold, %d wait, %d live" % (
                    "APPLIED" if a.apply else "DRY RUN (--apply switches)",
                    *(sum(1 for r in rows if r["verdict"] == k) for k in ("switch", "back", "hold", "wait", "live"))))
            return 0
        if a.cmd == "writer":
            changed, rec = set_writer(a.name, a.state, a.why, a.by, journal=a.journal)
            print("%s %s -> %s (record %s)" % ("SWITCHED" if changed else "RESTARTED", a.name, a.state, rec["key"]))
            return 0
        if a.cmd == "replay":
            import tempfile
            d = None
            if a.keep:
                path = a.keep
                if os.path.exists(path):
                    os.remove(path)
            else:
                d = tempfile.mkdtemp(prefix="handoff_replay_")
                path = os.path.join(d, "handoffs.jsonl")
            try:
                rows = replay(path)
            finally:
                if d:
                    import shutil
                    shutil.rmtree(d, ignore_errors=True)
            cnt = replay_counts(rows)
            if a.json:
                print(json.dumps(cnt, indent=1))
            else:
                for k, v in cnt.items():
                    print("%s: %s" % (k, v))
            bad = replay_check(cnt)
            if a.check:
                print("REPLAY %s" % ("HOLDS" if not bad else "FAILS:\n  " + "\n  ".join(bad)))
                return 0 if not bad else 1
            return 0
    except Refused as e:
        print("REFUSED: %s" % e, file=sys.stderr)
        return 2
    except (CouldNotLook, TestWroteLiveJournal) as e:
        print("COULD NOT LOOK: %s" % e, file=sys.stderr)
        return 3
    return 2


if __name__ == "__main__":
    sys.exit(main())
