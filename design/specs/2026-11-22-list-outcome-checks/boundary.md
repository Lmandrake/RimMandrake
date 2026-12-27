# BOUNDARY: outcome checks on list items, and the tick that closes what passes, Design Version 0.1.0

Code: `src/RimMandrake/rimflow/list_effect.py` (all of it), `src/RimMandrake/rimflow/model.py` (the `effect` field of
`file`, the `effect` verb, `Item.effect` and `Item.effect_seen`), `src/RimMandrake/rimflow/cli.py` (`file --effect`,
`effect`, the shared live gate on a Workshop Pipeline check-close), `src/RimMandrake/Utils/systemd/rm-list-effect.{service,timer}`.
Item: `RIMMANDRAKE_BUILD_LIST_OUTCOME_CHECKS_SEVEN_DONE_NEVER_CLOSED`, step 1 of
`design/specs/2026-11-22-coordination-every-agent-must-use/plan.md`. Why: 7 of the 48 Conductor debts in the census of
2026-11-22 were done and never closed. Each promise has a test of its name in
`src/RimMandrake/rimflow/selftest_list_effect.py`. This page covers only these parts of the files named.

## ACCEPTS (the only inputs this is built for)

- **an-outcome-check-text.** One string in one of three forms: `path-has:<repo path>::<text>` (the file holds the text),
  `path-lacks:<repo path>::<text>` (the file exists and does not hold the text) and `cmd:<shell command>` (run by
  `bash -c` from the clone's root; exit 0 holds, exit 1 fails, any other exit, a timeout or a command that cannot start
  is unmeasured). A repo path is relative and has no `..`; a file outside the repo is checked with `cmd:`.
- **a-ledger-item-outside-a-mod.** Any ledger item. A mod's own state is not in the ledger and is not touched.
- **the-clone-the-tick-runs-in.** The tick reads files and runs commands in the clone it runs from (the dispatch clone,
  kept level with origin/main by its own sync). A check reads that clone's bytes.

## DOES NOT SURVIVE (not promised)

- **a-check-that-reads-a-stale-clone.** A check on a clone behind origin/main reads old bytes; a `path-has` that holds on
  origin may read fails for a beat. The next beat after the sync reads it again.
- **a-cmd-check-that-changes-the-world.** A `cmd:` check is run as written on every beat. A command with side effects
  repeats them. The filer writes a read-only command.
- **a-check-that-passes-for-the-wrong-reason.** A `path-has` text that also appears for another reason closes the item.
  The attach gate refuses a check that held already when the item was filed, and nothing more.

## PROMISES (each one is owed a test of the same name)

- **parse-reads-three-forms-and-never-raises.** `parse` returns the kind and its parts for each of the three forms, and
  `{"kind": "unreadable", "why": ...}` for anything else (empty, an unknown prefix, a path check with no `::text`, an
  absolute path or `..`), with no exception.
- **holds-keeps-could-not-look-apart-from-fails.** `holds` returns `holds`, `fails` or `unmeasured`. A missing page is
  `fails` for `path-has` (the text is not there) and `unmeasured` for `path-lacks`. A command that cannot start, exits
  other than 0 or 1, or outlives its deadline is `unmeasured`. An unreadable check is `unmeasured`. Unmeasured is never
  `holds` and never `fails`.
