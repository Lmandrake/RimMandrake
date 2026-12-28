# Parked: the landing that retires the old pipeline (line RIMMANDRAKE_RIMMANDRAKE_STOP_THE_MACHINERY_THE_DIAGNOSIS)

Parked on Dec 28, 2026, about 7:10 AM PST, by the Conductor's order: Archmagi is powered off for the drive repair.
Nothing of this landing is on main. The first try was refused by the publish door at 6:53 AM PST; its two causes are repaired.

## State
- Local branch `wip` = 777b996a544 (the landing's content). This branch, `work/stop-the-machinery-parked`, is `wip` plus
  the folder `Transient/stopmach/` (scratch tools and this note). The folder must NOT go into the landing.
- The base of `wip` is 319bd81b0a6 on origin/main.
- Scratch folder: `D:\ClaudeWork\scratch\stopmach` (tools, HANDOFF.md, landmsg.txt). If it is lost, the copy here serves.
  `. env.sh` starts each shell; copy it to /tmp/env.sh first (the reboot clears /tmp).
- No run of this line is live; no game is held by it. The held timers are disabled, so the reboot does not start them.
  After the boot, check: `systemctl --user list-timers` shows none of the names in HANDOFF.md or census.md.

## Green now
- selftest_control whole; the control-surface page covers 42 of 42 promises. Four promises got their tests back or a new
  one: the owner's hold lifts by the user or the Conductor, the gates on Guardian read Archmagi's copy, every gate says
  what the run's order covers, a void is written once.
- The three one-off acceptance tests that the door refused: two deleted with their retired parts, rank3 passes 15 of 15.

## Next try, in order
1. `git switch wip`; `git fetch`; rebase on origin/main (squash first; take the wip side of a conflict).
2. The control-surface page still names the one-mod rule and the advancing list (lines 121, 133, 200, 230, 235, 236, 346): cut.
3. Read the possibly lost LIVE promises of the other pages (`python3 src/RimMandrake/Utils/boundary_check.py`, no
   arguments): run-end-continue, pager, account-plan can_use, easy-spot-stop, one-control-store, seat-model store,
   game-kept-for-its-run, loaded-receipt, held-game-use, truestore, card-brief-spend, conductor-jobs clone return.
   Restore the test where the behaviour lives; cut the promise where its part is retired.
4. Tell the CONDUCTOR just before the try. Make one commit from `wip^{tree}` on origin/main with landmsg.txt, on its own
   branch, then `./publish` with no paths. Write the sha before the landing into the line as the way back.
5. Tell the CONDUCTOR "landed" or "refused". Then read each act again on main: a detached launch on both machines, a
   queued launch, the wake at a run's end, `rimflow said` and `direct`, game_lock, the account plan, seat_restart wake,
   ./publish, the HanSolo next step.
6. Not proved with a real run: the account switch by plan (it was due about 11:30 AM PST Dec 28).
7. Then: uninstall the retired units on both machines, set Operations' clock runs to none, lift the dead stops, drop the
   moot tickets, the text-only landing, the disk clean-up, the owed fresh reads (a2445c3aa444, d67757e8c70c, 49d550b54591,
   c01fd4e39340, 76531ea1b169, f6c55c29e9e4, 9f7f881f5272), the report table, RESULT.md, and the close of both lines.

## Lessons not filed yet (`python3 src/RimMandrake/Utils/lessons.py add "..."`)
- A test that is red on the base too can hide a new break: compare the failure lines, not only the exit codes.
- A state file written without fsync before its rename is full of NUL bytes after a machine crash, and a program that
  refuses such a state stops for good: move the file aside and start new.
