# BOUNDARY: the Workshop Pipeline's Waiting, Ready and Work stages (list_dispatch.py), Design Version 0.1.0


The program names keep the old word "list" (`list_dispatch`, `list_pipeline`, `list_home`, `list_effect`, the key `list_dispatch`); the pipeline's name is the Workshop Pipeline.
Code: `src/RimMandrake/rimflow/list_dispatch.py` (all of it), `src/RimMandrake/rimflow/list_dispatch.json`,
`src/RimMandrake/rimflow/mod_work.py` (all of it) and its callers `list_pipeline.facts`/`stage_of`, `list_home.offer`
and `maturation_nonmod.section`,
`maturation_dispatch.occupancy` (the lane's runs only), `ops_watch.list_gate_blind` and its target in
`src/RimMandrake/Utils/ops_watch_rules.json`,
`src/RimMandrake/Utils/systemd/rm-list-dispatch.{service,timer}`, the `list_dispatch` family in
`src/RimMandrake/rimflow/control.py`, `detached_helper.py launch --next-act-owner` and the one line in
`left_open_continue.plan` that reads it, and the lane's dead-run chore (`reap_dead_lane_runs`, with
`maturation_dispatch.reap_dead`, `reap_run` and `detached_helper.unit_reading`).
Item: `RIMMANDRAKE_BUILD_LIST_LANE_ON_RED_DISPATCH_GOALS_FIRST`, step 2 of
`design/specs/2026-11-22-coordination-every-agent-must-use/plan.md`. Why: on 2026-11-23 about 918 open list items
waited for the Conductor's hand, because no program launched them. Each promise has a test of its name in
`src/RimMandrake/rimflow/selftest_list_dispatch.py` or `src/RimMandrake/rimflow/selftest_art_passes_game_pause.py`. The plan's acceptance script
(`src/RimMandrake/rimflow/acceptance/step2_list_lane_accept.py`) checks `decide` over fake facts.

## Art work

Set the ticket's ledger home group to exactly `art` with `rimflow home`.
The existing home event can carry this mark and preserve the ticket's home, such as
`game:ship`. The router reads the recorded group through `list_home.is_art_work`.
Titles, filenames, and inherited homes cannot supply this mark.

Mark work limited to drawing, preparing, judging, or installing pictures for an
existing design. When the same ticket also changes gameplay, file the drawing and
its art install as a separate art ticket, and put the mechanics or new design on an
unmarked game ticket. Follow standing rulings §Art runs on its own schedule for
the scope of an art install.
Read the install destination from the ticket's explicit mod home or repo paths.

The mark sends art to the Workshop ticket queue. Workshop rows, bundle intake,
and hand sends admit art during the game work pause and a mod owner hold.
A mod's `pipe off` still applies to its art tickets. Non-art work still reads
the owner hold. `selftest_art_passes_game_pause.py` checks these cases.

## ACCEPTS (the only inputs this is built for)

- **an-open-list-item-with-an-outcome-check.** A ledger item that is not done, dropped or superseded and that carries an
  outcome check (`Item.effect`, step 1). The check is run by `list_effect.run` in the clone that the tick runs from.
- **an-open-list-item-whose-verify-names-an-acceptance-script.** An item with no check whose `## verify` or
  `## criteria` section names `python3 <repo path>_accept.py`, and that file exists. The tick attaches
  `cmd:python3 <path>` as its check through `rimflow effect` (the step-1 gate: it must be seen failing). It launches
  nothing on that tick.
- **the-detached-run-records.** `detached_helper.all_records()` and `live_status`: a unit is live while it is
  `launching` or `running`. The lane asks `all_records` to report unreadable records during that same scan.
- **the-gates.** The pipeline's pause (`pipeline_pause.blocks`), the control store (`control.blocked` with family
  `list_dispatch`, the item and the item's mod), the owner's mod holds (`mod_owner_hold`), the switching plan's drain (`detached_helper.drain_refusal`),
  the Dispatcher's account pick (`maturation_dispatch.account_gate`), the clone pool's admission (`scratch_clone.pool_admit`).

## DOES NOT SURVIVE (not promised)

- **an-item-whose-mod-is-not-named-in-its-id-or-title.** The mod of a list item is read from its id and title words.
  An item about a held mod that names no mod is launched. `detached_helper.launch` refuses it only if its brief sets
  `RM_CONTROL_MOD`.
- **a-mod-ticket-that-names-no-home-and-no-mod-path.** `mod_work.of` reads the ticket's home, then the repo paths in its
  title, check and prose. A ticket about one mod that has no home and names the mod only by a word stays in the List
  Pipeline. A ticket with an explicit non-mod home (`pipeline:`, `game:`, `machine:`) stays, whatever its paths say.
- **an-old-unreadable-record-of-a-live-run.** An unreadable record last written before the lag is not a recent launch,
  and its item and liveness are not read: if it is in fact a live run, its item can read as having no run. A record is
  written whole (`write_record` replaces the file), so no such record is known; such a record is listed in
  the tick's `unread_old` fact.
- **a-check-that-passes-for-the-wrong-reason.** Step 1's page says it. The lane trusts the check.
- **two-ticks-at-once.** The tick holds a file lock; a second tick on another clone with another state directory is not
  seen.

## PROMISES (each one is owed a test of the same name)

- **the-claude-pause-holds-starts-on-both-hosts.** With `claude_pause.on` in `list_dispatch.json`, the ticket lane plans
  no Claude Work, Shape, judge, bundle or onboarding starts on Archmagi or SteveDesktop. Existing runs keep their
  place and the lane can still close passing checks and adopt outcome checks. Codex and Gemini sends go through their
  usual gates. A built result that needs a Sonnet lander waits. With the pause off or absent, Claude starts use their
  usual gates. `status` and `pause claude status` show the current setting, including its reason and end while on.

- **decide-is-pure-and-says-why-on-every-row.** `decide(cfg, st, facts, now, account)` reads only its inputs (and two
  files: a host's work switch, `host_work_switch.json` through `switch_refuses`, and the shipped `list_dispatch.json`
  for a key a partial cfg leaves out), writes only `st`, and returns one row per item with a non-empty `why`. A ledger that could not be read (`facts["items"]` is
  None) is one `blind` row and no launch.
- **each-row-says-since-when-it-took-its-decision.** Each row of `reading.json` carries `since`: the time of the first
  full applied tick that gave the item its decision; a changed decision starts it again (state `kind_since`). A
  `mod_work` row also names `mod` and the ticket's own `wait_until`. `conductor_stops.py` reads a stop's age from it
  (RIMMANDRAKE_BUILD_STUCK_STOP_REPAIRS_HE_RULED_SIX).
- **a-mod-ticket-is-not-the-list-pipelines.** A ticket whose home is `mod:<folder>`, or that has no home (or `unplaced`)
  and whose every repo path (title, check, prose) lies inside one mod's folder (`src/<Tier>/<Mod>/` or
  `design/concepts/<Mod>/`), is one mod's work (`mod_work.of`, the one rule). The tick runs no check on it, adopts,
  closes and launches nothing (decision `mod_work`); `list_home.py offer`, the feed of a Codex lane, does not offer it
  and counts it under its mod; its status line on the page (`stage_of`, stage `waiting`) says that it waits for the
  Maturation Pipeline run of that mod, and names the mod. A pipeline ticket that names a mod only as its example (a
  path outside the mod, or paths in two mods) stays in the Workshop Pipeline. A home that cannot be read, or prose that
  cannot be read, launches nothing and is not offered: the row reads `blind` and the stage `unmeasured`, "could not
  look". A live run on such a ticket still shows as Work. Measured 2026-11-24: the Codex lane built two HugeThings tickets
  (home mod:HugeThings), because HugeThings has no version folder and the page counted them as list work.
- **a-run-carries-a-mod-only-when-mod-work-reads-the-ticket-as-that-mods.** The mod that a launch records
  (`RM_CONTROL_MOD`) comes from `mod_work`'s ownership reading (`run_mod`). A pipeline-tool ticket that names a mod
  only in its title launches a run with no recorded mod. Measured 2026-11-27: a lane run that repaired `maturation_hands.py` carried
  `RM_CONTROL_MOD=ExplosiveKnockback` and the status page read "helper on it" under that passed mod. Tested by
  `t_a_run_carries_a_mod_only_when_mod_work_reads_the_ticket_as_that_mods`.
