#!/usr/bin/env python3
"""start_check.py: the one answer to "may work start on this ticket now, and if not, why".

A ticket is parked by a block that holds whose blocker is still open (`waits_on`), by a block that holds with no open
blocker (`blocked`), or by a dated wait (`rimflow wait`) whose date is ahead or cannot be read (`waiting`). Whether a
block holds is priority.block_holds, the one rule of blocks; this module adds no rule of its own. A block takes
precedence over a wait.

A ticket marked to a provider (`rimflow provider <ID> --to codex`, `rimflow file ... --provider codex`; an ORDER when its
event carries his words, else a preference that work_router.stale_order lifts when the provider is out over a day) is parked
(`ordered`) for every starter that is not that provider, before any other park. A starter is "claude" unless it says
otherwise: the Codex lane asks with starter="codex", and a Claude run that acts on a provider's route for one ticket (the
Codex lane's lander) carries ROUTE_ENV. `--despite-park` never passes an order: the order is changed by its own verb.

Every program and ledger verb that starts, claims, continues or bundles work on a ticket asks this module: `rimflow
claim` and `rimflow start`, a hand launch (detached_helper.py), the ticket lane (list_dispatch.py), the Codex lane, the
list offer (list_home.py), the work bundle, the red fixer launch and the continuation of a LEFT OPEN run. The census of
selftest_start_check.py fails when one of them reads a park by its own code.

Two forms of one answer: `check(items, it, now)` over ledger Items, and `check_facts(d, now)` over the facts dict
that `facts()` writes (the form of the ticket lane's tick facts, which the Codex lane and the red fixer read).

Page: design/specs/2026-11-30-one-start-check/boundary.md. Item:
RIMMANDRAKE_SHARE_ONE_START_CHECK_EACH_LAUNCHER_READS_BLOCKS_ALONE.

    python3 src/RimMandrake/rimflow/start_check.py <ID>     # the answer for one ticket on this clone's ledger
"""
import collections
import datetime
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))

# kind: waits_on | blocked | waiting. why: one line. on: the open blockers (waits_on). reason: the block's or the
# wait's own reason. until: the wait's date in epoch seconds (waiting, when it can be read).
Park = collections.namedtuple("Park", "kind why on reason until")

FLAG = "--despite-park"
ENV = "RM_START_DESPITE_PARK"       # "<ID>: <why>": the Conductor's --despite-park at a hand launch, for that ticket
ROUTE_ENV = "RM_START_ROUTE"        # "<ID>: <provider>": this run acts on that provider's route for that one ticket
CLAUDE = "claude"                   # the starter of every launcher that does not name another


def _priority():
    up = os.path.dirname(HERE)
    if up not in sys.path:
        sys.path.insert(0, up)          # priority imports only as rimflow.priority
    from rimflow import priority as PR
    return PR


class _World(object):
    """The one field that priority.block_holds reads of a world: its items."""
    def __init__(self, items):
        self.items = items


def _items(x):
    """A world or its items -> its items."""
    return x if isinstance(x, dict) else x.items


def _epoch(v):
    """-> epoch seconds of a wait date (a number, a ledger stamp or an ISO date or time), or None."""
    if isinstance(v, bool):
        return None
    if isinstance(v, (int, float)):
        return float(v)
    try:
        return datetime.datetime.fromisoformat(str(v).replace("Z", "+00:00")).timestamp()
    except ValueError:
        return None


def block_facts(world, it, now):
    """-> (the open items that `it`'s block waits on, whether a block with no open blocker holds). `world` is a world
    or its items. Whether a block holds at all is priority.block_holds."""
    PR = _priority()
    w = _World(_items(world))
    if it is None or not PR.block_holds(w, it, now):
        return [], False
    waits = []
    for on in PR.block_ons(it):
        b = PR.follow(w, on)[0]
        if b is not None and b.state not in ("done", "dropped", "superseded") and b.id not in waits:
            waits.append(b.id)
    return waits, not waits


