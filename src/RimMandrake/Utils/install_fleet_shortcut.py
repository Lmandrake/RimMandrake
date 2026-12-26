#!/usr/bin/env python3
"""install_fleet_shortcut.py: the two ways the fleet windows open, made or repaired in one run.

    python3 src/RimMandrake/Utils/install_fleet_shortcut.py            # print the plan, change nothing
    python3 src/RimMandrake/Utils/install_fleet_shortcut.py --apply    # write, then read back

1. The DESKTOP SHORTCUT "Start Agent Fleet": a double-click opens the fleet. (It is also the thing to pin.)
2. The WINDOWS TASK "\\RimMandrake\\Start Agent Fleet at logon": the one automatic start, 30 s after a logon.

Both run launch_fleet.ps1, which keeps every live window and opens only what is missing. Which windows, and where, is that
script's -Seats default and its rect table; the Windows Terminal profiles are install_wt_seat_profiles.py's.

WHY A TASK AND NOT THE STARTUP FOLDER (page design/specs/2026-12-25-fleet-start/boundary.md): Windows holds the Startup
folder back after a boot. Measured 2026-12-25: logon at 6:53:08 PM, the Startup copy of the shortcut ran at 6:58:03 PM.
So the task replaces that copy: this script removes the copy, but only after it has read the task back as right.
fleet_start_check.py (an arm of rm-deadman) says after each logon whether the task began in time.

To switch the automatic start off: Disable-ScheduledTask -TaskPath '\\RimMandrake\\' -TaskName 'Start Agent Fleet at logon'
(the next --apply of this script switches it on again).

WHY A .lnk AND NOT A .bat: a batch file flashes a console window on every click. The shortcut and the task run
powershell.exe with -WindowStyle Hidden, so the only windows that appear are the fleet's.

Exit 0 done or planned; 1 Windows refused a write, or the read-back is wrong; 3 COULD NOT LOOK (nothing was changed).
"""
import argparse
import os
import re
import subprocess
import sys
import xml.etree.ElementTree as ET

import time_budget

WT = r"C:\Users\Mandrake\AppData\Local\Microsoft\WindowsApps\wt.exe"
PS = r"C:\Windows\System32\WindowsPowerShell\v1.0\powershell.exe"
# The D:\ tree is the exported mirror of origin/main (./mirror sync), so a landed launcher is the one that runs.
SCRIPT = r"D:\Luke\dev\RimMandrake\src\RimMandrake\Utils\launch_fleet.ps1"
REPO_WIN = r"D:\Luke\dev\RimMandrake"
ACTION_ARGS = '-NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File "%s"' % SCRIPT
DESKTOPS = (r"C:\Users\Mandrake\OneDrive\Desktop", r"C:\Users\Mandrake\Desktop")
STARTUP = (r"C:\Users\Mandrake\AppData\Roaming\Microsoft\Windows"
           r"\Start Menu\Programs\Startup")
NAME = "Start Agent Fleet.lnk"
TASK_PATH, TASK_NAME = "\\RimMandrake\\", "Start Agent Fleet at logon"
# The 30 s: at a logon the desktop is ready before WSL and the network are, and every window is a WSL session.
DELAY = "PT30S"
# What a right task says in its export. Windows leaves an <Enabled> out when it is true.
WANT = {"command": PS, "arguments": ACTION_ARGS, "triggers": "LogonTrigger", "delay": DELAY, "trigger enabled": "true",
        "enabled": "true", "DisallowStartIfOnBatteries": "false", "StopIfGoingOnBatteries": "false",
        "ExecutionTimeLimit": "PT0S", "MultipleInstancesPolicy": "IgnoreNew", "Priority": "4"}


def win_to_wsl(p):
    return "/mnt/" + p[0].lower() + p[2:].replace("\\", "/")


def powershell(script):
    """-> (exit code, stdout, stderr) of one Windows PowerShell command."""
    r = subprocess.run([win_to_wsl(PS), "-NoProfile", "-NonInteractive", "-Command", script],
                       capture_output=True, text=True, errors="replace", timeout=time_budget.CALL_S)
    return r.returncode, r.stdout.replace("\r", "").strip(), " ".join(r.stderr.split())


def q(v):   # a PowerShell single-quoted literal: an apostrophe would end the string
    return "'" + v.replace("'", "''") + "'"


READ = ("$ErrorActionPreference = 'Stop'; $k = Get-ScheduledTask | Where-Object { $_.TaskPath -eq %s -and $_.TaskName -eq %s }; "
        "if ($k) { Export-ScheduledTask -TaskPath %s -TaskName %s } else { 'ABSENT' }"
        % ((q(TASK_PATH), q(TASK_NAME)) * 2))
REGISTER = ("$ErrorActionPreference = 'Stop'; "
            "$a = New-ScheduledTaskAction -Execute %s -Argument %s; "
            "$t = New-ScheduledTaskTrigger -AtLogOn -User \"$env:USERDOMAIN\\$env:USERNAME\"; $t.Delay = '%s'; "
            "$s = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries "
            "-ExecutionTimeLimit ([TimeSpan]::Zero) -MultipleInstances IgnoreNew -Priority 4; "
            "Register-ScheduledTask -TaskPath %s -TaskName %s -Action $a -Trigger $t -Settings $s -Force "
            "-Description 'Opens the fleet windows 30 s after a logon (install_fleet_shortcut.py). The Startup folder is not "
            "used: Windows ran it 5 min late on 2026-12-25.' | Out-Null"
            % (q(PS), q(ACTION_ARGS), DELAY, q(TASK_PATH), q(TASK_NAME)))