- **a-title-only-mod-hold-blocks-workshop-and-codex-dispatch.** The owner hold gate uses the declared mod home
  and any mod paths. For a ticket with no home or an unplaced home and no mod path, a title that starts with
  `Mod:` or `Mod (qualifier):` supplies that one mod as the hold target, whatever other mods the title mentions
  (`mod_work.heading_head`; a title `UtilityCreatures: ... FlowWorks ...` was launched under `pipe off
  UtilityCreatures` on 2026-12-08 when only a one-mod title held). This covers a build with a shared acceptance check.
  An incidental mention, in a title with no mod heading or after the heading, is never a hold target. An explicit pipeline home keeps
  its authority over title-only evidence. The Workshop tick skips Work starts, Codex sends and landers for a held
  ticket. Hand sends read the same hold.
- **a-check-that-holds-is-not-closed-while-a-run-holds-the-item.** An item whose check holds and that a live run, a
  live work bundle or a run's lease holds (`list_effect.run_hold`, the `run_hold` fact) reads `live` or `in_bundle` and
  names that run: no close. When the run records or the lease facts cannot be read, it reads `blind`: no close. After
  the run ends, it reads `close`. Item RIMMANDRAKE_HOLD_EFFECT_CLOSE_WHILE_RUN_LIVE_TWO_MISFIRES.
- **the-check-runs-before-every-attempt.** An item whose check holds and that no run holds reads `close`, whatever its ended runs (an item whose close
  was refused before and that a live run works reads `live`: a-refused-close-a-run-can-repair-gets-one-run); the tick closes it
  as the pipeline's act (`list_effect.close_item`, role unit `rm-list-dispatch.service`) if its live gate allows it,
  and launches nothing on it. Both ticks share the live gate on the outcome-check boundary page. An
  unmeasured check reads `blind`. An item with no check reads `no_effect`, unless it is routed (`routed`) or due for
  Shape (`shape`); those two are promised on the Shape page, `design/specs/2026-11-23-list-shape/boundary.md`.
- **one-work-run-then-one-more-only-on-a-named-next-act.** An item gets a first Work run. After a run ended with the check
  failing, it gets one more run only when that run left a `LEFT OPEN:` note (its next act) and did not put a wait on the
  item. `max_runs_per_item` (2) runs is the most. Every other end reads `stopped`. A re-shape by another party starts the
  count again (the Shape page).
- **a-launch-that-never-started-is-not-spent.** A launch that returned no unit is recorded with `failed` set and is not
  counted as a run. After `max_never_started` such launches in a row the item reads `system_wait`, is said once, and the
  next launch waits `SYSTEM_WAIT_S`, so a launch that cannot start is not sent again on every tick. A launch refused for
  its form reads `stopped` with its repair. A run that died of a cause outside the work is not counted either
  (`design/specs/2026-11-23-one-failure-classifier/boundary.md`).
- **a-launch-refused-by-a-live-run-reads-live-and-spends-nothing.** The tick reads the run records once, before its
  launches; a run whose record lands after that read (a hand launch: its record lands only once its clone is made) is
  seen by the launch itself (`detached_helper.item_held`, under the item's clone lock), which refuses with
  `ONE LIVE RUN PER ITEM` and the run's name. The row then reads `live`, naming that run, and no attempt is written: the
  item is not sent toward `system_wait` or `stopped` for another run's life. Seen 2026-11-30: the Conductor's run went
  live on Archmagi at 9:31:26 PM PST, its record landed at 9:31:55, the tick began at 9:31:49, and the lane's second
  run started on SteveDesktop (RIMMANDRAKE_STOP_LANE_SECOND_RUN_ON_ITEM_LIVE_ON_OTHER_HOST). Test:
  `t_a_launch_refused_by_a_live_run_reads_live_and_spends_nothing`.
- **a-launch-refused-for-disk-room-is-a-wait.** A launch, or a work bundle's launch, whose text carries the clone
  pool's refusal (`POOL REFUSED`, `scratch_clone.pool_admit`: the pool's clone cap or its disk floor) ran no work for
  lack of room. Its row reads `pool_full` with the refusal, and no attempt is written. So the refusal never counts
  toward `max_never_started`, never reads NEVER STARTED, and never raises a `need` (a NEEDS CONDUCTOR line). The next
  tick tries again when room is read. Seen 2026-12-02: nineteen launches on SteveDesktop failed this way, and two
  items went to `system_wait` with a NEEDS CONDUCTOR line (RIMMANDRAKE_TRIM_STEVEDESKTOP_WORK_DISK_NINE_RUNS_FILL_IT).
- **a-host-reads-its-clone-room-fresh-at-the-tick.** `pool_room` reads a host's clone room in one ssh call at the tick:
  the host's own `scratch_clone.pool_admit` on a fresh `pool_reading` (about 0.4 s on SteveDesktop, measured
  2026-12-02), and rm-pool-room.timer's `pool_room.json` only for the size of a new clone. A fresh refusal is
  `pool_more` 0, with the host's words in `pool_why`, so no run is placed there. A fresh admission is
  `pool_more` = 1 + the fresh margin over the floor divided by the new-clone size (1 when that size cannot be read).
  When the fresh reading cannot be made, the timer's count is used as before. Measured 2026-12-02: `pool_room.json`
  of 9:31 PM read ROOM with 10 more clones, while the disk at 10:07 PM was under the floor and each launch there failed.
- **a-stop-names-the-outcome-the-reason-and-the-smallest-act.** A `stopped` row carries `need` with `outcome` (the
  check that still fails), `why_not_recovered` and `smallest_act`, all non-empty. The tick writes it once as a Needs
  Conductor line, and not again until the item changes. The outcome says what the check read: "still fails" only for
  a check that fails or whose verdict was not read; a check that holds under a refused close reads "holds, but
  `rimflow close` refused it"; an unmeasured check reads "is unmeasured" (`selftest_need_line_names_real_stop.py`; two
  real cases of 2026-12-04 were told "still fails" while their checks held).
