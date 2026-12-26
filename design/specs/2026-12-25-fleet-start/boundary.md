# BOUNDARY: the fleet windows open by themselves after a logon, Design Version 0.1.0

Code: `src/RimMandrake/Utils/install_fleet_shortcut.py`, `src/RimMandrake/Utils/fleet_start_check.py`,
`src/RimMandrake/Utils/launch_fleet.ps1` (the start record and the lock of one launch at a time), and in
`src/RimMandrake/Utils/deadman_check.py` the call of `fleet_start_check.arm()`. Tests:
`src/RimMandrake/Utils/selftest_fleet_start.py`; the tiles that the launcher opens are tested by
`src/RimMandrake/Utils/selftest_launch_fleet_tiles.py`. Line:
`RIMMANDRAKE_TAKE_THE_HANSOLO_WINDOW_OUT_OF_THE_FLEET_LAUNCH`.

The danger guarded: Archmagi starts again and the fleet windows do not open. On 2026-12-25 the logon was at 6:53:08 PM and
the Startup-folder shortcut began the launch at 6:58:03 PM, because Windows holds the Startup folder back after a boot.

## ACCEPTS

- **archmagi.** The one machine with fleet windows. On another machine the check answers nothing.
- **a-logon-that-starts-wsl.** The Windows task `\WSL Keepalive` starts WSL at each logon, so a new boot id of WSL is a new
  logon to look at. The check asks Windows for the logon time once for each boot id.

## DOES NOT SURVIVE

- **a-second-logon-in-one-wsl-boot.** A sign-out and a sign-in that leave WSL running are not looked at.
- **windows-that-open-and-die.** The check reads when the launch began. `memwatch.py` reads whether the windows live.

## PROMISES (each one has a test of the same name)

- **the-logon-task-is-made-or-repaired.** An absent task, and a task with another action, trigger, delay or setting, or one
  that is disabled, is registered again and read back. A task that matches is not written.
- **a-task-that-cannot-be-read-is-not-called-absent.** The installer says COULD NOT LOOK and changes nothing.
- **the-startup-copy-goes-only-when-the-task-stands.** The Startup-folder copy is removed after the task is read back as
  right. When the task cannot be made, the copy stays, so one automatic start is always there.
- **the-desktop-shortcut-stays.** Each run writes it, with no `-DelaySec`.
- **a-plan-writes-nothing.** With no `--apply` nothing changes, and the plan names each act.
- **the-launcher-records-each-real-start.** A launch writes its start time and the program that started it, before it opens
  a window. A test, a survey and a close of test tiles write no record.
- **a-late-or-missing-start-is-named.** No launch by the task within 2 minutes of the logon is a fault that gives the logon
  time and what began instead. A start by a click is not the task's start.
- **a-start-in-time-is-no-fault.** The task's launch within 2 minutes reads kept, and stays kept when the record is trimmed.
- **what-could-not-be-seen-is-neither.** An unread logon time, an unread record, a logon less than 5 minutes old and a logon
  from before the first record leave the arm out: no ticket is filed and none is closed.
