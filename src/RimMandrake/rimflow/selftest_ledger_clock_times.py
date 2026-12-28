#!/usr/bin/env python3
"""selftest_ledger_clock_times.py — an estimated clock time is returned at write time, with its repair.

    python3 src/RimMandrake/rimflow/selftest_ledger_clock_times.py

Item RIMMANDRAKE_GUARD_ESTIMATED_CLOCK_TIMES_IN_LEDGER_TEXT. Page: design/specs/2026-12-11-ledger-clock-times/boundary.md
(each promise is a t_<name> below). The danger: on 2026-12-02 the Conductor wrote 11:10, 11:22 and 11:27 AM PST for
messages that arrived at 11:13 to 11:19 AM PST (ledger note tsn 1796239386519194529), and the audit
infrastructure/agents/outside_review/conductor_audit/00_audit.md counted 40 future-dated clock times in 48 hours.
The cases drive the real CLI (`cli.py note|file`) on a scratch ledger, the way an agent writes: as a launched run
(RM_ROLE_UNIT set), which is refused, and as the Conductor window, which is noted and not refused (principal.form).
Exit 0 when every check passes; 1 otherwise (each failure named).
"""
import json
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
CLI = os.path.join(HERE, "cli.py")
sys.path.insert(0, HERE)

FAILS = []
ITEM = "RIMMANDRAKE_PROBE_CLOCK_TIMES_FIXTURE"
UNMARKED_TIMES = ("at about 9:05 PM PST", "around 9:30 PM PST")
TWO_TIME_NOTE = "told him %s, then followed up %s" % UNMARKED_TIMES
HELPER_UNIT = "rm-detached-bench-selftest-clock-times-1.service"     # a launched run: never a principal


def check(name, ok, detail=""):
    print("%s  %s%s" % ("PASS" if ok else "FAIL", name, "" if ok else "  -- " + str(detail)[-600:]))
    if not ok:
        FAILS.append(name)


class Scratch:
    """A scratch ledger and items folder; .cli(...) runs the real CLI against it as seat BENCH."""

    def __init__(self):
        tmp = tempfile.mkdtemp(prefix="clock_times_")
        self.ledger, self.items = os.path.join(tmp, "events.jsonl"), os.path.join(tmp, "items")
        os.makedirs(os.path.join(self.items, "closed"))
        self.root = tmp

    def cli(self, *args, unit=HELPER_UNIT, seat="BENCH"):
        rc, stdout, stderr = self.cli_output(*args, unit=unit, seat=seat)
        return rc, stdout + stderr

    def cli_output(self, *args, unit=HELPER_UNIT, seat="BENCH"):
        """Run as a launched helper by default, or pass unit=None for the principal at seat."""
        env = {k: v for k, v in os.environ.items() if k not in ("RIMFLOW_SEAT", "AGENT_SEAT", "CLAUDE_SESSION_ID",
                                                                 "RIMFLOW_GITINDEX", "RM_ROLE_UNIT")}
        env.update(RIMFLOW_LEDGER=self.ledger, RIMFLOW_ITEMS=self.items, RIMFLOW_SEAT=seat, AGENT_SEAT=seat)
        # The filing gate is not under test: a state folder of its own and a program's filing, so the verdict is the same
        # by hand (real state: the gate reads a window) and at the door (RM_DISPATCHER_STATE set: it refused the fixture).
        env.update(RM_DISPATCHER_STATE=os.path.join(self.root, "state"), RM_FILING_PROGRAM="selftest_ledger_clock_times")
        if unit:
            env["RM_ROLE_UNIT"] = unit
        r = subprocess.run([sys.executable, CLI, *args], cwd=REPO, env=env, capture_output=True, text=True,
                           timeout=120)
        return r.returncode, r.stdout, r.stderr

    def written(self):
        text = ""
        for root, _, files in os.walk(self.root):
            for fn in files:
                if fn.endswith(".jsonl"):
                    text += open(os.path.join(root, fn), encoding="utf-8").read()
        return text


def _scratch_with_item():
    s = Scratch()
    rc, out = s.cli("file", ITEM, "--for", "BENCH", "--title", "clock times fixture", "--why", "selftest fixture")
    return s, rc, out