- **a-close-fix-run-is-told-every-route-to-close.** The close-fix brief (`CLOSE_FIX`) names the guard route and, for a
  guard refusal on an alarm item, the true-reading close (`--ring-class true-reading`) with the clear reading that it
  needs (ops_watch's "cleared at" note, or the sweep's `kept`) (`selftest_close_fix_sees_whole_refusal.py`; two alarm
  items of 2026-12-04 ended their close-fix runs refused and were closed by the Conductor's hand).
- **waits-are-not-launched.** An item that waits on an open item reads `waits_on` and names that item. An item with a
  dated wait in the future reads `waiting`. An old item that nobody named, whose dated wait has passed and whose check
  still fails, reads `reshape` and launches nothing (plan: a date never launches old work). An item with no check that is
  due for Shape goes on to `shape`. A blocked item reads `blocked`, unless its block is stale (the next promise) or it is a lane-cause ticket whose cause ended in two incidents (the last promise).
- **blocked-idle-window-open-is-due.** The age line (P-5 of the retired Producer, revived by the Conductor 2026-11-25;
  `design/RimMandrake/retired_v3_role_duties_2026-11-23.md`). A block idle past `block_idle_days` since the item's last
  own event, whose `needs` window opened `block_window_min` times or more since (`game-up`: the game came UP;
  `bridge`: a bridge went free), is stale. A stale block on an item with no check, no route and no split makes it due
  for Shape, and the Shape brief's why names the block and `rimflow unblock`. A stale block on an item whose check
  fails does not stop its Work run, and the Work brief asks to settle the block first. Every later gate still holds.
  `needs` offline, deploy, harvest and owner have no ledger event that opens their window, so the age line never
  fires on them. A block of kind `owner` (he decides) or `time` (its own date) is never stale by a `needs` window: a
  window is not its lift event. Measured 2026-11-24: 30 items blocked past 3 days, 18 with a window that had opened
  since, and no program looked at one.
- **a-block-with-no-end-ages-whatever-its-needs.** `block_end` names the event that lifts a block that holds with no open
  predecessor: the owner's act (kind `owner`), its date (kind `time` with a lift date), an outside event (kind
  `external` with a reason) or a `needs` window (kind `live` with `needs` `game-up` or `bridge`). Any other block has no
  end: no kind (or `other`), `item` or `judge` with no open predecessor, `time` with no date, `external` with no reason,
  `live` with no window. A block with no end, idle `block_idle_days` since the item's last own event, is stale whatever
  its `needs` (this rule decides before the window rule of the promise above: a block with no end and `needs`
  `game-up` whose window opened is read by this rule alone), and the Work run's why asks it to drop a stale or wrong ticket first, then type the block (`rimflow
  block --kind`) or lift it. Its route must be open: a `mod:` ticket is its mod's (the next promise of the work bundles
  page), a ticket whose home class is off in `onboard_classes` waits for its class, and a ticket with no home waits for
  `no_home_shape_from`. Decision: the Conductor, 2026-11-26 (`design/specs/2026-11-26-testless-tickets/conductor_decisions.md`,
  question 2). Measured 2026-11-26: 66 open tickets with no test sat under such a block, and 49 of them need `offline`,
  which no window opens.
- **old-no-home-tickets-are-placed-then-named-for-shape.** Each applied full tick first writes the homes that
  `list_home.rule_home` gives (one `rimflow home --from` act). Then, from `no_home_shape_from`, it names for Shape
  (`rimflow shape <ID> --enter`) at most `no_home_shape_per_day` in any 24 hours of the old tickets that no rule places:
  open, no test, never named, filed before `shape_from`, not one mod's work, not parked, not off, not held, not under a
  live lease; oldest first. Its names are kept in the state (`no_home_named`) and counted from there. A dry tick and a
  run-now (`--only`) tick write none. Decision: the Conductor, 2026-11-26 (question 1 of the same page).
- **a-passed-wait-gets-one-second-look.** A lane item with a check (named for the lane, or filed at or after `shape_from`)
  whose dated wait passed and whose check still fails gets one Work run (opus) after that date, whose brief names what the
  wait was for and asks first if the work is still worth the touch. It counts as a Work run: after `max_runs_per_item` the
  item reads `stopped`, with its Needs Conductor line. A lane run launched since the date was that look. Measured
  2026-11-24: such an item read `reshape` for good and no program ever launched it.
- **a-shaped-old-item-gets-its-second-look.** An old item (filed before `shape_from`) that a Shape split gave its check
  is a lane item: the run that wrote the split read it against now. Its passed wait gets the one second look above. An
  old item whose check came from `file --effect`, never named and never split, still reads `reshape`. Measured
  2026-11-27: two items shaped 2026-11-26 by a work bundle read `reshape`, and the `shape --enter` it asked for refused
  them, so neither a program nor a hand could move them.
- **a-block-whose-predecessor-is-done-is-not-a-block.** `block_facts` asks `priority.block_holds`, the one rule of every
  offer path. When each ticket that the block names has reached its level, the item reads neither `waits_on` nor
  `blocked` and the lane works it. A superseded predecessor is followed to its successor. A block of another kind, or on
  a predecessor dropped with nothing released, still reads `blocked`. Measured 2026-11-23: 40 open items were blocked on
  a done ticket, and the plain-English batch chain had stood still for 16 hours behind such blocks.
- **the-gates-launch-nothing.** The lane launches nothing when it is disabled, under the pause, under `pipe off` (all,
  `family:list_dispatch`, the item or its mod), on an item whose mod is held by the owner, under an account hold (the plan's drain or the Dispatcher's pick), when
  the control store cannot be read, or when the clone pool refuses a new clone. Each reads its own decision. Disabled, the pause and `pipe off` (or a
  control store that cannot be read) also stop its closes and its adoptions, and the tick runs no check under the pause.
  When the larger of the 1 and 5 minute load averages is at or over `machine_load_per_core` times the machine's cores, a
  ready item reads `machine_load` and nothing launches on this machine, own slots included; a host of `hosts` with room
  still takes the run, and a ticket on an advancing mod's path takes an own slot (next promise). A load or core count
  that cannot be read is never read as 0: the row says so (`load_could_not_look`, and "could not look" in its why) and
  the launch goes on.
- **an-advancing-mod-path-ticket-starts-at-the-load-line.** A Workshop ticket is on the path of an advancing mod
  (`mod_pipeline.advancing`) when the readiness list of that mod marks it BLOCKS, its title heading names that mod, its
  nearest homed ancestor's home is that mod's, or its parent (`caused_by`) is that mod's work by `mod_work`
  (`advancing_path_why`). Such a ticket reads urgent: its row goes first, so a free slot goes to it before older list
  work, and the hold never holds it. When the machine line holds every other launch on Archmagi, it takes one of the
  lane's own `max_live` slots while the load is under the alarm line (`alarm_load_per_core` times the cores,
  `path_room`); at the alarm line, with the own slots taken, or with no alarm line, it reads `machine_load` and says why.
  Its system, when that is a cause (`cause:<parent>`) with a live bundle, reads `item:<id>`, so it leads its own bundle
  and does not wait behind an unrelated fix of the same cause; a real home keeps one live bundle. An advancing list that
  cannot be read puts no ticket on a path (said on stderr): each waits the line, as before. Measured 2026-12-03: a ticket
  that blocked Ignition's breathing scene read `machine_load` from 1:59 to 8:51 AM PST (load 18.9, line 17.5) while
  list tickets filled the room, and the Conductor launched it by hand (item
  RIMMANDRAKE_PASS_ADVANCING_MOD_BLOCKERS_OVER_LOAD_LINE_LIST_WORK_FILLED_IT). Danger the alarm line guards: load 37 to
  50 on 14 cores and ENOMEM on 2026-11-29. Cost: between the two lines, path work can push timing tests toward false
  reds. Test: `t_an_advancing_mod_path_ticket_starts_at_the_load_line`.
- **the-lane-has-its-own-slots-and-chain-rule.** The lane keeps `max_live` slots for lane items below the machine line
  (`machine_load`, above). Past them it
  launches only while the larger of the 1 and 5 minute load averages, plus `load_per_run` for each run that the same
  tick starts on Archmagi and each recent lane launch, is under `load_line` (a ticket that joins a bundle starts no run,
  and a run placed on a host loads that host: neither counts; `acceptance/same_tick_launch_count_accept.py`); a load that cannot be read is no spare room. Mod and nightly-test runs do not count. An item whose chain of causes (its `caused_by` ancestors) already holds `max_chain_depth` lane runs reads
  `chain_stop`. Live runs on items that carry no check do not fill the lane's slots, except Work runs on items due for
  Shape, which do.
- **a-ticket-of-an-archmagi-only-home-runs-on-archmagi.** A ticket whose home (`list_home`) `archmagi_only_homes` in
  `list_dispatch.json` names takes Archmagi's room, though a host has room: its tools are on Archmagi only. Measured
  2026-11-26: the game:art-canon tickets went to SteveDesktop, where the art queue, art_eval and its observed inventory
  are absent. Test: `t_a_ticket_of_an_archmagi_only_home_runs_on_archmagi`.
- **a-ready-ticket-goes-to-a-host-with-room-first.** A ready ticket goes to a host of `hosts` (SteveDesktop) first,
  before Archmagi's own slots, while the host has fewer live Claude runs than its `max_live`, its live account plan
  gate permits a run, its disk holds another helper clone (`pool_more`, read fresh at the tick:
  a-host-reads-its-clone-room-fresh-at-the-tick; no count leaves it to the host's own pool admission at launch), its work switch allows the
  ticket (`switch_refuses`), and the ticket's `needs` is `offline` (any other `needs` names a thing only Archmagi has).
  Archmagi takes the run otherwise, and the row says why the host did not (`on Archmagi: ...`). A host that cannot be
  read takes no run. Archmagi's clone pool does not stop a run placed on a host. Measured 2026-11-25 10:53 PM PST:
  SteveDesktop at load 0.04 with no run while every lane run started on Archmagi.
- **router-places-offline-work-on-open-stevedesktop-when-archmagi-is-at-line.** The host's own plan gate decides its
  room. Archmagi's account gate applies to local placements. A game or other Archmagi-only need still waits there.
  The code review pause holds Claude work, and explicit pipe or game stops take precedence over the review exception.
- **a-ready-row-says-which-host-would-take-it.** Each row that reaches the bundle hold or the host gate carries
  `host_no`: for each host of
  `hosts`, None when the host would take the ticket once it has room, or the words of why it never takes it (the
  ticket's `needs`, a home that runs on Archmagi only, or the host's work switch, `switch_refuses`). Room is not in
  `host_no`. The page counts from it how many ready tickets SteveDesktop can take; a row without the field reads could
  not look there. Item RIMMANDRAKE_SHOW_NONMOD_COUNT_BY_STATE_FORTY_EIGHT_READ_WORKABLE: on 2026-11-28 the owner read
  that SteveDesktop had no non-mod work while the page showed 48 tickets. Tested by
  `t_a_ready_row_says_which_host_would_take_it`.
- **the-reading-says-each-machines-room.** Each tick's reading carries `machines`: Archmagi's own live lane runs,
  `max_live`, load, `load_line` and machine line, and each host's facts (live runs, week left, clones its disk holds)
  with its `max_live` and `min_left_pct`. A fact that could not be read stays None, never 0. The Maturation Pipeline
  page draws each machine's room from it (`maturation_nonmod.machines`).
- **a-host-row-carries-its-load-and-machine-line.** Each remote host in `cfg["hosts"]` is probed for its OS load
  (max of 1 and 5 minute load averages) and core count (`list_dispatch.host_load`, using `machine_line.REMOTE_CMD`),
  and `list_dispatch.machine_reading` publishes `load`, `cores`, and `machine_line` (`machine_load_per_core * cores`)
  on that host's row in `reading.json`. Unreadable values stay `None` with `load_why`, never 0. Item
  `RIMMANDRAKE_FIND_WHY_ROUTER_READS_NO_LOAD_ON_STEVEDESKTOP`. Tested by `t_a_host_row_carries_its_load_and_machine_line`.
- **a-chain-counts-only-links-that-a-lane-run-filed.** `chain_stop` guards the lane feeding itself: a lane run that
  files an item that the lane then works. A link of the item's `caused_by` chain counts the parent's lane runs only when
  a lane run on that parent filed the child (the filing's role unit is one of the parent's attempts); a child filed by a
  hand, the Conductor or another run ends the chain there. A tick that cannot read the filings counts every ancestor.
  Measured 2026-11-25 10:52 PM PST: 2 of 5 `chain_stop` items had been filed by no lane run.
- **a-clear-grants-one-run-past-the-chain-stop.** `list_dispatch.py clear <ID> --why ...` grants the item ONE lane run
  past `chain_stop`: the gate reads the item's newest `cleared` record, and grants the run while no spent attempt
  (launched, not `failed`, not `void`) has a launch time at or after that record. The run spends the grant when it
  launches; after it ends, the item reads `chain_stop` again, naming the clear that run spent, until a hand clears it
  again. A launch that never started, or a run that did not count, spends nothing. The launch row names the clear and
  its why. An item that nobody cleared, and a state with no `cleared` key, keep the chain rule unchanged. Measured
  2026-11-27: three Conductor clears at 5:54 AM PST printed `CLEARED` and no run started in 50 minutes, because the gate
  read only `depth`.
- **a-ticket-at-the-chain-stop-gets-one-take-run.** With `chain_take` on in `list_dispatch.json`, an item at
  `max_chain_depth` with no grant, no spent chain take run of its own (in `attempts` or under `cleared`) and no ancestor
  that had one (`chain_taken_above`) launches ONE Opus run of kind `chain_take`, on Archmagi (its clear writes the
  lane's state there), never in a bundle; every other gate still stops it. The run judges the chain: it drops or
  reshapes a real loop and clears an item that is no loop. A take run that never started, or did not count, spends
  nothing. A chain take run is no Work run (it counts in no run limit). After it, the item reads `chain_stop`, naming
  that run, until a clear grants its one run; it never gets a second take run, and a child of a judged chain gets none.
  `chain_take` off or absent: `chain_stop` waits for a hand, as before. Measured 2026-11-22 to 29
  (`design/specs/2026-11-29-dispatcher-grill/one_page.md` section 2.2): four tickets waited 26 to 52 h at `chain_stop`,
  and six of the ten worst ticket waits were `chain_stop`.
- **the-chain-take-brief-judges-the-loop.** The chain take brief names the chain's depth, asks whether the chain is a
  loop, forbids the item's work and any new filing in that run, and gives the four acts with their command lines (close,
  drop, reshape then clear, `list_dispatch.py clear`), the Evidence-for-Ask ruling and the window acts (a looser bar, the
  owner's five acts, a hold lift) that stay for the Conductor in a `WINDOW ACT:` note.
- **chain-take-check-reads-red-on-an-untaken-chain-stop.** `chain_take_check.py` exits 0 only when the real tick with
  the shipped `list_dispatch.json`, on a fake clock and a throwaway state folder, gives a ticket at the chain limit one
  chain take run and none on the next tick, and no `chain_stop` row of the live lane's `reading.json` lacks the words
  "chain take run"; 1 when either fails, one line each; 2 when the live reading cannot be read.
- **a-clear-is-never-lost-to-a-tick.** `clear` takes the tick's lock (`tick.lock`) before it reads and writes
  `state.json`: it waits for an applied tick that is running and writes its record on top of that tick's state, and the
  tick's own write is kept. Measured 2026-11-27 10:10 AM PST: a clear printed CLEARED while a tick ran; the tick had read
  the state before the clear and wrote its copy after, so the next tick still read the item `stopped`.
- **a-clear-keeps-the-runs-in-the-chain.** A clear moves an item's attempts under `cleared`, and those runs still count
  in its children's chains (`chain_depth`): a clear of a parent gives the parent one run, never its children.
- **the-tick-counts-recent-lane-launches-before-taking-spare-room.** For the load gate, the tick counts live detached
  records marked `next_act_owner=list_dispatch` whose launch time is within `load_lag_s` before the tick, including
  records outside the tick's item selection. An unreadable launch time, or an unreadable record that could hold a
  recent launch (its file was written inside `load_lag_s`, or its file time cannot be read), means no spare room, and
  the row names the record's file.
- **an-unreadable-record-blinds-only-what-it-can-change.** An unreadable record last written `load_lag_s` or more
  before the tick cannot hold a launch inside the lag: room is still counted, and the record goes to the tick's
  `unread_old` fact, out of the load decision. Another writer's file in the run-record folder is no record and blinds nothing
  (`detached_helper.record_unit`, design/specs/2026-11-24-record-readers/boundary.md). A run-record folder that cannot
  be listed hides which runs are live: every row past the check reads `blind`, says so, and nothing launches.
- **the-run-records-are-read-once.** The tick reads the run records through `_runs_kept`: an ended record (its file's
  status is not `launching` or `running`) is kept as its unit, its file's inode (`os.scandir`, no stat), its item and
  its system cause in `run_records_cache.json` beside the tick's state, and the next tick opens only the records whose
  inode changed, the new ones, and every record that is live on disk (whose unit state it asks, as before). A record is
  replaced whole (`detached_helper.write_record`), so a rewritten record has a new inode and is read again; a deleted
  one leaves the cache. The answer is the answer of a read of every record. A dry tick reads the cache and writes none;
  a cache that cannot be read reads every record. (Measured 2026-11-29: about 12,000 records, 13.3 s of a 63 s dry tick
  on Archmagi; RIMMANDRAKE_SLIM_LIST_TICK_TWO_GIG_EVERY_RUN_SWAPS. Outcome check:
  `acceptance/list_tick_slim_accept.py records`.)
  The dead-run chore of an applied tick (`reap_dead_lane_runs`) reads the same cache and opens no record that it says
  ended (`reapable_records`: such a record reads `ended` to `unit_reading` and is never reaped); it opened all 2,712 records,
  10.1 s, measured 2026-12-11. Test `t_reap_opens_no_record_that_the_cache_says_ended`.
- **idle-room-beside-startable-work-is-told.** Each applied tick of the whole lane reads the rooms left free after its
  launches (`free_room`: Archmagi below its machine line with no pool refusal and a slot or spare load free; a host of
  `hosts` with room) and every row held at a room gate (`slots_full`, `bundle_hold`, `machine_load`, `pool_full`) whose
  ticket has been ready over 30 min (`IDLE_ALARM_S`, its first ready tick `ready_at`) and that a free room fits (Archmagi
  fits any; a host fits a row whose `host_no` names no reason for that host and that is not a kind-bundle row
  (`local_only`: its bundle runs on Archmagi). When there is one, the tick writes ONE Needs Conductor line (UTC
  stamp, `NEEDS CONDUCTOR (list_dispatch)`, the free rooms, each ticket with its gate, its wait and its row's why, and
  the smallest act) per cause: the cause is the free rooms and the gates; the same cause on later ticks writes none, a
  new cause or the cause back after a clear writes again. The reading keeps `idle_room` (`n`, `minutes`, `free`,
  `tickets`, `key`, `since`, `told`); a dry or run-now tick writes and tells nothing. `ops_watch.py` reads `n` as
  `maturation.list_idle_room_held` (UNMEASURED when the reading is missing, a dry tick's or older than an hour), and past 0
  its target files or reopens the one item `OPS_LANE_HOLDS_STARTABLE_WORK_BESIDE_IDLE_ROOM`. Why: 2026-11-28 7:45 PM
  PST seven tickets sat in `bundle_hold` up to 4 h while both machines had free slots and nothing told; the owner saw
  it first (item RIMMANDRAKE_LOAD_IDLE_MACHINES_FORTY_TICKETS_WAIT_STEVEDESKTOP_RUNS_NOTHING). With the gates right
  this never fires: a room that fits a ticket takes it, so a line names a gate that is a pipeline defect. Test: with
  that night's fault planted (the hold ignores the room) six ticks write one line past 30 min and ops_watch reads 2;
  the real code starts the bundle and tells nothing; Archmagi at its line with no host tells nothing. The account gate
  is no room gate: a kind-bundle row under an account hold reads `account_hold`. Class test:
  `selftest_idle_room_gate_agreement.py` (over mixes of load, runs, account, host, pool and ticket kind, no ticket held
  at a room gate counts as startable beside free room).
- **a-gate-held-on-could-not-look-is-told.** A row held only because a reading could not be made (every `blind` row:
  the ledger, the mod work, the off store, the check, the run records, or a close whose live check could not decide;
  and `slots_full` where the load or the recent launches could not be read) carries `could_not_look`. Each applied tick
  of the whole lane keeps `blind_hold` in its state and its reading: the passes in a row that held a row so, the count
  held, the gate and the cause (it names the file). A tick that holds none sets passes to 0. A run-now (`--only`) tick
  sees part of the lane, so it neither counts nor ends the streak. Room used up, read, is not such a hold.
  `ops_watch.py` reads it as `maturation.list_gate_blind_passes` (UNMEASURED when the reading is missing, a dry tick's
  or older than an hour, never 0), and past 3 passes its target files the one item
  `OPS_LIST_GATE_HOLDS_READY_WORK_ON_COULD_NOT_LOOK`, its title naming the gate, the file and the count. The danger
  and the line's reason are on the target in `ops_watch_rules.json`.
- **a-lane-run-on-a-mod-takes-no-mod-slot.** The mod tick (`maturation_dispatch.occupancy`) does not count a live run that
  this lane launched (`next_act_owner` list_dispatch) in its own `max_live`. Measured 2026-11-24: lane runs on FlowWorks
  held the Gimme Some Slack walk brief at slots_full.
- **a-lane-run-holds-its-mod-only-on-its-files.** A live lane run is live on its mod (so no mod run starts beside it)
  only when it is on the mod's files (`maturation_dispatch.lane_on_mod_files`): its clone's working tree, its commits not
  on origin/main, or its commits since launch that name its item touch `src/<Tier>/<Mod>/` or `design/concepts/<Mod>/`.
  A run on other files is beside the mod (`lane_beside` in the mod's facts) and holds nothing. A run whose record, clone
  or git read cannot be read is held. Measured 2026-11-25 9:05 AM PST: a Shape run on pipeline code, whose title named
  FlowWorks, held FlowWorks's in-game visit while ArchBig read FREE. Does not survive: a lane run that starts a mod edit
  after a mod run launched beside it (the lane already launches beside a live mod run).
- **an-owed-ticket-is-not-the-lanes.** A ticket of kind `owed` is its filer's own act: it reads `owed` on every tick,
  with or without a check, and the lane shapes, bundles, adopts, closes and launches nothing on it. Why: the 24-hour wait
  before a ticket with no check was removed on 2026-11-29 (the owner: "No pauses on crap like that."), and state, not
  time, keeps the lane off a ticket its filer works itself. Test: `t_an_owed_ticket_is_not_the_lanes`.
- **a-claimed-item-is-not-the-lanes.** An item that is `doing` under a live lease, with no lane run on it, reads
  `claimed`: it is not launched and not adopted. The lease of the lane's own run does not stop its second run.
- **a-raised-item-goes-first.** Items that `rimflow raise` raised come before every other item, in the order they were
  raised (`model.raise_key`, the rule of every offer path).
- **oldest-blocking-item-first.** Items not raised are taken in this order: an item that another open item waits on first, then the
  oldest filing first.
- **the-run-owns-no-continuation.** A lane launch passes `--next-act-owner list_dispatch`; `left_open_continue.plan` does
  not continue such a run, so its `LEFT OPEN:` note is read by the lane alone and the two-run rule holds.
- **a-heavy-acceptance-script-is-not-adopted.** Before it adopts an acceptance script, the tick runs it once, bounded by
  `max_adopt_check_s`, and keeps the reading per item state. A script that does not end inside the bound reads
  `adopt_too_heavy` (or `shape`, when the item is due for Shape) and is not attached, because an attached check runs on
  every beat of two timers.
- **a-write-that-stands-unlanded-is-not-a-refusal.** A `rimflow close` or `rimflow effect` that exits 4 (written, not
  landed: another writer moved origin during the publish) stands. The row reads `closed_by_check` or `adopted` and says
  it is not landed yet; it is never recorded as a refusal. Measured 2026-11-23: two of the first ticks' writes exited
  4 and landed on origin minutes later.
- **a-refused-close-a-run-can-repair-gets-one-run.** An item whose check holds and whose close the lane's `rimflow
  close` refused (unchanged since) for a cause whose repair a run can do (`list_effect.run_can_repair`: an owed criterion
  or a guard, a card's work, a live line, an unbuilt remainder, a commit `--sha` fault, a guard's own line) returns the
  refusal and its path to pass (`list_effect.same_run_refusal`) to any active closing run (`live`, `in_bundle`,
  `run_hold`, or `claimed`) so the same run repairs and closes again; when liveness cannot be read (`blind`) or the
  closing run is not seen ended (`unseen`), no cold run starts. Only when the closing run has already ended does it read
  `launch`, kind `close_fix`, through every launch gate but the hold, as its own fallback run (never a bundle member);
  its brief says the check holds and carries the refusal and its repair. When a close-fix run ended and the close still
  refuses, the item reads `stopped` and rings the Conductor once, quoting the refusal; a Shape or Work run before is no
  close-fix run. A refusal of a cause that no run is known to repair stays `close_refused`. `list_dispatch.py clear`
  grants one more close-fix run. See also `design/specs/2026-12-01-close-repaired-in-run/boundary.md`. Why: three rings
  of the list_effect beat on 2026-11-27 started nothing (OPS_RESTART_UNSTICK_BENCH_YCVY_ZEXY and
  OPS_SCRATCH_OUTSIDE_READING_RESTORE_WLTC owed a guard; LIVE_RESTORE_RM_SCRATCH_REAP owed its live line and rang at 11:01
  PM and 11:16 PM PST while its own run was alive). Item RIMMANDRAKE_ROUTE_GUARD_REFUSED_CLOSE_TO_A_RUN_TWO_RANG_TONIGHT
  and RIMMANDRAKE_REPAIR_REFUSED_CLOSE_IN_SAME_RUN_NOT_COLD_CLOSE_FIX.
  Test: `t_a_refused_close_a_run_can_repair_gets_one_run`.
- **the-tick-files-nothing.** A tick writes no `file` or `spawn` event. It writes `close` for a check that holds,
  `effect` for an adopted acceptance script, the one shared note when a required live line is missing or fails, and the
  rule homes and Shape names of the promise old-no-home-tickets-are-placed-then-named-for-shape.
- **a-dry-tick-writes-nothing.** A tick without `--apply` launches nothing, closes nothing, attaches nothing and writes no
  state of the lane. It may write one thing that is not the lane's: a remote bundle's marker that takes the host's own
  reading (`work_bundle.refresh_remote`), the same write that the next applied tick makes. The router child takes
  `--admit` (which saves the waiting-start state) only on an applied tick (test
  `t_a_dry_tick_asks_the_router_to_admit_nothing`).
- **no-router-child-for-nothing-to-plan.** With an empty bundle list, `router.waiting_starts` off and no frozen unit in
  the waiting-start state, the tick takes `{}` as the routes and starts no `work_router.py plan` child (17.0 s and 320 MB
  a tick, measured 2026-12-11; the answer was 0 rows). A frozen unit (the child's admit step thaws it), the rule on, a
  non-empty list or a waiting state that cannot be read keeps the child.
- **a-switched-off-lane-reads-no-launch-room.** When `pipe off all` or `family:list_dispatch` or `family:detached` holds
  the lane (`lane_off`), every ticket reads `off` before any room gate, so the tick reads no host (`host_facts`: ssh),
  no clone pool, no account gate and no Codex room: those fields read "the ticket lane is switched off: launch room is
  not read", with no room. A run-now (`--only`) still reads every gate. Measured 2026-12-11: about 12 s of a 46 s tick.
- **the-tick-reads-the-ledger-once.** A tick runs inside `tick_scope.scope()` (an applied tick keeps the shard index in
  the Dispatcher's `kept` folder, a dry tick keeps nothing). Each ledger file is parsed once and folded once: the
  World, the visit-first waits (`visit_first.Waits` is given the tick's World), the ended runs, the cited bundles, the
  onboarding facts and the maturation scans all answer from that read. The router child is handed the World that the tick
  folded (`RM_ROUTER_WORLD_PICKLE`, a file the tick removes after the child ends) and reads the ledger itself only when no
  World was handed on or the file cannot be read. Measured 2026-12-11: 10 whole reads of the ledger in one dry tick.
  Test `t_the_tick_reads_the_ledger_once`: the same rows, each of 3 fixture files parsed once (9 parses before).
- **a-host-row-asks-the-host-for-its-account-only.** `host_facts` reads a host's live login with `run_host.read_account`
  (one ssh call), not `read_facts` (7 calls: echo up, claude, account, push route, launcher, free disk; 2.7 s, measured
  2026-12-11). A host with no door, or a login that cannot be read, has no account and reads `left_why`.
- **the-clone-pool-is-read-when-a-row-would-take-an-archmagi-slot.** `gather` leaves the clone pool's refusal as
  `pool_fn` (`once(_pool)`); `decide` and `free_room` ask it (`pool_of`) at the first row that reaches the pool gate, and
  a tick whose rows stop earlier never walks the pool. `_pool` reads `pool_reading(risk=False, cached_sizes=True)`: sizes
  from the pool's last walk when it is under `SIZE_MAX_AGE_S` old; count and free space live. (9 `find` walks, 1.1 s.)
- **one-git-read-primes-every-readiness-time.** `readiness_texts` asks `pipe_off_end.prime_git_times` once for the lists of
  every advancing mod: one `git status` and one `git log` for all (18 `git` processes for 9 lists, measured 2026-12-11);
  each commit time equals the one asked alone, and a dirty or untracked list is left to `_git_time`. Test in
  `selftest_pipe_off_end.py`: `t_one_git_read_primes_every_readiness_time`.
- **the-handoff-journal-is-parsed-once-a-tick.** Inside a tick scope `handoff_record.read_events` parses
  `handoffs.jsonl` once while its size and time stay the same (the lane read it 5 times a tick: 1,618 lines, 2.4 MB,
  2026-12-11); a record written in the tick changes the size and is read at once. Outside a scope nothing is kept.
- **a-state-file-holds-no-empty-ticket-entry.** An applied tick writes `state.json` without the item entries that hold
  nothing (1,297 of 2,532 held nothing); every reader of an entry reads `.get(iid) or {}`.
  `work_bundle.overlay` does not ask whether the units of an ended, replaced or never-started bundle live (509 such
  units, none live, on both machines, 2026-12-11); test in `selftest_work_bundle.py`.
- **a-ticket-is-ready-by-one-gate.** `ready_bundles` (the tickets offered to the router) and `decide` (each ticket's row)
  ask each question of a ticket once, through the same functions: `void_by_system`, `conductor_take`, `lane_offer`,
  `intake_word`, `route_word`, `check_gate`, `park_gate` (the park, the passed wait, a hold, a run that did not count, an
  unseen run, a bundle's refusal, the Work-run count, launches that never started) and `chain_gate`. A ticket that a gate
  parks is in no bundle (test `t_a_ticket_that_decide_parks_is_in_no_bundle`, 120 generated facts of 30 tickets). Where
  the two old copies gave different answers on one row, `decide`'s answer stands for both: (1) a ticket whose newest run
  the run records show ended by a cause outside the work: `decide` marks that run void at once and reads `system_wait`,
  so `ready_bundles` no longer offers it in that tick (it did, and the router planned it for nothing; test
  `t_a_run_that_ended_by_a_system_cause_is_not_offered_in_the_tick_that_marks_it`); (2) a ticket whose last two launches
  were refused for the same input (and ran no work): `ready_bundles` left it out, so `decide` read `router_waits` ("the
  plan has no row for it") for ever; it is now offered, and `decide` stops it at the model with the repeat-refusal rule or
  launches it when the candidate route differs (test `t_a_ticket_refused_twice_for_one_input_is_offered_and_decide_says_the_rest`).
  Left as they were, on purpose: a Claude pause (`ready_bundles` offers the ticket because the plan may route it to
  another provider; `decide` reads `off` only for a Claude start) and a climb conflict (offered with its tried routes;
  `decide` reads `climb_tried`).
- **one-function-reads-archmagis-room.** `archmagi_room` is the one reading of a launch's room on Archmagi: the account
  gate, the machine's load line (an advancing mod's path ticket keeps its own slots under the alarm line), the lane's
  slots and the clone pool, in that order. A ticket's row, `room` (kind and onboarding bundles) and `free_room` all ask it.
  `free_room` now reads the account gate too: with Archmagi's account refused the lane no longer tells a free Archmagi slot
  to `idle_room` (test `t_free_room_reads_the_account_gate`; test `t_archmagi_room_is_one_answer`). Which host takes a
  launch stays three questions (`workshop_host`, `host_first`, `host_room`), each its own caller's.
- **only-narrows-the-items-never-the-gates.** `tick --only ID...` (the Conductor's run-now) decides only the named
  items, in the order given, through every gate and the same slots; a named item that is not open with a check or an
  acceptance script reads `not_found`.
- **a-run-now-tick-keeps-the-whole-lane-reading.** Readers (`status`, `repairs_told.py`, `ops_watch`, the page) take
  `reading.json` for the whole lane. So an applied `--only` tick does not replace it: over the last full applied reading
  it writes its rows for the items of the lane (no `not_found` row), the counts of the merged rows and a `run_now`
  block (`at`, `items`, `launched`). The full tick's time and its other fields stay. With no full applied reading under
  it, it writes its own reading marked `partial`, which `repairs_told.py` reads as could not look and `status` names.
  Measured 2026-11-29 4:03 AM PST: a run-now tick left 5 rows in the reading, and `repairs_told.py` wrote "repairs
  complete" while 9 pipeline repair runs were live (item RIMMANDRAKE_KEEP_LANE_RECORD_ONLY_TICK_READ_ALL_CLEAR).
  Test: `t_a_run_now_tick_keeps_the_whole_lane_reading`.
- **a-judge-route-launches-one-fresh-judge-run.** A part routed to `judge` (list_shape) no longer reads `routed`: the old-work
  filter comes first (`judge_facts` stale reads `stopped`, with a Needs Conductor line, and launches nothing), then the
  row goes through every gate of a launch and reads `judge`: one opus run with `judge_brief_text` (it names who made the
  work and says "You are not ...", the stopping level, when to stop looking, the polish route, the art brief for an art
  ask, and never a flight test). An ask on in-game captures takes a free game of `game_lock.query_all` and stays on
  Archmagi, and two judges of one tick never take the same game; no free game reads `judge_waits_game` with each
  game's line; games that could not be read read `blind`. A
  judge row is never folded into a work bundle. A judge counts only judge runs (the Work run that routed the part did
  its act by routing); a judge run that ended and left its route reads `stopped` by the Work run rule. An owner, conductor or review route still reads `routed`. Why: on 2026-11-26 10 tickets were routed to a judge
  and nothing launched one; owner by card 2026-11-26, "Ticket lane starts it (Recommended)".
- **a-live-check-with-no-game-takes-a-free-game-or-waits.** An item whose `needs` is `bridge`, `game-up` or `deploy` and
  whose check exited 2 (`waits_for_game`: a live check that could not look, because no running game has what it reads)
  is not `blind`. It goes through every gate of a launch and takes a free game of `game_lock.query_all` on Archmagi, two
  rows of one tick never the same game: one Work run, never folded into a work bundle, whose brief claims, deploys and
  releases that game. No free game reads `waits_game` with each game's line; it carries no `could_not_look`, so
  `blind_hold` does not count it. Games that could not be read read `blind`. Every other unmeasured check reads `blind`
  (an offline item's exit 2, any item's exit 127 or other exit, a deadline, a missing file) until its repair run
  (a-check-that-stays-blind-gets-a-repair-run). A live item whose check
  fails takes no game. The tick reads the games only when a row may take one (`games_wanted`). Why: on 2026-11-26 and
  27 the alarm rang five times; in the fifth outage `DONOR_MUTATORS_MIGRATE_TWENTY_TWO_CAME_HOME` read blind on
  "not in the RUNNING mod list" and nothing launched. The Conductor ruled (note 16 on
  `OPS_LIST_GATE_HOLDS_READY_WORK_ON_COULD_NOT_LOOK_WTHJ`): "a live check reads as waiting for a game, not blind".
- **a-check-that-stays-blind-gets-a-repair-run.** One item's check that is unmeasured, on an item with no live run or
  live bundle and that is no live check waiting for a game, reads `blind` (with `could_not_look`) on its first
  `blind_repair_passes - 1` applied ticks in a row (list_dispatch.json, at or under the alarm's line of more than 3).
  On the next it goes through every launch gate as one Work run on opus, never folded into a work bundle, whose row
  carries `repair_check` and whose brief names the check's output and the repair it owes: the check, the cause in the
  lane's clone, or the runner `list_effect.py`. The streak is per item (`blind_n` in the item's state), counted and ended
  only by an applied full tick; a launch, or any other reading of the check, ends it. A repair row that a gate holds
  (slots, load, account, chain) keeps its streak and carries no `could_not_look`, so `blind_hold` does not count it.
  The run is counted as a Work run, so a check that still cannot look after it ended reads `stopped` on the
  Conductor's view by the Work-run rule (no next act, or `max_runs_per_item`), never `blind` for ever. A hold that is
  not one item's check (the ledger, the games, the load, the run records) stays `blind` and is told by the alarm. Why:
  item RELAPSE_MATURATION_FIX_DIED_TWICE. `maturation.list_gate_blind_passes` rang in six episodes on 2026-11-26 and
  27, each a new reason why one item's check could not look; each was fixed by hand after an Operations read, and the
  incident `maturation-20261121225203` was tamed after two relapses.
- **a-check-on-code-the-pointer-holds-back-waits-for-the-pointer.** An unmeasured check whose output names a missing
  file (`can't open file '<path>'`, `No such file or directory`) that this runner clone holds absent at the
  last-verified pointer (`verified_pointer.held_absent`: the overlay record lists the path as absent at the pointer and
  the file is absent on disk) carries `pointer_held` from `mark_pointer_held` in `gather`. Its row reads `system_wait`,
  naming the path and the pointer, with no `could_not_look` and no `check_blind`: `blind_hold` does not count it and no
  repair run starts, because the check is sound and the code it runs waits for the tip check. A missing file that the
  pointer does not hold, or an overlay record that cannot be read, stays `blind`. Why: on 2026-12-10 from 20:31Z to
  21:06Z the pointer stood at b8c434fe05 while `visit_fix_reads.py` and its selftest landed at 55753b6c06; at least eight
  items' checks named them, read blind and rang `LIST_GATE_BLIND` at 4 passes on
  `OPS_LIST_GATE_HOLDS_READY_WORK_ON_COULD_NOT_LOOK_WTHJ`.
