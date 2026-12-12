# Measurements: SteveDesktop's two Linux volumes, job by job (2026-12-11)

Line `RIMMANDRAKE_STEVEDESKTOP_TWO_DISKS_MEASURE_THEN_PLACE`. The owner's order, about 10:33 AM PST 2026-12-11: "Agreed,
large Linux disk, test it, then enable only the job types on it that tolerate non-SSD placement."

- The fast disk: `~/rm` (`/dev/sde`, the 80 GiB VHDX on the NVMe).
- The large volume: `/` (`/dev/sdd`, `D:\WSL\Ubuntu\ext4.vhdx` on the 14 TB hard disk). Trial root `/home/mandrake/rmbig`.
- Instrument: `infrastructure/stevedesktop/rm_ssd/disk_trial.py`. The large volume runs first in each pair, so a warm host
  cache can only favour the fast disk.

## The two readings, stated before the runs

The reading of each job is the ratio of its wall time on the large volume to its wall time on the fast disk.

- **Works (tolerates the hard disk): 1.0.** The job takes as long as on the fast disk.
- **Fails: 5.0.** This is the ratio that the owner called "Uselessly Slow" on 2026-11-25: a 4.7 GB tree write took 121 s
  on the hard disk and 24 s on the NVMe (`RIMMANDRAKE_MOVE_STEVEDESKTOP_CLONES_TO_SSD_LINUX_DRIVE_SITS_ON_HARD_DISK`).
- By `src/RimMandrake/Utils/two_readings.py`, a ratio of 2.33 or less is PASS, 3.67 or more is FAIL, and a ratio between
  them is UNDECIDED. The Conductor decides an UNDECIDED job type from the seconds that the job adds to one run.

| job type | the job measured | the run it belongs to |
|---|---|---|
| tip check | one whole pass: the full tree at `07b0d7ae470f`, then the 273 checks of Archmagi's pass of 18:13 UTC (range `9a9ce82745d0..07b0d7ae470f`), 3 workers | rm-tip-check (Archmagi today: 736 s) |
| read-only job (a slim helper run) | a slim pool clone made by `scratch_clone.py clone --slim --fetch`, then `git status` twice | every detached helper that is no mod run |
| in-game visit (a full mod run) | a full pool clone by `scratch_clone.py clone --checkout --fetch`, then `git status` twice and a read of every file of the largest mod folder | every mod run (`detached_helper.clone_full`) |

## Readings (Fri 2026-12-11, 10:38 AM to 12:39 PM PST, on SteveDesktop, other runs live on the machine)

| job type | large volume | fast disk | ratio | two_readings | decided |
|---|---|---|---|---|---|
| read-only job: slim clone + `git status` twice | 27.2 s (25.4 + 1.6 + 0.2) | 15.3 s (14.8 + 0.4 + 0.2) | 1.78 | PASS | `helper` may go to the large volume |
| in-game visit: full clone + `git status` twice | 88.7 s (86.1 + 2.3 + 0.2) | 30.3 s (29.5 + 0.5 + 0.3) | 2.93 | UNDECIDED | decided by the file work below |
| in-game visit's file work: a cold read of every file of `src/RimMandrake/FlowWorks` (0.67 GB), page cache dropped first, twice | 53.4 s, 66.3 s | 3.1 s, 3.7 s | about 17 | FAIL | `mod` stays on the fast disk |
| tip check, one whole pass (fresh tree, 273 checks, 3 workers) | 3634 s (tree 91 s, checks 3543 s) | 1758 s (tree 23 s, checks 1735 s) | 2.07 | PASS against the fast disk | the tip check does not move: see below |
| a check's temp files: `selftest_pipeline_pause.py` alone, `TMPDIR` on each disk, twice | 198.0 s, 128.6 s | 32.7 s, 29.9 s | 4.3 to 6.1 | FAIL | the door's checks write their temp files on the fast disk (`RM_CHECK_TMPDIR`) |