def shortcut_script(lnk):
    return ("$ErrorActionPreference = 'Stop'; $s = (New-Object -ComObject WScript.Shell).CreateShortcut(%s); "
            "$s.TargetPath = %s; $s.Arguments = %s; $s.WorkingDirectory = %s; "
            # Windows Terminal's icon: what the shortcut opens is terminals, and the icon is how it is found on a busy Desktop.
            "$s.IconLocation = %s; $s.Description = 'Open the agent fleet, tiled'; $s.Save()"
            % tuple(q(v) for v in (lnk, PS, ACTION_ARGS, REPO_WIN, WT + ",0")))


def task_faults(export):
    """The export of the task, or 'ABSENT' -> what differs from WANT, [] when it is right. ValueError: not an export."""
    if export == "ABSENT":
        return ["the task is absent"]
    try:
        root = ET.fromstring(re.sub(r"^\s*<\?xml[^>]*\?>", "", export))
    except ET.ParseError as e:
        raise ValueError("the export of the task is no XML (%s)" % e)
    for el in root.iter():
        el.tag = el.tag.rsplit("}", 1)[-1]

    def text(path, default=None):
        el = root.find(path)
        return default if el is None else (el.text or "").strip()
    triggers = list(root.find("Triggers") if root.find("Triggers") is not None else [])
    got = {"command": text("Actions/Exec/Command"), "arguments": text("Actions/Exec/Arguments"),
           "triggers": ",".join(t.tag for t in triggers) or "none", "delay": text("Triggers/LogonTrigger/Delay"),
           "trigger enabled": text("Triggers/LogonTrigger/Enabled", "true"), "enabled": text("Settings/Enabled", "true")}
    got.update({k: text("Settings/" + k) for k in WANT if k not in got})
    return ["%s is %r, not %r" % (k, got[k], v) for k, v in WANT.items() if got[k] != v]


def read_task(ps):
    """-> what is wrong with the registered task ([] = right). OSError when Windows did not answer."""
    rc, out, err = ps(READ)
    if rc or not out:
        raise OSError("Windows did not say whether the task is there (exit %s): %s" % (rc, err or "no output"))
    return task_faults(out)


def main(argv=None, ps=powershell, desktops=DESKTOPS, startup=STARTUP, launcher=None, to_wsl=win_to_wsl):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--apply", action="store_true", help="write the shortcut and the task (default: plan only)")
    ap.add_argument("--desktop", help="override the Desktop folder (Windows path)")
    args = ap.parse_args(argv)

    if not os.path.exists(launcher or to_wsl(SCRIPT)):
        print("COULD NOT LOOK: the launcher is missing: %s (./mirror sync)" % SCRIPT)
        return 3
    desktop = args.desktop or next((d for d in desktops if os.path.isdir(to_wsl(d))), None)
    if not desktop:
        print("COULD NOT LOOK: no Desktop folder found; pass --desktop")
        return 3
    lnk, copy = desktop + "\\" + NAME, startup + "\\" + NAME
    try:
        faults = read_task(ps)
    except (OSError, ValueError, subprocess.TimeoutExpired) as e:
        print("COULD NOT LOOK at the logon task, so nothing was changed: %s" % e)
        return 3

    mode = "" if args.apply else "PLAN "
    print("%sdesktop shortcut: %s\n    runs %s %s" % (mode, lnk, PS, ACTION_ARGS))
    print("%slogon task %s%s: %s" % (mode, TASK_PATH, TASK_NAME, "register it again: " + "; ".join(faults) if faults else "matches"))
    print("%sStartup copy %s: %s" % (mode, copy, "remove" if os.path.exists(to_wsl(copy)) else "absent already"))
    if not args.apply:
        print("\nnothing written. Re-run with --apply.")
        return 0

    rc, _out, err = ps(shortcut_script(lnk))
    if rc or not os.path.exists(to_wsl(lnk)):
        print("FAILED: the desktop shortcut was not written: %s" % (err or "it is not there"))
        return 1
    if faults:
        rc, _out, err = ps(REGISTER)
        if rc:
            print("FAILED: Windows did not register the logon task: %s\nThe Startup copy stays." % err)
            return 1
        try:
            faults = read_task(ps)
        except (OSError, ValueError, subprocess.TimeoutExpired) as e:
            faults = ["it could not be read back: %s" % e]
        if faults:
            print("FAILED: the logon task is still wrong: %s\nThe Startup copy stays." % "; ".join(faults))
            return 1
    try:
        os.remove(to_wsl(copy))
    except FileNotFoundError:
        pass
    except OSError as e:
        print("FAILED: the Startup copy was not removed, so two automatic starts stand: %s" % e)
        return 1
    print("READY: the desktop shortcut and the logon task stand; the Startup folder holds no copy.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