- **the-judge-filter-reads-the-ask-against-now.** `judge_facts(ask, root)`: stale when the ask names repo paths and
  every one is gone from `root`; an ask that names one path of now, or none, is not stale by program (the judge's own
  step 1 reads it against now). live when the ask names in-game captures, a screenshot, a live game or "on this build".
- **each-limit-names-its-danger.** Each numeric setting in `list_dispatch.json` has a `_<name>_doc` that names the danger
  it guards.
- **a-lane-cause-ticket-seen-in-two-incidents-gets-one-work-run.** A SteveDesktop lane-cause ticket
  (`lane_ticket.CAUSE_ITEM`) that the steward holds blocked carries `lane_cause` facts: its own ledger events read by
  `lane_ticket.incidents` (one steward block is one ended incident, a lift is a live one). It has no outcome check, and the
  steward's block normally keeps every run off the cause until the next incident. With two ended incidents (`OFFER_AT`)
  and no live one, the tick offers it one Work run (`kind lane_cause`, opus, never in a bundle) past the block, with a
  brief that carries each incident's end time, alarm text and recovery. With one ended incident, or a live incident, it
  reads `blocked` with the steward's reason. A Work run that started after the latest ended incident spends the offer
  (`blocked`, naming the run); a third ended incident makes one more. An incident record that cannot be read reads `blind`
  (could not look) and is never offered. The earlier runs of the ticket stop no later offer. The gates (pause, off, hold,
  slots, load, account) bind an offer like any launch. The rule that counts incidents lives in `lane_ticket.py` only.
