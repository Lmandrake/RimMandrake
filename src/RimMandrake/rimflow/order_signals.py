#!/usr/bin/env python3
"""order_signals.py: the four facts that suspect an order between a new ticket and an open one, and their replay.

Item RIMMANDRAKE_ASK_ORDER_AT_FILING_WHEN_FACTS_SUSPECT_ONE; page
design/specs/2026-11-30-file-carries-its-order/boundary.md; selftest selftest_order_signals.py. Why: on 2026-11-30 the
account-plan ticket of the control store was filed at 09:39Z with no order; its wait and block came at 10:15Z and
10:16Z, after Codex had taken it. `rimflow file --blocked-on` lets a filer state the order in the same act; this module
makes the filer think of it. All deterministic: no model judges an order.

The four signals (`signals`):
  shared-files   the new ticket's `## refs` name a file that an open ticket's refs also name.
  reads-made     the new ticket's outcome check reads a path that does not exist, and an open ticket's refs or check
                 name that path (a check that reads what another ticket makes).
  named-ticket   the new ticket's title or prose holds the id of an open ticket.
  step-in-set    an earlier ticket of the same filing run has the same `--caused-by` parent, and a title of the set
                 holds a step word with a number ("step 2", "group 3").

    python3 src/RimMandrake/rimflow/order_signals.py replay [--days 14] [--json]   the table of each signal over the
                                                                                    filings of the last N days
"""
import argparse
import collections
import json
import os
import re
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

SIGNALS = ("shared-files", "reads-made", "named-ticket", "step-in-set")
# The three control store tickets of 2026-11-30 that the spec names (the failure that happened).
CONTROL_STORE = ("RIMMANDRAKE_RESTORE_STORE_FROM_ACTS_FILE_BEFORE_ANY_MOVE",
                 "RIMMANDRAKE_SEND_STORE_ACTS_TO_DAILY_DIGEST_WITH_UNDO",
                 "RIMMANDRAKE_MOVE_ACCOUNT_PLAN_INTO_STORE_ACCT_STAYS_UNDO_TESTED")

# A ticket as the signals read it. `checks` holds the outcome check and each shape part's check; `refs` the files of
# its `## refs`; `unit` the filing run (RM_ROLE_UNIT), or None for a window.
Ticket = collections.namedtuple("Ticket", "id title prose refs checks caused_by unit")
# kind: one of SIGNALS; other: the open ticket (for step-in-set, the earlier ticket of the set); evidence: one line.
Signal = collections.namedtuple("Signal", "kind other evidence")

_ID = re.compile(r"\b[A-Z][A-Z0-9]*(?:_[A-Z0-9]+){2,}\b")
_STEP = re.compile(r"\b(?:step|group|phase|wave|part)\s+\d+\b", re.I)
# A repo path in a cmd: check: a token under one of the repo's top folders, or with a folder and a file suffix.
_PATH = re.compile(r"(?<![\w/.-])((?:src|design|infrastructure|skills|world|Transient)/[\w./-]+"
                   r"|[\w.-]+/[\w./-]*\.\w{1,5})\b")


def refs_of(prose):
    """-> the set of repo paths in the `## refs` section of an item's prose (lines `file: <path>`)."""
    out, inside = set(), False
    for line in (prose or "").splitlines():
        if line.startswith("## "):
            inside = line[3:].strip().lower() == "refs"
            continue
        if inside:
            m = re.match(r"\s*[-*]?\s*file:\s*`?([^`\s]+)`?", line)
            if m:
                out.add(m.group(1).strip().rstrip(".,;"))
    return out


def check_paths(check):
    """-> the set of repo paths that one outcome check reads (list_effect's forms)."""
    check = (check or "").strip()
    for pre in ("path-has:", "path-lacks:"):
        if check.startswith(pre):
            return {check[len(pre):].split("::", 1)[0].strip()}
    if check.startswith("cmd:"):
        return {m.group(1).rstrip(".,;:") for m in _PATH.finditer(check[4:])}
    return set()


def step_words(text):
    """-> the step words with a number in a text ("step 2", "group 3")."""
    return [m.group(0) for m in _STEP.finditer(text or "")]


