#!/usr/bin/env python3
"""form_fault.py — the one way a gate answers a fault of form (item RIMMANDRAKE_REPAIR_AT_THE_REFUSAL_NO_STOP_FOR_UNTIED_SHOES).

The ruling: design/RimMandrake/standing_rulings.md §A fault of form is repaired where it is found (owner, 2026-11-20
about 11:50 PM PST: "Any agent doing "something wrong" should be given the chance to fix it and redo it right now
without any delay. Period. No more large consequences for trivialities."). Promises and their tests:
design/specs/2026-11-21-repair-at-the-refusal/boundary.md (selftest_repair_at_refusal.py).

A fault of FORM is in how work is presented (a name, a flag, a missing paste, a missing section, a stale stamp, a file a
tool can make, a format). A fault of SUBSTANCE is in the work (the mod is wrong, the test is wrong, the run died, the
machine or an account failed without a plan). A WAIT ends by itself (a planned drain, a held bridge, his hold on a
game) and counts nothing.

Two routes, in this order:
  repaired(what, how, event=None)   the tool repaired the input itself: one NOTE line, the note on the event, go on (exit 0)
  refusal(what, repair)             only the agent can repair it: the text names the exact repair; the agent does it and
                                    repeats the act at once (BRIEF_LINE teaches every launched agent this)
A program caller (the tick) never sends a refused input again unchanged: it launches one repair run with the refusal
as its brief (maturation_dispatch.form_repair_step).

The fault loop's one principle: only a run that STARTED and DIED is a fault of substance (run_void.system_cause). A
launch that never started was refused before any work began: that is a fault of form, whatever gate said no, and it is
repaired, never counted. The only exception is a wait (maturation_autonomy.wait_refusal: a planned drain, a held
bridge, a stop someone chose), which waits. There is no table of refusal kinds: a machine fault that stops a launch
also stops the repair run's launch, and that repair launcher, refused REPAIR_LAUNCH_MOST times, names the Conductor.
"""
import hashlib
import re
import sys

FORM_HEAD = "REFUSED (form): "
NOTE_HEAD = "NOTE (form, repaired): "
REPAIR_HEAD = "REPAIR: "
BRIEF_LINE = ("- A refusal that names its repair is an instruction: do the repair and repeat the act; never stop or hand "
              "off for it. A fault of form (a name, a flag, a missing paste, a stale stamp, a file a tool can make) is "
              "repaired where it is found and the work goes on "
              "(`design/RimMandrake/standing_rulings.md` §A fault of form is repaired where it is found).\n")


def repaired(what, how, event=None, stream=None):
    """Route 1: the tool repaired the input itself. Prints one NOTE line, appends {what, how} to event["form_notes"]
    (when an event dict is given) and returns the note. Never exits."""
    note = {"what": str(what), "how": str(how)}
    print("%s%s -> %s" % (NOTE_HEAD, what, how), file=stream or sys.stdout)
    if isinstance(event, dict):
        event.setdefault("form_notes", []).append(note)
    return note


def refusal(what, repair):
    """Route 2: the refusal text an agent can act on. A form refusal with no repair is not allowed: ValueError."""
    if not str(repair or "").strip():
        raise ValueError("a form refusal must name its repair (what to run or the text to add): %s" % what)
    return "%s%s\n%s%s" % (FORM_HEAD, what, REPAIR_HEAD, str(repair).strip())


def repair_of(text):
    """Return the full repair from a form refusal, or the REPAIR line from surrounding text."""
    text = str(text or "")
    m = re.search(r"^%s(.+)$" % re.escape(REPAIR_HEAD), text, re.M)
    if m and text.startswith(FORM_HEAD):
        return text[m.start(1):].strip()
    return m.group(1).strip() if m else None


def fault_class(text):
    """-> "wait" for a launch refusal whose cause ends by itself (maturation_autonomy.wait_refusal), else "form"."""
    import maturation_autonomy as AUT
    return "wait" if AUT.wait_refusal(text) else "form"