- **a-lane-cause-counts-the-incidents-of-its-copies-and-joined-tickets.** The events that `lane_ticket.incidents` reads
  for a lane-cause ticket are those of every ticket of the same cause key (the key's `_R<n>` copies, closed ones
  included) and of every ticket superseded into one of them, in ledger order. A ticket with no copy and nothing joined
  reads only its own events.
- **the-code-review-pause-holds-a-review-by-what-it-is.** While `code_review_pause.on` is true in
  `list_dispatch.json`, `_off` holds a code review ticket whatever its name (`review_reading`, pure): its id matches an
  `id_patterns` entry; its title starts with the filing prefix of `fresh_reader.py` or `new_machinery_review.py`; its
  check runs `fresh_reader.py holds` or `new_machinery_review.py`; its title or check names `roles/code_review.md`; or
  its kind is `review` and its title says a fresh read, a full-file read or review, or a code review. Its row reads
  `off`, "code review is paused". A ticket of another kind whose name holds READ or REVIEW, a kind-review ticket that
  is not a code review (an in-game walk), and a fix of a review tool are not held. Facts that hold neither the kind
  nor the title read `blind`, "could not look", and launch nothing. With the pause off, nothing is read and nothing is
  held. Measured 2026-11-27: the hand-named fresh read RIMMANDRAKE_READ_RERUN_IN_CHECKS_TREE_FIX_FRESH_ONCE matched no
  pattern and ran on SteveDesktop during the pause.
