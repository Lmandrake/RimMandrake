#!/usr/bin/env python3
"""clock_times.py — a clock time an agent writes into the ledger says where it came from.

Item RIMMANDRAKE_GUARD_ESTIMATED_CLOCK_TIMES_IN_LEDGER_TEXT. Page: design/specs/2026-12-11-ledger-clock-times/boundary.md;
test: selftest_ledger_clock_times.py.

The danger: a time estimated from earlier output reads as a fact. On 2026-12-02 the Conductor wrote 11:10, 11:22 and
11:27 AM PST for messages that arrived at 11:13 to 11:19 AM PST (ledger note tsn 1796239386519194529), and the audit
infrastructure/agents/outside_review/conductor_audit/00_audit.md counted 40 clock times written up to 13 minutes AFTER
the moment of their own write in 48 hours. Nothing at write time asked where a time came from.

The check: in the text an agent gives `rimflow note|file|close`, a clock time in the forms 'about|around|at|~ H:MM AM/PM
<zone>' (zone PST, PDT or PT) needs a marker beside it: `[measured]` (taken from `date` or a log), `[guess ~N%]` (an
honest estimate), `[planned]` (a time ahead), or the word MEASURED, ESTIMATE or UNMEASURED. An unmarked one is a fault
of form: cli.py asks principal.form first. The owner and the Conductor window are not refused (standing_rulings.md §His
word and the Conductor's act are not refused): the write goes on, with the finding in the event's form_notes. Anyone
else is refused with form_fault.refusal, whose REPAIR: line names the date command and the markers.
Not read: --owner-said (his words, as typed), a time with no zone (a tool's quoted text: "try again at 11:38 PM"), a
stamp with its date first ("at 2026-12-11 6:50 PM PST", the form tools print), and times with seconds.
"""
import re

ZONES = r"(?:PST|PDT|PT)"
_TIME = re.compile(r"(?<![\w-])(?:(?:about|around|at)\s+(?:(?:about|around)\s+)?~?|~\s*)"
                   r"(\d{1,2}:\d\d\s*[AaPp]\.?[Mm]\.?\s*" + ZONES + r")\b")
_MARK = re.compile(r"\[(?:measured|planned|guess\b[^\]]*)\]|\b(?:MEASURED|UNMEASURED|ESTIMATE)\b")
AFTER, BEFORE = 60, 16          # how far beside a time its marker may stand, in characters

# the fields each verb's own text arrives in (argparse dest -> the flag a person reads); --owner-said is never read
FIELDS = {"note": (("text", "--text"), ("agent_why", "--why")),
          "file": (("title", "--title"), ("agent_why", "--why")),
          "close": (("evidence", "--evidence"), ("reason", "--reason"), ("no_code", "--no-code"),
                    ("agent_why", "--why"))}
DATE_CMD = "TZ=America/Los_Angeles date '+%-I:%M %p %Z %Y-%m-%d'"


def _unmarked_matches(text):
    """-> the regex matches of the clock times in text (a string) that no marker serves, in order."""
    out = []
    claimed = set()
    for m in _TIME.finditer(text):
        nxt = _TIME.search(text, m.end())                   # a marker past the next time belongs to that time
        after_end = min(m.end() + AFTER, nxt.start() if nxt else len(text))
        before_start = max(0, m.start() - BEFORE)
        markers = {mark.span() for mark in _MARK.finditer(text, m.end(), after_end)}
        markers.update(mark.span() for mark in _MARK.finditer(text, before_start, m.start()))
        if markers - claimed:
            claimed.update(markers)
        else:
            out.append(m)
    return out


def unmarked(text):
    """-> the clock times in text with no marker beside them, each as matched ('about 9:05 PM PST'); [] when none."""
    return [m.group(0).strip() for m in _unmarked_matches(str(text or ""))]


def mark_copied(text):
    """-> text with each unmarked clock time marked as copied: `at 1:57 PM PST [UNMEASURED: copied]`. For a program that
    puts words of a person or of an agent into its own ledger note: the program cannot know where the time came from,
    and a refusal has nobody to answer it (31 account orders waited behind one refused note, 2026-12-15 to 12-28)."""
    text = str(text or "")
    for m in reversed(_unmarked_matches(text)):         # from the end, so an earlier match keeps its place
        text = text[:m.end()] + " [UNMEASURED: copied]" + text[m.end():]
    return text


def unmarked_in_args(args):
    """-> [(flag, [times...])] for the agent's own text of a note, file or close; [] for any other verb."""
    found = []
    for dest, flag in FIELDS.get(getattr(args, "cmd", None), ()):
        times = unmarked(getattr(args, dest, None))
        if times:
            found.append((flag, times))
    return found


def what(found):
    """-> the one line that names unmarked_in_args's findings (the refusal's head; a principal's note)."""
    return "a clock time with no marker of where it came from: " + "; ".join(
        "%s %s" % (flag, ", ".join(repr(t) for t in times)) for flag, times in found)


def refusal(found):
    """-> the form refusal (form_fault.refusal) for unmarked_in_args's findings."""
    import form_fault as FF
    repair = ("take the time from `%s` (or from the log that recorded it) in the same command, write it with "
              "[measured] beside it ('at 9:05 PM PST [measured]'), and repeat the write. An estimate you keep is "
              "written with [guess ~N%%]; a time ahead with [planned]." % DATE_CMD)
    return FF.refusal(what(found), repair)
