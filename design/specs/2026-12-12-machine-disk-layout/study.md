# Study: where the work lives on SteveDesktop's two disks, and why the answer flipped four times

Line `RIMMANDRAKE_STUDY_MACHINE_DISK_LAYOUT_FROM_HISTORY_AND_READINGS`. Written Sat 2026-12-12, 1:16 PM to 2:40 PM PST,
by a detached worker that ran on SteveDesktop and read Archmagi over ssh. This run changed no machine setting. The
commands and raw readings are in `readings.md` beside this page. Each claim is tagged `[measured]` or `[guess ~N%]`.

The user's order, 2026-12-12: "Look at the full history, what we use, what we do, the kinds of runs we need, the
problems that happens, the real timing values, and find a right configuration. Then let's fix to it!"

## 1. The answer first

1. Put every tree that a run reads or writes on the NVMe. Keep the hard disk for cold things only: the WSL system
   image, backups, bundles, logs and the game installs. Put trees that live under a minute in RAM.
2. The NVMe has the room. 562 GB of its 931 GB is one cold folder of Steve's,
   `C:\Users\sjlewis\OneDrive\Desktop\old_computer`, last written in 2020. Every file of that folder already has a
   checked copy on `D:` (2026-11-01). Moving that folder to `D:` is the one act that needs the user's word `[measured]`.
3. With that room, add a second fixed-size work disk on the NVMe, `C:\WSL\rmssd\rmbig.vhdx` (300 GB), mounted at
   `/home/mandrake/rmbig`. All run clones, scratch clones, check trees and temp folders go there. No path changes.
4. The work disks stay fixed-size files. A fixed file cannot grow into `C:`, which is what forced the first move.
5. Today, before any move: repair one defect. Each run clone on the hard disk writes a private 6 GB check tree.
   That defect put 22 such trees, 133 GB, on the hard disk today, 17 of them between 10:10 AM and 12:20 PM, the
   hours of the jam `[measured]`.
6. The hard disk gives about 400 to 700 small operations a second in all. That carries two publishes at once, not
   twenty. No setting changes that number `[measured]`.
7. "WSL on both drives" already exists and works: during the jam the NVMe was 0.7% busy while the hard disk was
   100% busy `[measured]`. Runs move between disks by one line, `RM_BIG_KINDS`, for the next clone.
8. Archmagi needs no change: its WSL is alone on a 3.7 TB NVMe and its disk stall was 5 to 9% `[measured]`.

## 2. The dated timeline: what was decided, why, and what happened after

Each decision repaired the limit that hurt on that day and ran into the other limit. The two limits are **room on the
NVMe** and **speed of the hard disk**. Times are Pacific local.