- **a-cmd-check-finds-a-windows-program-off-a-bare-path.** `run` adds the Windows dirs of this WSL (`cmd_path`:
  `/mnt/c/Windows/System32`, `/mnt/c/Windows`, the PowerShell dir, each user's `WindowsApps`) to the PATH of each `cmd:`
  check, so a timer's shell finds `python.exe`. The beat's own PATH is not changed, a dir already on PATH is not added
  twice, and a program found nowhere still reads `unmeasured` (exit 127). `list_dispatch.py` runs its checks through
  `run`, so it holds no ready ticket for a `python.exe` that its shell cannot find.
- **a-cmd-check-that-names-this-machine-over-ssh-runs-here.** In a `cmd:` check, a plain `ssh <target> <command>` whose
  target is this machine (`live_line.HOSTS`) runs the command here, in the login shell and from the home folder, with
  its own exit code. Tailscale SSH refuses a machine's connection to itself, so a check that asks Archmagi read
  unmeasured on every tick there. A target that is another machine, and an ssh with no command, go to the real ssh. An
  ssh that another program starts (`timeout 10 ssh ...`) is not covered. Item OPS_DISK_DRAIN_XPPR_XYMP.
- **a-cmd-check-leaves-no-temp-files.** `run` gives each `cmd:` check its own TMPDIR (also TMP and TEMP) under the
  per-run tmp root (`run_tmp.py`), and deletes that dir when the command ends: on holds, fails, unmeasured and a
  deadline. A check that makes temp files or git repos through `tempfile` leaves nothing in /tmp. A check that writes
  a literal /tmp path is not covered: the reaper's /tmp backstop takes it.
- **decide-closes-only-on-holds-and-leaves-an-item-with-no-check-alone.** `decide` is `close` on holds, `work` on fails,
  `blind` on unmeasured, `no_effect` for an item with no check (whatever the verdict) and `closed` for an item that is
  done, dropped or superseded.
- **a-check-that-already-holds-is-refused-at-attach-unless-seen-failing-at-filing.** `attach_gate` accepts a check that
  fails now; a path check that holds now and failed at the item's filing commit; or a check that holds, with the filer's
  stated reason why it cannot be seen failing. It refuses a check that holds with no reason, and a vacuous command
  (`true`, `:`, `exit 0`, `echo …`) even with one. Each refusal names its path to pass. An unreadable or unmeasured
  check is refused with its cause.
- **a-check-read-from-an-unpublished-file-is-refused-at-attach.** `attach_gate` refuses a `cmd:` check that fails
  here when a repo file that the command names differs here from origin/main (edited, or deleted here). Names are
  read as the shell reads them (`chk.py;` names chk.py). The beats run origin's copy, so
  there the check may hold and close the item before the work lands. The refusal names the files and its path to
  pass: a new file (origin lacks it, so the beats read unmeasured until it lands), or shape before the edit. A file
  that origin lacks is not refused, staged or committed here or not. When git cannot say (no repo, no origin/main), the gate accepts as before.
- **file-and-effect-record-the-check-and-its-red-reading.** `rimflow file --effect` and `rimflow effect <ID> --check`
  write the check and the attach reading on the ledger; `Item.effect` and `Item.effect_seen` replay them;
  `rimflow effect <ID> --clear` removes the check. A refused attach writes nothing.
- **the-tick-closes-a-passing-item-as-the-pipelines-act-with-the-output.** A beat with `--apply` closes an open item whose
  check holds and whose live gate allows the close: a `close` with `noCode` naming the check, the head sha and the check's output, a `role_unit` (the timer's
  unit), seat BENCH, and no `ownerSaid`, `byCard` or `perRuling`. The output is also kept whole in the evidence folder.
- **both-ticks-keep-an-operational-item-open-until-its-live-promise-holds.** A check-close by either tick reads
  `origin/main` for commits naming the item in their subject. If `live_line.needs_line` wants a promise for a changed
  path, the close needs a live line that holds now and is current for the change. It can come from the item (an existing
  promise or `## live`) or a `# Live:` declaration on a changed systemd unit. The close records the line. An item that
  still owes a live line stays open with a single note naming the repair command. An unreadable git read leaves the item
  open as `blind`. The next tick can close an item after the live line starts holding. Ordinary non-operational items
  with no live line close as before.
- **the-tick-closes-nothing-on-fails-unmeasured-or-no-check.** An item whose check fails or is unmeasured is not closed,
  and an item with no check is not looked at. A note on an item closes nothing.
- **the-tick-obeys-pause-and-pipe-off.** Under the pipeline's pause (`pipeline_pause.blocks`), under `pipe off all`,
  `pipe off family:list_effect` or `pipe off item:<ID>`, and when the control store cannot be read, the beat closes
  nothing (the item reads `pipeline_paused`, `off` or `blind`).
- **the-tick-launches-nothing-and-files-nothing.** A beat writes no `file`, `spawn` or `start` and starts no unit. It
  writes `close` or the one note for an operational item that still owes a live promise. (A `close` itself files the remainder that the item's last note names as not built:
  `design/specs/2026-11-24-close-files-its-remainder/boundary.md`.)
- **a-refused-close-is-not-sent-again-unchanged.** When `rimflow close` refuses, the beat records the refusal with the
  item's event count, says it once on the Needs Conductor line while the ticket is open (unless a run can repair it:
  a-refused-close-a-run-can-repair-rings-no-one), and sends no close for that item until the item or its check
  changes. A pending live line or an unreadable git read is checked again because either can recover between beats.
