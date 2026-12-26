#!/usr/bin/env python3
"""selftest for install_fleet_shortcut.py, fleet_start_check.py and the start record of launch_fleet.ps1 (page
design/specs/2026-12-25-fleet-start/boundary.md). A stand-in Windows only: no task, shortcut or window is touched.

    python3 src/RimMandrake/Utils/selftest_fleet_start.py
"""
import contextlib
import io
import json
import os
import re
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
TMP = Path(tempfile.mkdtemp(prefix="selftest_fleet_start_"))
os.environ["RM_OPS_WATCH_DIR"] = str(TMP / "ops")
import fleet_start_check as C  # noqa: E402
import install_fleet_shortcut as I  # noqa: E402

FAILS = []


def check(ok, msg):
    print(("ok    " if ok else "FAIL  ") + msg)
    if not ok:
        FAILS.append(msg)


# The export of the task that the Conductor registered on 2026-12-25, as Windows printed it.
TASK = r"""<?xml version="1.0" encoding="UTF-16"?>
<Task version="1.3" xmlns="http://schemas.microsoft.com/windows/2004/02/mit/task">
  <RegistrationInfo><Description>any words</Description><URI>\RimMandrake\Start Agent Fleet at logon</URI></RegistrationInfo>
  <Principals><Principal id="Author"><UserId>S-1-5-21-1</UserId><LogonType>InteractiveToken</LogonType></Principal></Principals>
  <Settings>
    <DisallowStartIfOnBatteries>false</DisallowStartIfOnBatteries>
    <StopIfGoingOnBatteries>false</StopIfGoingOnBatteries>
    <ExecutionTimeLimit>PT0S</ExecutionTimeLimit>
    <MultipleInstancesPolicy>IgnoreNew</MultipleInstancesPolicy>
    <Priority>4</Priority>
    <UseUnifiedSchedulingEngine>true</UseUnifiedSchedulingEngine>
  </Settings>
  <Triggers><LogonTrigger><Delay>PT30S</Delay><UserId>ARCHMAGI\Mandrake</UserId></LogonTrigger></Triggers>
  <Actions Context="Author"><Exec>
    <Command>C:\Windows\System32\WindowsPowerShell\v1.0\powershell.exe</Command>
    <Arguments>-NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File "D:\Luke\dev\RimMandrake\src\RimMandrake\Utils\launch_fleet.ps1"</Arguments>
  </Exec></Actions>
</Task>
"""


class Windows:
    """A stand-in Windows: one task slot and two shortcut folders under TMP."""

    def __init__(self, task=None, startup_copy=True, unread=False, refuses=False, after_register=TASK, unread_after=False):
        self.dir = Path(tempfile.mkdtemp(dir=TMP))
        self.task, self.unread, self.refuses, self.calls = task, unread, refuses, []
        self.after_register, self.unread_after = after_register, unread_after
        for d in ("desktop", "startup"):
            (self.dir / d).mkdir()
        self.copy = self.dir / "startup" / I.NAME
        self.lnk = self.dir / "desktop" / I.NAME
        if startup_copy:
            self.copy.write_text("old")

    def ps(self, script):
        self.calls.append(script)
        if "Register-ScheduledTask" in script:
            if self.refuses:
                return 1, "", "Access is denied."
            self.task = self.after_register
            if self.unread_after:
                self.unread = True
            return 0, "", ""
        if "Export-ScheduledTask" in script:
            return (1, "", "the scheduler does not answer") if self.unread else (0, self.task or "ABSENT", "")
        if "CreateShortcut" in script:
            self.lnk.write_text(script)
            return 0, "", ""
        raise AssertionError("an unknown script: %s" % script)

    def wrote(self):
        return [c for c in self.calls if "Export-ScheduledTask" not in c]

    def install(self, *argv):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            rc = I.main(list(argv), ps=self.ps, desktops=[str(self.dir / "desktop")], startup=str(self.dir / "startup"),
                        launcher=__file__, to_wsl=lambda p: p.replace("\\", "/"))
        return rc, out.getvalue()


