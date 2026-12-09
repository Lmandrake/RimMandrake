# BOUNDARY: ./publish's door checks queue for a per-machine slot, Design Version 0.1.0

Code: `src/RimMandrake/Utils/treecheck_slots.py` (`Gate`, `recovery_gate`, `check_slot`, `checks_n`,
`recovery_checks_n`, `verify_recovery_incident`), used by `src/RimMandrake/Utils/publish.py` (`_publish`, `PushLock`,
`door_checks`, `tree_checks`, `pipeline_checks`, and `_run_tree_checks`, through which every door check runs), and
`src/RimMandrake/Utils/landed_content.py` (`on_main`, the look of a publish at origin/main).
Item: `RIMMANDRAKE_THROTTLE_TREECHECKS_WHEN_DISK_SATURATES_HANG_GUARDS_FIRE`,
written 2026-11-24. On SteveDesktop, 2026-11-24 5:49 PM to 9:41 PM PST, nine detached runs each ended with `./publish`.
Up to six door checks ran at once on one disk: the disk read 100% busy, load reached 47, one publish was starved for
148 minutes, and hang guards fired on healthy git calls. Each promise has a test of its name in
`src/RimMandrake/Utils/selftest_treecheck_slots.py`.

## ACCEPTS (the only inputs this is built for)

- **publishers-on-one-machine.** Any number of `./publish` processes, from any clones, that share one `RM_ROOT`
  (`PUBLISH_RM_ROOT`, default `/home/mandrake/rm`). The gate lives in `RM_ROOT/.treecheck-slots/`. Two machines never
  share a gate.
- **a-filesystem-with-flock.** The gate directory is on a local filesystem where `flock` works (ext4 here).
- **one-settings-file-per-machine.** The machine's tree-check slot count has one source: the machine's settings file,
  `<RM_ROOT>/runner/infrastructure/stevedesktop/testcentre_env.sh` (`treecheck_slots.machine_file`;
  `RM_MACHINE_SETTINGS_FILE` names another path), the file that SteveDesktop's `.bashrc` and its units source. Its last
  uncommented `RM_TREECHECK_SLOTS=<n>` line is the count; a file that sets none means `SLOTS`. Only a machine with no
  such file (Archmagi) reads `RM_TREECHECK_SLOTS` from the process's environment, else `SLOTS`. The environment of a
  process is not the source: it holds the count of the moment the process began, and a publish waits for hours. On
  SteveDesktop, 2026-12-03, the setting went from 1 to 2 at 8:25 PM PST, and three waiting publishes kept 1 slot (their
  environment) while slot 1 stood free (item `RIMMANDRAKE_END_PUBLISH_WAIT_WHEN_WORK_ALREADY_ON_MAIN`).

## DOES NOT SURVIVE (not promised)

- **a-holder-that-hangs-inside-its-checks.** A holder keeps its slot while it lives. The bounds on its own work end
  it: `CHECKTREE_GIT_TIMEOUT_S` for the checkout git calls, `progress_guard` and `CHECK_CAP_S` for each check. The gate
  adds no wall limit of its own.
- **orphaned-check-children.** The slot is the publisher's flock. When a publisher is killed while its check children
  live on, the slot frees, and the next publisher starts beside the orphans.
- **a-gate-directory-that-cannot-be-opened.** Then the publish says so in one line and runs its checks without the
  gate, as before this page. Could not look is not a refusal.
- **the-children-of-one-check.** The count bound counts door checks, not their children. The load reading counts them:
  a check's children (and threads) are in the load average, so while they hold the load over the line no other check
  starts. A check that starts its children while the machine is under the line can still carry it past the line;
  nothing stops a check that runs. (`selftest_scene_library.py` had over 15 copies live on 2026-11-29, and one copy ran
  as 9 processes on Archmagi at 1:52 AM PST 2026-11-30.)
- **a-load-line-that-lags.** The reading is the larger of the 1 and 5 minute load averages, as the lane reads it. The
  5 minute average stays over the line for some minutes after the load falls, and during that time the door runs at
  most its own slots (`load_cap`). A burst of checks that start in the same second, before the average rises, is
  bounded only by `checks_n()`.
