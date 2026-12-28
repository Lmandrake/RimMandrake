#!/usr/bin/env python3
"""handoff_record.py - the hand-off record: one small fixed form for each program's result, one journal, one router.

    python3 src/RimMandrake/rimflow/handoff_record.py write --writer W --kind K --outcome O [--reason R] [--ticket ID |
            --about A] [--next-act TEXT] [--evidence P] [--text TEXT] [--ticket-state S]
    python3 src/RimMandrake/rimflow/handoff_record.py route --json '<record>'      route one record, write nothing
    python3 src/RimMandrake/rimflow/handoff_record.py inbox <program> [--json]     the unsettled records to <program>
    python3 src/RimMandrake/rimflow/handoff_record.py settle <key> --by <program> --act "<what it did>"
    python3 src/RimMandrake/rimflow/handoff_record.py writer <writer> shadow|live --why "<why>"   switch one writer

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
ASSESS_WRITER = "handoff_assess"            # the writer of the switch, hold and back-to-shadow records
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
            elif not closed_ticket(r) and (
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
        if r["settled"] or r["to"] == "nobody" or (r["to"] != program and r["to"] not in table["receivers"]):
            continue                  # a receiver that is gone from the table left old records: nobody owes them an act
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

# ---- census: has each writer moved to the form? --------------------------------------------------------------------------

def _norm(t):
    return " ".join(str(t or "").split())


def _clip(t, n=160):
    t = _norm(t)
    return t if len(t) <= n else t[:n - 1] + "…"


# ---- assess: each writer switches on its own evidence (design.md §7, Design Version 0.1.1) ---------------------------------

# ---- replay: the measured two weeks through the real router (design.md §8) ------------------------------------------------

# ---- the replay's checks (design.md §5, each "Replay:" line) -------------------------------------------------------------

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
    wr = sub.add_parser("writer", help="switch one writer to shadow (its count starts again) or to live")
    wr.add_argument("name")
    wr.add_argument("state", choices=("shadow", "live"))
    wr.add_argument("--why", required=True)
    wr.add_argument("--by", default="hand")
    wr.add_argument("--journal")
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
        if a.cmd == "writer":
            changed, rec = set_writer(a.name, a.state, a.why, a.by, journal=a.journal)
            print("%s %s -> %s (record %s)" % ("SWITCHED" if changed else "RESTARTED", a.name, a.state, rec["key"]))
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