def dependency_reading(world, it, now, *, block_end_fn=None):
    """Read an open item's block and dated-wait state against the present ledger (`world`, `now`).

    Returns a dict with `kind`:
    - `clear`: an item-block whose predecessors all reached the requested level (or dropped with --release-dependents).
    - `dropped`: an item-block whose predecessor (directly or via supersession) was dropped without releasing dependents.
    - `no_end_wait`: a holding block with no open predecessor and no end event (`block_end_fn` returns None), or a
      dated wait whose date cannot be read.
    - `parked`: a holding block or dated wait that names a valid end event.
    - `none`: neither blocked nor waiting.
    """
    PR = _priority()
    w = _World(_items(world))
    if it is None or not getattr(it, "open", True):
        return {"kind": "none"}
    if getattr(it, "blocked", False):
        bkind = PR.block_kind(it)
        ons = list(PR.block_ons(it))
        until = getattr(it, "blocked_until", None) or "done"
        if bkind == "item" and ons:
            fe = PR.frontier_entry(w, it)
            if fe is not None and fe[0] == "satisfied":
                rel = PR.release_reason(w, it, now) or ("blocker reached %s: %s" % (until, ", ".join(ons)))
                blockers = []
                for on in ons:
                    b, _ = PR.follow(w, on)
                    blockers.append({"on": on, "resolved": b.id if b else on, "state": b.state if b else "unknown"})
                return {"kind": "clear", "ons": ons, "until": until, "reason": rel, "blockers": blockers}
            if fe is not None and fe[0] == "confirm":
                b = fe[1]
                if b is not None and getattr(b, "state", None) == "dropped" and not PR.ended_by_drop(b):
                    return {"kind": "dropped", "blocker": b.id, "blocker_state": "dropped",
                            "ons": ons, "until": until}
        waits, blocked_no_open = block_facts(w, it, now)
        if waits:
            return {"kind": "parked", "wait_kind": "waits_on", "waits_on": waits}
        if blocked_no_open:
            end = block_end_fn(it) if block_end_fn is not None else None
            if block_end_fn is not None and end is None:
                return {"kind": "no_end_wait", "wait_kind": "block",
                        "blocked_kind": getattr(it, "blocked_kind", None) or "none",
                        "reason": getattr(it, "blocked_reason", None) or "no reason given"}
            return {"kind": "parked", "wait_kind": "block", "end": end}
    wu = getattr(it, "wait_until", None)
    if wu not in (None, ""):
        e = _epoch(wu)
        if e is None:
            return {"kind": "no_end_wait", "wait_kind": "wait",
                    "bad_date": wu, "wait_at": getattr(it, "wait_at", None),
                    "reason": getattr(it, "wait_reason", None) or "no reason given"}
        if e > now:
            return {"kind": "parked", "wait_kind": "wait", "until": e}
    return {"kind": "none"}


def facts(items, it, now):
    """-> the facts of a park, in the form of the ticket lane's tick facts: waits_on, blocked, blocked_reason,
    wait_until (epoch seconds or None), wait_reason, wait_unreadable (why the wait date cannot be read, or None),
    provider (the provider the ticket is marked to, or None), provider_reason, provider_user (True when the mark is the
    user's order: his words on its event; else a preference the router may leave)."""
    if it is None:
        return {"waits_on": [], "blocked": False, "blocked_reason": None, "wait_until": None, "wait_reason": None,
                "wait_unreadable": None, "provider": None, "provider_reason": None, "provider_user": False}
    waits, blocked = block_facts(items, it, now)
    d = {"waits_on": waits, "blocked": blocked, "blocked_reason": getattr(it, "blocked_reason", None),
         "wait_until": None, "wait_reason": getattr(it, "wait_reason", None), "wait_unreadable": None,
         "provider": getattr(it, "provider", None), "provider_reason": getattr(it, "provider_reason", None),
         "provider_user": bool(getattr(it, "provider_user", False))}
    wu = getattr(it, "wait_until", None)
    if wu:
        e = _epoch(wu)
        if e is None:
            d["wait_unreadable"] = "its wait date %r cannot be read" % (wu,)
        else:
            d["wait_until"] = e
    return d


def _when(t):
    try:
        stamp = datetime.datetime.fromtimestamp(t, datetime.timezone.utc)
    except (OverflowError, OSError, ValueError):
        return "%s epoch seconds" % t
    return stamp.strftime("%Y-%m-%d %H:%M UTC")


def ordered_park(d, starter=None):
    """-> the `ordered` Park when the facts dict `d` orders its ticket to a provider that is not `starter` (default
    claude), else None."""
    d = d or {}
    want = str(d.get("provider") or "").strip().lower()
    who = str(starter or CLAUDE).strip().lower()
    if not want or want == who:
        return None
    r = d.get("provider_reason")
    return Park("ordered", "it is ordered to %s%s: a %s starter never takes it; it waits for %s" % (
        want, (" (%s)" % " ".join(str(r).split())) if r else "", who, want), (), r, None)