- **an-idle-reading-that-lags.** One processor idle reading (`IDLE_SAMPLE_S` of `/proc/stat`) serves every check of a
  publish for `IDLE_KEEP_S`. Checks that start inside that time do not see each other in it; they are bounded by the
  cap that the reading gave, never by more. Idle and memory are this VM's (WSL2) view: a live game on Windows is not
  in them, and only the load line and the alarm line see its effect on the VM.
- **a-look-that-cannot-fetch.** A publish whose fetch of origin, or whose read of its own paths, fails at a wait report
  keeps its place in the line (could not look is never "on main"); the next report looks again.
- **a-path-changed-again-on-main.** "On main" is the content of the paths that the publish's own commits
  change: each holds at origin/main the bytes and mode it holds at the publish's HEAD (an append-only union shard: every
  line that HEAD added is there). A path that origin changed again after the same work landed reads as differing, and the
  publish keeps its place: its landing would change that path.
- **a-publish-of-the-code-before.** A publish that began under the code before these promises neither reads the count
  again nor looks at origin/main. The publish watchdog (`design/specs/2026-12-03-publish-watchdog/boundary.md`) ends one
  whose work is on main, and says one that waits beside a free slot.
- **checks-outside-the-door.** `run_selftests.py` and a test that a helper runs by hand do not take a check slot.
- **other-disk-load.** The gate counts only door checks. The pool monitor's `find` scans, builds and live games are
  not in it.
- **a-check-that-starts-to-read-text.** The `"reads_text": false` mark is a measurement of 2026-11-26. A marked check
  that later starts to read text is not run on a text-only publish. A check with no mark always runs.
- **the-first-text-tree.** The first text-only publish on a machine makes the text tree: a full checkout (about 5 GB),
  outside the slots. Later ones reuse it and write only the files that differ. `rm_pool_room.py` on SteveDesktop counts
  it among the kept trees, but its `KEPT_TREES` still owes one per slot.

## PROMISES (each one is owed a test of the same name)

- **at-most-the-limit-run-at-once.** When more publishes than the limit reach their door checks on one machine, at most
  the limit run their full checkout and checks at the same time. The rest wait, and every one of them finishes.
- **waiters-go-first-come-first-served.** Publishes that wait take the free slots in the order in which they began to
  wait.
- **a-wider-waiter-takes-a-slot-no-earlier-waiter-can-take.** Item
  `RIMMANDRAKE_OPEN_GATE_CAPACITY_AND_TIP_VERIFIER_TONIGHT`. A waiter tries `slot.0` to `slot.<n-1>`, its own count, and
  its ticket says `n=<count>`. A waiter takes `slot.<i>` only while no live waiter ahead of it can take `slot.<i>`. So when
  a machine's count rises while publishes that began under the old count still wait (SteveDesktop, 2026-12-03: 1 to 2,
  with six waiters whose environment said 1), a publish that began under the new count takes the new slot past them,
  and the old slots stay theirs in their order. Old and new waiters count against the one gate: at most the largest
  count is held. An empty ticket (a waiter of the code before) reads its count from `/proc/<pid>/environ`
  (`RM_TREECHECK_SLOTS`, else the default); a count that cannot be read keeps every slot behind that waiter.
- **a-waiter-reads-the-machine-count-at-each-report.** Item `RIMMANDRAKE_END_PUBLISH_WAIT_WHEN_WORK_ALREADY_ON_MAIN`.
  A publish's gate (`Gate(root)`, no fixed count) reads the machine's count from the one source (ACCEPTS,
  one-settings-file-per-machine) when it begins to wait and again at each wait report. A new count is said on the
  waiting line, and the waiter's ticket says it (`n=<count>`, written in place, so the waiters behind read its reach).
  So when the setting goes from 1 to 2 while a publish waits behind slot 0, it takes slot 1 at its next report, while
  slot 0 is still held. A commented assignment (`# Undo: export RM_TREECHECK_SLOTS=1`) is not read. `slots_n` (and so
  `publish.kept_n`, the number of kept trees) reads the same source.
