# Brittle tool behaviours: the record for one clean-up

Item: `RIMMANDRAKE_COLLECT_BRITTLE_TOOL_BEHAVIOURS_FOR_ONE_CLEANUP`.

The owner, 2026-12-02, about 7:40 PM PST:

> The moment you find a silly behavior, or foolish reaper behavior, or an Operations confusion... please start
> recording these for a clean-up later in Form, not just the moment. We really need smarter tools to clean things.
> They're so brittle right now.

This page is a record, not a plan. Nothing starts from this page. The fix of one instance still happens in its own
run, as before. The page keeps the form of each fault, so that a later clean-up can repair the class and not one case.

## How to add an entry

Add an entry the moment the behaviour is seen: the Conductor from its own work and from each run report, a helper in
its landing. Put the newest entry at the end. Each entry has these five lines:

- **Form:** the class of the fault in one sentence, with no name of a ticket or a run in it.
- **Seen:** the case, with its local time and how it was measured.
- **Cost:** what the behaviour cost (runs that did not start, minutes, a paused mod, a hand act).
- **Act then:** what was done in the moment, with the ticket or the commit.
- **Tools:** the programs that show the behaviour.

Do not judge an entry when you add it, and do not remove an entry that was fixed: write `Fixed: <sha>` under it. The
clean-up reads the forms that repeat.

## Entries

### A cleaner counts its own housekeeping as activity

- **Form:** A reaper decides age from file stamps that another housekeeping job rewrites, so old things always read as young.
- **Seen:** 2026-12-02, from 5:32 PM PST, SteveDesktop. The hourly `scratch_clone.py dedupe` repack rewrote `.git` files
  of six old Codex job clones. `scratch_reap.py` then logged all six as young (0.5 to 0.6 h). MEASURED by the run on
  `RIMMANDRAKE_GROW_STEVEDESKTOP_WORK_DISK_POOL_REFUSES_NEW_CLONES`.
- **Cost:** The work disk stayed under its floor. At least six launches on SteveDesktop never started that evening.
- **Act then:** The same run fixed the age reading test first (`selftest_scratch_reap_repack_age.py`); its landing was in flight at 7:30 PM PST.
- **Tools:** `scratch_reap.py`, `scratch_clone.py dedupe`, `rm-pool-room.service`.

