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
| 1.1 | read whether OneDrive syncs `old_computer` | READ 3:36 PM PST 2026-12-12 (metadata read; no file opened; `CfGetPlaceholderStateFromFindData` per file, list `c_cfstate.txt`): every file on `C:` is a hydrated cloud placeholder (reparse tag 0x9000e01a; no file carries Offline, RecallOnOpen or RecallOnDataAccess, so none is online-only); 168,272 files (603,084,111,465 B) read PLACEHOLDER + IN_SYNC (state 0x9: OneDrive's own flag that local equals cloud, none partial); 482 files (113,683,146 B: Thumbs.db, `~$` lock files, .DS_Store, .tmp) are not placeholders (state 0, the Pinned+Unpinned attribute pair) and OneDrive does not hold them. A local move or delete of the folder also removes the cloud copy. IN_SYNC is not a read of the cloud's own file list; OneDrive.exe runs (since 12/9). |
| 1.2 | prove the copy on `D:` (file count, bytes, SHA-256), copying what is missing | DONE 5:35 PM PST 2026-12-12. **COPY PROVEN**: every one of the 168,754 files on `C:` has an equal-content (SHA-256) file on `D:`. Folder on `C:`: 168,754 files, 603,197,794,611 B (logical and per `GetCompressedFileSize`: the same), all on the disk, 0 online-only; the NVMe really holds the whole 603 GB (`C:` free 26.7 GB at 3:36 PM). All files sit under `old_computer\sjlewis`; `old_computer\Users` holds no file. Copy: `D:\sjlewis` (510,815 files; it holds more than `old_computer`). Compared path for path (`old_computer\sjlewis\X` = `D:\sjlewis\X`), SHA-256 of all 168,754 on `C:` (0 errors) and 168,669 on `D:`: **168,414** same path and same hash (597,891,941,172 B); **258** no file at that path but the same hash at another path on `D:` (`same_content_other_path.tsv`); **76** on `C:` only (1,298,536,316 B incl. the 1.2 GB `Movies\Arrival 2016 ... .m4v`, Pictures\Faces, Pictures\Raelen\headshots, 5 more): copied by robocopy (named files, no /MIR /PURGE /MOV) into `D:\sjlewis`, all 76 re-hashed equal to `C:`; **6** same path but different content on `D:` (3 are 1,018,642/371,283/332,106 B on `C:` against 992,628/411,762/370,180 B on `D:`; 3 same size and date, different hash: Belials_Brood.pdf, 2 win64 .enc): `D:`'s file kept, never overwritten; the `C:` version copied to `D:\sjlewis_variants_from_old_computer\sjlewis\...` and re-hashed equal (`differs_at_same_path.txt`). 168,414 + 258 + 76 + 6 = 168,754. Not compared: empty folders, security descriptors, alternate data streams, file contents of the 342,061 `D:`-only files. The full lists and logs: `D:\ClaudeWork\rimmandrake\steve_reconfig\` on SteveDesktop (`c_enum.csv`, `d_enum.csv`, `c_hash.tsv`, `d_hash.tsv`, `c_cfstate.txt`, `copied_missing.txt`, `copy_missing.log`, `same_content_other_path.tsv`, `differs_at_same_path.txt`, `hasher.ps1`). Commands: `Get-ChildItem -Recurse -Force -File` (metadata), a .NET SHA-256 reader (`hasher.ps1`; 8 threads on `C:`, 3 on `D:`; `C:` 27 min, `D:` 69 min, 3:39 to 4:48 PM). |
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