- **a-waiting-publish-whose-work-is-on-main-ends-clean.** Item `RIMMANDRAKE_END_PUBLISH_WAIT_WHEN_WORK_ALREADY_ON_MAIN`.
  At each wait report a publish fetches origin and asks `landed_content.on_main` whether its work is already on
  origin/main, by the content of the paths that its own commits change, not by `git cherry` alone (a commit that landed
  through another clone beside an unrelated change reads `+` in `git cherry`). When it is: the publish leaves the line
  (its ticket is removed), runs no check, moves its branch to origin's tip as a landing does (dirty files carried; a
  branch that cannot move is said and loses nothing), and prints `PUBLISHED <sha>  (work already on origin/main)`; exit 0.
  The sha is the commit on main that carried its newest commit (the same message and author), else the newest commit
  on main that touches its paths: a later writer's commit to the same paths is never named while the carrier is
  readable (`RIMMANDRAKE_PRINT_PUBLISHED_SHA_OF_RUN_NOT_LATER_TIP`; test `t_the_published_line_names_the_runs_own_commit`
  in `src/RimMandrake/Utils/selftest_publish_tree_checks.py`). A publish whose change origin does not hold keeps its place.
  Measured failure: SteveDesktop, 2026-12-03, three publishes each held the only check slot for over 60 min (from 7:18
  PM and 8:43 PM PST) with their commit already on origin/main, and others waited up to 105 min with work on main.
- **a-slot-holder-looks-before-each-check-batch.** A publish that holds a wide slot makes the same look after it takes
  the slot (before its checkout and whole-tree checks) and again before its pipeline checks. Work that landed meanwhile
  ends the door there: no further batch runs, the slot frees, and the publish ends as above.
- **a-dead-holder-frees-its-slot.** A slot is a lock held by a live process, not a file. When a holder dies (killed,
  `SIGKILL` included), the next waiter takes the slot at once. A waiter that dies leaves the line, and the waiters
  behind it move up.
- **a-waiter-shows-progress.** A publish that must wait says so at once, and again every `SAY_S` seconds, on stderr:
  `waiting <s> s for a tree-check slot, <N> ahead, <K> running (<holders>)`. So a guard on progress never reads the
  wait as a hang.
- **one-publish-holds-one-slot-across-both-checks.** A publish that runs the whole-tree checks and then the pipeline
  checks holds one slot for both. It does not join the back of the line between them.
- **a-check-under-a-held-slot-never-waits-again.** A process started inside a held slot (a door check that itself runs
  a fixture publish) passes the gate at once. So no set of holders can wait on each other.
- **a-publish-with-no-door-checks-takes-no-slot.** A publish whose change runs no door checks (only `skip_when_only`
  paths, no pipeline test touched) neither waits nor takes a slot.
- **a-close-publish-passes-held-slots.** While both slots are held, a publish of only ledger lines, or of a
  `rimflow close` (its ledger line and the move of `items/<ID>.md` to `items/closed/<ID>.md`), lands at once and runs
  no check. A publish that adds live item prose (`items/<ID>.md`) is still checked: `selftest_retired_era_gone`
  judges item file names. Item prose is text, so its checks run on the text tree (next promise). Design (2026-11-26, `RIMMANDRAKE_UNJAM_PUBLISH_DOOR_LEDGER_WAITED_THIRTY_MINUTES`): the
  smallest one that keeps the disk guarded. Such a publish makes no checkout and runs no check, so it adds no disk
  load, and it never needed a slot. `skip_when_only` names `items/closed/*.md`, and `publish.py runs_no_tree_check`
  counts the deleted `items/<ID>.md` of the same move. Measured: on 2026-11-26 the tick's own close (the dispatch
  clone, a ledger line and one prose move) waited in the line behind two pipeline runs of 31 min each. With two
  planted holders, the close publish landed in 0.3 s; on the code before, it still waited after 60 s
  (`evidence/close_publish_parent.txt`).

