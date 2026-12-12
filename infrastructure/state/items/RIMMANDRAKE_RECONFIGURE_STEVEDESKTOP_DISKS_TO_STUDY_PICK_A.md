# RIMMANDRAKE_RECONFIGURE_STEVEDESKTOP_DISKS_TO_STUDY_PICK_A

The user's order of 2026-12-12 (his words are on the ledger event of this item): reconfigure SteveDesktop to
Configuration A of `design/specs/2026-12-12-machine-disk-layout/study.md` (sections 4 and 6). The Conductor owns this
item and reads its state at each Troubleshooter wake until it is done.

## Rules of the order
- Launch nothing new on SteveDesktop until the reconfiguration is done.
- Reconfigure only after the runs there have wound down.
- `old_computer` moves off the NVMe to `D:`: the user said yes.
- Ask the user by card: what else may move off the NVMe, and which large unused programs may be uninstalled.
- Write the new configuration in a simple note. Add it to the skills on SteveDesktop, with two lines: do not
  reconfigure its disks again, and read the study first. The study is a committed, protected page: no second study.
- When all of it is done: retire this item, and go on with the Troubleshooter work.

## Steps (study section 6) and their state
| step | what | state |
|---|---|---|
| 0.1 | `publish.kept_root` serves a clone under `RM_BIG_ROOT` | LANDED 8529a25b47 (2026-12-12); not yet seen on a new clone on SteveDesktop |
| 0.2 | remove the private check trees under `~/rmbig` as each run ends | open |
| 0.3 | publish selection and style trees under a setting (`/dev/shm/rm-publish`) | open |
| 0.4 | two publishes at once from hard-disk clones until stage 2 | held by hand: the thaw loop `rm-conductor-thaw-scanfix-20261212` on SteveDesktop keeps two Codex jobs live |
| hold | no new launch on SteveDesktop | IN FORCE. Since 3:17 PM PST 2026-12-12 the switch `machine_closed.py close SteveDesktop` is set in Archmagi's control store (built by 0890cba9aa8d; lift with `machine_closed.py open SteveDesktop`), and the test lane is paused by hand until 2026-12-15 (`testq.py pause`; end it at the lift). Older acts still stand: `ticket_lane.steve_slots = 0` (ct_000973, was 6) and the ticket lane off (ct_000972). Not covered: a program on SteveDesktop that starts work with `router.binds` off; SteveDesktop's dispatch clone does not hold `machine_closed.py` yet. Not seen live: a launch refused by the switch |
| wind-down | the runs on SteveDesktop end | on the user's order "clear out that machine ASAP" (3:07 PM PST 2026-12-12): thaw loop stopped, a write-now stop order on each of the 16 runs (acts ct_000063 to ct_000078 of SteveDesktop's control store), frozen jobs thawed. At 3:17 PM PST: 3 Codex jobs and the DirectSun visit (Steve1) left, each has seen its order; the test lane job J20261212T215339Z-4e7615 (the FlowWorks bridges walk) took Steve2 at 3:12 PM, before the lane pause, and runs to its end. Then: void the DirectSun run, read both games free |
| 1.1 | read whether OneDrive syncs `old_computer` | READ 2:50 PM PST 2026-12-12: the folder and its files carry OneDrive's reparse mark, so OneDrive manages it; a local move or delete also removes the cloud copy. Whether each file is uploaded: NOT read. The copy of 2026-11-01 is under `D:\sjlewis` |
| 1.2 | prove the copy on `D:` (file count, bytes, SHA-256), copying what is missing | open; after the wind-down, because it reads the hard disk for about an hour |
| 1.3 | delete `C:\Users\sjlewis\OneDrive\Desktop\old_computer` | open |
| card | how `old_computer` leaves (online-only, move, or unlink OneDrive); what else moves off the NVMe; which programs to uninstall | ASKED in text 2:57 PM PST 2026-12-12 (a card was held back: he was away); scan result: beyond `old_computer` 52 GB could move, every installed program together is under about 15 GB. Until he answers: the plan is online-only for `old_computer`, nothing more moved, nothing uninstalled |
| 2.1 | `C:\WSL\rmssd\rmbig.vhdx`, 300 GB fixed | open |
| 2.2 | attach it and make the file system | open |
| 2.3 | mount it at `/home/mandrake/rmbig` (old folder moved aside) | open |
| 2.4 | `testcentre_env.sh`: `RM_BIG_KINDS=scratch,helper,mod`, `RM_TREECHECK_KEPT_ROOT`, `RM_CHECK_TMPDIR`, seat temp | open |
| 2.5 | delete the old `~/rmbig` and `~/rm-trees` on the hard disk; extend `rm_ssd_check.py`; correct `RUNBOOK.md` | open |
| 3.1 | the system image to the NVMe, only if the hard disk still reads over 30% busy after stage 2 | open |
| note | the simple note of the new configuration; the `using-stevedesktop` skill and its neighbours | open |
| done | one day of runs with the hard disk under 20% busy; then retire this item | open |