- **the-game-work-pause-holds-every-route-of-game-work.** While `game_work_pause.on` is true in `list_dispatch.json`,
  the lane starts no run for a ticket of game work: no Work launch, bundle lead or member, Codex lane run, or intake name of an old ticket with no home. The
  one reading is `game_work` (pure) through `_off`, which every route reads. A ticket is game work when its home is
  `game:<anything>`, or when `mod_work` reads it as one mod's work or it names a mod's files (`names`) and that mod is
  not in the advancing list (`mod_pipeline.advancing`, in `pipe queue` order and membership, read atomically with the
  pause setting via `control_settings.read_snapshot_and_advancing`). Its row reads `off`, "game work is paused", with the reason, why it is game work and the
  command that lifts the pause. A live run is not stopped. With the pause off (or no such key in a readable file),
  every row is as before. A setting that cannot be read, or a mod reading that cannot be made, holds the ticket and its
  row reads `blind`, "could not look", never "not game work". The Maturation Pipeline's own runs are not the lane's and
  are not read. Measured 2026-11-27 7:22 PM PST: after his order of one advancing mod, the lane started the work bundle
  `WB-game-direct-sun-20261128-032012` on a ticket of home `game:direct-sun` (a drawn tree shadow in
  CreatureBehaviors); `onboard_classes.game: off` stopped only the onboarding of old tickets.