| date | decision | his words | the reason then | what happened after |
|---|---|---|---|---|
| 2026-10-11 | Archmagi: WSL moves from `C:` to `E:\WSL\Ubuntu`, an empty 3.7 TB NVMe; the hard disk `F:` is the cold archive | "Mark the WSL move as complete" | room | Nothing. Archmagi has speed and room on one disk. It never flipped `[measured]`. |
| 2026-10-25 | SteveDesktop is set up. WSL's image is at its default place on `C:` (the NVMe) | none recorded | default | The image grows with each clone and never shrinks. |
| 2026-11-01 to 11-02 | The failing Samsung NVMe is replaced by the 1 TB Kingston. `old_computer` (561.8 GiB, 168,754 files) is checked against `D:`: 168,212 files match by SHA-256, 147 by byte compare, 328 are empty, and the 66 others are copied to `D:\ClaudeWork\backup\old_computer_66` (66 of 66 match). The delete from `C:` is planned, then "cancelled and stopped before it began" | "old_computer vs new folder on D; if a subset, the old folder is not needed" (the ledger's record of his word, 2026-11-01) | the ledger gives no reason for the cancel: unknown | **This is the root.** 562 GB of the only fast disk holds a folder with a full copy on the slow disk. Every later flip is a fight for the room that is left. |
| 2026-11-03 | `C:` has 39 GB free. Stale swap files deleted, image compacted: 68 GB free | none recorded | room | Lasts eight days. |
| 2026-11-11, 9:01 PM | `C:` has 2.6 GB free. The image (118.5 GB) moves to `D:\WSL\Ubuntu` on the hard disk with `wsl --manage Ubuntu --move` (579 s). `C:` has 121 GB free | card answer, 9:24 PM: "Keep it on the hard disk" | room. The card said that the move back needs 120 GB, all of the free space | **Flip 1: on the hard disk.** The same night: 37.6% I/O wait with 7 agents `[measured]`. |
| 2026-11-25, 12:38 AM | `~/rm` (clones, pool, `store.git`) moves to `C:\WSL\rmssd\rm.vhdx`, an 80 GiB fixed disk on the NVMe | "It is Uselessly Slow otherwise." | speed. A 4.7 GB tree write: 120.9 s on the hard disk, 24.2 s on the NVMe | **Flip 2: off the hard disk.** The disk is 80 GiB because `C:` had 109 GB free. `C:` is left with 23.6 GB. |
| 2026-11-29, 6:42 AM | The 80 GB disk "holds 0 more run clones". A worker binds the clone pool to `/` (the hard disk) | 11:22 AM: "Did you just move clones back to the larger slower drive in stevedesktop after we moved them intentionally to the smaller faster one just a week ago?" | room | **Flip 3: on the hard disk, undone in five hours** (11:43 AM). |
| 2026-11-29, 4:52 PM | One check tree on the machine, to fit the 80 GB | card: "One check tree, and repack". Not picked: "A bigger fast disk" | room | Publishes check one at a time and queue. |
| 2026-12-02 | The pool refuses new clones. The plan page counts: ten full clones need 108 GB; the disk is 29 GB short. It names two ways out, both the user's: a second NVMe, or a lift of the order for one tree | no answer recorded | room | The question stays open. |
| 2026-12-03, 5:40 PM | Six publishes waited at the one tree for up to 2 hours. The check trees move to `/` (the hard disk), two slots | "this must never happen again. It's not even CPU bound" | room. The reading used was `dd`: 1.1 GB/s on the hard disk against 320 MB/s on the NVMe | The `dd` reading measured memory, not the disk (trap, section 5). The trees are on the slow disk from now. |
| 2026-12-11, 12:41 PM | The pool floor refuses every new run for a morning while `/` has 894 GB free. Helper clones and scratch clones go to `/home/mandrake/rmbig` on the hard disk | "large Linux disk, test it, then enable only the job types on it that tolerate non-SSD placement"; 4:26 PM: "Let's watch the speed of items on the big disk carefully on Steve desktop." | room. Measured one job at a time: a slim clone is 1.78 times slower | **Flip 4: on the hard disk, by job kind.** The page says "Not measured: ten runs at once on the large volume". |
| 2026-12-12, 10:10 AM to 1:00 PM | Up to 27 publishes at once. The hard disk jams. The Conductor adds a launch brake, then proposes to move WSL off the hard disk | "Now you want to take WSL off SteveDesktop hard drive again! Look at the history of this topic please!" | speed | This study. |

What the timeline shows:

- No decision was wrong for its day. Each one was made with one limit in view: room on 2026-11-11, 11-29, 12-03 and
  12-11; speed on 2026-11-25 and 12-12.
- Two readings misled. On 2026-12-03 a `dd` run "measured" the hard disk as faster than the NVMe. On 2026-12-11 each
  job kind was timed alone, and the hard disk does well alone. The hard disk fails only when many runs share it.
- Nobody returned to the folder that takes the room. The open question of 2026-12-02 ("a second NVMe, or lift the
  order") had a third answer that was already checked on 2026-11-01.

## 3. What we run, and what each kind of run costs the disk

The tree at `HEAD` on 2026-12-12 `[measured, git ls-tree]`:

| tree | files | size | who writes it |
|---|---|---|---|
| the whole tree | 75,940 | 6.1 GB | a mod run's full clone; a check tree; a fresh tree for a red re-run |
| a slim clone (no media) | 52,488 | 1.84 GB | each helper run and each Codex job |
| the publish selection tree (`*.py`, `*.json`) | 18,672 | 821 MB | **each publish**, made and deleted (`publish.py selection_tree`) |
| the publish style tree | 6,547 and the changed paths | 90 MB | each publish, made and deleted (`publish.py style_tree`) |
| a private text check tree (the defect, section 8) | 75,940 | 6.06 GB; 6,302 MB written in 156.8 s on the hard disk | each clone under `/home/mandrake/rmbig`, at its first publish |

One kind of run, on the two disks `[measured]`:

| the job | hard disk | NVMe | RAM | when measured |
|---|---|---|---|---|
| one publish's selection tree: write, flush, walk, remove | 31.9 s, 22.1 s | 4.4 s, 4.9 s | 3.7 s, 3.7 s, 3.9 s | 2026-12-12, disk stall 16 to 46% |
| a slim clone and two `git status` | 27.2 s | 15.3 s | not measured | 2026-12-11, one job alone |
| a full clone and two `git status` | 88.7 s | 30.3 s | not measured | 2026-12-11, one job alone |
| a cold read of one mod folder (0.67 GB) | 53.4 s, 66.3 s | 3.1 s, 3.7 s | not measured | 2026-12-11 |
| a write of the whole tree (4.7 GB then) | 120.9 s | 24.2 s | not measured | 2026-11-25 |
| `git status`, cold | 9.0 s | 0.8 s | not measured | 2026-11-25 |
| one check with its temp files on that disk | 129 to 198 s | 30 to 33 s | not measured | 2026-12-11 |
| a size walk (`du`) of `/home/mandrake` | 169 s | not measured | not measured | 2026-12-12 |
| a size walk of the whole root volume | 1,107 s | not measured | not measured | 2026-12-12 |

A whole publish, from SteveDesktop's own door log
(`D:\ClaudeWork\logs\rimmandrake\publish_door.jsonl`, 3,661 publishes since 2026-12-02) `[measured]`:

| publishes already running when this one starts | A: run clones on the NVMe (2026-12-03 to 12-11) | B: helper and Codex clones on the hard disk (since 2026-12-11) |
|---|---|---|
| 0 | 37.6 s (n=1,226) | 57.1 s (n=271) |
| 1 to 2 | 62.3 s (n=828) | 78.5 s (n=357) |
| 3 to 5 | 90.4 s (n=302) | 179.4 s (n=67) |
| 6 to 9 | 96.2 s (n=57) | 396.2 s (n=27) |
| 10 or more | never reached | 974.3 s (n=128) |

- **The knee of the hard disk is at 3 publishes at once.** At 6 to 9 at once a publish takes 7 times its time alone.
  At 10 or more a publish takes 17 times as long `[measured]`.
- With the run clones on the NVMe the time rose 2.6 times from 0 to 9 at once and showed no knee. The check trees
  were on the hard disk in that period also, so the NVMe figure is an upper bound `[measured]`.
- Today's storm by hour: 10 AM, 62 publishes, median 548 s, up to 25 at once. 11 AM: 853 s, 27 at once. 12 PM: 960 s.
  From midnight to 9 AM: 32 to 101 s with at most 3 at once `[measured]`.

The disks under today's load, 30 s windows `[measured]`:

| disk | busy | reads a second | read wait | writes a second | write wait | MB a second |
|---|---|---|---|---|---|---|
| hard disk (`sdd`, the WSL root) | 100% | 342 | 26.7 ms | 41 | 166 ms | 1.9 read, 2.3 write |
| NVMe work disk (`sde`, `~/rm`) | 0.7% | 47 | 1.1 ms | 5 | 8.3 ms | 1.1 read, 0.4 write |

- The hard disk was full at 4 MB a second. The limit is the count of small operations (seeks), not bytes. Windows
  read 667 reads a second on `D:` in a later window, with `D:` 9% idle and `C:` 99.7% idle `[measured]`.
- Memory is not the cause: WSL used 11 of 62 GB, 51 GB was file cache, swap was idle. Windows has 128 GB, with 38 GB
  free `[measured]`.
- The games' own files (`D:\SteamLibrary`, `D:\ClaudeWork\rimmandrake\instances\b\game`) and the C# build stage
  (`D:\ClaudeWork\rimmandrake\build`) are on the hard disk. This run did not time a game load or a build there
  (section 8).

Room `[measured]`:

| place | size | used | what fills it |
|---|---|---|---|
| `C:` (Kingston NVMe, 931 GB) | 931 GB | 906 GB, 25 GB free | `old_computer` 562 GB; the rest of `C:\Users` 120 GB; `C:\WSL\rmssd\rm.vhdx` 80 GB; programs and Windows 92 GB; `C:\ProgramData` 21 GB; page file 8 GB. Sizes on this page are as PowerShell prints them (1 GB = 1,073,741,824 bytes) |
| `D:` (WD 14 TB hard disk) | 13,039 GB | 3,486 GB, 9,553 GB free | Steve's folders; `D:\WSL\Ubuntu\ext4.vhdx` 302.5 GB; `D:\ClaudeWork`; `D:\SteamLibrary` |
| `~/rm` (`/dev/sde`, the 80 GiB fixed disk on `C:`) | 79 GB | 63 GB, 16 GB free | `store.git`, seat clones, runners, 3 pool clones. This is the "other filesystem" of the 11.66 GB reading: the pool floor measures this disk, not `/` |
| `/` (`/dev/sdd`, on `D:`) | 1,007 GB | 277 GB by `df` (247 GB found by `du`) | `/home/mandrake/rmbig` 184 GB, then 194 GB an hour later, of which 133 GB is 22 private check trees; `/home/mandrake/rm-trees` 23 GB; `/home/mandrake/mutation` 11 GB; all else under 40 GB |

## 4. The configurations

His two direct questions first.

- **Can WSL live on both drives so that one does not slow the other? Yes, and it does now** `[measured]`. `~/rm` is a
  disk file on the NVMe, mounted into the same Ubuntu (`wsl --mount --vhd`). In the jam the NVMe was 0.7% busy with a
  1.1 ms read wait. A selection tree written to the NVMe during the jam took 4.4 and 4.9 s against 3.7 s in RAM. The
  two disks share one Linux memory, so a flood of unwritten data for the slow disk can delay a writer on the fast
  one; today that cost was about 1 s in 4 `[measured, 2 runs]`. A second Ubuntu on the other drive adds nothing: all
  WSL 2 distros run in one virtual machine with one kernel and one file cache `[guess ~95%]`, and a second distro
  needs its own logins and units.
- **Can runs be moved between disks as needed? Yes for the next clone, no for a live run** `[measured in code]`.
  `RM_BIG_KINDS` in `infrastructure/stevedesktop/testcentre_env.sh` names the job kinds that go to `RM_BIG_ROOT`;
  `work_disk.py` is the one decider; a clone is found in either root. A live run holds its path and stays.

### Configuration A (the pick): all work on the NVMe, in fixed disks; RAM for short-lived trees; the hard disk cold

- Shape: move `old_computer` to `D:`. Add `C:\WSL\rmssd\rmbig.vhdx`, 300 GB fixed, mounted at `/home/mandrake/rmbig`.
  All run clones (`helper`, `scratch`, `mod`), the check trees, the checks' temp folder and the seat temp folder go
  there. `~/rm` keeps `store.git`, the seat clones and the runners. The publish selection and style trees go to
  `/dev/shm`. The WSL system image stays on `D:`.
- Fixes: speed and room at once. Room needed at 24 runs: fixed trees 36 GB, check trees 30 GB, 22 slim clones 42 GB,
  2 full clones 13 GB, spares 4 GB, temp 10 GB, floor 12 GB: about 150 GB `[measured sizes, summed]`. The two disks
  give 380 GB.
- Costs: one word of the user for Steve's folder. About one hour of copy for that folder. One short drain of the
  runs in `/home/mandrake/rmbig` for the mount. `C:` keeps about 285 GB free.
- Risks: the Kingston NV3 is a low-cost drive; its write rate under hours of load is not measured (section 8). The
  work then shares `C:` with Windows.
- How it fails: a leak of trees fills the 300 GB disk. The pool floor then refuses new clones and names the disk.
  The disk file cannot grow, so `C:` and Steve's files are safe. Today's defect would have filled an open-ended image
  on `C:` in two days.
- Undo: set `RM_BIG_KINDS` and `RM_TREECHECK_KEPT_ROOT` back, unmount, delete the disk file.
- Capacity: the hard disk leaves the hot path, so the limit becomes the processors. About 20 to 24 runs
  `[guess ~70%]`; the measured part is that 9 publishes at once showed no knee on the NVMe.

### Configuration B: the same shape on a second NVMe (a money spend)

- Shape: a 1 TB or 2 TB NVMe in the second M.2 socket; the work disks, or the whole WSL image, live on it.
- Evidence that it fits: the board is an ASUS ROG STRIX Z490-G GAMING (WI-FI) with two M.2 sockets `[measured: board
  name; ASUS's page for the sockets]`. On 2026-11-01 the Samsung and the Kingston were both fitted; the Samsung was
  pulled on 2026-11-02, so one socket is free `[measured, ledger]`.
- Fixes: the same as A, and the work no longer shares a disk with Windows or with Steve's files.
- Costs: money (one of the user's six acts), hands inside the case, days of wait.
- Risks: this machine once hung at the BIOS screen with two NVMe drives fitted (2026-11-02; the failing Samsung
  was the suspect).
- Undo: move the disk files back.
- Capacity: as A.
- Use B when the user will not move `old_computer`.

### Configuration C: keep the hard disk for clones, and write far less to it (software only, today)

- Shape: repair the private-check-tree defect. Put the publish selection and style trees in RAM. Hold at most 2
  publishes at once for clones on the hard disk. Keep the launch brake of today.
- Fixes: the storm. The first publish of a hard-disk clone falls from about 7 GB written (6.06 GB private tree, 0.82 GB
  selection tree, 0.09 GB style tree) to the changed files of the shared kept tree `[measured sizes]`.
- Costs: three code changes, no hands, no restart.
- Risks and how it fails: each slim clone still writes 1.84 GB and 52,488 files to the hard disk, and each cold read
  still seeks. The knee stays at 3 writers at once. Capacity: about 6 to 8 runs `[guess ~60%]`.
- Undo: revert the commits.
- C is not a rival of A. C is the first stage of A, and the fallback if both A's and B's first step are refused.

### Configuration D: the whole WSL image back on `C:` (one disk, no placement rule)

- Shape: after `old_computer` leaves, `wsl --manage Ubuntu --move C:\WSL\Ubuntu` (this WSL, 3.0.5, has the command;
  it moved 118.5 GB in 579 s on 2026-11-11). 302.5 GB now: about 25 minutes `[guess ~70%]`.
- Fixes: everything is on the NVMe, the home folder and the system also. There is no placement left to decide.
- Costs: `wsl --shutdown` ends every run on the machine for the time of the move.
- Risks and how it fails: this is the layout of 2026-11-11 again. The image is open-ended (1 TB virtual). A leak
  grows it until `C:` is full, and a full `C:` stops Windows, the games and Steve's programs. `wsl --manage Ubuntu
  --resize` can cap it; whether it can shrink a 1 TB image is not tested (section 8). Sparse mode is marked
  experimental by Microsoft and was once switched off for data corruption; do not use it here.
- Undo: `wsl --manage Ubuntu --move D:\WSL\Ubuntu`.
- Use D only as the last stage of A (section 6, stage 3), after the root has shrunk to about 40 GB and has a cap.

### Looked at and set aside

- **Run clones in RAM.** 24 slim clones are 45 GB. WSL has 62 GB and the machine 128 GB, so it fits with
  `memory=100GB` in `.wslconfig`. A WSL restart then loses every clone with its unlanded work. RAM is right only for
  trees that are deleted in the same minute.
- **A scratch disk on the hard disk with no journal, or an ext4 journal on the NVMe.** Fewer seeks for each write,
  maybe 1.5 to 2 times `[guess ~50%]`. Cold reads still seek. The knee moves from 3 to perhaps 5.
- **An I/O limit for each run (cgroup `io.max`), or the `mq-deadline` scheduler.** Both share the 400 to 700
  operations more fairly. Neither adds an operation. `io.max` needs root to hand the `io` controller to user units.
- **Narrower job clones.** A Codex scan-fix job reads `src/RimMandrake/Utils` and `src/RimMandrake/rimflow`: about
  6,500 files and 90 MB, against 52,488 files and 1.84 GB. This cuts writes on any disk by 20 times for that job
  kind. It is worth a design of its own after A.

## 5. Why the pick will not flip again

The answer flipped because two limits were never met together. A meets both, and each has a number:

- Room: 150 GB needed at 24 runs, 380 GB given, in files that cannot grow.
- Speed: no hot tree on a disk with a knee at 3 writers.

The readings that would prove the pick wrong:

- **The NVMe becomes the slow part.** `sde` or the new disk more than 50% busy, or a read wait over 10 ms, for 10
  minutes with runs live. Then the drive itself is too slow, and Configuration B is next.
- **Hot work is back on the hard disk.** `sdd` more than 80% busy for 10 minutes while runs are live. This is
  today's fault: something writes trees to `/` again.
- **Room runs out.** `C:` under 100 GB free, or the pool floor refusing on the 300 GB disk with fewer than 20 runs
  live.
- **Publishes bend.** In `publish_door.jsonl`, the median at 6 to 9 at once is more than 3 times the median at 0.

The standing check that watches for them:

- `rm-ssd-check.timer` runs every 10 minutes now and `rm-deadman` on Archmagi rechecks its reading. Extend
  `rm_ssd_check.py` to write these four readings each run: the disk under each hot path (`findmnt -T` of the pool,
  the scratch root, the kept trees, the temp folders); the busy share of each disk over the last 10 minutes from
  `/proc/diskstats`; `C:` free; and the publish table of section 3 for the last 24 hours.
- A reading on the wrong side writes one line to the Conductor log, as `run_speed.py` does now.

Two instrument traps to file with the check, so that the next measurement does not mislead:

- `dd` to a file measures memory until the kernel flushes. Time a write with its flush (`sync -f <path>`), or read
  `/proc/diskstats`. The 1.1 GB/s of 2026-12-03 was memory.
- One job alone tells nothing about a hard disk. Time the job while 6 others write, or read the publish table.

## 6. The migration, in stages

Stage 0 needs nobody and no restart. Stage 1 needs the user's one word. No step needs a hand at a keyboard if the
elevated task route works (step 2.1).

**Stage 0: stop the bleeding on the hard disk (today, code only)**

| step | command or change | check | undo | stopped while it runs | lost if it fails halfway |
|---|---|---|---|---|---|
| 0.1 | `publish.kept_root` serves a clone under `RM_BIG_ROOT` as it serves a clone under `~/rm` (section 8, first fault) | a selftest, red first; then `ls -d /home/mandrake/rmbig/*/*/*/.git/rm-treecheck-*/` finds no new tree after the next publishes | revert the commit | nothing | nothing |
| 0.2 | remove the 22 private trees (133 GB) through the publish cleaner or the scratch reaper as each run ends | `du` of `/home/mandrake/rmbig` under 50 GB | none needed: a check tree is made again from `store.git` | nothing | nothing |
| 0.3 | the publish selection and style trees are made under a setting (`/dev/shm/rm-publish` on SteveDesktop) and not in the clone's `.git` | the selection step takes under 5 s in the door log | unset the setting | nothing | nothing |
| 0.4 | hold SteveDesktop to 2 publishes at once from hard-disk clones until stage 2 (the Conductor's number in the control store) | the publish table: no row over 5 at once | set the number back | nothing | nothing |

**Stage 1: free the NVMe (the user's word; Steve's folder)**

| step | command or change | check | undo | stopped while it runs | lost if it fails halfway |
|---|---|---|---|---|---|
| 1.1 | the user says yes, and Steve knows. Read first whether OneDrive syncs the folder (section 8): if it does, pause OneDrive for the move | the ledger holds his words | none | nothing | nothing |
| 1.2 | `robocopy "C:\Users\sjlewis\OneDrive\Desktop\old_computer" "D:\old_computer" /E /COPY:DAT /DCOPY:T /XJ /R:1 /W:1 /MT:8 /LOG:D:\ClaudeWork\logs\old_computer_move.log` at night, after stage 0. About 1 hour `[guess ~60%]` | 168,754 files and the same bytes on both sides; SHA-256 of every file against the copy | delete `D:\old_computer` | nothing; the hard disk is busy for the hour | nothing: the source is not touched |
| 1.3 | delete `C:\Users\sjlewis\OneDrive\Desktop\old_computer` | `C:` free is over 580 GB | copy it back from `D:\old_computer` | nothing | nothing: step 1.2 proved the copy first |

**Stage 2: the second work disk (no user)**

| step | command or change | check | undo | stopped while it runs | lost if it fails halfway |
|---|---|---|---|---|---|
| 2.1 | make `C:\WSL\rmssd\rmbig.vhdx`, 300 GB fixed, with `diskpart` through the elevated task `\RM SSD Attach` (the route of the 2026-12-02 plan, not yet tried; if it fails, this step is one UAC click for a person at the machine) | the file is 300 GB; `C:` free is over 280 GB | delete the file | nothing | nothing |
| 2.2 | attach it bare (`rm_ssd_attach.ps1` takes both files); `wsl.exe -u root -e mkfs.ext4 -L rmbig <device>` | `lsblk` shows a 300 GB disk with the label | detach | nothing | nothing |
| 2.3 | hold new launches on SteveDesktop (`./pipe off`), wait until no run holds a clone under `/home/mandrake/rmbig`, move the old folder aside, mount the new disk at `/home/mandrake/rmbig` with a second mount unit of the `rm-ssd-mount` kind, then `./pipe on` | `findmnt -T /home/mandrake/rmbig` names the new disk; a slim test clone there takes about 15 s | unmount; move the old folder back | new launches on SteveDesktop, for the drain (the longest run there) | nothing: no clone moves |
| 2.4 | in `testcentre_env.sh`: `RM_BIG_KINDS=scratch,helper,mod`; `RM_TREECHECK_KEPT_ROOT=/home/mandrake/rmbig/treecheck-kept`; `RM_CHECK_TMPDIR` and the seat temp folder under `/home/mandrake/rmbig` | the next publish makes its kept tree on the new disk in about 23 s; the pool room reading is ROOM for 10 runs | set the three lines back | nothing | nothing |
| 2.5 | delete the old `/home/mandrake/rmbig` folder and `/home/mandrake/rm-trees` on the hard disk; extend `rm_ssd_check.py` (section 5); correct `RUNBOOK.md` and the `using-stevedesktop` skill | `sdd` is under 20% busy with 20 runs live | none | nothing | nothing |

**Stage 3: the system image to the NVMe (optional; at the next planned restart of SteveDesktop)**

| step | command or change | check | undo | stopped while it runs | lost if it fails halfway |
|---|---|---|---|---|---|
| 3.1 | only if `sdd` still reads over 30% busy with runs live after stage 2. Then: `wsl --shutdown`; `wsl --manage Ubuntu --compact`; `wsl --manage Ubuntu --resize 120GB`; `wsl --manage Ubuntu --move C:\WSL\Ubuntu` | the image file is under 120 GB; both seats come back; `findmnt /` names a disk on `C:` | `wsl --manage Ubuntu --move D:\WSL\Ubuntu` | every run on SteveDesktop, about 15 minutes `[guess ~60%]` | the move command copies, then switches: a failed copy leaves the image on `D:` `[guess ~80%]`. Export the image first if the shrink of step 3.1 is untested |

## 7. Offline simulation: yes or no, and why

No for the layout, yes for its parts.

- The layout's claim is about a real disk under 20 real runs. A simulation would hold the same wrong model that
  misled on 2026-12-03 and 2026-12-11. The proof is the standing check on the live machine and the publish table.
- The code parts have offline tests, as `work_disk.py` has now: two pool roots in temporary folders and a patched
  "which disk" reading. Steps 0.1 and 0.3 each get a selftest of that kind, red first.

## 8. What this study could not settle, and the faults met on the way

Faults with a known fix. This run did not fix them: its brief holds it to the study, and the first one changes the
door that every publish uses.

- **Each run clone under `/home/mandrake/rmbig` writes a private 6 GB check tree to the hard disk.**
  `publish.kept_root(top)` returns the machine's kept root only for a clone under `RM_ROOT` (`/home/mandrake/rm`).
  The change of 2026-12-11 put helper and scratch clones under `/home/mandrake/rmbig`, outside `RM_ROOT`, so each
  clone makes `.git/rm-treecheck-text` for itself. Reading on 2026-12-12: 22 of the 23 clones there hold
  one; a Codex job clone is 8.2 to 8.7 GB against 1.95 GB for a clone that has not published;
  no clone under `~/rm` holds one `[measured]`. The 17 in Codex job clones were made between 10:10 AM and 12:20 PM.
  This run's own publish of these two text pages (`d7018855c7`, 2:17 PM) showed it live. The door printed: "the kept
  tree rm-treecheck-text, made fresh (none kept yet) (156.8 s, wrote 6302 MB)". The whole publish took 374 s.
  Fix: `kept_root` asks `work_disk` for both roots. Acceptance test: a
  selftest with a clone under a second root that must get the machine's kept root; red on today's code.
- **Each publish writes an 18,672-file tree into its clone's `.git` and deletes it** (`selection_tree`,
  `style_tree`). Fix: the room's folder comes from a setting; SteveDesktop sets a RAM folder.
- **Agents walk the whole disk.** Today: `find /home/mandrake /opt /mnt/c -name dotnet ...` and `bfs /`. One walk of
  the root volume took 1,107 s in this run. A lesson line for workers ("ask `which`, `dotnet --list-sdks` or the
  path in `game_paths.py`, never walk `/`") is owed.

Not settled, with the cheapest test for each:

- **Does OneDrive sync `old_computer` to the cloud?** If it does, a local delete also deletes the cloud copy (to the
  OneDrive bin). Test: Steve reads the folder's status mark in Explorer, or `Get-ItemProperty` of the file
  attributes of ten files and the OneDrive quota on its web page. One minute.
- **Why was the delete of 2026-11-02 cancelled?** The ledger gives no reason. Test: ask the user with step 1.1.
- **The Kingston NV3 under hours of clone writes.** Test: after stage 2, read the disk's busy share and write wait
  for one day of 20 runs from the standing check.
- **Can `wsl --manage Ubuntu --resize` shrink a 1 TB image?** Test: on Archmagi, import a throwaway distro from a
  small tar, resize it up and then down. Ten minutes, no risk to a real image.
- **The elevated task route for `diskpart`.** Test: step 2.1 itself; the fallback is one UAC click.
- **A game load and a C# build from the hard disk.** The games used 0.4 to 1.6 processors, so they wait on
  something else. Test: time `./game up` twice after a Windows restart (cold, then warm), and one `winbuild.py` run,
  once the hard disk is quiet.
- **Who wrote 90 MB a second to `D:` at 12:45 PM while WSL's processes showed 9 to 20?** The 22 private trees and
  the ext4 journal explain part `[guess ~60%]`. Backblaze's own counters need a Windows administrator to read.
  Backblaze already excludes `d:\claudework\` and `d:\wsl\` (its `bzinfo.xml` of today); its schedule still reads
  "continuously". Test: `Get-Counter '\Process(bztransmit64)\IO Data Bytes/sec'` from the elevated task for an hour.
- **How many runs before the NVMe bends.** The record shows no knee up to 9 publishes at once. Test: the publish
  table after stage 2.

Archmagi, for the record `[measured 2026-12-12, 1:32 PM]`: three 3.7 TB NVMe disks and one 13 TB hard disk. WSL is
alone on `E:\WSL\Ubuntu`; `F:` (the hard disk) is 97% empty and holds cold things. Disk stall 5 to 9% at load 17 on
14 processors. Two small notes: the root volume is 711 of 1,007 GB (the 1 TB is the image's own cap, and `E:` has
2,751 GB free, so `wsl --manage Ubuntu --resize` raises it at a restart); WSL has 28 GB of memory with 3 GB in swap.