- **a-text-publish-passes-held-slots.** While both slots are held, a publish of only rule or design text lands: every
  changed path is a `skip_when_only` path or a `.md` file outside `src/`, `.claude/` and `infrastructure/githooks/` that
  no `pipeline_files` glob names (`publish.py text_only`). Such a publish takes no slot. It runs on the machine's text
  tree (a kept full checkout of the landing commit, `TEXT_LANE`). The declared path and read relations select its
  checks. Code, defs or text that select no pipeline tests also use this lane. A new or related red refuses. Design
  (2026-11-26, `RIMMANDRAKE_BUILD_RULING_FAST_PATH_SENTENCE_TOOK_NINETY_MINUTES`): on 2026-11-26 the owner's
  one-sentence ruling, carried into `standing_rulings.md`, waited over 50 min in this line. At 5:35 PM PST that day the
  line held 7 waiters, the oldest 35 min. With two planted holders, a Markdown-only publish was still waiting after 30 s
  on the code before (`evidence/text_publish_parent.txt`), and landed in 0.9 s on the fix. Measured with the door-reads
  hook (2026-11-26, a clone at `4a9fd316d7`): 9 of the 28 whole-tree checks read no text, and they carry the mark; the
  other 19 read a `.md` file, list a folder that holds one, or run git over the whole tree.
  Real use on Archmagi, 2026-11-26 7:00 to 7:15 PM PST, while 3 to 5 publishes waited for a slot: three one-file
  text publishes took 86.4 s (the first; the text tree made fresh in 26.9 s, 5045 MB written), 151.3 s and 146.4 s
  (with `selftest_conductor_authority.py`, 64.5 s, for `standing_rulings.md`). The two code publishes of the same
  run waited 443 s and 638 s for a slot.

- **a-one-tree-machine-checks-text-in-its-slot.** A machine can be set to keep one check tree: `RM_TREECHECK_SLOTS=1`
  and `PUBLISH_TEXT_IN_SLOT=1` (`publish.py TEXT_IN_SLOT_ENV`). There a text publish that selects a pipeline test waits for the one tree-check
  slot, says so, and runs its selected checks on the slot's kept tree (`rm-treecheck-kept-0`). A publish with no pipeline test
  uses the independent lane even on this machine. A publish there that takes a kept tree first removes each free tree that the settings do not keep (a slot tree
  past the one, the text tree), under its lock; a held one stays (`publish.py _drop_extra_kept`). On 2026-11-30 a run
  launched before its launcher carried the settings made the text tree again on SteveDesktop, and a kept tree stays for
  good. A seeded small lane may exist while a wide landing holds the slot. Design (2026-11-30,
  `RIMMANDRAKE_WIDEN_STEVEDESKTOP_WORK_DISK_EIGHTY_GIG_CAPS_RUNS`): the owner's card of 2026-11-29, "One check tree, and
  repack", for SteveDesktop's 80 GB disk, which held three trees of 5.2 GB (two slot trees and the text tree). The cost
  that he accepted: publishes there check one at a time, so a text publish waits behind code publishes. Set in
  `infrastructure/stevedesktop/testcentre_env.sh`.

- **live-checks-never-exceed-the-machine-bound.** Item: `RIMMANDRAKE_BOUND_PUBLISH_CHECKS_ACROSS_RUNS_LOAD_NEAR_FIFTY`.
  Each door check holds one of the machine's `checks_n()` check slots while it runs (`treecheck_slots.check_slot`,
  under `RM_ROOT/.check-slots/`). The bound is across every publish on the machine: the two slot holders, the text
  door, and the re-runs of a red test (`split_pre_existing`). When three publishes start their checks at once, at most
  the bound are live at any moment, and every check runs. A waiting check waits first come first served, with no time
  limit. No check is left out: the bound slows the door, it never narrows it.
- **a-check-inside-a-held-check-slot-never-waits.** A door check carries `RM_PUBLISH_CHECK_SLOT_HELD` in its
  environment. A fixture publish that the check runs passes the check line at once, so no set of checks can wait on
  each other.
- **a-waiting-check-says-so-once-per-interval.** The checks of one publish share one `Throttle`. While they wait, the
  publish says so at once and again every `SAY_S` seconds, on one line for all its waiting checks:
  `waiting <s> s for a check slot, <N> ahead, <K> running (<holders>)`.
- **the-bound-is-sized-from-the-cores.** With no setting, `checks_n()` is half the machine's cores, at least 2 (7 on
  Archmagi's 14 cores). `RM_PUBLISH_CHECK_SLOTS` sets another number for one machine.