def signals(new, open_tickets, exists, siblings=()):
    """-> [Signal] for a new Ticket against the open Tickets (the new one itself is skipped).

    `exists(path)` -> True when the path exists (the check root at a filing; the git history at a replay).
    `siblings`: earlier Tickets of the same filing run.
    The result lists each (kind, other) once, in the order of SIGNALS then of `open_tickets`."""
    out, seen = [], set()

    def add(kind, other, evidence):
        if (kind, other) not in seen:
            seen.add((kind, other))
            out.append(Signal(kind, other, evidence))

    text = "%s\n%s" % (new.title or "", new.prose or "")
    ids = set(_ID.findall(text)) - {new.id}
    missing = set()
    for c in new.checks or ():
        missing |= {p for p in check_paths(c) if not exists(p)}
    opens = [t for t in open_tickets if t.id != new.id]
    for t in opens:
        both = sorted(set(new.refs or ()) & set(t.refs or ()))
        if both:
            add("shared-files", t.id, "both name %s in ## refs" % ", ".join(both))
    if missing:
        for t in opens:
            named = set(t.refs or ())
            for c in t.checks or ():
                named |= check_paths(c)
            hit = sorted(missing & named)
            if hit:
                add("reads-made", t.id, "the new check reads %s, which does not exist yet; %s names it"
                    % (", ".join(hit), t.id))
    for t in opens:
        if t.id in ids:
            add("named-ticket", t.id, "the new ticket names %s%s"
                % (t.id, " (its --caused-by parent)" if t.id == new.caused_by else ""))
    if new.caused_by:
        sibs = [s for s in siblings if s.caused_by == new.caused_by and s.id != new.id]
        # titles only: read with the prose, it fired on 72 filings and 51 never got a block (a spec's "Part 1");
        # titles only, 23 and 14 (the replay of 2026-11-30)
        words = step_words(new.title)
        for s in sibs:
            words += step_words(s.title)
        if sibs and words:
            for s in sibs:
                add("step-in-set", s.id, "the same run filed %s under %s; step words: %s"
                    % (s.id, new.caused_by, ", ".join(sorted(set(w.lower() for w in words)))))
    return out


# ------------------------------------------------------------------------------------------------- the filing (Part 2)

# The signals that return a filing to its filer. The replay of 2026-11-30 (the ORDER SIGNALS REPLAY note on the item)
# built these two; shared-files (0 of 250 firings got a block) and named-ticket (fires on 24% of all filings) are
# measured only, with their numbers on the page's polish.md.
RETURNS = ("reads-made", "step-in-set")
# A window has no run unit: its filings of one seat within this hour are one run (step-in-set).
# budget: danger=a window's unrelated filings read as one set, and a filing is returned for no set;
# budget: ends no work: a filing of the window more than an hour later starts a new run
WINDOW_RUN_S = 3600
INDEPENDENT_NOTE = "INDEPENDENT:"   # a note that says, after the filing, why a ticket of a set needs no order


def _file_events(events):
    return [e for e in events if e.get("event") == "file"]


def run_siblings(events, unit, seat, caused_by, now):
    """-> [Ticket] filed earlier by the same run under the same `--caused-by` parent. A unit names the run; with none,
    the run is the seat's filings with no unit within WINDOW_RUN_S."""
    if not caused_by:
        return []
    import model
    out = []
    for e in _file_events(events):
        if e.get("caused_by") != caused_by:
            continue
        if unit:
            if e.get("role_unit") != unit:
                continue
        elif e.get("role_unit") or e.get("seat") != seat or now - model.epoch(e["ts"]) > WINDOW_RUN_S:
            continue
        out.append(Ticket(e["id"], e.get("title"), "", frozenset(), (), caused_by, unit))
    return out


def open_tickets(world, prose_of):
    """-> [Ticket] of the open items of a world, with their refs and checks."""
    out = []
    for it in world.items.values():
        if it.open:
            p = prose_of(it.id)
            out.append(Ticket(it.id, it.title, p, frozenset(refs_of(p)), _checks_of(it), it.caused_by, None))
    return out


def at_filing(new, world, events, exists, unit, seat, prose_of, now=None):
    """-> [Signal] of the RETURNS kinds for a filing about to be written (`rimflow file` with no order). The open
    tickets are read only when the new check reads a path that does not exist (the only signal that needs them)."""
    now = time.time() if now is None else now
    sibs = run_siblings(events, unit, seat, new.caused_by, now)
    missing = any(not exists(p) for c in new.checks or () for p in check_paths(c))
    opens = open_tickets(world, prose_of) if missing else []
    return [s for s in signals(new, opens, exists, sibs) if s.kind in RETURNS]


