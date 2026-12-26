# Gemini and Claude work on Archmagi (`agy` lane)

Code: `src/RimMandrake/rimflow/gemini_lane.py`; Gemini first in the ticket lane: `src/RimMandrake/rimflow/codex_lane.py`
(`gemini_room`, `gemini_fit`, `after_gemini`, `offer_gemini`, `plan`), `src/RimMandrake/Utils/account_plan.py` (the `agy`
meter account), `src/RimMandrake/rimflow/list_dispatch.py` (the Opus pick after Gemini's tries) and the control store's
switch `ticket_lane.codex_lane.gemini_first` (`src/RimMandrake/rimflow/control_settings.py`, step `gemini-first`).

## Accepts

The Workshop's Archmagi `agy` lane runs fresh reads and whole jobs. The hand door can give
it an entire explicitly selected item and its check. Every run supplies a `gemini-` or
`claude-` model ID listed by `agy models` to `agy` (never an orchestrator or unknown name).
`gemini-` models book to the `agy` (gemini) pool; `claude-` models book to the
`agy claude+gpt` pool. Both Archmagi and Work Desktop logins draw from the same Antigravity
account. A whole job with an `agy` `claude-` model on Archmagi may take `bridge` work;
non-Claude models and other hosts take `offline` work only. When Augur's Antigravity snapshot
is absent, the owner's budget assumption is one Claude Max account.

### Gemini first (the owner's order of 2026-12-05; item RIMMANDRAKE_MAKE_THE_TICKET_LANE_SEND_EASIER_CODE_TICKETS_AND)

Each ticket-lane tick on Archmagi reads one Gemini room (`codex_lane.gemini_room`): the switch, Gemini's leave line, the
sign-in, a quota refusal, a closed 5-hour window, the machine's load line and the run records. Then:

- Every ticket that the lane gives Codex goes to Gemini before Codex, graphics excepted (the owner's order of
  2026-12-05, about 9:42 PM PST: "Shift our codex work to Gemini work, except for graphics of course. Gemini has lots
  of space left."; item RIMMANDRAKE_ROUTE_CODEX_LANE_WORK_TO_GEMINI_GRAPHICS_STAY). Such a ticket has no provider order
  and is one that the lane takes today (`eligible`: offline work, not parked, its check fails now), of two kinds:
  - a build whose check runs a selftest or an acceptance script: a whole Gemini job with the default Gemini model;
  - a blind review of new machinery whose title names its files: a whole Gemini job (`gemini-review`) whose brief is
    the review brief (`new_machinery_review.brief_text`) and `GEMINI_REVIEW_BRIEF`. Gemini marks each file clean, or
    fixes test first and flags it; it starts no Claude. Its check is the review's own (`new_machinery_review.py
    holds`). After `GEMINI_TRIES` failed review tries, the review takes its route of before: Codex reads it through
    `gpt_consult.py` and one Sonnet judge lands the read. No Opus run and no note.
- Graphics keep their route (`codex_lane.graphics`): a picture product, the art group of the ticket's home, an art home
  (`game:art-*`), or an art-pipeline path or word in its check or title (`GRAPHICS_RX`).
- What a run asks of Codex by name keeps Codex: a `gpt_consult.py` consult (a run's own question, the code review
  calibration, the art judges), a ticket ordered to Codex, and the check-first route of such a ticket.
- A fresh read goes to Gemini as before, and now also needs Gemini's leave line and a Gemini slot.
- When Gemini cannot take the ticket, it takes today's route at once (Codex, else the Claude lane). Nothing waits for
  Gemini. The row of that route says why Gemini could not take it.
- Opus keeps every other ticket: any other check, a mod's work, live work, a provider order, a judge, and every blind
  boundary as the rules place them.
- A Gemini result lands only when the ticket's own check holds on the published result (`gemini_lane.run`). After
  `GEMINI_TRIES` (2) tries whose check read fails (a check that could not look spends no try), the lane writes one note on the ticket naming each job folder
  (its `answer.md` and `result.json`). The Claude lane then gives the ticket an Opus run, never the Sonnet run that
  its test check would pick (`after_gemini`).

### Claude for mod builds (the owner's answer of 2026-12-05; item RIMMANDRAKE_ROUTE_LIST_TICKETS_TO_GEMINI_CLAUDE_KEEPS_MOD_BUILDS)

The owner's answer of 2026-12-05, about 10:30 PM PST, to the Conductor's four options for the Claude account until
its reset: "First three items, NOT \"let it stop Sunday\"". Two of the three are this rule: Claude for mod builds only,
and list tickets with no test go to Gemini too. The switch is the control store's row
`ticket_lane.claude_for_mod_builds_only` (step `claude-for-mod-builds`; its first row ships on;
`./pipe set ticket_lane.claude_for_mod_builds_only false --why "..."` turns it off). Code: `codex_lane.MOD_BUILDS_ONLY`,
`mod_builds_only_on`, `claude_keeps`, `gemini_list_fit`, `list_brief`, `plan(lean=...)`; `list_dispatch.lean_hold`
and the gate in `_decide`.

While the switch is on, the ticket lane starts a Claude run on a list ticket only when `claude_keeps` names why:

- the readiness list of an advancing mod marks it BLOCKS (the tick's `blocks` fact; a ticket that is only on the mod's
  path by heading, parent or cause is not this case);
- an operations alarm (`OPS_*`, `work_bundle.URGENT_OPS_RX`) or a broken live promise (`live_broken`);
- live work: it needs more than offline work, or a judge or a live check takes a live game this tick;
- graphics (`codex_lane.graphics`);
- Gemini's `GEMINI_TRIES` tries left it open (`after_gemini`, with the note that names each job folder);
- a provider order.

Every other list ticket goes to Gemini first, or waits:

- A ticket that the lane gives Codex keeps Gemini first and then Codex (above). Codex is no Claude run.
- Any other offline list ticket (a check that is no test, a check that cannot look, or no check), not parked, held, off,
  claimed, its filer's own, routed or a lane cause, goes to Gemini as a whole job (`gemini_list_fit`). Its brief
  (`list_brief`) tells Gemini to read it against today's code; to close it with the evidence when its outcome already
  holds; to drop it with the reason when it is stale; else to write a check that is red now, attach it, do the work,
  see it green, publish and close. The brief carries the two tests of CLAUDE.md, Touching code has a cost, and the
  fresh-reader line: a fix of code is read by a run that did not make it.
- A Gemini list try that leaves the ticket open counts one try, also when there was no check to read. After
  `GEMINI_TRIES`, Claude keeps it (an Opus run).
- When Gemini has no room (its leave line, the sign-in, a quota refusal, a closed 5-hour window, the load line, its
  slots, or the Gemini-first switch off), the ticket waits. Its row is `gemini_waits`: "Claude for mod builds: waits
  for Gemini room (<why>)". A run that Gemini does not take (a judge of a routed part, a lane-cause diagnosis, a kind
  bundle, a close-fix run) waits too, and its row names the run. Each row names the two ways out: `rimflow provider
  <id> --to claude`, or the switch off.
- A ticket whose wait has lasted `LEAN_TELL_S` (a day) goes on the Conductor's list once for that wait.
- Old tickets by home start no Opus Work bundle (the `-onboard` row reads `gemini_waits`).
- The Conductor's run-now (`list_dispatch.py tick --only`) is his act and is not held. The mod pipeline (builders,
  judges, fixers, the Designer) is not this lane and is not touched.

A switch that cannot be read is off (today's routes), with its cause in the lane state (`claude_for_mod_builds`), as
the Gemini-first switch is.

Pacing reuses Codex's door. Gemini's pool is the meter account `agy` of the account plan (`./acct account add agy`).
Its reading is Augur's Antigravity row of the Gemini pool. Its leave line is a step of the plan, normally a line
schedule that ramps down over Gemini's week (`./acct line agy --schedule "..."`), so that the pool lasts to its
reset. `./acct can-use agy` is the answer (`gemini_lane.advice`), and `codex_lane.share` reads it as it reads Codex's
answer. With no plan step, no reading or an unread plan, the answer is COULD NOT LOOK and the lane sends no new Gemini
job.

The switch `ticket_lane.codex_lane.gemini_first` (`./pipe set ticket_lane.codex_lane.gemini_first false --why "..."`)
turns the rule off. Off means today's routes, with fresh reads offered to Gemini without its leave line. A switch that
cannot be read (no row yet: `control_settings.py migrate gemini-first` writes the first row) is also off. Its cause
is in the lane state (`codex_lane.gemini_first`). This is the fail-closed direction: no new Gemini start.

Offline simulation: yes. The tests drive the real `list_dispatch.tick` and the real `codex_lane` and `account_plan`
functions. Fakes stand in for Gemini's leave line, the switch, the sign-in, the Antigravity pools, the launchers and
the ledger note. The replay of today's real queue is the lane's own dry tick on Archmagi (`list_dispatch.py tick`
without `--apply`: `would_gemini` rows). `work_router.py replay` replays the provider orders of December 1 only, and so it
cannot decide this rule.

## LIMITS

- `LEAN_TELL_S` (1 day, in `list_dispatch.py`): not a limit that ends work. The order: "A ticket that waits this way
  for more than a day is listed for the Conductor, once."

- `GEMINI_MAX_LIVE` (4, in `codex_lane.py`; a `codex_lane.gemini_max_live` key in `list_dispatch.json` would override it, and none is set): the Gemini units at once on Archmagi.
  Danger: memory failure (Archmagi, 27.4 GiB, returned ENOMEM on 2026-11-29 at load 37 to 50). Evidence:
  - The 6 to 12.5 GB "memory peak" of the `rm-gemini-*` journal lines (2026-12-02 to 2026-12-05) is the cgroup's
    high-water mark, page cache included. MemAvailable counts clean page cache as free.
  - A live Gemini unit (`rm-gemini-outside-reviewer-1796534203`), sampled each second for 221 s on 2026-12-05 about
    9:48 PM PST across its `./publish`, held at most 0.70 GiB anon and 0.34 GiB kernel memory while its file cache
    reached 6.99 GiB. Its journal line read "9.2G memory peak". Its largest processes: a test child 369 MiB, agy 200
    MiB, git 154 MiB. A pool clone is 75 to 93 % page cache (`infrastructure/state/facts/clone_memory_peak.md`).
  - No cheap change was left: the clone is already slim (`make_clone --slim`), and the door paces every `./publish`
    check by MemAvailable (`treecheck_slots.load_cap`).
  - `GEMINI_JOB_GIB` (2) is the measured 1.04 GiB rounded up for the unsampled part of a run. `GEMINI_LOW_AVAILABLE_GIB`
    (16.3) is the lowest MemAvailable measured under load (2026-12-02 5:48 PM PST, about 12 publishes). 16.3 - 4 x 2 =
    8.3 GiB stays over the 4 GiB reserve (`treecheck_slots.MEM_RESERVE_GIB`).
  Ends no work: a ticket over the limit takes today's route. The Work Desktop's outside reviewer, when it runs on
  Archmagi (`rm-gemini-outside-reviewer-*`), holds no slot of this limit.
- `GEMINI_DESKTOP_MAX_LIVE` (4, in `codex_lane.py`; key `codex_lane.gemini_desktop_max_live`): the lane's Gemini jobs at
  once on the Work Desktop. It equals the worker's own slots (`gemini_worker.DEFAULT_SLOTS`), so a job is never queued
  behind a full worker. Ends no work: a ticket over it waits for a slot on either machine. A Work Desktop job holds
  none of Archmagi's `GEMINI_MAX_LIVE`.
- `ticket_lane.gemini_guardian_max_live` (control store, step `steering-gemini-guardian`): the lane's Gemini jobs at once
  on Guardian. Danger: memory failure, as on Archmagi. Evidence: Guardian has 27 GiB of memory, as Archmagi has, so it
  starts at Archmagi's measured cap. Ends no work: a ticket over it goes to another machine or waits.
- `DESKTOP_NO_PASS_ALARM_S` (88,410 s = 10 × 8,841 s, in `codex_lane.py`): maximum time a Work Desktop
  job with no receipt on `origin/main` waits without a worker pass later than the send before ringing `unknown_run`.
  Danger: waiting forever for a pass later than the send hides a dead worker, while ringing before any pass after the
  send wakes the Conductor prematurely (2026-12-08: alarm rang 8 min after send while last pass was 11:59 AM before the
  12:13 PM send). Evidence: `git log` of `infrastructure/agents/gemini_worker/{STATUS.md,whole_job_room.json}` measured
  2026-12-09; longest gap between consecutive active passes was 8,841 s (147.3 min, 2026-12-07 23:35:45 PST to
  2026-12-08 02:03:06 PST while a whole job ran). Ends no work: only paces the `unknown_run` alarm.
- `GEMINI_TRIES` (2): the owner's order ("a Gemini run that fails its check twice hands the ticket to Opus"). Ends no
  work: the ticket goes to an Opus run.
- The machine load line (`ticket_lane.machine_load_per_core`) still holds every Gemini start. In those units, a
  Gemini job used 0.2 to 1.0 of a core over its run (CPU time over wall time), and its memory peak is the larger cost.
  The model runs off the machine, but the clone and the checks run on it. This change does not move the line.

## Failures outside the boundary

When Augur's live Antigravity quota snapshot (`fleet.antigravity`) is absent or stale, quota
and reset stay unmeasured. A provider refusal is a receipt (booked to that model's pool so a
`claude+gpt` refusal does not block the `gemini` pool). A missing signature, failed check, or
unavailable Git publication remains unverified. Offline simulation uses a fake model runner
and the same outcome-check interface as the live lane.

A failed or timed-out `desktop_send` publication can leave the three request files in the local job folder.
Retrying the same attempt then stops at exclusive file creation. Inspect origin/main and the local publication
state before retrying; a timeout can occur after origin accepted the request.

A Gemini week that resets early or late leaves a weekday line schedule out of step with the pool's week until the
Conductor types the schedule again (`./acct status` prints each point that is outside the week).

## PROMISES

- **a gemini run requires a gemini model.** A missing model, an unknown name (including a bare `claude-opus`), or an orchestrator starts no process.
- **a fresh read returns one verified record.** One Gemini call receives the reader brief. The lane records success only after the item's check reads holds in the published result.
- **one gemini account has unmeasured allowance.** Both known logins describe a single account. A quota refusal yields a failed receipt with the provider's evidence.
- **agy_claude_model_is_admitted_and_booked_to_its_own_pool.** The three doors (`gemini_lane.usable_model`, `run_gemini_job.py` `model.txt`, and `work_router.py send --model`) accept a `claude-` model listed by `agy models` and still refuse orchestrator and unknown names. A `claude-` run books to the `agy claude+gpt` pool rather than the `agy` gemini pool in the lane record and router room readings; a whole job with a `claude-` model on Archmagi may take bridge work; and `work_router.py send --help` states these rules.
- **an easy ticket goes to gemini first while its line has room.** With the switch on, Gemini's leave line reading yes and a free slot, an easy ticket (a selftest or acceptance check, no order) is sent to Gemini before Codex as a whole job whose packet names the provider `gemini` and the default Gemini model.
- **an easy ticket takes todays route when gemini has no room.** Gemini at or under its leave line, a line that cannot be read, no sign-in, a closed 5-hour window or full Gemini slots send the easy ticket to Codex in the same tick; its row says why Gemini could not take it. Over the machine's load line neither provider sends it.
- **a hard ticket never goes to gemini.** A check that is no test, a mod's work and live work never reach Gemini first.
- **a machinery review goes to gemini first.** A blind review of new machinery whose title names its files goes to Gemini as a whole job of kind `gemini-review`, with the default Gemini model, whose brief names the files and tells Gemini to mark clean or to fix and flag, starting no Claude; when Gemini has no room the review goes to Codex in the same tick and its row says why; a review whose title names no file keeps Codex's route.
- **failed gemini reviews go to codex not opus.** After one failed Gemini review try Gemini reads it again; after `GEMINI_TRIES`, Codex's review route takes it, with no Opus run and no note.
- **graphics keep their route.** A ticket of the art group, an art home, an art-pipeline path in its check, a picture word in its title or a picture product never goes to Gemini first; it takes Codex's route as before.
- **the gemini cap is set from the measurement.** The cap is 4 in the code, and no settings key overrides it, and the lowest measured MemAvailable less the cap's jobs at their measured budget stays over the machine's memory reserve.
- **an ordered ticket keeps its order.** A ticket ordered to Codex goes to Codex; a ticket ordered to Claude or Gemini is not sent by Gemini first.
- **gemini work goes to the work desktop when archmagi has no room.** A Gemini-first ticket, a list ticket under Claude for mod builds, or an order to Gemini with no check goes to Archmagi while Archmagi has its sign-in, is under its load line and has a free one of its own Gemini slots. Otherwise it goes to the Work Desktop as a whole job (`gemini_lane.desktop_send`), while the worker's published whole-job room reads ready and under its load line and the lane's Work Desktop jobs are fewer than `GEMINI_DESKTOP_MAX_LIVE`. A Work Desktop job holds a slot of the Work Desktop, never one of Archmagi. The account's refusal (its leave line, a quota refusal, a closed window, unread run records) holds both machines. With neither machine free the ticket waits, and its row names each machine's reason. (Item RIMMANDRAKE_FIND_WHY_ROUTER_SENDS_WORK_DESKTOP_NOTHING: on 2026-12-07 at 1:05 AM PST, 19 tickets waited on Archmagi's load line while the Work Desktop advertised room.)
- **gemini work goes to guardian up to its own slots.** agy is on Guardian from 2026-12-23. The router's plan (`work_router.machines_of`, `whole_jobs.read_room`) gives Gemini work to Archmagi first, then to Guardian while Guardian has its sign-in, is under its load line and has fewer `sent` Gemini jobs than `ticket_lane.gemini_guardian_max_live` (`codex_lane.gemini_guardian_held`), then to the Work Desktop. `list_dispatch.gemini_slots_full` counts a tick's own sends to Guardian. The account is one: both machines draw on the pool `agy`, and `./acct status` has one line for it. The lane's own pick with `router.binds` off (`codex_lane.gemini_place`) does not name Guardian. Tests: `selftest_work_router.py::t_gemini_overflow_goes_to_guardian_up_to_its_own_slots`, `selftest_steering_retries.py::test_gemini_guardian_slots_read_store`.
- **the work desktop takes no mod or live work.** The Work Desktop is sent no ticket that needs more than offline work, no Stage 3 build (`RIMMANDRAKE_AUTOBUILD_*`), no ticket whose mod reading names a mod, names a mod's files or could not be made, and no ticket with a game home. Its worker has no game; two such jobs came back "asks for a live game" on 2026-12-06.
- **one gemini ticket runs on one machine.** The lane starts no run on a ticket that the Work Desktop worker has an open take on (`infrastructure/state/gemini_worker/claims.jsonl`, a take with no end; a whole job's key names its item). Its row reads `gemini_waits` and names the worker. The lane publishes nothing new: the worker reads the lane's Archmagi jobs through `work_desktop_door.sh gemini-holds` (`codex_lane.gemini_holds_doc`) and takes none of them. (2026-12-07: RIMMANDRAKE_ROUTE_WEEKLY_REMAINDER_REDS_TO_BUILD_COP was sent here at 00:57 PST and taken on the Work Desktop at 01:16.)
- **a busy worker keeps its room fresh by its claims.** `gemini_lane.desktop_room` reads the worker's whole-job room as fresh while its own time, or the time of the newest record in the worker's `claims.jsonl`, is within `NOTICE_FRESH_S`. A room that says the worker cannot take a whole job stays refused. With neither time in the window the room is stale, as before. A free slot advertises the room once and its thread then ends, so in a long pass the file ages while the worker keeps claiming. On 2026-12-07 the tick read the room as stale at 02:17 PST, while the worker had claimed at 01:59 and 02:14.
- **an ordered gemini ticket with no check goes as a whole job.** A ticket ordered to Gemini, offline, with no outcome check, not a Stage 3 build, unclaimed and not parked, goes to Gemini as a whole job with the check-first brief (the brief of Claude for mod builds). The Work Desktop worker's marked-ticket pass hands such a ticket back ("no outcome check on marked ticket"; 24 such hand-backs to 2026-12-07). An order to Gemini with a check is left to that pass, so no ticket runs twice, except while the Work Desktop takes no whole job (see the next promise).
- **an ordered gemini ticket with a check goes to archmagi while the work desktop cannot take it.** A ticket ordered to Gemini, offline, with an outcome check that fails now, not a Stage 3 build, unclaimed, not parked and with no open take of the Work Desktop worker, goes to Archmagi's own Gemini as a whole job (kind `gemini`, no check-first brief) while the Work Desktop's whole-job reading refuses (stale, marked down, or the account's refusal) and Archmagi has its sign-in, load room and a free Gemini slot; with no Archmagi room its row reads `gemini_waits` and names both reasons. While the Work Desktop reads ready, the lane still leaves the ticket to the worker's marked-ticket pass. (2026-12-07 9:30 PM PST: five such tickets waited for hours while Archmagi held 0 of 4 Gemini slots and the Work Desktop reading was stale.)
- **a landed or unreceipted work desktop job holds no archmagi slot.** `codex_lane.gemini_slots_held` counts a `sent` Gemini record against Archmagi only when it has no host. A Work Desktop job whose worker landed it (its whole job's attempt, or its ticket after the send, ended `landed` in `claims.jsonl` with no later take) holds no Work Desktop slot either; a job with no receipt yet still holds one there, as it may be running. `work_router.machines_of` uses the same count.
- **a work desktop job with no receipt whose ticket closed leaves the lane.** When origin/main was read and holds no receipt for a Work Desktop attempt (`gemini_lane.desktop_read` returns `no_receipt`), and the attempt's ticket is done, dropped or superseded in the ledger, `codex_lane.retire_closed_unpicked` takes the record out of the lane with a `withdrawn` row, clears its `unknown_run` alarm and returns its owned files. A job whose receipt could not be read (a failed fetch), a job with a receipt, and a job whose ticket is open keep their records. (2026-12-08 06:25Z, incident refusals-20261208062743: RIMMANDRAKE_LIST_PIPELINE_PARAMETERS_BY_HOW_WELL_KNOWN landed through the worker's ticket pass and RIMMANDRAKE_STUDY_WARP_AGENTIC_SOFTWARE_FACTORY_AGAINST_OURS was dropped, yet each stayed `unknown` with an open alarm, and `codex_lane.withdraw` refuses an `unknown` record.)
- **a work desktop job with no receipt waits for a worker pass before ringing unknown run.** When origin/main was read and holds no receipt for a Work Desktop attempt (`gemini_lane.desktop_read` returns `no_receipt` and `worker_last_pass` from `STATUS.md` and the newest `gemini-worker: advertise` commit), `codex_lane.reconcile_routed` keeps the job `sent` with its claim held and raises no `unknown_run` alarm while no worker pass later than the send has gone by and less than `DESKTOP_NO_PASS_ALARM_S` (10 × 8,841 s) has elapsed since the send. Once a worker pass later than the send goes by with no receipt, or `DESKTOP_NO_PASS_ALARM_S` elapses, or `origin/main` could not be fetched (`no_receipt` absent), `reconcile_routed` marks the job `unknown` and raises the `unknown_run` alarm. (2026-12-08: RIMMANDRAKE_RECORD_ROUTER_REASON_IN_JOURNAL_NOT_PROGRAM_LAUNCH reached origin/main at 12:13 PM PST and `unknown_run` rang at 12:21 PM PST, 8 min later, while the worker's last pass was 11:59 AM and its newest advertise commit was 12:00 PM.)
- **the switch off restores todays routes.** The switch off, or a switch that cannot be read, gives today's routes: the easy ticket to Codex and a fresh read to Gemini without the leave line; the switch is the control store's row.
- **fresh reads take gemini line and slots.** With the switch on, a fresh read goes to Gemini only while Gemini's leave line reads yes and a Gemini slot is free; otherwise the Claude lane keeps it.
- **two failed gemini tries hand the ticket to opus.** A Gemini try whose check does not hold on the published result is counted; after one, Gemini tries again; after two, the lane writes one note naming the job folders, and the Claude lane launches Opus for the ticket. A try whose check holds counts nothing.
- **claude for mod builds sends a list ticket to gemini first with the check first brief.** With the switch on and Gemini room, a list ticket whose check is no test, or that has no check, goes to Gemini as a whole job whose brief reads the ticket against today's code, closes or drops it, or writes its check first, and carries the two tests and the fresh-reader line; with the switch off the same tickets take Claude runs.
- **claude for mod builds holds a list ticket that gemini cannot take now.** At Gemini's leave line, with the Gemini-first switch off, or with its slots full, such a ticket starts no Claude run: its row reads `gemini_waits` and says why; a run that Gemini does not take waits and says which; a ticket that the lane gives Codex still goes to Codex; old tickets start no Work bundle.
- **claude for mod builds keeps blocks alarms live graphics failed and ordered tickets.** A BLOCKS ticket of an advancing mod, an operations alarm, a broken live promise, live work, a judge that takes a live game, graphics, a ticket that Gemini failed twice and a provider order still start a Claude run; the same ticket without its case waits; a mod's work stays the mod pipeline's.
- **claude for mod builds tells the conductor once after a day of waiting.** A ticket whose `gemini_waits` decision has lasted a day is listed for the Conductor once for that wait; a shorter wait is not listed.
- **claude for mod builds counts a gemini try that leaves the ticket open.** A Gemini list try with no check to read counts one try; the second hands the ticket to an Opus run with the note of each job.
- **claude for mod builds is on by default and off restores todays routes.** The switch's first row ships on and list_dispatch.json does not override it; off, or a switch that cannot be read, gives today's Claude routes; the Conductor's run-now is not held.
- **gemini pacing is the account plans leave line.** `./acct account add agy` adds Gemini's pool as a meter account, and `can_use` answers for it from its reading against its step's line: a line schedule that ramps over the week refuses a pool spent faster than the week and allows the rest near the reset; no reading is COULD NOT LOOK.
- **a gemini command that reads its input ends at once.** `agy` gives each command of a run a terminal as its input. An empty input of `agy` itself does not change this. `agy` starts the command with `bash -c` on Archmagi and on Guardian, also when `SHELL` names `zsh`. `agy` starts it with `zsh -c` on the Work Desktop. (Measured 2026-12-25, `agy` 1.6.4.) Every door that starts `agy` hands it `agy_transport.command_env`. A door over ssh hands it `agy_transport.remote_command_env`. The start files in `src/RimMandrake/rimflow/no_command_input/` make a terminal input empty. A command given a pipe, a here-document or a file keeps that input. Danger: a command waits for good. (2026-12-25: `cat` with no file name waited 3 h 31 min in run `rm-gemini-job-bbb9e24812c24a7cbec2ff3a3c0adc1b`.) Enforced by: `src/RimMandrake/rimflow/selftest_agy_command_input.py`.
