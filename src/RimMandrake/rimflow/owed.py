#!/usr/bin/env python3
"""The owed view: what the Conductor owes, first at every wake (RIMMANDRAKE_LIST_CONDUCTOR_OWES_FIRST_AT_EVERY_WAKE,
design/specs/2026-11-15-conductor-restart-loses-nothing.md §3 E1).

WHY. Every measured wake read `queue CONDUCTOR | tail -40` of a 23,872-line view, so it saw the newest four items and
nothing a dying window had filed before them; 8 of 9 lost or late debts had no item saying the Conductor owed the act.
An owed act is an ordinary item, `rimflow file <ID> --for BENCH --kind owed --title "<the act>"` (`--caused-by` the
item it acts on). This module only reads: `view()` is `rimflow queue CONDUCTOR --owed`, `banner()` its first line (the
per-prompt notice, .claude/hooks/conductor_goodbye.py), `evidence_ok()` the discharge rule `rimflow close` applies,
`check_pointers()` the handoff gate (`owed.py check-pointers <handoff.md>`, run by `handoff.py --check`).

  OWED <n> (actionable <a>, waiting <w>), oldest <age> <ID>
    <age>  [LATE]  <ID>  <title>  [for <caused_by>]       actionable, oldest first; LATE past 2 h
  YOURS BY A WAIT (<k>): ... <j> window acts             not owed items: a dated wait that names the Conductor
    until|PASSED <date>  <ID>  <title>: <reason>  [WINDOW ACT | a run takes it]   (a lane take run at the date, else)
  WAITING (<w>):
    <age>  <ID>  <title>  until <date>: <reason>         under a running `rimflow wait`
  … <k> more: rimflow queue CONDUCTOR --owed --all        at most 40 lines in all

An item's age is from its `file`, never from a later event: nothing resets it. Closing its parent discharges nothing.

The open direct lines the Conductor keeps (kind direct, marked mine) are a second list beside the owed items: the banner
ends with their count and the oldest age, `direct_block` lists each with its age and whether a run is live on it, and
`rimflow direct triage` works them down (RIMMANDRAKE_LIST_EVERY_OPEN_DIRECT_LINE_OF_THE_CONDUCTOR_AT; boundary
design/specs/2026-12-14-list-open-direct-lines/boundary.md).
"""
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))

try:                                                 # imported by cli.py as rimflow.owed: share its rebound model
    from . import model, priority
except ImportError:                                  # a hook or script: priority imports only as rimflow.priority
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    from rimflow import model, priority

KIND = "owed"
NAMES_CONDUCTOR = re.compile(r"\bConductor\b", re.I)     # the launcher's wait line says "who acts next and on what"
# "nothing waits for the Conductor", "nobody waits for the Conductor", "not the Conductor": a mention that names no actor
# (design/specs/2026-11-29-conductor-waits-taken-by-run/boundary.md); "nobody but the Conductor" still names it
NEGATED = re.compile(r"\b(?:nothing|nobody|no one|not)\b(?:\s+(?!but\b|except\b|than\b|save\b)\w+){0,3}?\s+(?:for\s+)?"
                     r"the\s+Conductor\b", re.I)
WINDOW_NOTE = "WINDOW ACT:"     # a note that keeps a wait for the window: a looser bar, one of his acts, a hold lift
LATE_S = 2 * 3600
MAX_LINES = 40
TITLE_MAX = 110
ALL_CMD = "rimflow queue CONDUCTOR --owed --all"

# A discharge names its evidence: a commit sha, a detached run id, a path, or when he was told.
EVIDENCE = (("a commit sha (7+ hex)", re.compile(r"(?<![0-9A-Za-z])[0-9a-f]{7,40}(?![0-9A-Za-z])")),
            ("a run id (rm-detached-…)", re.compile(r"\brm-detached-[\w.-]+")),
            ("a path (contains / or \\)", re.compile(r"[/\\]")),
            ("`told him at <time>`", re.compile(r"\btold him at \S", re.I)))
SHAPES = "; ".join(n for n, _ in EVIDENCE)