def return_text(iid, sigs):
    """-> the text that returns a filing to its filer: the evidence and the two ways to pass."""
    others = list(dict.fromkeys(s.other for s in sigs))
    lines = ["ORDER SUSPECTED, NOT FILED: %s states no order, and the facts suspect one:" % iid]
    lines += ["  %s: %s" % (s.kind, s.evidence) for s in sigs]
    lines += ["File it again with one of these (a fault of form: repair it now, in this run):",
              "  --blocked-on %s      it follows that ticket (repeat the flag for several)" % others[0]]
    lines += ["  --blocked-on %s" % o for o in others[1:]]
    lines += ['  --independent "<why no order is needed>"']
    return "\n".join(lines)


def note_text(sigs):
    """-> the note that the owner's or the Conductor's filing carries in place of a return."""
    return "ORDER SUSPECTED: filed with no order; %s. Add one with `rimflow block <ID> --on <ITEM>` if it follows." % (
        "; ".join("%s: %s" % (s.kind, s.evidence) for s in sigs))


def unordered_sets(events, unit):
    """-> [(parent, [ids])]: the run `unit` filed two or more tickets under one `--caused-by` parent, and these have
    neither an order (a block that names an item, on it or on another ticket naming it) nor `--independent` (or a
    note on it that starts INDEPENDENT:). A note that starts INDEPENDENT: on the parent, by the same run, covers the
    whole set in one act (the replay of 2026-11-30: 133 of 670 filing runs filed such a set, mostly findings)."""
    if not unit:
        return []
    groups = collections.OrderedDict()
    for e in _file_events(events):
        if e.get("role_unit") == unit and e.get("caused_by"):
            groups.setdefault(e["caused_by"], []).append(e)
    ordered, whole = set(), set()
    for e in events:
        ev = e.get("event")
        if ev == "block" and (e.get("on") or e.get("also_on")):
            ordered.add(e.get("id"))
            ordered.add(e.get("on"))
            ordered.update(e.get("also_on") or ())
        elif ev == "file" and (e.get("independent") or "").strip():
            ordered.add(e.get("id"))
        elif ev == "note" and str(e.get("text") or "").startswith(INDEPENDENT_NOTE):
            ordered.add(e.get("id"))
            if e.get("role_unit") == unit:
                whole.add(e.get("id"))
    out = []
    for parent, fs in groups.items():
        ids = list(dict.fromkeys(f["id"] for f in fs))
        if len(ids) >= 2 and parent not in whole:
            left = [i for i in ids if i not in ordered]
            if left:
                out.append((parent, left))
    return out


def order_line(world, iid, written=()):
    """-> "order now: <id> waits on <...>; <...> waits on it": the world before the write, and the events just
    `written` (a block or wait of this ticket, a block of a ticket of its set), read together."""
    it = world.items.get(iid)
    waits, dep = [], set()
    if it is not None and it.blocked and it.blocked_on:
        waits = [it.blocked_on] + list(it.blocked_also or ())
    if it is not None and it.wait_until:
        waits.append("its date %s" % it.wait_until)
    for o in world.items.values():
        if o.open and o.blocked and (o.blocked_on == iid or iid in (o.blocked_also or ())):
            dep.add(o.id)
    for e in written:
        ons = [e.get("on")] + list(e.get("also_on") or ()) if e.get("event") == "block" else []
        if e.get("id") == iid and e.get("event") == "block":
            waits = [o for o in ons if o]
        elif e.get("id") == iid and e.get("event") == "wait":
            waits.append("its date %s" % e.get("until"))
        elif iid in ons:
            dep.add(e.get("id"))
    after = ("%s waits on it" % ", ".join(sorted(dep))) if dep else "nothing waits on it"
    return "order now: %s waits on %s; %s" % (iid, ", ".join(dict.fromkeys(waits)) or "nothing", after)