- **checks-wait-while-the-machine-is-over-its-line.** Item: `RIMMANDRAKE_PACE_PUBLISH_CHECKS_BY_MACHINE_LOAD_READ_37`.
  Unbounded fallback (when `rm-door-checks.slice` cgroup containment, `design/specs/2026-12-09-door-checks-cgroup/boundary.md`,
  is unavailable or `RM_DOOR_CHECK_NO_CGROUP=1` is set; with the slice active, the OS slice bounds the checks and
  `checks_n()` alone bounds check slots). While the machine's load is at or over its line and as many checks of any publishes hold a check slot as the
  door's own slots (`load_cap`, below), a check takes no free check slot. It waits, and its waiting line names the
  load, the line and that number. With one slot of its own (the case this test plants), the door runs one check at a
  time. Measured failure: Archmagi, 1:52 AM PST 2026-11-30, load 37.6 (1 min) and 28.6 (5 min) on 14
  cores against a line of 14, with five publishes at once and their pipeline checks the top processes;
  `OPS_MACHINE_LOAD_SHED_OVER_LINE_TVCL` rang three times that night.
- **a-publish-always-moves-over-the-line.** While the load is over the line and no check of any publish holds a check
  slot, a publish starts its next check at once. The door never stops for the load.
- **under-the-line-the-count-bound-alone-holds.** Under the line, a check waits only for a free one of the
  `checks_n()` slots, as before the load reading.
- **a-load-that-cannot-be-read-is-said-and-the-checks-go-on.** A load or a line that cannot be read is no verdict. The
  publish says so once (`the machine's load line did not look (<why>)`) and its checks run on the count bound alone.
- **the-door-keeps-slots-of-its-own-while-the-processors-idle.** Item:
  `RIMMANDRAKE_FIX_DOOR_STARVED_BY_LOAD_LINE_PROCESSORS_IDLE`. Over the launch line and under the alarm line, with the
  processors measured mostly idle and memory to spare, the door runs more than one check at once: three publishes
  waiting, load 20 on 14 cores, 70% idle, 16 GiB available, read 2 or 3 at once (the rule gives 3). Measured failure:
  Archmagi, 3:21 PM PST 2026-12-02, load 12 to 17 on 14 cores, at or over the line of 14; `vmstat` read 64 to 71
  percent idle and `/proc/pressure/cpu` some avg300 7.26; ten landings waited, two publishes held the one running
  check slot 46 and 50 minutes. The ticket lane fills the machine to the same line, and the load average counts short
  timed jobs and waits on D: as if they were processor work, so the door was throttled most when most runs waited to
  land.
- **at-the-alarm-line-the-door-takes-one-slot.** At or over the alarm line (`machine_line.alarm_line_of`:
  `alarm_load_per_core` times the cores, or the launch line when that key is absent), read as the larger of the 1 and 5
  minute loads, the door runs one check at a time, however idle the processors read. Danger guarded: Archmagi,
  2026-11-29, load 37 to 50 for hours, `rm` on D: returned ENOMEM and timing tests read false reds at 50.
- **busy-processors-leave-the-door-one-slot.** Over the launch line with the processors at or under `IDLE_FLOOR`
  idle (30% in the test), the door runs one check at a time.
- **the-door-slots-read-idle-and-memory.** `load_cap(read, idle, mem)` is the rule. Under the launch line: `False`, the
  count bound alone. A load or a line that cannot be read: `None` (said once, as above). Over the launch line: 1 at
  the alarm line, 1 when the processor idle share or the available memory cannot be read (its `why` names the cause),
  else the smaller of `int((idle - IDLE_FLOOR) x cores)` and `int((GiB available - MEM_RESERVE_GIB) /
  MEM_PER_CHECK_GIB)`, at least 1. Idle is `/proc/stat`'s idle time (iowait is not idle) over `IDLE_SAMPLE_S`;
  memory is `/proc/meminfo` MemAvailable. Under the door's flag a live read of either raises TEST READ LIVE STATE.