def t_estimate_returned_with_repair():
    """The planted note is refused with both times and a REPAIR: line naming `date`, and writes nothing."""
    s, rc0, out0 = _scratch_with_item()
    if rc0 != 0:
        check("estimate-returned: the fixture item files", False, out0)
        return
    from clock_times import DATE_CMD

    before = s.written()
    for form, text_args in (("flagged", ("--text", TWO_TIME_NOTE)), ("positional", (TWO_TIME_NOTE,))):
        rc, out = s.cli("note", ITEM, *text_args, "--why", "selftest")
        label = "estimate-returned (%s): " % form
        check(label + "the planted note exits 2", rc == 2, out)
        check(label + "the form refusal quotes both times",
              any(line.startswith("REFUSED (form):") and all(time in line for time in UNMARKED_TIMES)
                  for line in out.splitlines()), out)
        check(label + "the repair line names date and the markers",
              any(line.startswith("REPAIR: ") and all(term in line for term in
                  (DATE_CMD, "[measured]", "[guess ~N%]", "[planned]")) for line in out.splitlines()), out)
        check(label + "the ledger is unchanged", s.written() == before, s.written()[-400:])


def t_measured_time_passes():
    """The same time, taken from date and carrying [measured], is written."""
    s, rc0, out0 = _scratch_with_item()
    if rc0 != 0:
        check("measured-passes: the fixture item files", False, out0)
        return
    text = "told him at 9:05 PM PST [measured]"
    rc, out = s.cli("note", ITEM, "--text", text, "--why", "selftest")
    check("measured-passes: a note whose time carries [measured] is written", rc == 0 and text in s.written(), out)


def t_no_clock_time_passes():
    """A note with no clock time is written unchanged."""
    s, rc0, out0 = _scratch_with_item()
    if rc0 != 0:
        check("no-clock-passes: the fixture item files", False, out0)
        return
    text = "the test ran green on 2026-12-11; 3 of 3 cases at 100%"
    rc, out = s.cli("note", ITEM, "--text", text, "--why", "selftest")
    check("no-clock-passes: a note with no clock time is written", rc == 0 and text in s.written(), out)


def t_file_title_and_why_checked():
    """`file` is checked too: an estimated time in --title or --why is refused; --owner-said (his words) is never read."""
    s = Scratch()
    rc, out = s.cli("file", ITEM, "--for", "BENCH", "--title", "his message of about 11:10 AM PST", "--why", "x")
    check("file-checked: an estimated time in --title is refused", rc != 0 and "REPAIR: " in out, out)
    s = Scratch()
    rc, out = s.cli("file", ITEM, "--for", "BENCH", "--title", "fixture", "--why", "he wrote at 11:22 AM PST")
    check("file-checked: an estimated time in --why is refused", rc != 0 and "REPAIR: " in out, out)
    s = Scratch()                   # its own ledger: a wrongly written case above must not make this a duplicate id
    rc, out = s.cli("file", ITEM, "--for", "BENCH", "--title", "fixture",
                    "--owner-said", "do it at about 9 PM, say at 9:05 PM PST", "--why", "relayed")
    check("file-checked: his own words in --owner-said are not refused", rc == 0, out)


def t_principal_noted_not_refused():
    """The Conductor window's note with two unmarked times is written, and its event carries both findings in form_notes."""
    for seat, caller in (("BENCH", "Conductor"), ("OWNER", "owner")):
        s, rc0, out0 = _scratch_with_item()
        label = "principal-noted (%s): " % seat
        if rc0 != 0:
            check(label + "the fixture item files", False, out0)
            continue
        rc, stdout, stderr = s.cli_output("note", ITEM, "--text", TWO_TIME_NOTE, "--why", "selftest",
                                         unit=None, seat=seat)
        events = [json.loads(line) for line in s.written().splitlines() if line.strip()]
        notes = [event for event in events if event.get("event") == "note" and event.get("text") == TWO_TIME_NOTE]
        check(label + "the note is written (exit 0)", rc == 0 and len(notes) == 1, stdout + stderr)
        form_notes = notes[0].get("form_notes", []) if notes else []
        check(label + "its event names both unmarked times",
              all(any(time in note for note in form_notes) for time in UNMARKED_TIMES), notes)
        waiver = [line for line in stderr.splitlines() if line.startswith("NOTE (form, waived for the ")]
        check(label + "stderr contains one waiver naming both times",
              len(waiver) == 1 and waiver[0].startswith("NOTE (form, waived for the %s):" % caller)
              and all(time in waiver[0] for time in UNMARKED_TIMES), stderr)


