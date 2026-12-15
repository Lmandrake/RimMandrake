#!/usr/bin/env python3
"""direct_triage.py: work down the open direct lines the Conductor parked (`rimflow direct triage [--dry-run]`).

Boundary: design/specs/2026-12-14-list-open-direct-lines/boundary.md, promise 7. Cause: the audit of 2026-12-14
(design/RimMandrake/rulings_audit_2026-12-14.md) found 104 open lines marked mine, many of them already done by a run or
by a later item, with the line never closed.

The command prints every open mine line (owed.open_direct) in five groups and closes only the first two, each with its
evidence:

  DONE         a run record of the line ended and its RESULT says `STATUS: DONE`. Closed with the one landed sha when
               exactly one stands and it owes no fresh read; with a one-line evidence text naming the run and the shas
               when none or several stand and none owes a read. A sha that owes its fresh read stays open, with the
               read command (the owner's card of 2026-12-05, "Code yes, the rest no"); a sha that cannot be read stays
               open with the cause (could not look is never "done").
  SUPERSEDED   a note or the title of the line says `superseded|replaced by <ID>` and <ID> is a done item, or a done
               item was filed `--caused-by` the line. Closed with that item.
  RUN LIVE     a run is live on it: never closed.
  RUN NOT DONE a run ended without STATUS: DONE: never closed.
  NO RUN EVER  no run record names the line: never closed; the Conductor decides each.

A line with no evidence is never closed: a line closed on a guess loses its promise a second time.
"""
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

GROUPS = ("DONE", "SUPERSEDED", "RUN LIVE", "RUN NOT DONE", "NO RUN EVER")
CLOSING = ("DONE", "SUPERSEDED")
STATUS_RX = re.compile(r"\bSTATUS:\s*(DONE|LEFT OPEN|BLOCKED)\b")
LANDED_RX = re.compile(r"\bLANDED:\s*([^\n]*)")
SHA_RX = re.compile(r"(?<![0-9A-Za-z])[0-9a-f]{7,40}(?![0-9A-Za-z])")
SUPER_RX = re.compile(r"\b(?:superseded|replaced)\s+by\s+(?:the\s+)?(?:item\s+)?`?([A-Z][A-Z0-9_]{8,})`?", re.I)
ID_RX = re.compile(r"[A-Z][A-Z0-9_]{8,}")


def shas_of(landed):
    """-> the commit shas a LANDED line names, in order, each once. A hex word with no digit is a word (`defaced`)."""
    out = []
    for s in SHA_RX.findall(landed or ""):
        if re.search(r"\d", s) and s not in out:
            out.append(s)
    return out


def result_text(rec):
    """-> the RESULT text of a finished run record: its out file's `result`, else the record's conductor_text. None when
    neither can be read (the run's end carries no result: an error exit, a kill)."""
    out = rec.get("out")
    if out:
        try:
            with open(out, encoding="utf-8") as f:
                r = json.load(f).get("result")
            if isinstance(r, str) and r.strip():
                return r
        except (OSError, ValueError, AttributeError):
            pass
    t = rec.get("conductor_text")
    return t if isinstance(t, str) and t.strip() else None


def run_facts(records, read=result_text):
    """-> {item: [fact]} oldest first. fact: unit, status (the record's), live (launching or running), word (the STATUS
    word of the result or None), shas, ended. Pure but for `read`."""
    out = {}
    for rec in records:
        item = rec.get("item")
        if not item:
            continue
        live = rec.get("status") in ("launching", "running")
        text = read(rec) if rec.get("status") == "finished" else None
        m = STATUS_RX.search(text or "")
        landed = LANDED_RX.search(text or "")
        out.setdefault(item, []).append({
            "unit": rec.get("unit"), "status": rec.get("status"), "live": live, "word": m.group(1) if m else None,
            "shas": shas_of(landed.group(1)) if landed else [], "at": rec.get("at") or 0})
    for facts in out.values():
        facts.sort(key=lambda f: f["at"])
    return out


def superseder(line, world, notes):
    """-> the id of a done item that supersedes the line, or None. Evidence: a note or the title says `superseded by` or
    `replaced by` <ID>, and <ID> is a done item; or a done item was filed `--caused-by` the line. A bare mention of a done
    item ("when X ends, do Y") is no evidence: X done does not do Y."""
    for text in [line.title or ""] + list(notes):
        for m in SUPER_RX.finditer(text):
            it = world.items.get(m.group(1).upper())
            if it is not None and it.id != line.id and it.state == "done":
                return it.id
    for it in world.items.values():
        if it.caused_by == line.id and it.state == "done":
            return it.id
    return None


