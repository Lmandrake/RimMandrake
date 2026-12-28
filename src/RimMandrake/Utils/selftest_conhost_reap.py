#!/usr/bin/env python3
"""Selftest for conhost_reap.py: the decision, the two readings, the record. The end script is also exercised with fake processes when PowerShell is available.

Rows are recorded from Guardian: the four spinning hosts of 2026-12-27 (children of wslhost.exe 53528), and idle
hosts of the same evening. Planted breaks it must catch: a busy young console ended, an old idle one ended, a console
with no --headless ended, an unreadable reading ending anything or reading as idle, a single reading ending a
process, two readings closer than 10 minutes counted, a reused process id taken for the old process, and a whole
reading that failed reading as "nothing to end".

Each test is named for its promise in design/specs/2026-12-27-conhost-reap/boundary.md.
"""
import base64
import contextlib
import io
import shutil
import subprocess
import sys
import tempfile
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

sys.path.insert(0, str(Path(__file__).resolve().parent))
import conhost_reap as C  # noqa: E402

FAILS = []
LA = ZoneInfo("America/Los_Angeles")


def ok(cond, msg):
    print(("PASS " if cond else "FAIL ") + msg)
    if not cond:
        FAILS.append(msg)


def at(*a):
    return datetime(*a, tzinfo=LA).timestamp()


def ticks(epoch):
    return str(int(round(epoch * 1e7)) + C.EPOCH_TICKS)


HEADLESS = (r"\\?\C:\Windows\system32\conhost.exe --headless --inheritcursor --width 80 --height 24 "
            r"--signal 0x7c8 --server 0x7cc")
PLAIN = r"\??\C:\Windows\system32\conhost.exe 0x4"
NOW = at(2026, 12, 27, 18, 27, 0)


def row(pid, start, cpu_s, cmd=HEADLESS, name="conhost.exe", ppid=53528, parent="wslhost.exe"):
    return {"pid": pid, "name": name, "cmd": cmd, "ticks": None if start is None else ticks(start), "cpu_s": cpu_s,
            "ppid": ppid, "parent": parent}


SPINNING = [row(80752, at(2026, 12, 25, 23, 3, 10), 154_000.0), row(59820, at(2026, 12, 25, 21, 7, 20), 155_000.0),
            row(76708, at(2026, 12, 25, 21, 4, 44), 155_100.0), row(66908, at(2026, 12, 25, 20, 48, 2), 156_000.0)]


def prev_of(r, gap, rate):
    return {"cpu_s": r["cpu_s"] - rate * gap, "at": NOW - gap}


def verdict(r, prev, now=NOW):
    return C.judge(r, prev, now)[0]


def reading(rows, now=NOW):
    return {"now": ticks(now), "rows": rows}


def t_a_spinning_old_headless_host_is_ended():
    ok([verdict(r, prev_of(r, 3600, 0.99)) for r in SPINNING] == [C.END] * 4,
       "a-spinning-old-headless-host-is-ended: the four recorded hosts")


def t_a_busy_young_host_is_kept():
    r = row(90001, NOW - 3000, 2900.0)
    ok(verdict(r, prev_of(r, 900, 0.99)) == C.KEEP, "a-busy-young-host-is-kept: 50 minutes old at a full CPU")


def t_an_old_idle_host_is_kept():
    r = row(34000, at(2026, 12, 22, 15, 45, 41), 15.0)
    ok(verdict(r, prev_of(r, 3600, 0.0)) == C.KEEP, "an-old-idle-host-is-kept: no CPU used between the readings")
    ok(verdict(r, prev_of(r, 3600, 0.7)) == C.KEEP, "an-old-idle-host-is-kept: exactly 0.7 of one CPU is not over")


def t_a_host_with_no_headless_flag_is_kept():
    r = row(58280, at(2026, 12, 22, 15, 45, 41), 90_000.0, cmd=PLAIN)
    ok(verdict(r, prev_of(r, 3600, 0.99)) == C.KEEP, "a-host-with-no-headless-flag-is-kept")
    other = row(91960, at(2026, 12, 25, 1, 0, 0), 90_000.0, name="powershell.exe")
    ok(verdict(other, prev_of(other, 3600, 0.99)) == C.KEEP, "a-host-with-no-headless-flag-is-kept: not conhost.exe")