# What wakes an owed line (RIMMANDRAKE_CLASS_EACH_OWED_LINE_OR_NAME_ITS_WAKING_PROGRAM; boundary
# design/specs/2026-11-24-owed-view-named-waits/boundary.md §Each owed line names what wakes it). No program works an
# owed line (list_shape.filer_owns), so a line names a trigger a program reads (a dated wait, an outcome check, a timer)
# or its class: SHOW (a look the owner owes) or HIS (only the owner decides). On 2026-12-10 34 lines named none of these
# and sat, 19 of them 7 to 24 days late.
CLASSES = ("SHOW", "HIS")
TIMER = re.compile(r"^[A-Za-z0-9@_.:-]+\.timer$")
WAKES_NOTE = "WAKES:"           # a later note that names the line's timer or class (model.Item.wakes reads it)
TRIGGER_REPAIR = ("REPAIR: name what wakes the line, one of: --wait-until <YYYY-MM-DD> --wait-reason \"<who acts next "
                  "and on what>\" (a dated wait); --effect cmd:<check> (an outcome check, exit 0 when done); --wakes "
                  "<unit>.timer (the timer whose program acts); --wakes SHOW or --wakes HIS (a look he owes, or his "
                  "decision). Work that a worker can do is a ticket, not an owed line: file it without --kind owed.")
# A hold named in a wait or block reason: "his FeverWood hold", "the hold on Contagion", "held Stillsand". A negation
# just before it ("no owner hold remains on FeverWood") names no live hold. Ids (UPPER_SNAKE) never match: `_` is a word
# character, so "HELD_FEVER_WOOD" has no word boundary.
_NEG_BEFORE = re.compile(r"\b(?:no|not|never|none|without)\b[^.;:()]{0,24}$", re.I)


def wakes_of(text):
    """-> the timer or class that `text` names first ("HIS: his act 2" -> "HIS"), else None. Pure."""
    t = str(text or "").strip()
    if t.upper().startswith(WAKES_NOTE):
        t = t[len(WAKES_NOTE):].strip()
    word = re.split(r"[\s:;,]+", t, maxsplit=1)[0] if t else ""
    if word.upper() in CLASSES:
        return word.upper()
    return word if TIMER.match(word) else None


def filing_fault(wait_until=None, effect=None, wakes=None):
    """-> None when an owed filing names its trigger or class, else (what, repair). Pure."""
    if wakes is not None and not wakes_of(wakes):
        return ("--wakes %r is neither a timer (<unit>.timer) nor a class (%s)" % (wakes, ", ".join(CLASSES)),
                TRIGGER_REPAIR)
    if wait_until or effect or wakes:
        return None
    return ("the owed line names no trigger a program reads (no dated wait, outcome check or timer) and no class "
            "(SHOW, HIS): no program works an owed line, so nothing would wake it", TRIGGER_REPAIR)


def trigger_text(it, now):
    """-> what wakes an owed item, as the view says it, or None. A wait whose date has passed woke the line already and
    wakes nothing more. Pure."""
    w = wakes_of(getattr(it, "wakes", None))
    if w:
        return "[%s]" % w if w in CLASSES else "wakes %s" % w
    if getattr(it, "effect", None):
        return "check"
    e = model.iso_epoch(str(getattr(it, "wait_until", None) or "")) if getattr(it, "wait_until", None) else None
    if e is not None and e > now:       # its date, whatever the state: a proposed line filed with --wait-until too
        return "wait"
    return None


def _mod_rx(mod):
    """FeverWood -> a pattern that also takes "Fever Wood"."""
    parts = re.findall(r"[A-Z][a-z0-9]*|[a-z0-9]+|[A-Z]+(?![a-z])", mod) or [mod]
    return r"\s*".join(re.escape(p) for p in parts)


def named_holds(text, mods):
    """-> [mod]: the mods whose hold `text` names, in `mods` spelling, not negated. Pure."""
    out, t = [], str(text or "")
    for m in mods:
        p = _mod_rx(m)
        for rx in (r"\b(?:%s)(?:'s)?\s+(?:owner(?:'s)?\s+)?hold\b" % p,
                   r"\bhold(?:s)?\s+(?:on|of)\s+(?:the\s+)?(?:%s)\b" % p,
                   r"\bheld\s+(?:%s)\b|\b(?:%s)\s+(?:is\s+|stays\s+|remains\s+)?held\b" % (p, p)):
            hit = next((h for h in re.finditer(rx, t, re.I) if not _NEG_BEFORE.search(t[:h.start()])), None)
            if hit:
                out.append(m)
                break
    return out


def stale_holds(it, rows, mods):
    """-> ["<mod> (<what the store says>)"]: holds that the item's wait or block names and the store lists as no owner
    hold. rows: {mod: row} from mod_owner_hold.load() (a `control` row is a `pipe off`, not his hold). Pure."""
    text = " ".join(str(x) for x in ((getattr(it, "wait_reason", None) if getattr(it, "wait_until", None) else None),
                                     (getattr(it, "blocked_reason", None) if getattr(it, "blocked", False) else None))
                    if x)
    keyed = {re.sub(r"\s+", "", k).lower(): r for k, r in (rows or {}).items()}
    out = []
    for m in named_holds(text, mods):
        row = keyed.get(m.lower())
        if row and not row.get("control"):
            continue
        out.append("%s (%s)" % (m, "OFF by pipe act %s, no owner hold" % (row.get("act") or "?") if row
                                else "the store lists no hold"))
    return out


