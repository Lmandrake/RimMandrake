#!/usr/bin/env python3
"""ticket_close.py: close the open ticket whose outcome check holds, or whose alarm has read clear.

Page: design/specs/2026-12-27-stop-idle-machinery/boundary.md (tickets_* promises). No model, no launch. upkeep.py starts
one pass an hour in its own unit (rm-ticket-close.service), from the dispatch clone.

    ticket_close.py run [--apply]    one pass; closes only with --apply
    ticket_close.py status           the last pass, in lines

Per open ticket that has an outcome check (list_effect.py) or that an alarm rang, one decision:
    open     the check fails, or the alarm has not read clear since its newest ring
    held     a live lease or a live detached run holds the ticket: its run owns the close
    blind    the check could not be run, or whether a run holds the ticket could not be read
    closed   `rimflow close --no-code` with the check, the head sha and the output
    refused  `rimflow close` refused. The Conductor log says it once; the same close is not sent again until the ticket changes
Reading: <RM_DISPATCHER_STATE>/ticket_close/reading.json (RM_TICKET_CLOSE_DIR overrides the folder).
"""
import argparse
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
for _p in (HERE, os.path.join(REPO, "src", "RimMandrake", "Utils")):
    if _p not in sys.path:
        sys.path.insert(0, _p)
UNIT = "rm-ticket-close.service"
CLOSED = ("done", "dropped", "superseded")
# The live line of an alarm ticket closed on its clear reading: the next ring reopens the same id.
ALARM_ONCE_LINE = "once: alarm item; the alarm id reopens on a repeat"


def cdir():
    if os.environ.get("RM_TICKET_CLOSE_DIR"):
        return os.environ["RM_TICKET_CLOSE_DIR"]
    import doorbell
    return os.path.join(doorbell.state_dir(), "ticket_close")


def alarm_clear(it):
    """-> None when no alarm rang the ticket; False while its newest ring has no clear reading; else the clear reading's
    words. A ring of ops_watch clears on ops_watch's own note. A ring of the live sweep alone clears on the sweep's `kept`."""
    if not (getattr(it, "live_repeats", 0) or 0):
        return None
    note = getattr(it, "ring_clear_note", None)
    if note and note[1]:
        return note[1]
    kept = getattr(it, "ring_kept", None)
    if kept and not getattr(it, "ring_other", True):
        return "the live sweep read the promise kept at %s (%s)" % tuple(kept)
    return False


def decide(it, verdict, holder, now):
    """-> (decision, why, extra close arguments). Pure. verdict: the check's answer, None when the ticket has no check.
    holder: the unit of a live run on it, None, or an Exception when that could not be read."""
    import model as LM
    clear = alarm_clear(it)
    if verdict == "fails":
        return "open", "the check fails", {}
    if verdict not in ("holds", None):
        return "blind", "the check is unmeasured", {}
    if clear is False:
        return "open", "its alarm has not read clear since its newest ring", {}
    if verdict is None and clear is None:
        return "open", "no check and no alarm", {}
    if isinstance(holder, Exception):
        return "blind", "could not read whether a run holds it: %s: %s" % (type(holder).__name__, holder), {}
    if holder:
        return "held", "run %s is live on it" % holder, {}
    if LM.lease_status(it, now) == "live":
        return "held", "its lease is live", {}
    extra = {}
    if clear:
        extra["ring_class"] = "true-reading"
        if not getattr(it, "live", None):
            extra["live"] = ALARM_ONCE_LINE
    return "close", clear or "the check holds", extra


def live_holders():
    """-> {ticket: unit} of the live detached runs."""
    import detached_helper as DH
    return {r["item"]: r["unit"] for r in DH.all_records() if r.get("item") and r.get("status") in ("launching", "running")
            and DH.live_status(r) in ("launching", "running")}