def t_copied_words_marked():
    """A program's copy of someone's words carries a marker at each unmarked time, and only there."""
    import clock_times as CT
    got = CT.mark_copied("at 9:05 PM PST [measured], then at 9:05 PM PST and ~9:30 PM PST")
    check("copied: each unmarked time is marked, the marked one is left alone",
          got == "at 9:05 PM PST [measured], then at 9:05 PM PST [UNMEASURED: copied] and ~9:30 PM PST [UNMEASURED: copied]", got)
    check("copied: the ledger's form check then passes", CT.unmarked(got) == [], CT.unmarked(got))
    check("copied: text with no time stands as typed", CT.mark_copied("lower it") == "lower it")


def t_forms_read():
    """The text reader: which forms are an unmarked estimate, and which are not."""
    import clock_times as CT
    refused = ["told him at about 9:05 PM PST", "his message of about 11:10 AM PST 2026-12-02",
               "probed by hand at 9:40 AM PST", "around 11:30 pm PDT", "~11:27 AM PST", "at 9:05 PM PT"]
    passed = ["told him at 9:05 PM PST [measured]", "about 11:10 AM PST [guess ~60%]",
              "the next tick runs at 9:00 PM PST [planned]", "[measured] at 9:05 PM PST",
              "ld 1.7.5028 at 3:07 PM PST 2026-12-03 (Steam content log, MEASURED)",
              "try again at 11:38 PM.",                      # a tool's quoted text with no time zone
              "The launcher read the item at 2026-12-11 6:50 PM PST",   # a tool stamp: date first
              "no clock time here", "2:32-2:46 AM PST", "saved a note at 07:05:03 PM PST"]
    for t in refused:
        check("forms: %r is an unmarked estimate" % t, bool(CT.unmarked(t)), CT.unmarked(t))
    for t in passed:
        check("forms: %r passes" % t, not CT.unmarked(t), CT.unmarked(t))
    two = CT.unmarked("at 9:05 PM PST [measured], then at about 9:30 PM PST")
    check("forms: each time needs its own marker (the second, unmarked, is found)",
          len(two) == 1 and "9:30" in two[0], two)

    adjacent = CT.unmarked("at 9:05 PM PST [measured], at 9:30 PM PST")
    check("forms: an adjacent time cannot reuse the previous time's marker",
          adjacent == ["at 9:30 PM PST"], adjacent)


def t_close_fields_read():
    """`close` is checked on --evidence, --reason, --no-code and --why; the args reader names each field."""
    import argparse
    import clock_times as CT
    a = argparse.Namespace(cmd="close", evidence="green at about 3:10 PM PST", reason="at 3:11 PM PST",
                           no_code="at 3:12 PM PST", agent_why="at 3:13 PM PST", owner_said="at 3:14 PM PST")
    found = CT.unmarked_in_args(a)
    check("close-fields: all four agent fields are read and --owner-said is skipped",
          dict(found) == {"--evidence": ["at about 3:10 PM PST"], "--reason": ["at 3:11 PM PST"],
                          "--no-code": ["at 3:12 PM PST"], "--why": ["at 3:13 PM PST"]}, found)
    b = argparse.Namespace(cmd="show", text="at about 3:10 PM PST")
    check("close-fields: a verb outside note/file/close is not read", CT.unmarked_in_args(b) == [],
          CT.unmarked_in_args(b))

    s, rc0, out0 = _scratch_with_item()
    if rc0 != 0:
        check("close-fields: the fixture item files", False, out0)
        return
    before = s.written()
    evidence = "green at about 3:10 PM PST"
    rc, out = s.cli("close", ITEM, "--no-code", "completed the fixture", "--evidence", evidence, "--why", "selftest")
    check("close-fields: the launched helper's close exits 2 and names the unmarked time",
          rc == 2 and any(line.startswith("REFUSED (form):") and "at about 3:10 PM PST" in line
                          for line in out.splitlines()), out)
    check("close-fields: the refused close leaves the ledger unchanged", s.written() == before, s.written()[-400:])


def main():
    for t in (t_copied_words_marked, t_estimate_returned_with_repair, t_measured_time_passes, t_no_clock_time_passes,
              t_file_title_and_why_checked, t_principal_noted_not_refused, t_forms_read, t_close_fields_read):
        try:
            t()
        except Exception as e:  # noqa: BLE001
            check("%s ran" % t.__name__, False, "%s: %s" % (type(e).__name__, e))
    print("selftest_ledger_clock_times: %s (%d failed)" % ("FAIL" if FAILS else "PASS", len(FAILS)))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