def t_the_logon_task_is_made_or_repaired():
    w = Windows(task=None)
    rc, out = w.install("--apply")
    reg = [c for c in w.wrote() if "Register-ScheduledTask" in c]
    reg_at = next((i for i, c in enumerate(w.calls) if "Register-ScheduledTask" in c), -1)
    read_back = reg_at >= 0 and any("Export-ScheduledTask" in c for c in w.calls[reg_at + 1:])
    check(rc == 0 and len(reg) == 1 and read_back and "READY" in out,
          "an absent task is registered and read back (%s): %s" % (rc, out))
    check(all(s in reg[0] for s in ("-AtLogOn", "PT30S", "launch_fleet.ps1", "IgnoreNew", "-Priority 4")) and "DelaySec" not in reg[0],
          "the task has the logon trigger, its delay, the launcher and the settings: %s" % reg[0])
    for what, a, b in (("delay", "PT30S", "PT5M"), ("launcher", "launch_fleet.ps1\"", "launch_fleet.ps1\" -DelaySec 45"),
                       ("disabled", "<Priority>4</Priority>", "<Priority>4</Priority><Enabled>false</Enabled>"),
                       ("trigger off", "<Delay>PT30S</Delay>", "<Enabled>false</Enabled><Delay>PT30S</Delay>"),
                       ("battery", "<DisallowStartIfOnBatteries>false", "<DisallowStartIfOnBatteries>true"),
                       ("time limit", "PT0S", "PT72H"),
                       ("trigger", TASK[TASK.index("<Triggers>"):TASK.index("</Triggers>")], "<Triggers>")):
        w = Windows(task=TASK.replace(a, b))
        check(TASK.replace(a, b) != TASK and w.install("--apply")[0] == 0 and w.task == TASK, "a task with another %s is repaired" % what)
    w = Windows(task=TASK)
    rc, out = w.install("--apply")
    check(rc == 0 and not [c for c in w.wrote() if "Register-ScheduledTask" in c], "a task that matches is not written")


def t_a_task_that_cannot_be_read_is_not_called_absent():
    w = Windows(task=TASK, unread=True)
    rc, out = w.install("--apply")
    check(rc == 3 and "COULD NOT LOOK" in out and not w.wrote() and w.copy.exists(), "nothing changes: rc=%s %s" % (rc, out))
    w = Windows(task="<Task")
    rc, out = w.install("--apply")
    check(rc == 3 and "COULD NOT LOOK" in out and w.copy.exists(), "an export that is no XML is no answer: rc=%s %s" % (rc, out))


def t_the_startup_copy_goes_only_when_the_task_stands():
    w = Windows(task=None)
    rc, out = w.install("--apply")
    check(rc == 0 and not w.copy.exists(), "the Startup copy is removed: %s" % out)
    w = Windows(task=None, refuses=True)
    rc, out = w.install("--apply")
    check(rc == 1 and w.copy.exists() and "Access is denied" in out, "a task that Windows refuses keeps the copy: rc=%s %s" % (rc, out))
    w = Windows(task=None, after_register=TASK.replace("PT30S", "PT5M"))
    rc, out = w.install("--apply")
    check(rc == 1 and w.copy.exists() and "still wrong" in out,
          "a read-back that is still wrong keeps the copy: rc=%s %s" % (rc, out))
    w = Windows(task=None, unread_after=True)
    rc, out = w.install("--apply")
    check(rc == 1 and w.copy.exists() and "could not be read back" in out,
          "a task that cannot be read back keeps the copy: rc=%s %s" % (rc, out))
    w = Windows(task=TASK, startup_copy=False)
    check(w.install("--apply")[0] == 0, "no Startup copy is no fault")


def t_the_desktop_shortcut_stays():
    w = Windows(task=TASK)
    rc, _ = w.install("--apply")
    text = w.lnk.read_text() if w.lnk.exists() else ""
    check(rc == 0 and I.ACTION_ARGS.replace("'", "''") in text and "DelaySec" not in text,
          "the desktop shortcut runs the launcher: %r" % text[:300])


def t_a_plan_writes_nothing():
    w = Windows(task=None)
    rc, out = w.install()
    check(rc == 0 and not w.wrote() and w.copy.exists() and not w.lnk.exists(), "nothing is written: %s" % w.wrote())
    check(all(s in out for s in ("PLAN", I.TASK_NAME, "remove", I.NAME)), "the plan names each act: %s" % out)


def t_the_launcher_records_each_real_start():
    text = (HERE / "launch_fleet.ps1").read_text(encoding="utf-8")
    code = text[text.index("param("):]
    at = code.find("fleet_launch.jsonl")
    check(0 < at < code.index("Start-Process"), "the record is written before a window opens")
    guard = re.search(r"if \(-not \(\$Test -or \$CloseTest -or \$Survey\)\) \{(.*?)^\}", code, re.S | re.M)
    check(bool(guard) and "fleet_launch.jsonl" in guard.group(1), "a test, a survey and a close of test tiles write no record")
    check(str(C.RECORD_NAME) == "fleet_launch.jsonl" and all('%s' % k in guard.group(1) for k in ("began", "by")),
          "the launcher and the check name one file and the same keys")
    check("RimMandrakeFleetLaunch" in guard.group(1), "a second real launch waits for the first, so no window opens twice")