- Cold reads of a slim clone's own work, page cache dropped first, twice each (large volume / fast disk): `git status`
  23.0 and 9.3 s / 1.0 and 1.2 s; a `grep -r` of `src` 9.0 and 6.4 s / 1.0 and 1.4 s; `selftest_tick_reads.py` 34.0 and
  26.6 s / 15.9 and 19.4 s. Each file is read cold once in a run, then from the page cache, so a helper's run of 30 to
  90 minutes pays them once: under a minute. This keeps `helper` a PASS, and it is the reason `mod` is not one: a mod
  run reads hundreds of megabytes of textures it has not read before.
- Worker scratch trees (`scratch`) are slim clones and Codex job clones (`scratch_clone.py clone`): the slim reading
  decides them.
- The door's check trees are on the large volume since 2026-12-03 (`RM_TREECHECK_KEPT_ROOT`). A kept tree is reused,
  so the 91 s against 23 s of a fresh tree is paid rarely.

## What differs from 2026-11-25

- Then, a 4.7 GB tree write took 121 s on the hard disk against 24 s on the NVMe, and every clone sat there. That
  reading stands: a fresh full tree is still 3 to 4 times slower (86.1 against 29.5 s, 91 against 23 s).
- New: the cost depends on the job. A slim clone is 1.7 times slower, and a run reads its few files from the page cache
  after the first touch. A mod run reads hundreds of megabytes cold, about 17 times slower. So the order of 2026-11-25
  still holds for mod runs, `store.git`, the seat clones and the test lane's runners, and the owner's order of
  2026-12-11 opens the large volume to helpers and scratch trees only.
- New: the slowest part of a check run on SteveDesktop was not the tree at all but the seat temp folder on the hard
  disk (`~/.seat-tmp`), which every run used, before and after 2026-11-25.

## The tip check stays on Archmagi

- Archmagi ran the same pass (`9a9ce82745d0..07b0d7ae470f`, the same 273 checks) in 736 s at 18:13 UTC. SteveDesktop
  took 1758 s with the tree on the fast disk and 3634 s with it on the large volume, where its check trees live. A
  move would make the pointer lag 2.4 to 4.9 times longer.
- Both SteveDesktop passes wrote their temp files on the hard disk. One more pass, with the kept tree on the large volume
  reused (22.9 s) and `RM_CHECK_TMPDIR` on the fast disk, took 2853 s (12:40 to 13:28 PM PST). Three publishes and a
  fresh read ran on the machine at the same time, so this reading is not a clean one. It is still 3.9 times Archmagi's
  736 s, and the tip check stays on Archmagi.
- Not measured: ten runs at once on the large volume; a cold read after a reboot of SteveDesktop.

## The standing record

The owner, about 4:40 PM PST 2026-12-11: "Let's watch the speed of items on the big disk carefully on Steve desktop."
Page: `design/specs/2026-12-11-run-speed-record/boundary.md`.

- Every detached run that ends on SteveDesktop has one row in `/mnt/d/ClaudeWork/logs/rimmandrake/run_speed.jsonl`
  (unit, item, disk, job kind, `clone_s`, the seconds of its publishes and their tree waits and tree checks,
  `tool_seconds`, `model_seconds`; a value not measured reads `UNMEASURED: <cause>`). `detached_helper.return_clone` writes it.
- Read it on SteveDesktop: `python3 src/RimMandrake/Utils/run_speed.py report`. From Archmagi:
  `ssh mandrake@stevedesktop-wsl 'cd ~/rm/bench && python3 src/RimMandrake/Utils/run_speed.py report'`. It prints, per job kind,
  the large-disk rows against the fast-disk rows (count, median, worst, ratio) and the `two_readings` verdict of each
  ratio; with fewer than 3 rows on a side it prints UNDECIDED and the counts. `run_speed.py backfill` writes the rows of
  runs that ended before the record began.
- A disk step that reads FAIL, or a clone or tree wait over 2.0 times this page's worst value, writes one line headed
  `RUN SPEED` to the Conductor log (over ssh to Archmagi, as SteveDesktop has no log of its own).
- The wake does not print it: its report is on SteveDesktop's disk, and one line on Archmagi cannot read it.