- **the-game-work-pause-never-holds-pipeline-work.** A ticket whose home is `pipeline:` or `machine:`, an Ops alarm
  item (`OPS_*`), a live promise item (it holds a `--live` promise, or its promise broke), and a ticket of an advancing
  mod are never game work: they launch as before with the pause on, and the pause's own setting is not read for them,
  so even a setting that cannot be read holds no pipeline repair.
- **a-homeless-game-ticket-waits-during-the-game-work-pause.** Under the standing one-mod rule (his ruling of
  2026-12-02), a due unshaped ticket with no home (or `unplaced`) is held by the game work pause only when `game_work`
  reads it as a non-advancing mod's game work (paths or single-mod heading) or unreadable. A homeless ticket that is
  not game work runs; a `pipeline:` home runs; a `game:` home waits.
- **the-game-pause-command-writes-the-store-and-counts-the-held.** `list_dispatch.py pause game on|off|status [--why ...]`
  writes the game work pause in the control store (`ticket_lane.game_work_pause.*`; `since` stamped when it turns on from
  off, kept while on, cleared off) and no other setting; `pause on|off|show` keeps its present words for the code review
  pause. `status` prints the pause, its reason, its advancing mods and the count of tickets that the last applied tick
  held (`game_pause` in `reading.json`), or UNMEASURED when no reading holds that count. Shipped on, by the owner's order
  of 2026-11-27 (one advancing mod, FlowWorks; pipeline ticket cleanup first); only the owner or the Conductor window
  switches it off. The file-based writer (`set_pause` over `list_dispatch.json`) is gone (2026-12-11).