_NOISE = re.compile(r"\d{4}-\d\d-\d\dT[\d:.]+Z?|\b[0-9a-f]{7,40}\b|\b\d+(\.\d+)?\b|rm-[\w.-]+")


def fingerprint(text):
    """-> a short hash of a refusal with its times, hashes, numbers and unit names taken out: the same refusal on a
    later tick has the same fingerprint."""
    return hashlib.sha256(_NOISE.sub("#", str(text or "")).encode()).hexdigest()[:12]


def what_of(text, room=160):
    """-> the refusal's head for a status line: its first non-empty line after any 'its launch never started: '."""
    t = str(text or "").strip()
    t = re.sub(r"^its launch never started:\s*", "", t)
    first = next((ln.strip() for ln in t.splitlines() if ln.strip()), "")
    return first if len(first) <= room else first[:room - 1] + "…"


# ---- the tick's repair records (state.json mods.<Mod>.form_repairs / fault_repairs / auto_cleared) -----------------

OPEN = ("owed", "running")


def open_repair(s):
    """-> the mod's first open form repair (owed or running), or None."""
    return next((r for r in (s or {}).get("form_repairs") or [] if isinstance(r, dict) and r.get("state") in OPEN), None)


def landing(s):
    """-> the mod's newest form repair that ended done and whose fix the tick's code may not hold yet (sync_repairs marks
    it `landing`; `landed_at` ends it), or None. Not an open repair: it owes no run, its mod only waits."""
    reps = [r for r in (s or {}).get("form_repairs") or [] if isinstance(r, dict)]
    last = reps[-1] if reps else None
    return last if last and last.get("state") == "done" and last.get("landing") and not last.get("landed_at") else None


def owe_repair(s, text, where, now, book=None, key=None):
    """Record a form refusal on the mod's state s: one repair is owed for it (one open record per fingerprint).
    -> None, or the cause of ONE fault of substance when the same refusal came back after a finished repair run
    ("the repair of <what> did not hold"); a new repair is owed then too."""
    fp = fingerprint(text)
    reps = s.setdefault("form_repairs", [])
    for r in reps:
        if isinstance(r, dict) and r.get("fp") == fp and r.get("state") in OPEN:
            r["seen"] = int(r.get("seen") or 1) + 1
            return None
    held = next((r for r in reversed(reps) if isinstance(r, dict) and r.get("fp") == fp and r.get("state") == "done"),
                None)
    reps.append({"fp": fp, "what": what_of(text), "text": str(text), "where": where, "book": book, "key": key,
                 "at": now, "state": "owed", "unit": None, "item": None, "seen": 1,
                 **({"after": held.get("unit")} if held else {})})
    if held:
        return "the repair of %s did not hold (repair run %s ended; the same refusal came back): %s" % (
            what_of(text, 100), held.get("unit") or "?", what_of(text))
    return None



def core(text):
    """-> the fingerprint of the refusal itself: the text from its last "REFUSED" up to " | whole output" (the filed
    item, the run and the full-text path before and after it differ between mods). None when the text has no REFUSED:
    a free text is never matched across mods."""
    t = str(text or "")
    i = t.rfind("REFUSED")
    if i < 0:
        return None
    return fingerprint(t[i:].split(" | whole output", 1)[0].strip())