def one_pass(apply, world, run_checks, holders, close, tell, now, d):
    """One pass. -> the reading. The callables stand in for the live ones in a selftest."""
    path = os.path.join(d, "reading.json")
    try:
        with open(path, encoding="utf-8") as f:
            previous = json.load(f)
        last = previous.get("refusals")
        if last is None:
            last = {iid: row for iid, row in (previous.get("tickets") or {}).items() if row.get("decision") == "refused"}
    except (OSError, ValueError):       # no pass yet, or a torn file: a refusal is then said a second time, never lost
        last = {}
    refusals = {}
    for iid, before in last.items():
        it = world.items.get(iid)
        if it is not None and it.state not in CLOSED and before.get("mark") == [getattr(it, "effect", None), len(it.history)]:
            refusals[iid] = before
    todo = {i: it for i, it in sorted(world.items.items())
            if it.state not in CLOSED and (getattr(it, "effect", None) or alarm_clear(it))}
    ran = run_checks([it.effect for it in todo.values() if getattr(it, "effect", None)])
    try:
        held = holders()
    except Exception as e:      # noqa: BLE001  could not look: no ticket closes on this pass
        held = e
    rows = {}
    for iid, it in todo.items():
        eff = getattr(it, "effect", None)
        verdict, out = (ran.get(eff) or ("unmeasured", "")) if eff else (None, "")
        what, why, extra = decide(it, verdict, held if isinstance(held, Exception) else held.get(iid), now)
        row = rows[iid] = {"decision": what, "why": why}
        if what != "close":
            if verdict in ("fails", "unmeasured"):
                row["out"] = " ".join(str(out).split())[:300]     # cut-ok: a status line; `list_effect.py check` prints it whole
            continue
        if iid in refusals:
            rows[iid] = refusals[iid]
            continue
        if not apply:
            row["decision"] = "would_close"
            continue
        mark = [eff, len(it.history)]
        rc, said = close(iid, ("outcome check holds: %s | output: %s" % (eff, " ".join(str(out).split())[:400] or "(none)"))  # cut-ok: the head of the output; the check prints it whole
                         if eff else "its alarm read clear: %s" % why, "ticket_close: %s" % why, True, **extra)
        if rc in (0, 4):        # 4: written, and its landing waits (list_effect.WRITTEN_NOT_LANDED)
            row["decision"] = "closed"
            continue
        row.update(decision="refused", why=str(said), mark=mark)
        refusals[iid] = row
        tell("%s: its work reads done, but `rimflow close` refused: %s" % (iid, said), now)
    rd = {"at": now, "apply": apply, "tickets": rows, "refusals": refusals}
    if apply:
        os.makedirs(d, exist_ok=True)
        with open(path + ".tmp", "w", encoding="utf-8") as f:
            json.dump(rd, f, indent=1)
        os.replace(path + ".tmp", path)
    return rd


def run(apply):
    import check_once
    import list_effect as LE
    import pipeline_pause as PP
    paused = PP.blocks(None, time.time())
    if paused:
        return {"at": time.time(), "apply": apply, "paused": str(paused), "tickets": {}}
    os.environ["RM_ROLE_UNIT"] = UNIT
    world, root = LE._world(), LE.check_root()
    return one_pass(apply, world, lambda texts: check_once.run_many(texts, root, world=world, write=apply)[0], live_holders,
                    LE.close_item, lambda text, now: LE.conductor_need(text, now, source="ticket_close"), time.time(), cdir())


def lines(rd):
    if rd.get("paused"):
        return ["paused: %s" % rd["paused"]]
    n = {}
    for r in rd["tickets"].values():
        n[r["decision"]] = n.get(r["decision"], 0) + 1
    return ["%-60s %-11s %s" % (i, r["decision"], " ".join(("%s %s" % (r["why"], r.get("out") or "")).split())[:160])  # cut-ok: a status line
            for i, r in sorted(rd["tickets"].items())] + ["%d tickets: %s" % (len(rd["tickets"]), ", ".join(
                "%s %d" % kv for kv in sorted(n.items())) or "none has a check or a clear alarm")]


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("run").add_argument("--apply", action="store_true")
    sub.add_parser("status")
    o = ap.parse_args(argv)
    if o.cmd == "run":
        import ledger_index
        ledger_index.share()
        rd = run(o.apply)
    else:
        try:
            with open(os.path.join(cdir(), "reading.json"), encoding="utf-8") as f:
                rd = json.load(f)
        except (OSError, ValueError) as e:
            print("UNMEASURED: %s" % e)
            return 2
    print("\n".join(lines(rd)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