def read_holds():
    """-> (rows, cause): rows {mod: row} of the control store's holds, or (None, cause) when it could not be read."""
    try:
        try:
            from . import mod_owner_hold as MH
        except ImportError:
            import mod_owner_hold as MH
        return MH.load(), None
    except Exception as e:      # any failure to read is a could-not-look, named; never a calm "no holds"
        return None, "%s: %s" % (type(e).__name__, e)


def known_mods(repo=None, rows=None):
    """-> [mod]: the concept folders of design/concepts and the store's held mods (the names a hold can be on)."""
    d = os.path.join(repo or os.path.dirname(os.path.dirname(os.path.dirname(HERE))), "design", "concepts")
    try:
        names = [n for n in os.listdir(d) if os.path.isdir(os.path.join(d, n)) and not n.startswith((".", "_"))]
    except OSError:
        names = []
    return sorted(set(names) | set(rows or {}), key=lambda n: (-len(n), n))   # longest first: PyrelandsMechanics


def is_owed(it):
    return getattr(it, "kind", None) == KIND


def evidence_ok(text):
    """-> True when a `--no-code` text holds one of the four evidence shapes."""
    return any(rx.search(text or "") for _, rx in EVIDENCE)


def refusal(iid, text):
    """The refusal record for an owed close without evidence: evidence, would_pass, smallest_fix."""
    return ("close refused: %s is an owed act, and closing one needs evidence that it was done.\n"
            "  evidence:     --no-code %r holds none of the four shapes: %s.\n"
            "  would_pass:   `close %s --sha <sha>` or `--no-code` text naming one of those, e.g. "
            "\"told him at 4:56 PM PST [measured]\" or \"launched rm-detached-<id>\".\n"
            "  smallest_fix: add the sha, run id, path or time you told him to the --no-code text. If the act was not "
            "done, it is still owed: leave it open, or `drop` it with why.\nNothing changed: the item is as it was."
            % (iid, text, SHAPES, iid))