- **a-dead-lane-run-is-finished-and-its-clone-returned.** Each applied full tick runs `reap_dead_lane_runs` after its
  launches. A run record of this lane (`next_act_owner` list_dispatch) that reads `launching` past `LAUNCH_GRACE_S`, or
  `running`, and whose unit is inactive, failed or not found (`detached_helper.unit_reading` "dead") gets a dead clock
  in `state.json` (`reap.seen`). Once it has been dead `maturation_dispatch.DEAD_WAIT_S` (a run launched before this
  machine's boot at once: its own finish died with the machine), `maturation_dispatch.reap_dead`
  finishes it and starts its return (`reap_run`), the same rule as the Maturation tick's `slow_chores`; the next tick
  then offers its ticket again. A record of another owner, a run on another host (it is not judged from this machine,
  even when its record holds the host's own `dead`, copied by `remote_live_status`) and a finished record (`pipe stop --kill` records its kill as finished, which keeps its own path) are not touched.
  Measured 2026-11-28: the launch of 2:05 AM PST left its record `launching` with no unit, which held its clone and its
  ticket until the Conductor ran finish and return by hand at 2:57 AM PST
  (RIMMANDRAKE_REAP_DEAD_LANE_RUN_HOLDS_CLONE_AND_ITEM).
- **a-young-launching-record-is-not-touched.** A `launching` record inside `LAUNCH_GRACE_S` may not have its unit yet:
  the chore does not finish it and starts no dead clock for it, whatever clock an older tick left.
- **a-unit-that-cannot-be-read-finishes-nothing.** A unit whose state systemd cannot read (`unit_state` "unknown") is no
  proof of death: the chore finishes nothing for it, drops its dead clock and says "could not look" with the unit in
  `reading.json` (`reap`). A run-record folder that cannot be listed finishes nothing and is said the same way.
- **the-tick-runs-the-dead-run-chore.** The applied full tick calls the chore once, after its launches, and its lines are
  `reap` in `reading.json` and on the tick's printout. A dry tick and a run-now (`--only`) tick reap nothing
  (`reap` None). A chore that raises is a could-not-look line, never a lost tick.
- **a-direct-line-ticket-is-not-the-lanes.** A ticket that the Conductor works in his window (kind `direct` marked
  `mine`, a `DIRECT LINE:` note, or his own claim with its lease lapsed) gets no launch, no Shape run and no bundle, the
  same as an owed act (owner 2026-12-05, "Known work is done directly"; the
  [direct line](../2026-12-05-direct-line/boundary.md) page). A released direct line and a run's own lapsed claim are
  the lane's again.
- **an-open-direct-line-is-launched-once-by-one-worker.** An `open` direct line with no check gets one run with the
  short brief (the owner's card 2026-12-05, "I mark each line"). Once a run of it launched, or a run took it, it is
  never offered again; a launch that never started is no run, and the line is offered again.
- **a-done-alarm-item-with-a-clear-reading-clears-its-lane-stop.** When an alarm item (`live_repeats > 0`) has ledger
  state `done` and ops_watch's cleared note arrived since its newest ring (`alarm_facts.ring_clear`), the lane clears
  its own stop in `state.json` (moving prior `attempts` under `cleared` marked `auto: True` so `chain_depth` keeps them
  without creating a hand `chain_grant`, and clearing `close_refused` and `told*`), leaves no `stopped` row, launches
  nothing, and emits no `NEEDS CONDUCTOR` line. A `done` alarm item without ops_watch's clear note (e.g. sweep `kept`
  while the metric is still over its line) and non-alarm `done` items are not auto-cleared; a dry tick writes nothing.
  While open, a `reading_settled` alarm item whose plain close hits a stale-guard refusal (`is not the test shown
  failing`) waits in `alarm_clear_wait` and closes `--ring-class true-reading` once ops_watch clears, with no
  `close_fix` run and no `NEEDS CONDUCTOR` line. Measured 2026-12-07 19:02Z–19:46Z on
  `OPS_WORKER_CLONE_POOL_RESTORE_HMOQ_PBAL` (`RIMMANDRAKE_CLEAR_LANE_STOP_WHEN_ALARM_RING_ENDS_WITH_NO_FIX`).
  Test: `t_a_done_alarm_item_with_a_clear_reading_clears_its_lane_stop` and
  `src/RimMandrake/rimflow/selftest_list_dispatch_alarm_stop_clear.py`.
- **a-remote-run-is-classed-by-its-hosts-end-at-first-sight.** A lane run on another host (`host` in its record) is
  classed in `_runs` by the end its host reported, on the tick that first sees that end. `detached_helper.live_status`
  writes the host's end (`host_end`) into a new record. `_runs` reads that record again and classes it, not the
  running record that it read before. A host success is an ended run that counts. A kill is still a system end
  (KILLED) that voids the attempt. Found by trial C on 2026-12-11
  (`design/specs/2026-11-29-one-week-of-mods/trial_c_result.md`): the earlier record read UNCLASSED, which voided a
  success for good. The lost result is the 23-run fault of 2026-11-22..29, still possible after its repair in
  `failure_class`. In
  real use since 2026-11-29 no success was voided, 0 of 72 remote lane runs, because the Maturation tick's gather
  usually writes the host's end first. Test: `src/RimMandrake/rimflow/selftest_list_remote_end_first_sight.py`.

Later lists beside this page: `polish.md`.

- **scan-onboard-obeys-router.** A bound router permits old tickets to attach to an existing Claude lead; an old home without a Claude lead starts no independent Claude bundle. Same-tick Gemini and Codex sends take no duplicate Claude run. Without router binding standalone onboarding remains available. Tested by `selftest_list_dispatch.py::t_scan_onboard_obeys_router`.

- **scan-live-lane-cause-reads-work.** A lane-cause Work run or bundle still live after spending its offer remains visible as live Work and starts no second run. Tested by `selftest_list_dispatch.py::t_scan_live_lane_cause_reads_work`.

- **scan-judge-word-boundaries.** A judge ask extracts repository paths only at word boundaries, including Unicode words; compound words such as redesign/texture invent no path. Real missing paths remain stale. Tested by `selftest_list_dispatch.py::t_scan_judge_word_boundaries`.

- **scan-failed-bundle-members-wait.** When a bundle lead waits or fails before starting, its still-bundled members report the same wait or failure; unrelated rows and individual live or left-out readings retain their decisions. Successful starts preserve bundled members. Tested by `selftest_list_dispatch.py::t_scan_failed_bundle_members_wait`.

- **scan-pause-reads-once-per-gather.** Each gather shares one reading of each pause across ticket routes and the published pause counts, including unreadable settings. Review patterns compile once for the shared reading. The next gather refreshes both settings. Ticket holds and pipeline exemptions retain their meaning. Tested by `selftest_list_dispatch.py::t_scan_pause_reads_once_per_gather`.

- **scan-game-pause-has-one-decider.** `_game_paused` classes a ticket's game work once, by `game_work`, for intake tickets too: an unreadable mod reading holds the ticket blind (the could-not-look slot), never as a plain off, and a ticket that is not game work runs `game_work` once. Tested by `selftest_list_dispatch.py::t_scan_game_pause_has_one_decider`.

- **scan-gather-scans-the-ledger-once-per-question.** One gather asks the ledger for the bundle refusals and the ended runs at most once each (`onboard_facts` takes gather's answers), and `_read_next` builds its id set once. Tested by `selftest_list_dispatch.py::t_scan_gather_scans_the_ledger_once_per_question`.

- **scan-a-full-cfg-reads-no-shipped-settings.** A setting that the cfg holds is read from the cfg; the shipped settings (`load_cfg`) are read only for a key the cfg leaves out. Tested by `selftest_list_dispatch.py::t_scan_a_full_cfg_reads_no_shipped_settings`.

- **scan-gather-reads-each-mod-reading-once.** One gather reads each ticket's mod reading (`mod_work.reading`) once, whichever route asks: the ticket loop, a block's age, a parent, the join candidates, `old_facts` and `onboard_facts`. Tested by `selftest_list_dispatch.py::t_scan_gather_reads_each_mod_reading_once`.

- **room-is-published-before-launches.** An applied tick writes its gathered machine figures to `reading.json`
  before the router plan, Codex/Gemini step, router sends or Claude execution can start work. `machines_at` dates
  those figures; existing ticket rows, counts and their `at` stay until the final reading replaces them. With no
  previous reading the room-only reading is `partial`, with no ticket rows. A dry tick writes nothing. A run-now
  tick refreshes room without replacing the full lane's ticket date. The completed tick keeps the original room
  measurement date. Danger: the 2026-12-12 inline starts delayed room publication 21.5 minutes.
  Enforced by: `selftest_list_dispatch.py::t_room_is_published_before_launches`.

### Delayed remote finish

- **a-remote-contradiction-is-not-cached-as-an-end.** A remote record that reads dead while its host end still reads
  launching or running is not retained in the ended-record cache. A later host success is copied and classified
  as success on the next pass, with and without the cache. Existing cache entries are discarded on this repair.
  Test: `src/RimMandrake/rimflow/selftest_list_remote_end_first_sight.py::t_a_remote_contradiction_is_not_cached_as_an_end`.
