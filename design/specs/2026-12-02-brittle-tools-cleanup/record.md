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