def classify(line, facts, world, notes):
    """-> (group, evidence dict) for one open line. Pure. facts: the line's run facts."""
    if any(f["live"] for f in facts):
        return "RUN LIVE", {"units": [f["unit"] for f in facts if f["live"]]}
    done = [f for f in facts if f["status"] == "finished" and f["word"] == "DONE"]
    if done:
        return "DONE", {"fact": done[-1]}
    by = superseder(line, world, notes)
    if by:
        return "SUPERSEDED", {"by": by}
    if facts:
        return "RUN NOT DONE", {"last": facts[-1]}
    return "NO RUN EVER", {}


def triage(world, events, lines, facts, seat="BENCH"):
    """-> {group: [(line, evidence)]}, each oldest first. lines: owed.open_direct; events: the ledger events (for notes)."""
    ids = {i.id for i in lines}
    notes = {}
    for e in events:
        if e.get("event") == "note" and e.get("id") in ids and e.get("text"):
            notes.setdefault(e["id"], []).append(str(e["text"]))
    groups = {g: [] for g in GROUPS}
    for ln in lines:
        g, ev = classify(ln, facts.get(ln.id, []), world, notes.get(ln.id, []))
        groups[g].append((ln, ev))
    return groups


def close_plan(line, ev, group, read_owed, root):
    """-> (what to close with or None, why not). DONE: the sha or the evidence text; SUPERSEDED: the evidence text.
    read_owed(root, sha) -> (full, [paths owing a read]) as direct_line.read_owed; raises its CouldNotLook."""
    import direct_line as DL
    if group == "SUPERSEDED":
        return "superseded by %s (done)" % ev["by"], None
    f = ev["fact"]
    shas = f["shas"]
    for s in shas:
        try:
            _full, owed = read_owed(root, s)
        except DL.CouldNotLook as e:
            return None, "COULD NOT LOOK at %s: %s" % (s, e)
        if owed:
            return None, "READ OWED for %s: %s" % (s, DL.read_command(s, owed))
    if len(shas) == 1:
        return shas[0], None
    return "run %s ended STATUS: DONE; LANDED %s" % (f["unit"], ", ".join(shas) if shas else "none"), None


def run(world, events, seat, facts, closer, read_owed, root, dry_run=False, out=print, now=None):
    """Print the groups; close the first two (unless dry_run). closer(id, said) -> rc. -> {group: [line ids]} left open,
    and the closed ids, as (left, closed)."""
    import owed
    lines = owed.open_direct(world, seat)
    groups = triage(world, events, lines, facts, seat)
    closed, kept = [], {g: [] for g in GROUPS}
    out("direct triage: %d open direct lines marked mine (seat %s)%s" % (len(lines), seat, " [dry run: nothing closed]"
                                                                        if dry_run else ""))
    for g in GROUPS:
        rows = groups[g]
        out("\n== %s (%d)%s" % (g, len(rows), {
            "DONE": ": a run ended STATUS: DONE; closed with its sha or its evidence line",
            "SUPERSEDED": ": a done item took the work; closed with that item",
            "RUN LIVE": ": a run is on it now; never closed here",
            "RUN NOT DONE": ": a run ended and did not say DONE; never closed here: read its end, close or relaunch",
            "NO RUN EVER": ": no run was ever started on it; never closed here: decide each"}[g]))
        for ln, ev in rows:
            tag = ""
            if g in CLOSING:
                said, why = close_plan(ln, ev, g, read_owed, root)
                if said is None:
                    tag = "  STAYS OPEN: %s" % why
                elif dry_run:
                    tag = "  would close: %s" % said
                else:
                    rc = closer(ln.id, said)
                    if rc == 0:
                        closed.append(ln.id)
                        tag = "  CLOSED: %s" % said
                    else:
                        tag = "  STAYS OPEN: the close returned %s (%s)" % (rc, said)
                if not tag.startswith(("  CLOSED", "  would")):
                    kept[g].append(ln.id)
            elif g == "RUN NOT DONE":
                f = ev["last"]
                tag = "  last run %s: %s%s" % (f["unit"], f["status"], "" if not f["word"] else ", " + f["word"])
                kept[g].append(ln.id)
            elif g == "RUN LIVE":
                tag = "  %s" % ", ".join(ev["units"])
                kept[g].append(ln.id)
            else:
                kept[g].append(ln.id)
            out("  %s  %s  %s%s" % (owed._age(ln.created_at, now if now is not None else owed.model.epoch_now())[1],
                                    ln.id, " ".join((ln.title or "").split())[:90], tag))
    out("\nRESULT: open before %d; closed now %d; open after %d (%d with no run ever)"
        % (len(lines), len(closed), len(lines) - len(closed), len(kept["NO RUN EVER"])))
    return kept, closed