def share_repair(st, mod, rec):
    """A new owed record `rec` of `mod` whose refusal (core) another mod's repair already answers follows that repair:
    a running repair's unit (sync_repairs ends both records together), or an ended repair whose fix the code the tick
    runs does not hold yet (landing, with its tip). Without this the second mod starts a repair run for a fault already
    fixed (RIMMANDRAKE_REPAIR_EXPLOSIVEKNOCKBACK_FORM_REFUSAL_AT_RUN_THREE, 2026-12-12 4:07 AM PST: the same refusal as
    DirectSun's repair, whose fix cab58ca07b waited for the verified pointer). A repair already in the running code
    (landed_at) did not cover this mod: nothing is shared. -> the other mod's name, or None."""
    c = core(rec.get("text"))
    if not c:
        return None
    for other, s in ((st or {}).get("mods") or {}).items():
        if other == mod or not isinstance(s, dict):
            continue
        for r in reversed(s.get("form_repairs") or []):
            if not (isinstance(r, dict) and r.get("unit") and not r.get("shared_from") and core(r.get("text")) == c):
                continue
            keep = {k: r[k] for k in ("whole_job", "provider", "tip", "started_at", "ended_at") if r.get(k)}
            if r.get("state") == "running":
                rec.update(keep, state="running", unit=r["unit"], shared_from=other)
                return other
            if r.get("state") == "done" and r.get("landing") and not r.get("landed_at"):
                rec.update(keep, state="done", unit=r["unit"], landing=True, shared_from=other)
                return other
    return None

def _ended(rec, live=None):
    if not isinstance(rec, dict):
        return None          # could not look: the repair stays as it is
    if rec.get("status") == "finished":
        return True
    if live is not None:
        try:
            return live(rec) == "dead"
        except Exception:    # noqa: BLE001
            return None
    return False


def _killed(rec):
    """-> the Reading of an ended run whose outcome is classed and does not count (failure_class), else None. A run whose
    unit died with its finish never run is KILLED; a record with no result reads as before."""
    import failure_class as FC
    fc = FC.of_run(rec) if rec.get("status") == "finished" else FC.read(FC.KILLED, "its unit died, its finish never ran")
    return fc if fc.classed and not fc.counts else None


_WHOLE_PREFIXES = ("rm-gemini-job-", "rm-codex-job-", "whole-job:")
_WHOLE_VOID_OUTCOMES = ("void", "killed", "stalled", "hang guard")


def is_whole_repair(r):
    """-> True when repair record `r` tracks a routed whole-job run (Gemini/Codex) rather than a detached Claude run."""
    return isinstance(r, dict) and (bool(r.get("whole_job"))
                                    or str(r.get("unit") or "").startswith(_WHOLE_PREFIXES))


def _whole_repair_entry(r, whole_state):
    """-> the matching whole-job state dict (state, unit, outcome, never_started, why) for repair record `r`, or None."""
    if not isinstance(whole_state, dict) or whole_state.get("unread"):
        return None
    unit = str(r.get("unit") or "")
    item = r.get("item") or (unit[len("whole-job:"):] if unit.startswith("whole-job:") else None)
    items = whole_state.get("items") or {}
    if item and isinstance(items.get(item), dict):
        return items[item]
    for rec in items.values():
        if isinstance(rec, dict) and unit and rec.get("unit") == unit:
            return rec
    for row in whole_state.get("fleet") or []:
        if not isinstance(row, dict):
            continue
        if (item and row.get("item") == item) or (unit and row.get("unit") == unit):
            st = "sent" if row.get("status") == "running" else "whole_returned" if row.get("status") == "finished" else None
            if st:
                return {"state": st, "unit": row.get("unit"), "outcome": row.get("outcome"), "why": row.get("why")}
    return None