Fixed: 474cdc97ff8 (fresh reader's test repair b88d35ae)

### A fixer is sent to the machine that the fault broke

- **Form:** An alarm launches its repair on the same resource whose failure raised the alarm, so the repair cannot start.
- **Seen:** 2026-12-02, 6:09 PM PST. The pool-room alarm `LIVE_RESTORE_RM_POOL_ROOM` tried twice to start its fixer on
  SteveDesktop, whose full work disk was the cause. Both launches never started. MEASURED from the Conductor log.
- **Cost:** Two dead launches and one `NEEDS CONDUCTOR` line; the Conductor parked the alarm by hand.
- **Act then:** Parked on the live disk run with `rimflow wait`.
- **Tools:** `red_dispatch.py`, `list_dispatch.py`, the host choice of `detached_helper.py`.

### One cause raises one alarm for each ticket

- **Form:** A host that refuses every launch has no "this host is down" state, so each waiting ticket fails there and each failure rings alone.
- **Seen:** 2026-12-02, 5:03 PM to 7:16 PM PST. Six tickets each got "2 launches in a row never started" on SteveDesktop for
  the one disk cause, and each raised its own `NEEDS CONDUCTOR` line. MEASURED from the Conductor log.
- **Cost:** Six alarm lines for one fault, and repeated failed launches every 20 to 50 minutes.
- **Act then:** None beyond the disk repair.
- **Tools:** `list_dispatch.py`, `work_bundle.py`, `scratch_clone.py`.

### His answer does not end the wait that asked for it

- **Form:** A ticket that waits for the owner stays refused after his answer is recorded, because nothing reads the answer as the end of the wait.
- **Seen:** 2026-12-02, 6:40 PM PST. He approved three art decisions in his own words, recorded with `--owner-said`.
  `./pipe bundle` still left the three tickets out ("REFUSED BY BUNDLE: needs one of the owner's five acts"). MEASURED.
- **Cost:** The Conductor rewrote the parts of three tickets by hand (`rimflow shape`); one reshape took over two minutes at the machine's load line.
- **Act then:** Hand reshape, then the bundle launched.
- **Tools:** `work_bundle.py` (`refusals`), `list_shape.py`, `rimflow shape`.

### A stop does not name what it refused

- **Form:** A guard ends a run with a reason and leaves out the one fact that the repair needs.
- **Seen:** 2026-12-02, 6:58 PM PST. Ignition's first blind cycle ended STOPPED, "lane 1 read outside the allowed room".
  The record names no path. MEASURED from `judge_looks/rm-card-look-ignition-1-89658dca9d63.log`.
- **Cost:** The tick paused the one advancing mod. A fixer run had to search for the path before it could class the stop.
- **Act then:** Ticket `RIMMANDRAKE_FIX_IGNITION_BLIND_LOOK_STOPPED_ON_ROOM_WALL`, one detached fixer.
- **Tools:** `judge_beside.py` (`read_lane_one`, `check_look_transcript_in_room`).

### A required page cannot be built by its own tool

- **Form:** A rule demands an artifact, and the tool that makes the artifact refuses the ordinary case of that rule.
- **Seen:** 2026-12-02, 6:30 PM PST, Archmagi. `shadow.py build murrincatch_redraw_20261202` failed twice: the sheet gate
  found "no scale panel (set A has no archived picture)" for a redraw whose old picture is in the run's `kept/` folder. MEASURED.
- **Cost:** The owner has not seen a swap that was made under his "show me after" card.
- **Act then:** Failure noted on `RIMMANDRAKE_SHOW_MURRINCATCH_SWAP_SHEET_ON_ARCHMAGI`.
- **Tools:** `art_eval/shadow.py`, `art_sheet.py`, `scaled_review_gate.py`.

### A limit reads a different account from the one it limits

- **Form:** A spend limit stops a run on a figure that is not that run's spend.
- **Seen:** 2026-12-02, 5:47 PM PST. A 75 million token line on Ignition's build stage stopped the builder four minutes
  after its start; the report card read about 75.1 million spent. Cause unknown. Recorded by the earlier Conductor window.
- **Cost:** One builder stop; three lines and two stop orders taken back by hand.
- **Act then:** Lines removed (`ct_000561` to `ct_000565`); first step filed on `RIMMANDRAKE_SIZE_BUILDER_STOP_FROM_MEASURED_TOKENS_PER_BAR`.
- **Tools:** `report_cards.py`, the stage spend account of `maturation_dispatch.py`.

### Finished work reads as unfinished after a failed last step

- **Form:** A job whose work landed is classed by its last exit, so the lane plans to run the whole job again.
- **Seen:** 2026-12-02, 6:45 PM PST. A Gemini job stalled on "503 no capacity" in its tail of reads, after five fixes and
  its runbook were on main. Its item stayed "ordered to gemini: waits for gemini". MEASURED.
- **Cost:** A hand check of each read and a hand close; without them, a second paid round on finished work.
- **Act then:** Closed `RIMMANDRAKE_REHEARSE_NOON_HOLDS_OFF_ONLY_IGNITION_STARTS` with the evidence.
- **Tools:** `run_codex_job.py` (the Gemini and Codex job lane), `list_dispatch.py`.

### An alarm item cannot wait for its own next reading

- **Form:** A fix lands after the last timed reading, and the alarm item reads "stopped, no program can close it" until a hand parks it.
- **Seen:** 2026-12-02. The matrix alarm's fix landed at 3:34 AM PST, nine minutes after the 3:25 AM run; the next run
  was 23 hours later. The item stood 14 hours as a stop for the Conductor. MEASURED.
- **Cost:** One standing stop on the Conductor's list, and a hand wait.
- **Act then:** `rimflow wait OPS_VV_MATRIX_REPAIR_VAHX` until the next timed run.
- **Tools:** `ops_watch.py` alarms, `list_dispatch.py`, `deadman_check.py`.

### A status page prints an id where a name is owed

- **Form:** A page that people read falls back to a machine id when a job brings no name.
- **Seen:** 2026-12-02, about 7:20 PM PST. FLEET_NOW showed `01a239dc-70f5-71d0-bdb5-527bb42a67ce`: a Codex session that
  `fresh_reader.py` forked from a prepared judge session. MEASURED from `~/.codex/sessions`. A ticket for the like case of art jobs was filed on 2026-12-01
  (`RIMMANDRAKE_NAME_ART_CODEX_JOBS_BY_THING_DRAWN_ON_FLEET_NOW`).
- **Cost:** The owner cannot read what the machine is doing.
- **Act then:** Ticket `RIMMANDRAKE_NAME_FLEET_JOBS_IN_WORDS_NEVER_BARE_ID`.
- **Tools:** Augur's fleet page (`~/dev/MandrakeWorkflows/augur`), `fresh_reader.py`, the judge fork launch.

### A prose check cannot tell his quoted words from guidance

- **Form:** A checker of how agents are told to act flags a quotation that nobody may rewrite.
- **Seen:** 2026-12-02, 7:25 PM PST. The brief check returned a brief three times; five of its faults were sentences of
  the owner, quoted word for word. The launcher started the brief only when it was sent again unchanged. MEASURED.
- **Cost:** Two extra launch attempts.
- **Act then:** None.
- **Tools:** `guiding_prose.py brief`, `detached_helper.py launch`.

### The load line holds the repair of what the load delays

- **Form:** One machine-wide limit treats a light repair run like heavy work, so repairs queue behind the load they would relieve.
- **Seen:** 2026-12-02, evening, Archmagi at a load average of 17 to 18 on 14 cores. A swap-sheet fixer could not start;
  two Conductor launches needed `--despite-load`; publishes took many minutes. MEASURED from `list_dispatch.py status`.
- **Cost:** Delay on every landing and launch; hand overrides.
- **Act then:** The door fix `RIMMANDRAKE_FIX_DOOR_STARVED_BY_LOAD_LINE_PROCESSORS_IDLE` was live; a stopgap setting of 1.25 per core stood.
- **Tools:** `machine_line.py`, `list_dispatch.py`, `publish.py`.

### A small look-up writes thousands of ledger events

- **Form:** A tool that needs one old fact fills in the whole history in a shared store as a side effect.
- **Seen:** 2026-12-02, about 7:25 PM PST. To show one old picture on a sheet, an art run ran `art.py backfill git`. The
  command added 11,714 history events to `infrastructure/state/art/events/BENCH.jsonl`. Reported by the run on
  `RIMMANDRAKE_RESEAT_MYNOCK_FACINGS_SINCE_GRAPHIC_MULTI_SWAP`; the count is the run's, not measured again.
- **Cost:** A large growth of a tracked ledger file for one picture.
- **Act then:** None.
- **Tools:** `art.py backfill`, `art_sheet.py`.

### A stage exit passes on checks alone while the product does not exist

- **Form:** An exit check counts that each test exists and can fail, so the exit passes on a product that was never built, and no later step builds the product.
- **Seen:** 2026-12-02, 7:34 PM PST. Stage 3 of Ignition 0.1.0 passed by program with kernels, settings and 19 scenes on
  main, and no game-side build (no DLL, no map component). The tick moved the mod to the blind round. The item that
  builds the runtime sat blocked on a finished item, and the ticket lane classed it as work of the mod's pipeline run.
  MEASURED by the Conductor at 7:55 PM PST (`report_cards.py show Ignition`, the files under `src/RimMandrake/Ignition/Source`).
- **Cost:** About 25 minutes with no run on the game-side build of the one advancing mod; one hand launch.
- **Act then:** The Conductor unblocked and launched the build by hand at 7:58 PM PST
  (`RIMMANDRAKE_BUILD_IGNITION_FIRST_VERSION_FIRE_AND_AIR`), and filed the repair
  `RIMMANDRAKE_FIX_STAGE_THREE_EXIT_PASSES_WITH_NO_RUNTIME`.
- **Tools:** `maturation.py` (the Stage 3 exit), `maturation_dispatch.py` (the Stage 3 launch), `list_dispatch.py` (the class mod_work).

### A run frees a game and leaves the game running

- **Form:** A tool releases its claim on a costly resource and does not stop the resource, and no program stops a resource that nobody claims.
- **Seen:** 2026-12-02, 8:14 PM PST. ArchSmall, started at 3:19 PM PST by a live-check run and free since, used 2.25 of the
  host's 14 logical processors. MEASURED over 10 s with `Get-Process`, while 9 publishes waited for a check slot.
- **Cost:** About 16 percent of the machine for up to five hours.
- **Act then:** The Conductor stopped ArchSmall at 8:17 PM PST and filed `RIMMANDRAKE_STOP_FREE_GAME_BURNS_TWO_CORES_WHILE_IDLE`.
- **Tools:** `game_lock.py` (release), `game_instance.py`, each live-check run.

### A label for the owner keeps a count that his answers already settled

- **Form:** A route to a person is written once with a count, and nothing lowers the count when the person answers part of it.
- **Seen:** 2026-12-02, 8:05 PM PST. The ticket lane still read "42 creature facing sets ... routed to owner" on
  `FACING_CAPPED_REDRAW_STUBBORN_NORTHS`. He had answered 11 sets by card on 2026-11-28, and 26 never needed him.
  MEASURED from the item's card records. The Conductor repeated the stale count to him.
- **Cost:** A false ask to the owner, and his question about it.
- **Act then:** A correcting note on the item; `RIMMANDRAKE_SHOW_HIM_LAST_FOUR_CAPPED_FACING_SETS_CANON_BESIDE` filed.
- **Tools:** `list_shape.py` (the route text), `list_dispatch.py status`.

### One passing read error rings an outage

- **Form:** A tool treats the first failure of one file read as an outage and rings an alarm, with no second try.
- **Seen:** 2026-12-02, 7:58 PM PST. One read by the Designer chain sweep failed with `[Errno 12] Cannot allocate memory`
  (kernel: `page allocation failure: order:4` in `p9_fcall_init`, the client of the Windows drives, on fragmented
  memory). The next read worked. MEASURED: 78 such kernel lines in 24 h.
- **Cost:** One incident that climbed to the Conductor after 30 minutes; sporadic tool errors all day.
- **Act then:** Incident acked with its cause; `RIMMANDRAKE_FIX_WINDOWS_DRIVE_READS_FAIL_ON_FRAGMENTED_MEMORY` filed.
- **Tools:** `role_launch.py` (`chain_sweep`), every reader of a file under `/mnt/d`.

### A guard reads a project file by text and takes a valid wildcard for a file name

- **Form:** A check re-derives what a build tool would include by matching the project file's text, so a form the build
  tool accepts (here a wildcard include) reads as a mismatch, and the guard refuses a correct build.
- **Seen:** 2026-12-02, 8:45 PM PST. `./publish` refused the Ignition DLL twice (`DLL_SOURCE_STAMP_GUARD_1`), once
  after its own rebuild from committed source, because the csproj used `<Compile Include="Kernel\*.cs" />` with
  `EnableDefaultCompileItems` false. MEASURED: `dll_source_stamp.expected_compile_set` takes each Include literally.
- **Cost:** One publish (about 4 minutes of tree checks) and a stray rebuild commit; the csproj went back to one
  explicit line per file.
- **Act then:** The Ignition csproj lists each file; no ticket (the explicit form is the house pattern).
- **Tools:** `src/RimMandrake/Utils/dll_source_stamp.py`, `src/RimMandrake/Utils/publish.py`.

### A flag that cites authority turns a helper's act into the owner's hold

- **Form:** A tool reads a provenance flag as the identity of the actor, so a helper's routine act takes the strongest lock in the name of the owner.
- **Seen:** 2026-12-02 evening. A helper ran `rimflow bridge take` with the `--per-ruling` flag that its brief gave. The
  take was recorded as his OWNER hold and locked ArchSmall for every seat for 45 minutes. Reported by the run on
  `RIMMANDRAKE_RUN_UNRUN_LIVE_CHECKS_OF_BRIDGE_REVIEW_FIXES`; not measured again.
- **Cost:** A game locked against all work; the helper released it at once by hand.
- **Act then:** Fixed in that run: a launched helper that passes only `--per-ruling` takes the bridge as its own seat.
- **Tools:** `rimflow bridge take`, `owner_interaction.py`.

Fixed: 3e299c94e408

### A tool writes into a tree that is read-only by rule

- **Form:** A tool resolves its output path from where it was started, so it writes into a tree that the rules call a read-only mirror.
- **Seen:** 2026-12-02 evening. `load_session.py` wrote a file into `D:\Luke\dev\RimMandrake`. Reported by the same run,
  which moved the file out; not measured again.
- **Cost:** A stray file in the mirror; a later mirror sync can refuse or delete it.
- **Act then:** One line on the bridge review's `polish.md`. No fix.
- **Tools:** `load_session.py`.

### A keep-forever setting is set with no reason and no end

- **Form:** A job sets a switch that makes a cleaner keep a whole class of things forever, and writes no reason, no danger and no end beside the switch.
- **Seen:** 2026-12-02, 4:02 AM PST, SteveDesktop. A Codex job set the reaper's `SCRATCH_REAP_KEEP_UNLANDED=1`, so every clone with unlanded work (staged files, `outside-review` branches) was kept. Reported by the run on `RIMMANDRAKE_GROW_STEVEDESKTOP_WORK_DISK_POOL_REFUSES_NEW_CLONES`, which read the setting.
- **Cost:** With the repack fault above, the work disk fell under its floor. At 9:17 PM PST SteveDesktop ran one job while 57 tickets waited on machine load (MEASURED, `list_dispatch.py status`).
- **Act then:** The same run made the reaper bundle the unlanded work to `D:` and delete the clone, as on Archmagi (c0a4f870, test gap filled in e0900ba2).
- **Tools:** `scratch_reap.py`, the reaper's unit settings on SteveDesktop.

Fixed: c0a4f870

### A landing tool reports success for a commit that never left the clone

- **Form:** A landing tool prints its success line from the remote's state, without a check that the caller's own commit is in what landed.
- **Seen:** 2026-12-02 evening, Archmagi. `./publish` printed `PUBLISHED <origin's sha>` for a commit that was still only in the clone. The run had started a fresh reader in the same clone while its own publish ran. Reported by the run on `RIMMANDRAKE_CALIBRATE_BLIND_ROUND_AND_LIVE_GAME_JUDGE_BRIEFS`.
- **Cost:** One landing that was believed and was not real; found by the same run before its close.
- **Act then:** Publish now refuses when the run's commit is not in what landed (e798ca85703).
- **Tools:** `publish.py`, `fresh_reader.py` (two writers in one clone).

Fixed: e798ca85703

### A reader of an answer refuses a right answer for its form

- **Form:** A parser takes only one exact shape of a model's answer, so a correct verdict with one sentence before it reads as no answer, and the paid run is spent again.
- **Seen:** 2026-12-02, the calibration of the judge briefs. A judge wrote a sentence before its fenced JSON answer and was read as silent. The contract also checked words that the brief never named. Reported by the run on `RIMMANDRAKE_CALIBRATE_BLIND_ROUND_AND_LIVE_GAME_JUDGE_BRIEFS`: in every paid run the verdicts were right, and each failure was in the form of the answer.
- **Cost:** Several paid calibration reruns; the run lasted about 9 hours with its publish waits.
- **Act then:** The parser takes the last fenced JSON object, and the brief names every word that the contract checks (landed with 0df1f0d9327 and the commits before it).
- **Tools:** `refusal_contract.py`, `judge_beside.py`, the judge briefs.

Fixed: 0df1f0d9327

### A launcher learns that a host is full only by a failed launch

- **Form:** A scheduler places work on a host from a count of room that another timer wrote earlier, so a full host is found only when the launch fails, and the failure is booked as a fault of the work.
- **Seen:** 2026-12-02, about 10:00 PM PST. SteveDesktop's work disk had 9.8 GB free against a floor of 12 GB, with nine runs live (MEASURED 10:08 PM PST, `df` and `du` over ssh). The ticket lane launched a work bundle there twice; each clone failed, each try read NEVER STARTED, and the second raised a `NEEDS CONDUCTOR` line for a ticket with no fault of its own.
- **Cost:** Two launches that never started, one alarm line for the Conductor, and a ticket parked for 50 minutes.
- **Act then:** The Conductor launched one run that trims the disk and makes "no room" a wait (`RIMMANDRAKE_TRIM_STEVEDESKTOP_WORK_DISK_NINE_RUNS_FILL_IT`).
- **Tools:** `list_dispatch.py` (`host_room`, `pool_more`), `rm-pool-room.timer`, `scratch_clone.py`.

### An alarm recites an old refusal after the work moved on

- **Form:** A lane that cannot close a ticket raises it with the oldest refusal on the ticket, not with what is left now, so the reader is sent to repair a cause that later work already settled.
- **Seen:** 2026-12-02, 10:16 PM PST. The ticket lane raised `KIT_ART_INSTALL_FISHED_FROM_THE_WORKERS` with a bundle refusal of 2026-11-26 ("every one of the 10 kit lines is content of a held mod"). Nine of the ten lines were installed on 2026-12-02 (55369b65c2); one part was left, and it waits for a live run on a held mod. MEASURED by `rimflow show` of the ticket.
- **Cost:** One `NEEDS CONDUCTOR` line and a hand read of the ticket's history to find the real state.
- **Act then:** The Conductor parked the ticket on the hold that its last part waits for (`rimflow block --kind owner`).
- **Tools:** `list_dispatch.py` (the "not recovered" text of a NEEDS CONDUCTOR line), work bundle refusals.


### A run installs a unit before its text lands, and the alarm sends a fixer to the run's own files

- **Form:** A live run installs a new systemd unit on the machine to test it, before its publish lands the unit's text. The check that every installed unit has its text in the repo reads a true fault, reopens its standing item every 15 minutes and asks for a fixer, while the only run that can clear the fault is the run that is still working.
- **Seen:** 2026-12-02, 11:18 PM to 11:46 PM PST. The run on `RIMMANDRAKE_CUT_PUBLISH_WAIT_SMALL_PUBLISHES_SKIP_SLOT_RECORDS_FRESH` installed `rm-door-reads-refresh.service` and `.timer`; their text was in the run's clone and not on origin/main. `ops_clocks.py check` read "installed only on this machine" for both (MEASURED 11:50 PM PST), and `LIVE_RESTORE_UNITS_5B47353D` reopened twice. The `NEEDS CONDUCTOR` line named a different unit, `rm-work-router-page`, from an older refusal; that unit was in the repo and its timer had run at 11:45 PM PST.
- **Cost:** Two reopens of a closed item, one `NEEDS CONDUCTOR` line that named the wrong unit, and a hand read to find that a live run held the files.
- **Act then:** The Conductor parked the item until that run ends (`rimflow wait`), so that no fixer starts on the run's files.
- **Tools:** `ops_clocks.py check`, `deadman_check.py` (`rimflow live --result broken`), `red_dispatch.py`, `list_dispatch.py` (the "not recovered" text).

### A live scene run loses its identity when a ledger note lands in its clone

- **Form:** A run's identity is compared over the whole tree, so a change that the run does not read (a ledger line, a note) reads as "the tree changed" and the run's result is thrown away.
- **Seen:** 2026-11-25 on ArchBig, and again 2026-12-02 on ArchSmall: the Ignition builder landed a ledger note during a scene batch, and two live scene runs kept no identity (the builder's report of 12:11 AM PST 2026-12-03; lesson `20261125T135014Z-BENCH-no-publish-during-accept-run.md`). NOT MEASURED by the Conductor: read from the run's report and the lesson.
- **Cost:** Two live scene runs on ArchSmall with no recorded row; each must run again.
- **Act then:** The builder holds its notes until a batch ends. The Conductor filed `RIMMANDRAKE_KEEP_SCENE_RUN_IDENTITY_WHEN_LEDGER_NOTE_LANDS` for Codex.
- **Tools:** `scene.py` (accept, both-ways), `rimflow note`, `./publish`.

Fixed: 1fade91ea3f1 (`RIMMANDRAKE_KEEP_SCENE_RUN_IDENTITY_WHEN_LEDGER_NOTE_LANDS`, closed at `516e7f4ca0`; end-to-end mid-scene `rimflow note --publish` also covered by `RIMMANDRAKE_CLEAN_ONE_WRITE_PATH_FOR_LEDGER_AND_NOTES`).

### A stop order "at an easy spot" never reaches its run

- **Form:** A soft stop is written to the control store and waits for the run to read it. Nothing checks that the run can read it, and nothing escalates when the run does not, so the order reads "pending" while the run does all of its work.
- **Seen:** 2026-12-02, about 9:51 PM PST to 12:24 AM PST 2026-12-03. On the owner's pause of `SPECIES_HEADS_REDRAW_GREY_FOR_TINT`, the Conductor sent stop order ct_000570 to the item's run on SteveDesktop. `./pipe show` read "pending (seen not yet)" at 11:01 PM, 11:03 PM and 12:25 AM PST (MEASURED). The run filed new art rounds, installed nine head sets and closed the item. A second order, on a run of `SELFTEST_FIX_FLOWWORKS_STOCK_ELFQ_JHJJ`, also reads pending; that run finished earlier.
- **Cost:** About 2.5 hours of art work that the owner had paused, and a stop that looked sent. Both orders still read pending after their runs ended.
- **Act then:** The Conductor told the owner, and filed `RIMMANDRAKE_DELIVER_EASY_SPOT_STOP_TWO_RUNS_NEVER_SAW_IT` for Codex.
- **Tools:** `./pipe stop --at-easy-spot` (`pipeline_control.py`), the control store copy on SteveDesktop, `./pipe show`.

### A watchdog reads only the CPU of its own side of the machine

- **Form:** A hang guard calls a job hung from no CPU and no output, when the job's work runs in a process on the other operating system that the guard cannot see.
- **Seen:** 2026-12-03, about 2:50 AM PST, Archmagi. `waitalive.py run` over a batch of Ignition scenes (each scene a Windows `python.exe` driving ArchSmall) printed `HUNG: no output, no progress and 0.00 s of CPU in 10m00s` during a long scene; `waitalive.py attach` then waited to `FINISHED rc=0`. MEASURED by the run on `RIMMANDRAKE_BUILD_IGNITION_FIRST_VERSION_FIRE_AND_AIR`.
- **Cost:** One false HUNG verdict and one extra attach call; a run that trusted the verdict would have abandoned a healthy batch.
- **Act then:** None beyond the attach.
- **Fixed:** RIMMANDRAKE_FIX_WAITALIVE_FALSE_HUNG_AGENTS_LEARNED_TO_MUTE (2026-12-03): a Windows program in the job's tree makes the CPU reading "could not look", a live scenario's run folder and a `./publish` worker are read with no flag, and a HUNG line names its readings (`design/specs/2026-11-23-long-waits/boundary.md`).
- **Tools:** `src/RimMandrake/Utils/waitalive.py`.

### A ledger write leaves its own line uncommitted in the clone that wrote it

- **Form:** A tool lands a file's new line on origin but leaves the same line as an uncommitted change in the writer's working tree, so the next clean-tree gate refuses.
- **Seen:** 2026-12-03, about 2:00 AM PST, Archmagi. `rimflow note ... --publish` printed `PUBLISHED dd56585dd`, but `infrastructure/state/ledger/events/BENCH.jsonl` in the helper clone still read `M` with that line; the next ten `scene.py accept` runs refused `TREE_NOT_CLEAN` at once. MEASURED by the run on `RIMMANDRAKE_BUILD_IGNITION_FIRST_VERSION_FIRE_AND_AIR` (git diff showed the published note line).
- **Cost:** One scene batch (ten scenes) refused; about two minutes and one relaunch of the batch.
- **Act then:** `git restore` of the shard and a plain `git pull --rebase` in the clone.
- **Tools:** `src/RimMandrake/rimflow/cli.py note --publish`, `src/RimMandrake/Utils/scene.py accept`.

Fixed: `RIMMANDRAKE_CLEAN_ONE_WRITE_PATH_FOR_LEDGER_AND_NOTES` (2026-12-11): `publish.land_ledger` uses serialized retrying `_fetch`, `_level_if_free` replays unlanded local commits onto `origin/main` in place so the shard reads clean and reports `LANDED, CLONE NOT MOVED` when leveling is blocked (`ledger_landing.land` forwards the warning).

- **Form:** A tool's stop verb takes only a process id and refuses the game's name, and its refusal names the wrong game for that pid.
- **Seen:** 2026-12-03, about 4:10 AM PST, Archmagi. `game_instance.py stop ArchSmall` refused "argument pid: invalid int value"; `stop 56748` (ArchSmall's pid) refused "pid 56748 is not ArchBig's"; only `stop 56748 --instance ArchSmall` worked. MEASURED by the three exits in one session.
- **Cost:** Three calls and a mis-read deploy ("STILL DIFFERS") while the game still ran.
- **Act then:** `stop <pid> --instance ArchSmall`.
- **Tools:** `src/RimMandrake/Utils/game_instance.py stop`.

- **Form:** The same mid-batch ledger write repeats: a note published from the clone a scene batch runs in leaves the shard dirty again, and the batch loses a run's identity and refuses the rest.
- **Seen:** 2026-12-03, about 3:50 AM PST, Archmagi (batch b8): one `rimflow note --publish` mid-batch; sc_fire_edge's SUCCESS ended "THE TREE CHANGED DURING THE RUN" and three planted runs refused. MEASURED by the batch logs.
- **Cost:** One SUCCESS without identity and three planted runs (about 15 minutes of game time).
- **Act then:** restore the shard; notes and code moved to a second clone (`scratch_clone.py clone`).
- **Tools:** `src/RimMandrake/rimflow/cli.py note --publish`, `src/RimMandrake/Utils/scene.py accept`.

Fixed: `RIMMANDRAKE_CLEAN_ONE_WRITE_PATH_FOR_LEDGER_AND_NOTES` (2026-12-11): `publish.land_ledger` uses serialized retrying `_fetch`, `_level_if_free` replays unlanded local commits onto `origin/main` in place so the shard reads clean and reports `LANDED, CLONE NOT MOVED` when leveling is blocked (`ledger_landing.land` forwards the warning).

### A wake line calls landed commits unlanded

- **Form:** A restart report counts the commits of a scratch clone as unlanded because the clone's HEAD is on no branch with a remote, when each commit is already on origin/main.
- **Seen:** 2026-12-03, about 8:33 AM PST, Archmagi. `seat_restart.py wake --seat BENCH --full` printed "scratch clone(s) the old window left with UNLANDED work (kept): ... slender-watch-1796177107: 14 commit(s) on no remote". In that clone, after a fetch, `git merge-base --is-ancestor HEAD origin/main` answered yes and `git log origin/main..HEAD` listed 0 commits. MEASURED by the Conductor window.
- **Cost:** One check by hand at each wake; a window that trusted the line would try to land work that is landed.
- **Act then:** None beyond the check.
- **Tools:** `src/RimMandrake/rimflow/seat_restart.py wake`.

### A new launch waits behind the clean-up publish of the run it replaces

- **Form:** The clean-up of an ended run lands its "run ended" ledger line with a whole `./publish` from the run's clone. An unlanded commit of the dead run rides along, the door selects a wide set of pipeline tests, and the next launch on the same item waits for that clone the whole time.
- **Seen:** 2026-12-03, 9:11 to after 9:20 AM PST, Archmagi. The Ignition builder (`rm-detached-bench-rimmandrake-build-ignition-first-version-1796314781`) was stopped on the owner's order and killed at 9:11 AM. `control.py reap` started `publish.py -m "ledger: detached run ... ended"` in the clone; the clone held the builder's unlanded commit `3ff2f712140` (the scene runner), so the door selected 156 of 335 pipeline tests. The Conductor's relaunch of the builder (`detached_helper.py launch`, 9:14 AM) printed nothing and waited. MEASURED from the publish job log and the process list.
- **Cost:** The one mod that advances had no builder for the length of a wide publish, on the morning that the owner ordered it built.
- **Act then:** None; the launch goes on by itself when the publish ends.
- **Tools:** `src/RimMandrake/rimflow/control.py reap`, `src/RimMandrake/rimflow/detached_helper.py launch`, `./publish`.

Fixed: `RIMMANDRAKE_CLEAN_ONE_WRITE_PATH_FOR_LEDGER_AND_NOTES` (2026-12-11): `detached_helper.finish`, `detached_helper.return_clone`, `detached_helper.origin_gate`, `role_clones.land`, `seat_restart.publish_shard`, `ruling_fast.publish_ledger`, and `ledger_landing.land` all route through `ledger_landing.publish_argv` (`--ledger`), landing only ledger shards without carrying unlanded local commits into whole-tree checks.

### The brief prose gate names new faults on each launch, and names the owner's quoted words

- **Form:** A gate with a model reader returns a different list of form faults each time it reads the same kind of text, and it reads a quotation of the owner as the writer's prose.
- **Seen:** 2026-12-03, 9:13 to 9:14 AM PST, Archmagi. `detached_helper.py launch` refused the Conductor's brief for the Ignition builder (exit 5) with three faults; after their repair, the second launch refused again with five other faults in lines that the first reading had passed, one of them a pronoun in the owner's own sentence ("This is all established knowledge..."). The third launch of the unchanged brief was let through, as the gate says. MEASURED by the two launch logs.
- **Cost:** Two refused launches and one repair, about two minutes, during a stop that the owner ordered because of waste.
- **Act then:** Launched the same brief again unchanged.
- **Tools:** `src/RimMandrake/rimflow/detached_helper.py launch`, `src/RimMandrake/Utils/guiding_prose.py`.

### `game_instance.py stop` takes a pid, and refuses ArchSmall's pid without the instance environment

- **Seen:** 2026-12-03, 1:20 PM PST, Archmagi. `game_instance.py stop ArchSmall` failed: "argument pid: invalid int value:
  'ArchSmall'". `game_instance.py stop 44096` (ArchSmall's pid from `status`) was then refused: "pid 44096 is not ArchBig's
  (ArchBig: not running)". It stopped the game only after `eval "$(game_instance.py env ArchSmall)"`. `CLAUDE.md` says
  that every tool takes a game name, and that `stop` ends one game.
- **Cost:** Three calls, about one minute, at the end of a live pass.
- **Act then:** Ran it with the instance environment set.
- **Tools:** `src/RimMandrake/Utils/game_instance.py stop`.

### A lost race for a shared git ref fails a timer unit and rings an escalation

- **Form:** A timed job that fetches in a clone that other jobs also fetch in treats a lost ref race as "could not look" and ends as a failed unit, so a wait that ends by itself rings an alarm.
- **Seen:** 2026-12-03, 2:13 PM PST, Archmagi. `rm-door-reads-refresh.service` exited 3: "git fetch: error: fetching ref
  refs/remotes/origin/main failed: incorrect old value provided", in the shared clone `/home/mandrake/rm/dispatch`. The
  run of 2:08 PM was whole. MEASURED from the unit's journal: 64 runs that day, 1 lost race.
- **Cost:** One `DISPATCHER ESCALATION` line to the Conductor and one diagnosis, about three minutes.
- **Act then:** The retry fix was written as an order on `RIMMANDRAKE_CHARGE_PUBLISH_ONLY_ITS_OWN_CHANGE_STALE_RECORDS_REFRESH_AT_TIP` (the same file), with a red-first test.
- **Tools:** `src/RimMandrake/Utils/door_reads_refresh.py`, the Dispatcher's timer-failure escalation.

### A launcher for a game with its own install refuses when another game's install is broken

- **Form:** A tool checks the source of a copy before it looks whether the copy already exists, so a fault in the source stops work that does not need the source.
- **Seen:** 2026-12-03, 1:53 PM PST, Archmagi. `game_instance.py launch ArchSmall` refused: "ArchBig's install ... holds no
  RimWorldWin64.exe", after Steam replaced ArchBig's RimWorld 1.6 with 1.7.5028 at 1:38 PM PST. ArchSmall's own copy was whole.
- **Cost:** A live pass waited; the builder run repaired the tool before it could launch.
- **Act then:** The Ignition builder repaired `install()` test first (`selftest_game_instance` case `kept_copy_outlives_a`); the version guard is item `RIMMANDRAKE_PROTECT_ONE_SIX_GAMES_STEAM_UPDATED_ARCHBIG`.
- **Tools:** `src/RimMandrake/Utils/game_instance.py launch`.

### The ticket lane rings for a ticket that is already done

- **Form:** A monitor reads the outcome check of a closed ticket and reports the ticket as work that no program can close.
- **Seen:** 2026-12-03, 8:19 PM PST, Archmagi. `list_dispatch` wrote `NEEDS CONDUCTOR ... LIVE_RESTORE_RM_POOL_ROOM: no program
  can close it`. The ticket read `done` (closed at `82f94ab304`), and `rimflow wait` refused it for that reason. SteveDesktop's
  pool read SHORT by one run again (9 of 10, 20.3 GB free against a 12 GB floor) because two live runs held full clones.
- **Cost:** One watcher event and one diagnosis by the Conductor, about four minutes.
- **Act then:** None on the ticket. The reading clears when the two runs return their clones.
- **Tools:** `src/RimMandrake/rimflow/list_dispatch.py`, the promise check of `rm-deadman`.

### A run that edits its own launch wrapper ends with a false failure

- **Form:** A shell wrapper is still running when the run rewrites the wrapper's file, so the shell reads the new bytes at the old offset and fails.
- **Seen:** 2026-12-03, 8:39 PM PST, SteveDesktop. The effort-low run changed a comment in `claude_bounded.sh` in its own clone.
  The run's work was whole and its item closed at `274b0db660`, but the unit ended `exited 2`:
  `claude_bounded.sh: line 288: unexpected EOF while looking for matching` a quote.
- **Cost:** The run-end wake listed a finished run under "not a success"; one diagnosis by the Conductor.
- **Act then:** None; the work was on main.
- **Tools:** `src/RimMandrake/Utils/claude_bounded.sh`, `detached_helper.py` (the unit runs the wrapper from the run's own clone).

### `make_test_table.py --help` writes the test table instead of printing help

- **Form:** A tool with no argument parser treats every argument as absent and does its write, so a call that asks for help changes a tracked file.
- **Seen:** 2026-12-04, Archmagi, Ignition builder run. `python3 src/RimMandrake/Ignition/make_test_table.py --help` printed "wrote design/concepts/Ignition/version/test_table.json". The file was current, so nothing changed this time.
- **Cost:** A tracked file can change under a run that only asked how to use the tool.
- **Act then:** None; the table was current. The fix is an argument parser that refuses an unknown flag.
- **Tools:** `src/RimMandrake/Ignition/make_test_table.py`.

### An accept run whose receipt carries no counting marks counts for no bar, and nothing says so until Stage 6

- **Seen:** 2026-12-04, Archmagi, Ignition builder run. Every `scene.py accept` run of every mod read "NOT COUNTED" in the scene verdict ledger: `scene_judge.ledger_append` copies six marks (overlay, tainted, arm, compared, build_kind, map_kind) from the top level of the `s.run` receipt, and `scene.py` never wrote them there; the companion's deviation record on the same receipt already read overlay `none` and tainted false. Separately, one changing `s.raw` call (the dense runner's early-look `rimworld/save_game`) stamps the game process EXPLORED for its life, so every later run in that process is NOT COUNTED; and the Stage 6 exit read a check's runs under its test id, never under the dense scenario that its command runs. The accept run, its judge (SUCCESS) and its live row all read as passes.
- **Cost:** Six live passes of Ignition, each with SUCCESS scenarios, counted for no bar; the Stage 6 exit reads ZERO for every check.
- **Act then:** Fixed 2026-12-04: `scene.py` writes on each `s.run` receipt the marks that it measured (9ab96d20ec5); the exit reads the scene that a check's command runs, and a settings check counts a run under the overlay that its spec names in `claim_overlay` (aed08857695); Ignition's dn_turn_north saves no early look again. Keep changing raw calls out of acceptance scenes, or run them last in a fresh game process; read `scene_verdicts.py show` before trusting a pass.
- **Tools:** `src/RimMandrake/Utils/scene.py` (s.run receipt, raw), `src/RimMandrake/rimflow/scene_judge.py` (ledger_append), `src/RimMandrake/rimflow/scene_verdicts.py` (bar_refusal, exit_veto), `src/RimMandrake/Ignition/scenes/dense.py`.

### A move of a working folder to another disk leaves the old copy, and the room reading still reads the old folder

- **Form:** A setting moves a tool's working folder to another disk, nothing removes the old folder, and a reader that hard-codes the old path counts the stale copy and owes the moved one on the wrong disk.
- **Seen:** 2026-12-04, 8:05 AM PST, SteveDesktop. `testcentre_env.sh` moved the kept check trees to `~/rm-trees` on 2026-12-03. A 5.4 GB tree stayed in `~/rm/treecheck-kept` on the 79 GB run disk, its HEAD unreadable. `rm_pool_room.py` read the old folder and owed a 5.8 GB tree there. Its unit ran a copy in `~/.local/bin` that lagged the repo. MEASURED with `du`, `df` and `pool_room.json`.
- **Cost:** The pool refused new clones (17 GB free less a 6.19 GB clone, under the 12 GB floor). The room reading said SHORT for a false reason. A hand launch failed at 7:16 AM PST.
- **Act then:** The stale tree was removed (17 to 23.9 GB free). `rm_pool_room.py` reads `RM_TREECHECK_KEPT_ROOT`, and its unit runs the runner's copy (`RIMMANDRAKE_RESTORE_STEVEDESKTOP_CLONE_ROOM_POOL_REFUSES_NEW_RUNS`, test `the-kept-trees-are-read-where-publish-keeps-them`).
- **Tools:** `infrastructure/stevedesktop/testcentre_env.sh`, `publish.py kept_root`, `infrastructure/stevedesktop/rm_ssd/rm_pool_room.py`, `rm-pool-room.service`.

### A launch that fails before the host writes a record keeps this machine's attempt `launching`

- **Form:** A two-machine launch writes a pending marker on this machine. The far side fails before it writes its own record, and the near side reads that as "could not look", not as a failure. So the marker holds the item.
- **Seen:** 2026-12-04, 7:16 AM PST, Archmagi to SteveDesktop. The host's pool refused the clone (exit 1, "clone failed: POOL REFUSED: disk floor"). The attempt lookup read empty, `_launch_on_host` printed "COULD NOT LOOK: awaiting host launch receipt", and `rm-attempt-5b025fabd1cf…` stayed `launching`. MEASURED from the record in the dispatcher's `detached/` folder.
- **Cost:** The next launch on the item was refused until the Conductor killed the attempt by hand.
- **Act then:** `_launch_on_host` now writes `launch_failed` with the host's line when the host exits 1 and its lookup reads empty (`RIMMANDRAKE_RESTORE_STEVEDESKTOP_CLONE_ROOM_POOL_REFUSES_NEW_RUNS`, test `t_a_failed_host_clone_ends_launch_failed`).
- **Tools:** `src/RimMandrake/rimflow/detached_helper.py` (`_launch_on_host`), `src/RimMandrake/rimflow/run_host.py` (`lookup_attempt`, `remote_status`).

### The scratch reaper keeps a clone forever because the note of a done item names its path

- **Form:** A reaper treats any ledger line that names a path as a live claim on the path. It does not ask whether the item that wrote the line is still open, so an old note keeps a dead clone forever.
- **Seen:** 2026-12-04, 8:04 AM PST, SteveDesktop. `scratch_reap.py` logged `REFUSE clone 1.4 GB` for `scratch/BENCH/cx-rimmandrake-feed-designer-bare-1796149974` (idle since 2026-12-01) because a PROGRESS note on `RIMMANDRAKE_GROW_STEVEDESKTOP_WORK_DISK_POOL_REFUSES_NEW_CLONES` (done) named it. The clone held no unlanded work: its HEAD was on main, and its 39 intent-to-add files equalled main byte for byte. MEASURED with `git hash-object` against the runner's HEAD.
- **Cost:** 1.4 GB of the 79 GB run disk for three days, while the pool refused clones.
- **Act then:** Removed by hand in `RIMMANDRAKE_RESTORE_STEVEDESKTOP_CLONE_ROOM_POOL_REFUSES_NEW_RUNS`.
- **Tools:** `src/RimMandrake/Utils/scratch_reap.py` (the ledger-names-it refusal).

Fixed: `RIMMANDRAKE_CLEAN_ONE_LIVE_TEST_FOR_EVERY_REAPER` (a clone named only by a done item is not held; test `a-done-items-note-keeps-no-clone` of `selftest_is_live.py`)

### The run peek counts the time of earlier scenes on a scene that has not started

- **Form:** A monitor gives the time of a run to the check that it names as current. It names the check from text that lists the check as planned, so the time of other work is counted on a check that has not run.
- **Seen:** 2026-12-04, 10:18 AM PST, Archmagi. `run_peek.py show` read "sc_settings 61 min" and the tick wrote `LONG ON ONE CHECK` for the Ignition in-game acceptance run. The run first started `sc_settings` at 10:18 AM; from 9:15 AM it ran nine `dn_*` scenarios, which the peek does not list. MEASURED from the log times in `D:\ClaudeWork\scratch\ign_v1\b1` and `b2` and from the process list. Why the peek named `sc_settings` is not read yet.
- **Cost:** One false `LONG ON ONE CHECK` line and one Conductor look of about three minutes.
- **Act then:** The Conductor recorded "the test stays" on the run's item. No fix was made.
- **Tools:** `src/RimMandrake/rimflow/run_peek.py`.

### A cut self-test leaves a temp folder that rings the scratch cleaner's end alarm

- **Form:** A self-test makes a temp folder with a half-made git state and removes it only at a normal end. A cut run leaves the folder, and a cleaner that refuses unmerged git work counts the folder as a failure.
- **Seen:** 2026-12-04, 9:41 AM PST, Archmagi. `rm-scratch-reap` ended with "gscensus_gi4tmfie: pipe/a.py is unmerged" for a 192 KB fixture that `selftest_gemini_scan_census.py` (`tempfile.mkdtemp(prefix="gscensus_")`) left in the Conductor's seat tmp on 2026-12-03. MEASURED from `sanity.json` and the folder.
- **Cost:** The alarm `OPS_SCRATCH_DIRT_MEASURE_AT_END_YOGQ` reopened, with two escalations to the Conductor.
- **Act then:** The Conductor deleted the folder and closed the alarm item (afc6e5a1cbc0).
- **Tools:** `src/RimMandrake/rimflow/selftest_gemini_scan_census.py`, `src/RimMandrake/Utils/scratch_reap.py`.

Fixed: `RIMMANDRAKE_CLEAN_ONE_LIVE_TEST_FOR_EVERY_REAPER` (a seat-tmp or /tmp dir with its own owner marker is a fixture, whatever its name, and the census test marks its temp folders; test `a-dead-tests-marked-dir-is-a-fixture` of `selftest_is_live.py`)

### A line for the Conductor says "its outcome check still fails" when the check passes

- **Form:** A reporter builds its line from a template that names one cause. It does not read which gate stopped the act, so the line states a cause that is false and puts the true cause after it.
- **Seen:** 2026-12-04, 10:00 AM, 10:50 AM and 1:00 PM PST, Archmagi. `list_dispatch.py` `_need()` wrote `NEEDS CONDUCTOR ... its outcome check <cmd> still fails (<output>)` for `OPS_SCRATCH_DIRT_MEASURE_AT_END_YOGQ` and `OPS_WORKER_CLONE_POOL_RESTORE_HMOQ_PBAL`. Each check exited 0 when the Conductor ran it (`selftest_scratch_reap_preserve_enomem.py --at origin/main`: PASS; `killed_unit_clone_freed_accept.py`: HOLDS). The quoted output in each line was the check's own pass lines. The real stop in each case was the guard at `rimflow close` (a class guard owed after repeated returns). MEASURED from the log lines and the two exit codes.
- **Cost:** The window of the morning wrote "outcome check still fails" as a fact in its state note. Three Conductor looks ran a passing check before they read the true stop.
- **Act then:** The Conductor read the full line each time and closed each item on its real cause. Ticket `RIMMANDRAKE_FIX_NEEDS_CONDUCTOR_LINE_SAYS_CHECK_FAILS_WHEN_IT_PASSES`.
- **Tools:** `src/RimMandrake/rimflow/list_dispatch.py` (`_need`).

### The end of a run in a borrowed clone leaves its transcripts untracked, and the pool alarm reads the clone as stranded

- **Form:** A clean-up step skips a thing that it does not own. A second duty (landing the run's records) sits behind the same skip, so the duty is never done for that thing, and a later monitor reads the leftovers as lost work.
- **Seen:** 2026-12-04, about 12:04 PM to 1:09 PM PST, Archmagi. `detached_helper.return_clone` exits at `if not owns_clone(rec)` before `conversations_land.py --apply`. Six transcripts of the Ignition builder stayed untracked in `/home/mandrake/rm/scratch/BENCH/ignition_builder_three_steps` (given with `--clone`), and `disk.pool_breach` read 1 (stranded). MEASURED from `disk.jsonl`, the clone's `git status` and the code.
- **Cost:** The alarm `OPS_WORKER_CLONE_POOL_RESTORE_HMOQ_PBAL` rang about every 11 minutes for an hour, with one incident (work_belt-20261204153840). The morning window could not name the breach.
- **Act then:** The Conductor landed the six files (8a0b2ce5ac41) and deleted the clone. Ticket `RIMMANDRAKE_LAND_TRANSCRIPTS_OF_BORROWED_CLONE_RUNS_AT_END`, launched on SteveDesktop.
- **Tools:** `src/RimMandrake/rimflow/detached_helper.py` (`return_clone`, `owns_clone`), `src/RimMandrake/Utils/scratch_clone.py` (`scratch_stranded`).

### A stop of a run on another machine says "done" and "nothing was running" while the run lives

- **Form:** A relay passes the name it was given to the other machine and prints that machine's exit code as the outcome. The name is not the other machine's name for the run, and the other machine answers "nothing was running" with exit code 0, so "done" stands over a live run.
- **Seen:** 2026-12-09, 9:18 PM to 9:22 PM PST, Archmagi. A launch routed to SteveDesktop was cut off on Archmagi (marker `rm-attempt-a187e1439bec47b1a725b05e5495e3f7`, status `launching`, `pending_receipt` true); the run lived on SteveDesktop as unit `rm-detached-bench-rimmandrake-renew-system-signin-before-d-1796879812`. `./pipe stop <attempt id> --kill` printed `stop on SteveDesktop: done` and `nothing was running in it`; `./pipe stop <unit> --kill` printed `nothing was running in it` and never asked SteveDesktop (its stand-in row counted as "held here"). MEASURED from the two command outputs and `detached_helper.py status` (`host unit active`).
- **Cost:** The Conductor believed the run dead for four minutes, and the next launch refused on `ONE LIVE RUN PER ITEM`. The Conductor ended the unit by hand with `systemctl --user stop` over ssh.
- **Act then:** Fixed in `control.remote_stop` (the host's unit is read from the attempt by `run_host.lookup_attempt`; four answers said apart: stopped, WAS NOT RUNNING, COULD NOT LOOK, NOT DONE) and `control._unit_held_here` (a detached unit with no record here and nothing killed here is also asked of the hosts). Live proof 2026-12-09 10:52 PM PST: a `sleep` unit on Archmagi was stopped from SteveDesktop by unit name and read `inactive` after. Item `RIMMANDRAKE_FIX_REMOTE_STOP_SAYS_NOTHING_RAN_AND_HALF_CLONE_BLOCKS_RELAUNCH`.
- **Tools:** `src/RimMandrake/rimflow/control.py` (`remote_stop`, `cmd_stop`), `src/RimMandrake/rimflow/run_host.py` (`lookup_attempt`), test `selftest_run_host.py`.

### A cut-off launch leaves a half-made clone that the next launch copies to another disk, so no retry can finish

- **Form:** A move helper falls back to a copy when a rename crosses a filesystem, silently, and the copy is slower than the retry window of the caller that was cut off.
- **Seen:** 2026-12-09, 9:22 PM to 9:27 PM PST, Archmagi. A launch with `--host archmagi` was cut off twice by `timeout` while `take_clone` made `/home/mandrake/rm/runs/clones/<ITEM>.det`. Each retry ran `move_half_made_aside`, whose `shutil.move` to `/mnt/d/ClaudeWork/retired-trees` raised `Errno 18` on `os.rename` and fell to a file-by-file `copytree`; the copy outlasted each 110 s retry and the launch printed nothing. MEASURED from the Conductor's two cut-off launches; reproduced by `selftest_take_clone_half_made.py` (32 copy calls on the base).
- **Cost:** A launch that could not start again after one interruption, for five minutes, with no line that said why. The Conductor deleted the clone by hand.
- **Act then:** `move_half_made_aside` now renames only: a clone holding work goes to `<pool>/retired-trees` when the agent storage retired-trees folder is on another filesystem (the work stays whole, nothing is deleted), and `take_clone` prints one line on stderr before each slow step (`detached_helper.say`).
- **Tools:** `src/RimMandrake/rimflow/detached_helper.py` (`move_half_made_aside`, `take_clone`), test `selftest_take_clone_half_made.py`.

## Reading of 2026-12-09: which forms repeat (Conductor)

Counted from the `**Form:**` lines above (about 45 entries). Six classes recur; each is a clean-up of the class, not of a case.

1. **A monitor or alarm rings from a stale, partial or false reading** (about 10 entries: one read error rings an outage, a lost git ref race fails a timer, an alarm recites an old refusal, the ticket lane rings for a done ticket, a wake line calls landed commits unlanded, a line states a false cause, the peek counts another scene's time, an end alarm counts a cut self-test's temp folder). Clean-up: one shared reading helper that retries once, separates "could not look" from "failed" (`distinguish-nothing-from-zero`), and rebuilds its reason from the live state, never from the oldest refusal.
2. **A reaper or cleaner decides from the wrong signal** (age from rewritten stamps, a done item's note keeps a clone, an old folder after a disk move, an own-duty skipped behind a not-mine skip). Clean-up: one shared "is this thing live?" test (owner item open, process alive, last real work), used by every reaper. Built: `src/RimMandrake/rimflow/is_live.py` (page `design/specs/2026-12-11-one-live-test/boundary.md`), item `RIMMANDRAKE_CLEAN_ONE_LIVE_TEST_FOR_EVERY_REAPER`.
3. **A ledger or note write leaves the writer's clone dirty or loses a run's identity** (about 5 entries). Clean-up: one write path that lands and commits the line together, and run identity read only over the files the run reads.
4. **A reader or guard is exact about form where meaning is enough** (an answer parser, the brief prose gate twice, a wildcard read by text, a pid-only stop verb twice). Clean-up: parse by meaning with a fallback, and exempt quoted owner words in prose gates.
5. **A tool does more than it was asked** (`--help` writes a tracked file, a look-up backfills 11,714 events, a tool writes into the read-only mirror, a keep-forever switch with no end). Clean-up: every tool gets an argument parser, a dry-run default for bulk writes, and a reason and end date on every keep-forever.
6. **A scheduler or launcher learns a host is down only by failing on it** (a fixer sent to the broken machine, one cause rings per ticket, full-host found by failed launch, a pending marker holds an item). Clean-up: a host-down state read before placement, one alarm per cause.

Proposal for him: one clean-up item per class, in the order 1, 2, 3 (most entries and most Conductor hand acts), each built with its red test first. Not filed yet: his word decides whether to file them.
