# BOUNDARY: a spinning console host is ended, Design Version 0.1.0

Code: `src/RimMandrake/Utils/conhost_reap.py` and the `ExecStartPost` line of
`src/RimMandrake/Utils/systemd/stevedesktop/rm-scratch-reap.service.d/90-stevedesktop.conf`. Line:
`RIMMANDRAKE_END_SPINNING_CONSOLE_HOSTS_ON_GUARDIAN_BY_PROGRAM`, written Sun 2026-12-27. Each promise has a test of its
name in `src/RimMandrake/Utils/selftest_conhost_reap.py`.

## Why

A headless `conhost.exe` on Guardian kept one processor busy for days: five found on 2026-12-25, four on 2026-12-27 at
43 processor hours each. The busy reading held launches off the machine. What made the four, and its repair:
`design/specs/2026-12-27-agy-no-tty/boundary.md`. This page is the backstop.

## The design

After each hourly scratch reap on Guardian, `conhost_reap.py --apply` reads every `conhost.exe` and keeps each one's
processor time. A host that stays over the line between two readings is ended. No new timer.

## The danger the limits guard

- **MIN_CORES 0.7, MIN_GAP_S 600, MIN_AGE_S 3600.** They guard the console of live work. A live build's console prints
  for minutes, not for an hour at a full processor. The spinning hosts read 1.1 and lasted days.
- **PS_TIMEOUT_S 300.** It guards the reaper's unit: a `powershell.exe` that never returns would hold it active, and no
  later run would fire. The longest measured reading is 4 s.

## ACCEPTS (the only inputs this is built for)

- **guardian-process-list.** The `conhost.exe` rows of `Win32_Process` on Guardian, with their processor time, start
  time, command line and parent.

## DOES NOT SURVIVE (not promised)

- **other-machines.** A spinning host on a machine other than Guardian stays.

## PROMISES (each one is owed a test of the same name)

- **a-spinning-old-headless-host-is-ended.** Over 0.7 of one processor, over 1 hour old and `--headless`: ended.
- **a-busy-young-host-is-kept.** A host of 1 hour or less is kept however busy.
- **an-old-idle-host-is-kept.** 0.7 of one processor or less is kept.
- **a-host-with-no-headless-flag-is-kept.** No `--headless`, or another program name, is kept.
- **two-readings-ten-minutes-apart-are-needed.** One reading, or two closer than 10 minutes, end nothing, and a run in
  between keeps the older reading.
- **a-reused-process-id-starts-again.** The same process id with another start time has no earlier reading.
- **an-unreadable-reading-ends-nothing.** A row or a list that could not be read ends nothing and says COULD NOT LOOK.
- **each-ended-process-is-written-down.** `ended.log` gets one line each, with the parent and the start time.
- **a-dry-run-ends-nothing.** Without `--apply` nothing is ended or written.
- **a-failed-end-fails-the-run.** An end that failed exits 1; a host that changed since the reading is left alone.
- **the-end-names-the-process-it-read.** The id, the name and the start time are checked again in the call that ends it.
- **guardian-runs-it-after-each-reap.** The reaper's drop-in of Guardian runs it with `--apply`.

## Offline simulation: yes

Recorded process rows drive the decision and the record.