- **the-checks-read-the-machine-line.** The reading is the lane's: the larger of the 1 and 5 minute load averages
  against `list_dispatch.json` `machine_load_per_core` times the cores (`machine_line.over_line`, the reading of
  `list_dispatch.machine_load` and of a hand launch's hold). `RM_PUBLISH_LOAD_GATE=0` turns the reading off for one
  machine.
- **a-recovery-publish-takes-reserved-slots-past-full-ordinary-gates.** Item
  `RIMMANDRAKE_RESERVE_RECOVERY_SLOT_IN_GATE_CODE_REPAIR_ALWAYS_RUNS` (plan `03-merged.md` A2). Ordinary slots and the
  reserved recovery slot are counted apart (`<root>/recovery` under both `.treecheck-slots` and `.check-slots`). While
  ordinary publishes hold every ordinary tree-check slot AND every ordinary check slot (and even while machine load is
  over the line), a publish naming an open publish incident (`./publish --recovery <incident_id>`) takes its reserved
  recovery tree-check slot (`recovery_gate`), its dedicated kept recovery tree (`rm-treecheck-recovery`), and its
  reserved recovery check slots (`recovery_checks_n()`, bypassing the load cap) at once, runs all of its checks, and
  lands. Measured need: 2026-12-03 9:04 PM PST, a route-1 publish waited 0 s for its tree slot but 1954 s in sum for
  check slots under the load cap (`design/specs/2026-12-03-publish-gate-cost/trial_two_slots.md`).
- **at-most-one-recovery-publish-runs.** The reserved recovery tree-check gate holds `RECOVERY_SLOTS` (1) slot. When
  two recovery publishes arrive at the same time, at most one runs its checks at once, the second waits in the recovery
  queue, and both finish green.
- **a-recovery-claim-without-open-incident-is-refused.** `verify_recovery_incident` checks `told.jsonl` before any
  commit is made or any slot is taken. Only an open incident with cause `publish` or `tip_red` qualifies. An unknown
  incident id, a closed publish incident, an open non-publish incident, an empty id, or an unreadable/torn `told.jsonl`
  is refused before commit, with the cause and its path to pass (`./publish` without `--recovery`, `rimflow incidents`,
  or `design/specs/2026-12-03-publish-gate-cost/recovery_route.md`).
- **ordinary-waiters-still-move-beside-recovery.** Because the recovery tree-check slot, recovery tree, and recovery
  check slots are separate from the ordinary ones, ordinary waiters in both lines still acquire ordinary slots and
  complete while recovery holds its reserved slots. On the shared push lock (`PushLock(priority=True)`), a waiting
  recovery publish goes next ahead of ordinary push waiters without stranding them once it finishes.

## LIMITS

- **`checks_n()`: half the cores, at least 2** (`RM_PUBLISH_CHECK_SLOTS` sets another). Danger: past the load line
  (28 on Archmagi's 14 cores, `src/RimMandrake/rimflow/list_dispatch.json` `_load_line_doc`), timing tests read false
  reds. Evidence: on Archmagi, 2026-11-29 from about 4:18 to 4:40 AM PST, the load stayed over 28; at 4:33 AM it was
  47.1 (1 min) and 41.2 (5 min), with 39 selftest processes under 3 publishes beside two games and 9 detached runs. The
  two slot holders ran 6 checks each and the text door 6 beside them: 18 checks at once, with nothing to bound them
  across publishes. Two publishes that night read a flaky test. Half the cores leaves the other half for the games,
  the detached runs and the checks' own children. The door's throughput at 7 against 12 or 18 is UNMEASURED; the
  2026-11-24 measurement below found the machine's throughput flat from 2 publishes (12 checks) up.

- **`SLOTS = 2`** (`RM_TREECHECK_SLOTS` sets another number for one machine). Danger: the 2026-11-24 SteveDesktop
  failure above. Evidence, measured on Archmagi 2026-11-24 9:47 to 10:01 PM PST at load 10 to 15
  (`evidence/measure_archmagi.jsonl`, made by `evidence/measure.py`): one door check run (full checkout and the 23
  checks) took 50 s alone. With 2, 4, 6 and 8 started at once, each took 44, 82, 133 and 179 s. So the machine's
  throughput is the same from 2 up (about 22 s of wall per run), and each run past 2 only adds wait and load (load 34 at
  4, 68 at 8). SteveDesktop was not measured: its disk was saturated by live runs, and a measurement there would have
  slowed them.
- **Measured again on Archmagi, 2026-11-26** (`RIMMANDRAKE_UNJAM_PUBLISH_DOOR_LEDGER_WAITED_THIRTY_MINUTES`). A slot
  holder's run is no longer the 50 s above. The tree checks are now 28 and take 21 to 40 s. A publish that changes a
  pipeline file then runs the pipeline tests in the same slot. Eleven green door runs are in the `waitalive` logs of
  the day, at load 15 to 30. In nine of them, the pipeline checks ran 220 to 229 tests and took 396 to 608 s. In two,
  they ran 2 tests and took 163 and 176 s. So one slot is held about 7 to 11 min for a typical pipeline publish.
  - **With two at once.** Each run above was with two at once: from 1:52 PM to 4:23 PM PST, both slots were held
    without a break, and 5 to 12 publishes waited in the line. One publish waited 2785 s (46 min) for a slot.
  - **Alone: UNMEASURED.** Neither slot was free during this run. A third run beside the two holders would be the load
    that this limit guards against. The nearest reading: all 243 pipeline tests run outside the door, 6 at once, took
    728 s at load 29.
  - **A red test made a slot hold 22 min or more.** Each red was run again on HEAD's commit and on the base. With both
    kept trees held, each re-run tree was a fresh 5044 MB checkout (34.8 s and 28.0 s). On 2026-11-26 four pipeline
    tests were red on origin/main, so many publishes paid for those re-runs. Those four tests are repaired, and
    `RIMMANDRAKE_FIT_PUBLISH_PROOF_TREES_STEVEDESKTOP_POOL_DISK` now re-runs HEAD's commit in the checks' own tree. The
    base re-run still makes a fresh tree while both kept trees are held.
  - The time is mostly the number of pipeline tests that a change selects, and the slowest ones. The door now leaves
    out a test whose last green run read no changed path (`design/specs/2026-11-26-door-reads/boundary.md`: a
    `publish.py` change drops from 228 to 102 tests). `selftest_conductor_authority.py`, the slowest test, drops from
    196 s to 64 s.
  - SLOTS stays 2. This measurement shows a long line, not a disk that two runs at once saturate.
- **The load line** is `list_dispatch.json` `machine_load_per_core` times the cores, the lane's own line, and the alarm
  line is `alarm_load_per_core` times the cores; this page adds no number to either. Their danger and evidence are in
  `_machine_load_per_core_doc` there.
- **`IDLE_FLOOR = 0.45`**: the door takes no slot of its own that its reading says would bring processor idle under
  45%. Danger: the door pushes the machine towards the 2026-11-29 state. Evidence: on Archmagi, 2026-12-02, the
  Conductor's stopgap at 1.5 per core let the 1 minute load reach 26.8 with processor idle about 45 percent, and the
  Conductor stepped the line back to 1.25 (acts `ct_000553`, `ct_000554`). At the failure's measured 64 to 71 percent
  idle on 14 cores the rule gives 2 or 3 slots; at 62 percent (5:50 PM PST, read by `read_cpu_idle`), 2.
- **`MEM_PER_CHECK_GIB = 1`, `MEM_RESERVE_GIB = 4`.** Danger: 2026-11-29, `rm` on D: returned ENOMEM under load.
  Evidence: Archmagi 5:48 PM PST 2026-12-02, 33 selftest processes under about 12 publishes held 1726 MiB of resident
  memory, the largest 275 MiB; MemAvailable read 16.3 of 27.4 GiB with 7.0 GiB of swap in use. A check is given 1 GiB
  (about 3.6 times the largest process), and 4 GiB (about 15 percent of the memory) stays free. At that reading memory
  allows 12 slots, so idle decides.
- **`IDLE_SAMPLE_S = 1`, `IDLE_KEEP_S = 5`.** Not limits: the window of one idle reading and how long it is reused. Nothing
  ends on them.
- **`SAY_S = 30`**. Not a limit: the interval of the waiting line. The wait goes on.
- **The look at origin/main** is made at each wait report (`SAY_S`) and before each check batch: one `git fetch`
  of origin and a few local git calls (`landed_content.GIT_TIMEOUT_S`, a hang guard per call). Not a limit: nothing
  ends on it but the wait it answers.
- **The wait itself has no limit.** It is a guard on progress: the line moves while the holders live, and each holder's
  work is bounded by the limits named above.
- **`RECOVERY_SLOTS = 1` and `RECOVERY_CHECK_SLOTS = 2`** (`RM_PUBLISH_RECOVERY_CHECK_SLOTS` overrides the recovery
  check slots). Danger: unbounded concurrent recovery publishes or unbounded recovery checks alongside full ordinary
  slots could recreate the 2026-11-24 disk saturation (load 47, 148 min starvation) or 2026-11-29 ENOMEM (load 37-50).
  Evidence: `design/specs/2026-12-03-publish-gate-cost/trial_two_slots.md` (three trees raised load to 30.6 and did not
  shorten a publish; a route-1 publish waited 1954 s for check slots under the load cap) and the 2026-12-02 memory
  reading (275 MiB max per check, 4 GiB reserve). One recovery publish with two reserved check slots guarantees a gate
  repair always moves while capping its own footprint.

## PROOF

- 2026-12-09 (`RIMMANDRAKE_RESERVE_RECOVERY_SLOT_IN_GATE_CODE_REPAIR_ALWAYS_RUNS`): all four recovery promises went red
  on the code before the reserved recovery route (12 FAIL lines: `--recovery` unrecognized, `_run_tree_checks` and
  `door_checks` lacked `recovery`, `push_lock` lacked `priority`), and all four are green on the implementation.

- 2026-12-02, Archmagi (`RIMMANDRAKE_FIX_DOOR_STARVED_BY_LOAD_LINE_PROCESSORS_IDLE`): on the code before `load_cap`,
  `the-door-keeps-slots-of-its-own-while-the-processors-idle` was red (1 check at once, want 2 or 3) and
  `the-door-slots-read-idle-and-memory` was red (no `load_cap`); the alarm and busy cases were green, as they must be.
  On the fix all four are green, the whole selftest is green, and `--mutants` caught 18 of 18 plants, among them
  `door-cap-always-one`, `alarm-line-ignored`, `idle-ignored`, `memory-ignored` and `blind-idle-unbounded`.
- 2026-12-02, the fresh read of `73d4b5b43cb9` found a race: a ticket delayed between its name and its rename could
  sort ahead of a waiter that had already counted the holders, so two checks shared a cap of one. The ticket's
  publication and the slot admission now share a flock (`.admission.lock`); `t_alarm_cap_survives_a_delayed_ticket` was
  red on `73d4b5b43cb9` (overlapped) and is green on the repair, and its threads are bounded, so a gate that never
  admits is a red, not a hung selftest (`load-holds-alone` hung it once: 17 of 18 plants, then 18 of 18).

- 2026-11-24 10:28 PM PST, Archmagi: four `./publish` runs of trivial commits, from four scratch clones, started at
  once (`evidence/proof4.py`, timeline in `evidence/proof4.json`). All four printed `PUBLISHED`. At most 2 of them held a
  check tree at the same time, and at most 2 slots were locked (`/proc/locks`). The two that waited printed the waiting
  line at 0 s and 30 s, and took a slot after 51 s and 52 s.
- The selftest was red on the code before the gate (`evidence/selftest_red_old_publish.txt`: 4 probes at once) and
  caught 4 of 4 plants (`evidence/selftest_mutants.txt`).
- 2026-11-30, SteveDesktop (`RIMMANDRAKE_PACE_PUBLISH_CHECKS_BY_MACHINE_LOAD_READ_37`): the five load promises were red
  on the code before the load reading (7 FAIL lines from `selftest_publish_load_pace.py` with origin's
  `treecheck_slots.py`, `codex_lane.py` and `machine_line.py`), and `selftest_treecheck_slots.py --mutants` caught 13
  of 13 plants, among them the five load plants. Before this run the harness did not end under
  `dead-holder-never-freed`: the close test's killed holders held the shared gate root, and the one-tree publish waited
  until the 1800 s hang guard ended the copy. The publish tests now each use a gate root of their own.
