#!/usr/bin/env python3
"""form_fault.py — the one way a gate answers a fault of form (item RIMMANDRAKE_REPAIR_AT_THE_REFUSAL_NO_STOP_FOR_UNTIED_SHOES).

The ruling: design/RimMandrake/standing_rulings.md §A fault of form is repaired where it is found (owner, 2026-11-20
about 11:50 PM PST: "Any agent doing "something wrong" should be given the chance to fix it and redo it right now
without any delay. Period. No more large consequences for trivialities."). Promises and their tests:
old-pipeline:design/specs/2026-11-21-repair-at-the-refusal/boundary.md (selftest_repair_at_refusal.py).

A fault of FORM is in how work is presented (a name, a flag, a missing paste, a missing section, a stale stamp, a file a
tool can make, a format). A fault of SUBSTANCE is in the work (the mod is wrong, the test is wrong, the run died, the
machine or an account failed without a plan). A WAIT ends by itself (a planned drain, a held bridge, his hold on a
game) and counts nothing.

Two routes, in this order:
  repaired(what, how, event=None)   the tool repaired the input itself: one NOTE line, the note on the event, go on (exit 0)
  refusal(what, repair)             only the agent can repair it: the text names the exact repair; the agent does it and
                                    repeats the act at once (BRIEF_LINE teaches every launched agent this)
"""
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