- **a-refused-close-a-run-can-repair-rings-no-one.** A refusal whose cause `CLOSE_CAUSES` knows (`run_can_repair`:
  each of them names a repair that a run can do) on an item that the lane works (`lane_takes`: no mod's work by
  `mod_work`) rings no Needs Conductor line, on its first refusal or after the item changes; the row carries its
  same-run repair (`same_run_refusal`, `close_repair`) so the closing run repairs it in the same run, and notes that
  `list_dispatch` starts one cold close-fix fallback run only if the closing run has already ended without closing
  (`design/specs/2026-12-01-close-repaired-in-run/boundary.md`,
  `design/specs/2026-11-23-list-dispatch/boundary.md` a-refused-close-a-run-can-repair-gets-one-run), which rings only
  if that run ends with the close still refused. A refusal of an unknown cause, a mod's item, or an item whose mod
  reading cannot be made rings as before. Item RIMMANDRAKE_ROUTE_GUARD_REFUSED_CLOSE_TO_A_RUN_TWO_RANG_TONIGHT (three
  rings on 2026-11-27 that started nothing) and RIMMANDRAKE_REPAIR_REFUSED_CLOSE_IN_SAME_RUN_NOT_COLD_CLOSE_FIX.
- **one-refusal-rings-once-and-never-while-a-live-run-works-the-item.** A refusal that rings rings once per refusal
  cause (`refusal_cause`) at one state of the item (its check and its state word): a later beat that sends the close
  again after a note and gets the same cause writes no second line, and its row says when the cause was said. While a
  detached run launches or runs on the item (`live_runs_on`), the beat writes no line and the ring stays pending; it
  rings once on the first beat after that run ends, if the refusal still stands, with no second close. A new cause
  rings again. When the run records cannot be read, the beat sends no close and reads `blind`
  (a-live-run-holds-its-item-and-the-tick-closes-it-after-the-run-ends), so nothing new rings. Item
  RIMMANDRAKE_RING_REFUSED_CLOSE_ONCE_FOUR_RINGS_ONE_ITEM (four lines on 2026-11-27 for one owed criterion while a live
  run worked to earn it).
- **a-live-run-holds-its-item-and-the-tick-closes-it-after-the-run-ends.** A beat sends no close to an item whose check
  holds while a run holds the item (`run_hold`): a detached run launches or runs on it (`live_runs_on`), a live work
  bundle holds it as a member (`live_bundle_of`), or its lease holds it (`work_bundle.lease_hold`: a live lease, or a
  launched run's lapsed lease while no end note names its unit). The row reads `run_live` and names that run, on a dry
  beat too. The first beat after that run ends closes it. When the beat cannot look whether a run holds the item, it
  sends no close and reads `blind`. Item RIMMANDRAKE_HOLD_EFFECT_CLOSE_WHILE_RUN_LIVE_TWO_MISFIRES (two closes under a
  live run on 2026-12-01; one filed a remainder item from the run's stale note, and a run was spent on it).
  A sent Workshop attempt follows the same hold via its current unit state
  (`design/specs/2026-12-04-codex-host-outcome-hold/boundary.md`).
- **a-refused-close-says-its-own-cause.** A refused `close_item` returns `close refused (<cause>): <the close's own
  words>; repair: <repair>` (`refusal_line`, `CLOSE_CAUSES`: an owed criterion, a card's unaccounted work, a missing
  live line, a guard, else "a cause this tool does not know"). The publish wrapper's "nothing to publish" line is
  dropped: it is a consequence, never the cause. A close that is written and waits only for its publish returns 4
  (written, not landed), not a refusal. Why: all 26 refusals of 2026-11-23 to 26 led with that line
  (RIMMANDRAKE_BUILD_STUCK_STOP_REPAIRS_HE_RULED_SIX part 6).
- **a-close-of-an-item-already-done-is-not-a-refusal.** `close_item` returns 0 when `rimflow close` refuses because that
  item is already done. An item already dropped, another item's name in the text, and every other refusal stay refusals.
  Why: on 2026-11-23 a run closed its item while the beat was at work, and the beat raised a Needs Conductor line.
- **a-dry-beat-writes-nothing.** A beat without `--apply` runs the checks and prints what it would do, and writes no
  ledger event and no state.
- **closed-reads-item-states-for-a-check.** `list_effect.py closed ID...` exits 0 when every item is done, dropped or
  superseded (with `--started`, also doing, built or validated), 1 when one is not or was never filed (each named), and 2 when it is given no item or cannot read the
  ledger: a check built on it never holds on a ledger it could not read.

Later lists beside this page: `polish.md` (none yet).