def _age(created, now):
    e = model.iso_epoch(created) if created else None
    if e is None:
        return None, "age?"
    s = max(0, now - e)
    if s < 3600:
        return s, "%dm" % (s // 60)
    if s < 86400 * 2:
        return s, "%dh%02d" % (s // 3600, (s % 3600) // 60)
    return s, "%dd" % (s // 86400)


def _title(it):
    t = " ".join((it.title or "(no title)").split())
    return t if len(t) <= TITLE_MAX else t[:TITLE_MAX - 1] + "…"


def split(world, seat="BENCH", now=None):
    """-> (actionable, waiting): the seat's open owed items, each oldest first. Pure."""
    now = model.epoch_now() if now is None else now
    seat = model.canonical(seat)
    mine = sorted((i for i in world.items.values() if i.owner == seat and i.open and is_owed(i)),
                  key=lambda i: (i.created_at or "", i.id))
    waiting = [i for i in mine if priority.wait_running(i, now)]
    wids = {i.id for i in waiting}
    return [i for i in mine if i.id not in wids], waiting


def names_conductor(reason):
    """-> True when a wait reason names the Conductor as one who acts, not only in a negated mention. Pure."""
    return bool(NAMES_CONDUCTOR.search(NEGATED.sub(" ", str(reason or ""))))


def window_act(it):
    """-> the text of the item's newest `WINDOW ACT:` note when it was written at or after its wait was set, else None.
    Such a wait stays for the window; every other wait that names the Conductor is taken by a lane run at its date
    (list_dispatch.py, kind take). Pure."""
    note = getattr(it, "window_note", None)
    if not note:
        return None
    at, text = note
    set_at = getattr(it, "wait_at", None)
    if set_at:
        a, b = model.iso_epoch(str(at)), model.iso_epoch(str(set_at))
        if a is None or b is None or a < b:
            return None
    return text


def take_late(world, attempts, seat="BENCH", now=None):
    """-> [item]: the seat's waits that name the Conductor whose date passed, with no `WINDOW ACT:` note since the wait
    and no lane run launched since the date. attempts: {item: [lane attempt]} from list_dispatch/state.json. Pure."""
    now = model.epoch_now() if now is None else now
    out = []
    for i in named_waits(world, seat, now):
        e = model.iso_epoch(str(i.wait_until))
        if e is None or e > now or window_act(i):
            continue
        ran = [a for a in (attempts.get(i.id) or []) if isinstance(a, dict) and not a.get("failed")
               and not a.get("void") and (a.get("at") or 0) >= e]
        if not ran:
            out.append(i)
    return out


def named_waits(world, seat="BENCH", now=None):
    """-> [item], the soonest date first: the seat's open items that are not owed items and whose dated wait names the
    Conductor. Nothing else starts such an item: the Workshop Pipeline reads a wait as Waiting, and no owed item exists.
    seat None: every seat's (the take check, as the lane's take row reads every open item). Pure."""
    seat = model.canonical(seat) if seat else None
    return sorted((i for i in world.items.values()
                   if (seat is None or i.owner == seat) and i.open and i.kind not in (KIND, "standing") and i.wait_until
                   and names_conductor(i.wait_reason)), key=lambda i: (str(i.wait_until), i.id))


def banner(world, seat="BENCH", now=None):
    """-> the view's first line: `OWED n (actionable a, waiting w), oldest <age> <ID>[ · k waits name you]`."""
    k = len(named_waits(world, seat, now))
    return (_banner(world, seat, now) + ("" if not k else " · 1 wait names you" if k == 1 else " · %d waits name you" % k)
            + direct_suffix(world, seat, now))


def _banner(world, seat, now):
    now = model.epoch_now() if now is None else now
    act, wait = split(world, seat, now)
    n = len(act) + len(wait)
    if not n:
        return "OWED 0 (actionable 0, waiting 0)"
    old = min(act + wait, key=lambda i: (i.created_at or "", i.id))
    return "OWED %d (actionable %d, waiting %d), oldest %s %s" % (n, len(act), len(wait), _age(old.created_at, now)[1],
                                                                  old.id)


# ---- the open direct lines of the Conductor (RIMMANDRAKE_LIST_EVERY_OPEN_DIRECT_LINE_OF_THE_CONDUCTOR_AT) -------------
# The Conductor parks an unfinished promise as a direct line marked mine: no lane starts it, and the owed view left it
# out, so the next window never saw it (design/RimMandrake/rulings_audit_2026-12-14.md, mechanism 1: 7 of 10 checked lines
# were named in no later wake). Boundary: design/specs/2026-12-14-list-open-direct-lines/boundary.md.
DIRECT_FULL_AT = 30          # a view longer than this prints the oldest DIRECT_FULL_AT and the newest day, the rest to a file
DIRECT_RECENT_S = 86400      # every line opened within this is printed whatever the count
DIRECT_ROW_MAX = 150         # one row's width: the row's id is whole, the title is cut (the ledger holds the whole)
DIRECT_HEAD = "OPEN DIRECT LINES"
TRIAGE_CMD = "python3 src/RimMandrake/rimflow/cli.py direct triage"


def open_direct(world, seat="BENCH"):
    """-> [item]: the seat's open direct lines marked `mine`, oldest first. The seat's are those it filed and those the
    Conductor filed `--for OWNER` under his words (the event then carries the OWNER seat). A line marked open or taken is a
    worker's and is not listed. Pure."""
    seats = {model.canonical(seat), "OWNER"}
    return sorted((i for i in world.items.values()
                   if getattr(i, "kind", None) == model.DIRECT_KIND and i.open and i.owner in seats
                   and getattr(i, "direct", None) and i.direct[2] == "mine"),
                  key=lambda i: (i.created_at or "", i.id))


def direct_suffix(world, seat="BENCH", now=None):
    """-> the banner's tail: ` · <n> open direct line(s), oldest <age>`, or "" when none are open."""
    now = model.epoch_now() if now is None else now
    lines = open_direct(world, seat)
    if not lines:
        return ""
    return " · %d open direct line%s (mine), oldest %s" % (len(lines), "" if len(lines) == 1 else "s",
                                                           _age(lines[0].created_at, now)[1])


def read_live_runs(runner=None):
    """-> ({item: [unit]}, None) for each run record that is launching or running with a unit that is not dead, or
    (None, cause) when the records could not be read: never an empty dict for a folder that could not be looked in. A run on
    another host reads live while its record says so (no ssh from a view). Reads every record of the folder, about 5 s."""
    try:
        if HERE not in sys.path:
            sys.path.insert(0, HERE)
        import detached_helper as DH
        out = {}
        for rec in DH.all_records(create=False):
            if rec.get("status") not in ("launching", "running") or \
                    (DH.unit_reading(rec, runner) if runner else DH.unit_reading(rec)) == "dead":
                continue
            out.setdefault(rec.get("item"), []).append(rec.get("unit"))
        return out, None
    except Exception as e:      # noqa: BLE001 - a record folder that cannot be read is could-not-look, never "no runs"
        return None, "%s: %s" % (type(e).__name__, e)


def direct_rows(world, seat="BENCH", now=None, runs=None):
    """-> [(item, age text, run text)] oldest first. runs: (map, cause) from read_live_runs (None: not read: `run?`)."""
    now = model.epoch_now() if now is None else now
    live = runs[0] if runs else None
    rows = []
    for i in open_direct(world, seat):
        units = (live or {}).get(i.id)
        run = "run?" if live is None else ("RUN LIVE" if units else "no run")
        rows.append((i, _age(i.created_at, now)[1], run, units))
    return rows


def direct_selected(rows, now=None):
    """-> (printed rows, whole list is longer): the DIRECT_FULL_AT oldest and every line opened in the last day."""
    now = model.epoch_now() if now is None else now
    if len(rows) <= DIRECT_FULL_AT:
        return rows, False
    keep = set(range(DIRECT_FULL_AT))
    for n, (i, _a, _r, _u) in enumerate(rows):
        e = model.iso_epoch(i.created_at) if i.created_at else None
        if e is not None and now - e <= DIRECT_RECENT_S:
            keep.add(n)
    return [r for n, r in enumerate(rows) if n in keep], True


def direct_row_text(row):
    i, age, run, units = row
    title = " ".join((i.title or "").split())
    head = "  %-5s %-8s %s  " % (age, run, i.id)
    return head + title[:max(0, DIRECT_ROW_MAX - len(head))]


def _direct_head(rows, runs):
    """-> (the head text up to the run state) shared by the block and the count line."""
    nlive = sum(1 for r in rows if r[2] == "RUN LIVE")
    state = ("run state: could not look (%s)" % runs[1]
             if runs is not None and runs[0] is None else
             "run state not read" if runs is None else "%d with a run live now, %d with none" % (nlive, len(rows) - nlive))
    return "%s (%d), yours until you close each (`rimflow direct close <ID> <sha | evidence>`)" % (DIRECT_HEAD, len(rows)), state


def direct_count_line(world, seat="BENCH", now=None, runs=None):
    """-> [one line] for the short wake: the count, the oldest line's age, the run state and the commands that list the
    lines and work them down. Empty when none are open."""
    now = model.epoch_now() if now is None else now
    rows = direct_rows(world, seat, now, runs)
    if not rows:
        return []
    head, state = _direct_head(rows, runs)
    return ["%s; oldest %s; %s; list them: python3 src/RimMandrake/rimflow/cli.py queue CONDUCTOR --owed; work them "
            "down: %s" % (head, rows[0][1], state, TRIAGE_CMD)]


def direct_block(world, seat="BENCH", now=None, runs=None, full_path=None):
    """-> [line]: the open direct lines, oldest first, for a wake or the owed view. Empty when none are open (nothing to
    say). More than DIRECT_FULL_AT: the oldest DIRECT_FULL_AT and every line of the last day, and the whole list goes to
    `full_path` (a path the caller names; its write failing is said, never silent). Pure but for that file."""
    now = model.epoch_now() if now is None else now
    rows = direct_rows(world, seat, now, runs)
    if not rows:
        return []
    shown, cut = direct_selected(rows, now)
    head, state = _direct_head(rows, runs)
    out = ["%s, oldest first; %s; %s" % (head, state, "work them down: " + TRIAGE_CMD)]
    out += [direct_row_text(r) for r in shown]
    if cut:
        where = ""
        if full_path:
            try:
                os.makedirs(os.path.dirname(full_path), exist_ok=True)
                with open(full_path, "w", encoding="utf-8") as f:
                    f.write("\n".join([out[0]] + [direct_row_text(r) for r in rows]) + "\n")
                where = ": the whole list is in %s" % full_path
            except OSError as e:
                where = ": the whole list could not be written (%s)" % type(e).__name__
        out.append("  … %d more lines older than a day and past the oldest %d%s" % (len(rows) - len(shown), DIRECT_FULL_AT, where))
    return out


def direct_full_path(seat="BENCH"):
    """-> where the whole list of a long view is written: a file of the dispatcher state folder."""
    if HERE not in sys.path:
        sys.path.insert(0, HERE)
    import doorbell
    return os.path.join(doorbell.state_dir(), "open_direct_lines.%s.txt" % seat)


def _blind(cause):
    c = str(cause or "").strip()
    return c if c.startswith("could not look") else "could not look (%s)" % (c or "no cause given")


def view(world, seat="BENCH", now=None, show_all=False, stops=None, asks=None, holds=None, mods=()):
    """-> [line]: the owed view, at most MAX_LINES unless `show_all`. Pure.
    stops, asks: (rows, cause) from conductor_stops.load and conductor_stops.asks (None: not read, no block).
    holds: (rows, cause) from read_holds (None: not read); mods: the names a hold can be on (known_mods). An item line
    whose wait or block names a hold that the store lists as no owner hold ends `STALE HOLD: <mod> (<store>)`; an owed
    line that names no trigger ends `NO TRIGGER`."""
    now = model.epoch_now() if now is None else now
    act, wait = split(world, seat, now)
    body = []
    hold_rows = holds[0] if holds is not None else None
    if holds is not None and hold_rows is None:
        body.append((None, "HOLDS: " + _blind(holds[1]) + "; no hold named below is checked against the store"))

    def marks(i, owed_line=False):
        out = ""
        if owed_line:
            t = trigger_text(i, now)
            out += "  NO TRIGGER" if t is None else ("  " + t if t not in ("wait", "check") else "")
        if hold_rows is not None:
            s = stale_holds(i, hold_rows, mods)
            out += ("  STALE HOLD: " + ", ".join(s)) if s else ""
        return out
    if stops is not None:       # the stops no program ends: the Conductor is told first (conductor_stops.py)
        rows, cause = stops
        if rows is None:
            body.append((None, "STOPS FOR YOU: " + _blind(cause)))
        elif rows:
            body.append((None, "STOPS FOR YOU (%d): no program ends these; you decide, or route to him" % len(rows)))
            for r in rows:
                body.append((r, "  %-6s %-15s %s  %s" % (r["age"], r["kind"], ",".join(r["items"]), r["why"])))
    if asks is not None:        # lane asks to him that nobody read against now (owner_queue lane-ask-filter)
        rows, cause = asks
        if rows is None:
            body.append((None, "ASKS TO READ: " + _blind(cause)))
        elif rows:
            body.append((None, "ASKS TO READ (%d): a lane ask to him; class it STALE (remove the route), NOT HIS "
                               "(route it to you) or HIS (`rimflow note <ID> --text \"ASK HIS: <why>\"`)" % len(rows)))
            for x in rows:
                body.append((x, "  %-6s %s  %s" % (x.get("age") or "age?", x["item"], " ".join(str(x["q"]).split())[:150])))  # cut-ok: a view line; the whole ask stays on the ticket
    for i in act:
        s, age = _age(i.created_at, now)
        late = "LATE" if s is not None and s > LATE_S else "    "
        extra = ("  for %s" % i.caused_by if i.caused_by else "") + \
                ("  (blocked: %s)" % (i.blocked_reason or "unexplained") if i.blocked else "")
        body.append((i, "  %-6s %s  %s  %s%s%s" % (age, late, i.id, _title(i), extra, marks(i, owed_line=True))))
    named = named_waits(world, seat, now)
    if named:
        nwin = sum(1 for i in named if window_act(i))
        body.append((None, "YOURS BY A WAIT (%d): a ticket whose dated wait names the Conductor; %d window act%s (one card: "
                           "a looser bar, his acts, a hold lift); a lane run takes each other one at its date"
                     % (len(named), nwin, "" if nwin == 1 else "s")))
        for i in named:
            e = model.iso_epoch(str(i.wait_until))
            body.append((i, "  %s%s  %s  %s: %s  [%s]%s" % ("PASSED " if e is not None and e <= now else "until ",
                                                           str(i.wait_until)[:10], i.id, _title(i), i.wait_reason,
                                                           "WINDOW ACT" if window_act(i) else "a run takes it", marks(i))))
    if wait:
        body.append((None, "WAITING (%d):" % len(wait)))
        for i in wait:
            body.append((i, "  %-6s %s  %s  until %s: %s%s" % (_age(i.created_at, now)[1], i.id, _title(i),
                                                               (i.wait_until or "?")[:10], i.wait_reason or "?",
                                                               marks(i))))
    head = banner(world, seat, now)
    if show_all or 1 + len(body) <= MAX_LINES:
        return [head] + [ln for _, ln in body]
    keep = body[:MAX_LINES - 2]
    if keep and keep[-1][0] is None:            # never end on a bare WAITING header
        keep = keep[:-1]
    more = sum(1 for i, _ in body if i is not None) - sum(1 for i, _ in keep if i is not None)
    return [head] + [ln for _, ln in keep] + ["… %d more: %s" % (more, ALL_CMD)]


def _replay_live(bind_env=False):
    """Replay the live ledger; raise FileNotFoundError when neither events.jsonl nor events/ exists."""
    if bind_env and os.environ.get("RIMFLOW_LEDGER"):   # a throwaway ledger, as cli._bind_paths reads it (shards beside it)
        model.EVENTS = os.environ["RIMFLOW_LEDGER"]
    led = os.path.dirname(model.EVENTS)
    if not (os.path.exists(model.EVENTS) or os.path.isdir(os.path.join(led, model.SHARD_DIR))):
        # no ledger at all is could-not-look, never "OWED 0" (a hook run with CLAUDE_PROJECT_DIR elsewhere replayed
        # an empty world and said 0; found by RIMMANDRAKE_SLIM_OPERATIONS_START_PACKAGE_HALF_IS_UNRELATED)
        raise FileNotFoundError("no ledger at %s" % led)
    return model.replay()


def safe_banner_and_items(seat="BENCH"):
    """-> (first line, {open owed id: (title, caused_by)} or None when the ledger could not be read), from one replay:
    the per-prompt hook (.claude/hooks/conductor_goodbye.py) needs both, the banner and what promise_scan.covered reads,
    so a promise an open owed item already tracks is not said again. A per-prompt caller must never fail."""
    try:
        w = _replay_live()
        act, wait = split(w, seat)
        return banner(w, seat), {i.id: (i.title or "", i.caused_by or "") for i in act + wait}
    except Exception as e:                      # noqa: BLE001 - said, never silent
        return "OWED view did not run (%s: %s): run `rimflow queue CONDUCTOR --owed`" % (type(e).__name__, e), None


WAKE_HEAD = "== what the Conductor OWES (rimflow queue CONDUCTOR --owed): act on these before anything else"


def wake_lines(repo, seat="CONDUCTOR", timeout=300):  # budget: class=rimflow
    """-> [line] for a wake (seat_restart.py wake, handoff.py --wake), printed right after the old window's last reply.
    Runs `cli.py queue <seat> --owed`; a view that cannot run says `did not run` and the wake goes on."""
    import subprocess
    cmd = [sys.executable, os.path.join(repo, "src", "RimMandrake", "rimflow", "cli.py"), "queue", seat, "--owed"]
    try:
        r = subprocess.run(cmd, cwd=repo, capture_output=True, text=True, timeout=timeout)
        out = (r.stdout or "").rstrip()
        if r.returncode or not out:
            raise RuntimeError("exit %d: %s" % (r.returncode, (r.stderr or "").strip()))
    except Exception as e:                      # noqa: BLE001 - said, never silent
        return ["", WAKE_HEAD, "OWED view did not run (%s: %s). Run `rimflow queue CONDUCTOR --owed` yourself and say "
                "so to him in one line." % (type(e).__name__, e)]
    return ["", WAKE_HEAD] + out.splitlines()


# A handoff pointer (RIMMANDRAKE_REFUSE_HANDOFF_POINTER_WITHOUT_OWED_ID, spec §3 E4): `- `ID`` or the template's
# `- ID -- state` / `- ID — state`, on a line holding `NEXT:` (handoff.pointer_ids reads the same two shapes).
POINTER = re.compile(r"^- (?:`[A-Z][A-Z0-9_]+`|[A-Z][A-Z0-9_]+ (?:--|\u2014|\u2013) )")
LIST_OR_HEAD = re.compile(r"^\s*(?:[-*+]\s|\d+[.)]\s|#|<!--)")    # a new bullet (any marker, any depth), heading or comment
CITED = re.compile(r"(?<![A-Za-z0-9_])[A-Z][A-Z0-9_]{2,}(?![A-Za-z0-9_])")


def pointer_bullets(text):
    """-> [(first line number, bullet text)] for each pointer, its continuation lines folded in: in the 17:27 Conductor
    handoff of 2026-11-18, 5 of 6 pointers wrapped their `NEXT:` onto a later line (handoff._bullets folds the same
    way). A blank line, a heading or a new bullet ends one."""
    out, cur = [], None
    for n, line in enumerate((text or "").splitlines(), 1):
        if cur is not None and line.strip() and not LIST_OR_HEAD.match(line):
            cur[1] += " " + line.strip()
            continue
        if cur is not None:
            out.append(tuple(cur))
            cur = None
        if POINTER.match(line):
            cur = [n, line]
    if cur is not None:
        out.append(tuple(cur))
    return [(n, b) for n, b in out if "NEXT:" in b]


def check_pointers(text, world):
    """-> [(line number, reason)] for each pointer that cites no open owed id, or cites a closed one. Pure: a validator
    that writes nothing. Any id in the pointer's bullet counts, its own included; a cited owed id that is no longer open
    refuses the pointer even beside an open one (the act it named is done: drop the pointer, or file the new act)."""
    bad = []
    for n, line in pointer_bullets(text):
        owed = [world.items[i] for i in dict.fromkeys(CITED.findall(line)) if i in world.items
                and is_owed(world.items[i])]
        closed = [i for i in owed if not i.open]
        if closed:
            bad.append((n, "; ".join("owed %s is closed (%s): drop the pointer, or file the new act and cite it"
                                     % (i.id, i.state) for i in closed)))
        elif not owed:
            bad.append((n, "no owed id: file the act (`rimflow file <ID> --for BENCH --kind owed --title \"<the act>\" "
                           "--caused-by <item>`), then cite it on this line (no act owed? write it as prose, not a `- `ID` … NEXT:` pointer)"))
    return bad


def check_pointers_main(path):
    """`owed.py check-pointers <handoff.md>`: 0 every pointer cites an open owed id (or there are none), 1 one or more
    do not (one line each), 2 could not look (the file or the ledger unreadable; nothing was judged)."""
    try:
        text = open(path, encoding="utf-8").read()
    except (OSError, UnicodeDecodeError) as e:
        print("check-pointers could not look: %s unreadable (%s)" % (path, e))
        return 2
    try:
        world = _replay_live(bind_env=True)
    except Exception as e:                      # noqa: BLE001 - said, never silent
        print("check-pointers could not look: the ledger did not replay (%s: %s)" % (type(e).__name__, e))
        return 2
    bad = check_pointers(text, world)
    lines = text.splitlines()
    for n, why in bad:
        print("%s:%d: %s\n    %s" % (path, n, why, lines[n - 1].strip()[:160]))  # cut-ok: terminal display
    n_ptr = len(pointer_bullets(text))
    print("check-pointers: %d pointer(s), %d refused" % (n_ptr, len(bad)) if bad or n_ptr else
          "check-pointers: no pointers in %s" % path)
    return 1 if bad else 0


def _lane_attempts(lane_dir=None):
    """-> {item: [attempt]} from the Workshop lane's state.json. Raises when it cannot be read (could not look)."""
    import json
    if lane_dir is None:
        lane_dir = os.environ.get("RM_LIST_DISPATCH_DIR")
        if not lane_dir:
            if HERE not in sys.path:
                sys.path.insert(0, HERE)
            import doorbell     # the same folder list_dispatch.sdir reads
            lane_dir = os.path.join(doorbell.state_dir(), "list_dispatch")
    with open(os.path.join(lane_dir, "state.json"), encoding="utf-8") as f:
        st = json.load(f)
    return {k: (v or {}).get("attempts") or [] for k, v in (st.get("items") or {}).items()}


def take_check_main(world=None, lane_dir=None, now=None, seat=None):
    """`take_check.py` (the item's outcome check): 0 no wait that names the Conductor sits past its date untaken (a lane run since the date,
    or a `WINDOW ACT:` note since the wait), 1 one or more do (one line each), 2 could not look (the ledger or the
    lane's state.json unreadable; nothing was judged)."""
    try:
        if world is None:
            world = _replay_live(bind_env=True)
        attempts = _lane_attempts(lane_dir)
    except Exception as e:                      # noqa: BLE001 - said, never silent
        print("take-check could not look: %s: %s" % (type(e).__name__, e))
        return 2
    late = take_late(world, attempts, seat, now)
    for i in late:
        print("UNTAKEN  %s  passed %s: %s" % (i.id, str(i.wait_until)[:10], " ".join(str(i.wait_reason).split())[:200]))  # cut-ok: a terminal line; the reason stays on the ticket
    print("take-check: %d wait(s) that name the Conductor passed with no take run and no WINDOW ACT: note" % len(late)
          if late else "take-check: every passed wait that names the Conductor was taken by a run or is a window act")
    return 1 if late else 0


if __name__ == "__main__":
    if sys.argv[1:2] == ["check-pointers"]:
        if len(sys.argv) != 3:
            print("usage: owed.py check-pointers <handoff.md>")
            sys.exit(2)
        sys.exit(check_pointers_main(sys.argv[2]))
    if sys.argv[1:] not in ([], ["--all"]):     # an unknown verb (the retired sync-sources too) never reads as a view
        print("owed.py: unknown command %r. Commands: owed.py [--all] | owed.py check-pointers <handoff.md> (the take check "
              "is take_check.py). The Dispatcher "
              "files no owed item (design/specs/2026-11-23-owed-sources-retired/boundary.md)" % " ".join(sys.argv[1:]))
        sys.exit(2)
    try:
        w = _replay_live(bind_env=True)
    except Exception as e:                      # noqa: BLE001 - said, never silent
        print("owed.py could not look: %s: %s" % (type(e).__name__, e))
        sys.exit(2)
    print("\n".join(view(w, show_all="--all" in sys.argv)))