def plan_problems(plan, known):
    """A `rimflow file-set` plan: {"tickets": [{"id", "for", "title", "blocked_on": [...] | "independent": "<why>",
    ...}], "caused_by", "not_now", "set"}. -> (problems, the ids in filing order: each predecessor first). A plan of two
    or more tickets states each edge (a ticket is ordered when it names a predecessor or one names it), or the word
    independent with a reason. `known`: the ids already filed."""
    tickets = plan.get("tickets") if isinstance(plan, dict) else None
    if not isinstance(tickets, list) or len(tickets) < 2:
        return ["a set is two or more tickets under \"tickets\" (one ticket: `rimflow file`)"], []
    probs, ids = [], []
    for i, t in enumerate(tickets):
        if not isinstance(t, dict) or not all((t.get(k) or "").strip() for k in ("id", "for", "title")):
            probs.append("ticket %d needs \"id\", \"for\" and \"title\"" % (i + 1))
            continue
        ids.append(t["id"])
    if probs:
        return probs, []
    dup = sorted({i for i in ids if ids.count(i) > 1})
    if dup:
        probs.append("an id is in the set twice: %s" % ", ".join(dup))
    old = [i for i in ids if i in known]
    if old:
        probs.append("already filed: %s" % ", ".join(old))
    inset, named, edges = set(ids), set(), {}
    for t in tickets:
        ons = t.get("blocked_on") or []
        ons = [ons] if isinstance(ons, str) else list(ons)
        edges[t["id"]] = [o for o in ons if o in inset]
        named.update(ons)
        bad = [o for o in ons if o not in inset and o not in known]
        if bad:
            probs.append("%s follows %s, which is neither in the set nor filed" % (t["id"], ", ".join(bad)))
        why = (t.get("independent") or "").strip()
        if ons and why:
            probs.append("%s states an edge and independent: give one" % t["id"])
    for t in tickets:
        if not edges[t["id"]] and not (t.get("blocked_on")) and t["id"] not in named \
                and not (t.get("independent") or "").strip():
            probs.append("%s states no edge and no independent: give it \"blocked_on\": [<ID>], or \"independent\": "
                         "\"<why no order is needed>\"" % t["id"])
    order, state = [], {}

    def visit(i, path):
        if state.get(i) == 2:
            return None
        if state.get(i) == 1:
            return path[path.index(i):] + [i]
        state[i] = 1
        for o in edges[i]:
            cyc = visit(o, path + [i])
            if cyc:
                return cyc
        state[i] = 2
        order.append(i)
        return None
    for i in ids:
        cyc = visit(i, [])
        if cyc:
            probs.append("cycle refused: %s" % " -> ".join(cyc))
            break
    return probs, (order if not probs else [])


# ------------------------------------------------------------------------------------------------- the replay (Part 1)

def prose_text(iid, model):
    """-> the item's prose as it stands on disk (live, then closed), "" when it has no prose file. A file that exists
    and cannot be read raises: it is not read as no prose."""
    path = model.item_path(iid)
    if not os.path.exists(path):
        return ""
    with open(path, encoding="utf-8") as fh:
        return fh.read()


def _checks_of(item):
    out = [item.effect] if item.effect else []
    for p in ((item.shape or {}).get("parts") or []):
        if p.get("effect"):
            out.append(p["effect"])
    return tuple(out)


def _git_missing(asks, root):
    """asks: {(ts, path)} -> the set of (ts, path) whose path did not exist on the root's history at ts."""
    if not asks:
        return set()
    utils = os.path.join(REPO, "src", "RimMandrake", "Utils")
    if utils not in sys.path:       # the replay only: the filing path needs nothing outside rimflow/
        sys.path.insert(0, utils)
    import time_budget
    revs = {}
    for ts in sorted({a[0] for a in asks}):
        r = subprocess.run(["git", "-C", root, "rev-list", "-1", "--before=%s" % ts, "HEAD"], capture_output=True,
                           text=True, timeout=time_budget.CALL_S)
        revs[ts] = r.stdout.strip()
    order = sorted(asks)
    lines = "".join("%s:%s\n" % (revs[ts], p) for ts, p in order if revs[ts])
    r = subprocess.run(["git", "-C", root, "cat-file", "--batch-check"], input=lines, capture_output=True, text=True,
                       timeout=time_budget.CALL_S)
    res = iter(r.stdout.splitlines())
    gone = set()
    for ts, p in order:
        if not revs[ts]:
            gone.add((ts, p))
            continue
        if next(res, "").endswith(" missing"):
            gone.add((ts, p))
    return gone