LOGON = 1_798_253_588


def arm(records, logon=LOGON, now=LOGON + 900, boot="b1", here="archmagi", fresh=True):
    """One pass of the check. `records`: rows, or None for no file. -> (the arm, the reading)"""
    ops = TMP / "ops"
    ops.mkdir(exist_ok=True)
    if fresh:
        (ops / "fleet_start.json").unlink(missing_ok=True)
    p = ops / C.RECORD_NAME
    p.unlink(missing_ok=True)
    if records is not None:
        p.write_text("".join((r if isinstance(r, str) else json.dumps(r)) + "\n" for r in records))

    def ask():
        if isinstance(logon, Exception):
            raise logon
        return logon
    got = C.arm(now=now, ask=ask, boot=boot, here=here)
    try:
        return got, json.loads((ops / "fleet_start.json").read_text())
    except FileNotFoundError:
        return got, None


BEFORE = {"began": LOGON - 5000, "by": "svchost"}


def t_a_late_or_missing_start_is_named():
    got, reading = arm([BEFORE, {"began": LOGON + 295, "by": "svchost"}])
    check("295 s after the logon" in (got.get("fleet_start") or ""), "a late start is named with its delay: %r" % got)
    check(reading["status"] == "alarm" and reading["logon"] == LOGON, "the reading holds it: %r" % reading)
    got, _ = arm([BEFORE])
    check("did not begin" in (got.get("fleet_start") or ""), "no start at all is named: %r" % got)
    got, _ = arm([BEFORE, {"began": LOGON + 60, "by": "explorer"}])
    check("explorer" in (got.get("fleet_start") or ""), "a click within 2 minutes is not the task's start: %r" % got)


def t_a_start_in_time_is_no_fault():
    got, reading = arm([BEFORE, {"began": LOGON + 31, "by": "svchost"}])
    check(got == {"fleet_start": None} and reading["status"] == "ok", "the task's launch at 31 s reads kept: %r" % got)
    got, _ = arm([{"began": LOGON + 9000, "by": "explorer"}], now=LOGON + 9900, fresh=False)
    check(got == {"fleet_start": None}, "it stays kept when its record is trimmed: %r" % got)
    got, _ = arm([BEFORE, {"began": LOGON + 31, "by": "svchost"}, BEFORE], logon=LOGON + 86400, now=LOGON + 87300, boot="b2", fresh=False)
    check(got.get("fleet_start"), "the next logon is judged on its own: %r" % got)
    asked = []
    C.arm(now=LOGON + 87400, ask=lambda: asked.append(1), boot="b2", here="archmagi")
    check(not asked, "Windows is asked for the logon time once in one boot of WSL")


def t_what_could_not_be_seen_is_neither():
    ok = [BEFORE, {"began": LOGON + 31, "by": "svchost"}]
    for what, kw in (("an unread logon time", dict(records=ok, logon=OSError("powershell exit 1"))),
                     ("a logon less than 5 minutes old", dict(records=[BEFORE], now=LOGON + 200)),
                     ("no record file", dict(records=None)),
                     ("a record that starts after the logon", dict(records=[{"began": LOGON + 3000, "by": "svchost"}])),
                     ("a record with a line that is no JSON", dict(records=ok[:1] + ["{\"began\":"])),
                     ("another machine", dict(records=[BEFORE], here="stevedesktop"))):
        got, reading = arm(**kw)
        check(got == {}, "%s leaves the arm out: %r" % (what, got))
        if what != "another machine":
            check(reading["status"] == "unread" and reading["why"], "%s is told in the reading: %r" % (what, reading))
    got, _ = arm([BEFORE, "{\"began\":", {"began": LOGON + 31, "by": "svchost"}])
    check(got == {"fleet_start": None}, "a start in time counts beside a line that is no JSON: %r" % got)


def main():
    for t in (t_the_logon_task_is_made_or_repaired, t_a_task_that_cannot_be_read_is_not_called_absent,
              t_the_startup_copy_goes_only_when_the_task_stands, t_the_desktop_shortcut_stays, t_a_plan_writes_nothing,
              t_the_launcher_records_each_real_start, t_a_late_or_missing_start_is_named, t_a_start_in_time_is_no_fault,
              t_what_could_not_be_seen_is_neither):
        t()
    print("FAIL %d" % len(FAILS) if FAILS else "PASS")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