def t_two_readings_ten_minutes_apart_are_needed():
    r = SPINNING[0]
    ok(verdict(r, None) == C.KEEP, "two-readings-ten-minutes-apart-are-needed: one reading ends nothing")
    ok(verdict(r, prev_of(r, 599, 0.99)) == C.KEEP, "two-readings-ten-minutes-apart-are-needed: 599 s is too close")
    ok(verdict(r, prev_of(r, 600, 0.99)) == C.END, "two-readings-ten-minutes-apart-are-needed: 600 s counts")
    # A run between the two keeps the older reading, so frequent runs cannot reset the window for ever.
    state = {}
    for n, t in enumerate((NOW - 700, NOW - 400, NOW)):
        r2 = dict(r, cpu_s=1000.0 + (t - (NOW - 700)))
        rows, state, _ = C.step(reading([r2], t), state)
    ok(rows[0][1] == C.END, "two-readings-ten-minutes-apart-are-needed: a run in between keeps the older reading")


def t_a_reused_process_id_starts_again():
    old = SPINNING[0]
    _, state, _ = C.step(reading([old], NOW - 3600), {})
    new = row(old["pid"], NOW - 7200, old["cpu_s"] + 3500.0)
    rows, _, _ = C.step(reading([new]), state)
    ok(rows[0][1] == C.KEEP, "a-reused-process-id-starts-again: same pid, other start time")


def t_an_unreadable_reading_ends_nothing():
    r = SPINNING[0]
    for label, bad in (("no CPU time", dict(r, cpu_s=None)), ("no start time", dict(r, ticks=None))):
        v, why = C.judge(bad, prev_of(r, 3600, 0.99), NOW)
        ok(v == C.BLIND and why, "an-unreadable-reading-ends-nothing: " + label)
    hidden = dict(r, cmd=None)
    ok(verdict(hidden, prev_of(r, 3600, 0.99)) == C.BLIND,
       "an-unreadable-reading-ends-nothing: a spinning host with no readable command line")
    ok(verdict(hidden, prev_of(r, 3600, 0.0)) == C.KEEP,
       "an-unreadable-reading-ends-nothing: an idle host with no command line is idle, not unread")
    rc, out, ended, tried = run([(None, "powershell.exe rc=1: Invalid argument")], apply=True)
    ok(rc == C.RC_BLIND and "COULD NOT LOOK" in out and not tried and ended == "",
       "an-unreadable-reading-ends-nothing: a failed reading says COULD NOT LOOK and fails")
    rc, out, _, tried = run([(reading([dict(r, cpu_s=None)]), "")], apply=True)
    ok("COULD NOT LOOK" in out and not tried, "an-unreadable-reading-ends-nothing: the row is named in the output")


def run(readings, apply, end_result=("ENDED", "")):
    """Drive main over a sequence of readings with a fake killer. -> (last rc, all output, ended.log, ids tried)."""
    tried, out = [], io.StringIO()
    it = iter(readings)

    def fake_end(r):
        tried.append(r["pid"])
        return end_result

    with tempfile.TemporaryDirectory() as td, contextlib.redirect_stdout(out):
        rc = 0
        for _ in readings:
            rc = C.main(["--apply"] if apply else [], read=lambda: next(it), end=fake_end, state_dir=Path(td))
        log = Path(td) / "ended.log"
        ended = log.read_text() if log.exists() else ""
    return rc, out.getvalue(), ended, tried


def two(rows):
    later = [dict(r, cpu_s=None if r["cpu_s"] is None else r["cpu_s"] + 3560.0) for r in rows]
    return [(reading(rows, NOW - 3600), ""), (reading(later), "")]


def t_each_ended_process_is_written_down():
    rc, out, ended, tried = run(two(SPINNING), apply=True)
    lines = ended.strip().splitlines()
    ok(rc == 0 and tried == [80752, 59820, 76708, 66908] and len(lines) == 4,
       "each-ended-process-is-written-down: one line for each")
    ok("pid=80752" in lines[0] and "parent=53528:wslhost.exe" in lines[0]
       and "started=2026-12-25 11:03:10 PM PST" in lines[0],
       "each-ended-process-is-written-down: the parent and the start time")