def replay(events, model, days=14, now=None, root=REPO, prose_of=None, true_within_s=86400, gone_fn=None):
    """Fold the ledger and compute the signals of every `file` event of the last `days` days against the tickets open
    at that moment. -> {"rows": [...], "table": {signal: counts}, "none": counts, "named": {id: [kinds]}, "filings": n}.

    A filing's true order: a block on that ticket that names an item, within `true_within_s` of its filing (the same
    act included). `prose_of(iid)` -> the prose text now (the prose at filing time is not in the ledger: refs and prose
    are read as they stand today). `gone_fn({(ts, path)})` -> the pairs whose path did not exist at ts (default: the
    git history of `root`)."""
    now = now or time.time()
    cut = now - days * 86400
    prose_of = prose_of or (lambda iid: prose_text(iid, model))
    pcache = {}

    def prose(iid):
        if iid not in pcache:
            pcache[iid] = prose_of(iid)
        return pcache[iid]

    tcache = {}

    def ticket(it, unit=None):
        key = (it.id, it.effect, repr(it.shape) if it.shape else None)
        t = tcache.get(key)
        if t is None:
            p = prose(it.id)
            t = tcache[key] = Ticket(it.id, it.title, p, frozenset(refs_of(p)), _checks_of(it), it.caused_by, unit)
        return t

    # 1. which paths each in-window filing's check reads, so one git call answers "did it exist then"
    asks = set()
    for ev in events:
        if ev.get("event") == "file" and model.epoch(ev["ts"]) >= cut and ev.get("effect"):
            for p in check_paths(ev["effect"]):
                asks.add((ev["ts"], p))
    gone = gone_fn(asks) if gone_fn else _git_missing(asks, root)

    rows, runs = [], collections.defaultdict(list)

    def observe(ev, world, ok):
        if not ok or ev.get("event") != "file" or model.epoch(ev["ts"]) < cut:
            return
        it = world.items.get(ev["id"])
        if it is None:
            return
        unit = ev.get("role_unit") or "%s/%s" % (ev.get("seat"), ev["ts"][:13])   # a window: one hour, one seat
        new = ticket(it, unit)
        opens = [ticket(o) for o in world.items.values() if o.open and o.id != it.id]
        ts = ev["ts"]
        sigs = signals(new, opens, lambda p: (ts, p) not in gone, siblings=runs[unit])
        runs[unit].append(new)
        rows.append({"id": it.id, "ts": ts, "seat": ev.get("seat"), "signals": [s._asdict() for s in sigs]})

    model.replay(events, observe=observe)

    blocks = collections.defaultdict(list)
    for ev in events:
        if ev.get("event") == "block" and (ev.get("on") or ev.get("also_on")):
            blocks[ev["id"]].append((model.epoch(ev["ts"]), {ev.get("on")} | set(ev.get("also_on") or ())))
    table = {k: collections.Counter() for k in SIGNALS}
    none = collections.Counter()
    named = {}
    for r in rows:
        t0 = model.epoch(r["ts"])
        bl = blocks.get(r["id"], [])
        soon = [b for b in bl if b[0] - t0 <= true_within_s]
        r["order"] = "within-1d" if soon else ("later" if bl else "never")
        ons = set().union(*[b[1] for b in bl]) if bl else set()
        kinds = sorted({s["kind"] for s in r["signals"]})
        if r["id"] in CONTROL_STORE:
            named[r["id"]] = kinds
        if not kinds:
            none["fired"] += 1
            none[r["order"]] += 1
        for k in kinds:
            table[k]["fired"] += 1
            table[k][r["order"]] += 1
            if ons & {s["other"] for s in r["signals"] if s["kind"] == k}:
                table[k]["block-names-it"] += 1
    return {"rows": rows, "table": {k: dict(v) for k, v in table.items()}, "none": dict(none), "named": named,
            "filings": len(rows), "days": days}


def table_text(res):
    """-> the replay table, one line a signal, as the ticket's note carries it."""
    lines = ["%d filings of the last %d days; true order = a block naming an item within 1 day of the filing."
             % (res["filings"], res["days"])]
    lines.append("signal | fired | blocked <=1d | blocked later | never blocked | the block names the signalled ticket")
    for k in SIGNALS:
        c = res["table"].get(k, {})
        lines.append("%s | %d | %d | %d | %d | %d" % (k, c.get("fired", 0), c.get("within-1d", 0), c.get("later", 0),
                                                     c.get("never", 0), c.get("block-names-it", 0)))
    c = res["none"]
    lines.append("no signal | %d | %d | %d | %d | -" % (c.get("fired", 0), c.get("within-1d", 0), c.get("later", 0),
                                                         c.get("never", 0)))
    for iid in CONTROL_STORE:
        lines.append("%s: %s" % (iid, ", ".join(res["named"][iid]) or "no signal") if iid in res["named"]
                     else "%s: not filed in the window" % iid)
    return "\n".join(lines)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("replay", help="the table of each signal over the filings of the last N days")
    r.add_argument("--days", type=int, default=14)
    r.add_argument("--json", action="store_true", help="every row, as JSON")
    a = ap.parse_args(argv)
    import model
    res = replay(model.read(), model, days=a.days)
    print(json.dumps(res, indent=1) if a.json else table_text(res))
    return 0


if __name__ == "__main__":
    sys.exit(main())