def sync_repairs(st, record, now, live=None, whole_state=None):
    """Mark each running repair (form and fault) whose run has ended `done`, or `void` when it was killed from outside; a fault repair that ended resets the mod's
    fault count (auto_cleared, read by run_void.faults: the tick's own reset, never a hand `clear`).
    Whole-job repairs (Gemini/Codex) are read from `whole_state` instead of detached_helper records.
    -> [(mod, kind, unit)] ended this call."""
    out = []
    for mod, s in ((st or {}).get("mods") or {}).items():
        if not isinstance(s, dict):
            continue
        for kind in ("form_repairs", "fault_repairs"):
            for r in s.get(kind) or []:
                if not (isinstance(r, dict) and r.get("state") == "running" and r.get("unit")):
                    continue
                if is_whole_repair(r):
                    entry = _whole_repair_entry(r, whole_state)
                    if not entry:
                        continue
                    estate = entry.get("state")
                    if estate == "queued":
                        continue
                    if estate == "sent":
                        if entry.get("unit"):
                            r["unit"] = entry["unit"]
                        continue
                    if estate != "whole_returned":
                        continue
                    ended_unit = entry.get("unit") or r.get("unit")
                    outcome = str(entry.get("outcome") or "").strip().lower()
                    if entry.get("never_started") and kind == "form_repairs":
                        r.update(state="owed", unit=None)
                        out.append((mod, kind, ended_unit))
                        continue
                    if entry.get("never_started") or outcome in _WHOLE_VOID_OUTCOMES:
                        r.update(state="void", ended_at=now,
                                 void="%s (%s)" % (outcome or "void", entry.get("why") or "whole job did not finish"))
                        out.append((mod, kind, ended_unit))
                        continue
                    r.update(state="done", ended_at=now)
                    if entry.get("unit"):
                        r["unit"] = entry["unit"]
                    if kind == "form_repairs":      # its fix acts once the tick's code holds it (landing)
                        r["landing"] = True
                    out.append((mod, kind, ended_unit))
                    if kind == "fault_repairs":
                        s.setdefault("auto_cleared", []).append(
                            {"at": now, "why": "the tick's repair run %s on the fault loop ended" % ended_unit})
                    continue
                rec = record(r["unit"])
                e = _ended(rec, live)
                if e:
                    fc = _killed(rec)
                    if fc:      # a run that died repaired nothing: no repair that did not hold, no reset of the count
                        r.update(state="void", ended_at=now, void="%s (%s)" % (fc.word, fc.why))
                        out.append((mod, kind, r["unit"]))
                        continue
                    r.update(state="done", ended_at=now)
                    if kind == "form_repairs":      # its fix acts once the tick's code holds it (landing)
                        r["landing"] = True
                    out.append((mod, kind, r["unit"]))
                    if kind == "fault_repairs":
                        s.setdefault("auto_cleared", []).append(
                            {"at": now, "why": "the tick's repair run %s on the fault loop ended" % r["unit"]})
    return out


def repair_brief(mod, records, kind="form"):
    """-> the brief of one repair run: the refusal (or the faults) whole, and what to do."""
    head = ("A gate on %s's pipeline path refused work for a fault of form, and the tick never sends a refused input "
            "again unchanged. Repair it where it was found, so the same act passes:" % mod) if kind == "form" else (
            "The fault loop (OPS_MATURATION_SYSTEM_FAULT_LOOP) tripped on %s: faults of substance (runs that died, "
            "machine or account failures) repeated. The evidence:" % mod)
    out = ["# Repair run: %s (%s)" % (mod, kind), "", head, ""]
    for r in records:
        out += ["## %s" % (r.get("where") or r.get("book") or "refusal"), "", "```", str(r.get("text") or r.get("cause")),
                "```", ""]
    out += [
        "Do, in this order:",
        "1. Find the gate that refused (search the refusal text under src/RimMandrake and .claude/hooks) and the "
        "caller that built the input.",
        "2. If the refusal names its repair (a `REPAIR:` line or a command in the text), do it." if kind == "form" else
        "2. Read the dead runs' records (detached_helper.py status --all; the unit names above) and find the cause.",
        "3. Fix the caller or the gate, test first (a selftest red on the parent, green on the fix), so the same act "
        "passes on the next tick. A gate that refuses a fault of form becomes repair-and-continue or names its repair "
        "(src/RimMandrake/rimflow/form_fault.py).",
        "4. Publish with ./publish and explicit paths. Do not stop, kill or disturb any live run; take no bridge.",
        "5. Close your item with the sha. If the fix is unknown or outside your tools, write a `LEFT OPEN:` note "
        "with the evidence; the Conductor reads it.",
        "",
        "The ruling: design/RimMandrake/standing_rulings.md §A fault of form is repaired where it is found.",
    ]
    return "\n".join(out) + "\n"