def t_a_dry_run_ends_nothing():
    rc, out, ended, tried = run(two(SPINNING), apply=False)
    ok(rc == 0 and not tried and ended == "", "a-dry-run-ends-nothing")


def t_a_failed_end_fails_the_run():
    rc, out, ended, tried = run(two(SPINNING[:1]), apply=True, end_result=("FAILED", "Access is denied"))
    ok(rc == C.RC_END_FAILED and "Access is denied" in out and ended == "", "a-failed-end-fails-the-run")
    rc, out, ended, tried = run(two(SPINNING[:1]), apply=True, end_result=("CHANGED", ""))
    ok(rc == 0 and ended == "" and "CHANGED" in out, "a-failed-end-fails-the-run: a host that changed is left alone")


def t_the_end_names_the_process_it_read():
    r = SPINNING[0]
    script = C.end_script(r)
    ps = shutil.which("pwsh") or shutil.which("powershell.exe")
    if ps is None:
        print("SKIP the-end-names-the-process-it-read: PowerShell is unavailable")
        return
    fake = r"""
$ErrorActionPreference = 'Stop'
$original = [pscustomobject]@{
    Id = 80752; Name = 'conhost.exe'; ProcessName = 'conhost'; Handle = 42
    CreationDate = [datetime]::new(READ_TICKS, [DateTimeKind]::Utc)
    StartTime = [datetime]::new(READ_TICKS, [DateTimeKind]::Utc)
}
$original | Add-Member ScriptMethod Kill { 'ENDED ORIGINAL' }
$original | Add-Member ScriptMethod Dispose {}
$replacement = $original.PSObject.Copy()
$replacement.CreationDate = $replacement.StartTime = $original.StartTime.AddSeconds(1)
$replacement | Add-Member -Force ScriptMethod Kill { 'ENDED REPLACEMENT' }
function Get-CimInstance($ClassName, $Filter) { $candidate }
function Get-Process($Id) { $candidate }
function Stop-Process($Id, [switch]$Force) { 'ENDED REPLACEMENT' }
""".replace("READ_TICKS", r["ticks"])
    for label, candidate, expected in (
        ("reuse after lookup", "$original", ["ENDED ORIGINAL", "ENDED"]),
        ("reuse before lookup", "$replacement", ["CHANGED"]),
    ):
        command = fake + "\n$candidate = " + candidate + "\n" + script
        encoded = base64.b64encode(command.encode("utf-16-le")).decode()
        result = subprocess.run([ps, "-NoProfile", "-NonInteractive", "-EncodedCommand", encoded],
                                stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=C.PS_TIMEOUT_S)
        actual = result.stdout.splitlines()
        ok(result.returncode == 0 and actual == expected,
           "the-end-names-the-process-it-read: %s, got %r" % (label, actual))


def t_guardian_runs_it_after_each_reap():
    drop = Path(__file__).resolve().parent / "systemd/stevedesktop/rm-scratch-reap.service.d/90-stevedesktop.conf"
    lines = [x for x in drop.read_text().splitlines() if x.startswith("ExecStartPost=")]
    ok(any(x.endswith("src/RimMandrake/Utils/conhost_reap.py --apply") for x in lines),
       "guardian-runs-it-after-each-reap: the reaper's drop-in of Guardian")



def main():
    t_a_spinning_old_headless_host_is_ended()
    t_a_busy_young_host_is_kept()
    t_an_old_idle_host_is_kept()
    t_a_host_with_no_headless_flag_is_kept()
    t_two_readings_ten_minutes_apart_are_needed()
    t_a_reused_process_id_starts_again()
    t_an_unreadable_reading_ends_nothing()
    t_each_ended_process_is_written_down()
    t_a_dry_run_ends_nothing()
    t_a_failed_end_fails_the_run()
    t_the_end_names_the_process_it_read()
    t_guardian_runs_it_after_each_reap()
    print("%d failure(s)" % len(FAILS))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