def check_facts(d, now, starter=None):
    """-> a Park when the facts dict `d` (the form of facts()) parks its ticket for `starter` (default claude), else
    None. A field that is absent reads as absent; a wait date may be epoch seconds or an ISO string. An order to
    another provider parks before any other park."""
    d = d or {}
    op = ordered_park(d, starter)
    if op is not None:
        return op
    waits = list(d.get("waits_on") or [])
    if waits:
        return Park("waits_on", "it waits on the open item(s) %s" % ", ".join(waits), tuple(waits),
                    d.get("blocked_reason"), None)
    if d.get("blocked"):
        r = d.get("blocked_reason") or "no reason given"
        return Park("blocked", "it is blocked: %s" % " ".join(str(r).split()), (), d.get("blocked_reason"), None)
    if d.get("wait_unreadable"):
        return Park("waiting", str(d["wait_unreadable"]), (), d.get("wait_reason"), None)
    wu = d.get("wait_until")
    if wu not in (None, ""):
        e = _epoch(wu)
        if e is None:
            return Park("waiting", "its wait date %r cannot be read" % (wu,), (), d.get("wait_reason"), None)
        if e > now:
            r = d.get("wait_reason") or "no reason given"
            return Park("waiting", "it waits until %s: %s" % (_when(e), " ".join(str(r).split())), (),
                        d.get("wait_reason"), e)
    return None


def passed_wait(d, now):
    """-> the date (epoch seconds) of a wait that has passed in the facts dict `d` (the form of facts()), else None. A
    wait still ahead, a date that cannot be read and an absent wait all read None. For a launcher that acts on a
    passed wait (a take run, a second look, a reshape): such a ticket is not parked, and this is its date. A launcher
    never reads the wait field by its own code."""
    wu = (d or {}).get("wait_until")
    if wu in (None, ""):
        return None
    e = _epoch(wu)
    return e if e is not None and e <= now else None


def check(items, it, now, starter=None):
    """-> a Park when `starter` (default claude) may not start work on `it` now, else None. `items`: a world or its
    items ({id: Item}); `it`: an Item of it, or None (an item not in the ledger: nothing parks it)."""
    return check_facts(facts(items, it, now), now, starter)


def may_start(items, it, now, starter=None):
    """-> (True, None) or (False, why)."""
    p = check(items, it, now, starter)
    return (True, None) if p is None else (False, p.why)


def route_of(iid, env=None):
    """-> the provider whose route this process acts on for ticket `iid` (ROUTE_ENV, "<ID>: <provider>"), else claude."""
    v = str((os.environ if env is None else env).get(ROUTE_ENV) or "")
    head, sep, prov = v.partition(":")
    if sep and head.strip() == iid and prov.strip():
        return prov.strip().lower()
    return CLAUDE


def refusal(iid, park, verb):
    """-> the refusal text of `verb` (claim, start, a hand launch) for a parked ticket: its blocker, and the ways to
    pass. An order to a provider is passed only by changing the order."""
    if park.kind == "ordered":
        return ("REFUSED: %s of %s: %s. Nothing passes an order, --despite-park included: change the order with "
                "`rimflow provider %s --to <claude|codex|gemini|none> --reason \"<why>\"`. Page: "
                "design/specs/2026-11-30-one-start-check/boundary.md." % (verb, iid, park.why, iid))
    lift = ("`rimflow unwait %s --reason \"<why the date no longer holds>\"`" % iid if park.kind == "waiting" else
            "`rimflow unblock %s --reason \"<why the block no longer holds>\"`" % iid)
    return ("REFUSED: %s of %s: the ticket is parked: %s. Pass by one of two ways: lift the park with %s, or give "
            "%s \"<why it starts anyway>\" (the Conductor window or the owner only; a launched run never gives it). "
            "Page: design/specs/2026-11-30-one-start-check/boundary.md." % (verb, iid, park.why, lift, FLAG))


def carried(iid, env=None):
    """-> the why of the Conductor's --despite-park that a hand launch carried to its run for ticket `iid`, or None."""
    v = str((os.environ if env is None else env).get(ENV) or "")
    head, sep, why = v.partition(":")
    if sep and head.strip() == iid:
        return why.strip() or None
    return None


def read_items():
    """-> the items of this clone's ledger. Raises when it cannot be read."""
    if HERE not in sys.path:
        sys.path.insert(0, HERE)
    import model
    return model.replay(model.read()).items


def main(argv=None):
    import time
    argv = sys.argv[1:] if argv is None else argv
    if len(argv) != 1:
        print(__doc__.strip().splitlines()[-1].strip())
        return 2
    items = read_items()
    p = check(items, items.get(argv[0]), time.time())
    print("%s: %s" % (argv[0], "may start" if p is None else "parked (%s): %s" % (p.kind, p.why)))
    return 0 if p is None else 1


if __name__ == "__main__":
    sys.exit(main())
