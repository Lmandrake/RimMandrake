# BOUNDARY: the control store and `pipe`, Design Version 0.1.0

Code: `src/RimMandrake/rimflow/control.py`, `src/RimMandrake/rimflow/pipeline_pause.py` (its reading of the store's
switches), `src/RimMandrake/rimflow/mod_owner_hold.py` (his hold as a file row, and the status line of a held or off
mod), and the two doors that ask `src/RimMandrake/rimflow/test_process.py`
(`launch_unit` here, `append` in `src/RimMandrake/rimflow/model.py`). This page says where the control store stops. A claim about the store
counts only if it quotes an entry here (`standing_rulings.md` §A boundary page before pipeline code). Written
2026-11-18 11:50 PM PST. Read fresh 2026-11-19 by `RIMMANDRAKE_READ_CONTROL_PAGE_FRESH_BEFORE_CODE_IS_CUT`: 4 holes
added. Code cut to it 2026-11-19 by `RIMMANDRAKE_CUT_CONTROL_STORE_TO_PAGE_ARGV_READER_GOES`. "Tested by" names today's test in `selftest_control.py`; each promise also has a test of its own name there, and
`./publish` refuses a promise without one (`src/RimMandrake/Utils/boundary_check.py`).

## ACCEPTS (the only inputs the store is built for)

The ledger's `append` writes whole criterion text inline when an `implemented` event fits. An oversize event can keep
long criteria in the fulltext store with bounded previews on the ledger (`selftest_model.py`, `selftest_prooflint_at_filing.py`).

- **launch-through-one-door.** A launch is `launch_unit(args, spec)`. `args` are systemd-run's arguments: its
  options, `--`, then the payload; they are never read. The unit's name is the field `spec["unit"]`, and `spec` names
  one of the 9 launch families. Only `launch_unit` writes `systemd-run`: an `args` that starts with it, or has no `--`,
  is refused by name and never run.
- **one-name-one-run.** A unit name is one run. A launcher that uses one name for every run says `reuse_name` (the
  stop-resume sweep and the testq wake do). Any other name that has run is refused as DUPLICATE, so a left-open run
  is continued once. Each launch is its own call: two threads launching one name in the same instant are outside.
- **a-launch-names-its-mods.** A launch is checked against the mods its spec names and no others. A hand-launched
  detached helper names none unless it passes `--env RM_CONTROL_MOD=<Mod>`: 98 of 98 detached runs in the store
  named none [measured 2026-11-19], 6 of them on FeverWood design tickets while he held FeverWood.
- **scope-names.** `all`, a mod in the pipeline, `stage:S`, `item:ID`, `family:F`, `role:R`. A wrong name is refused
  with the nearest names. `pipe queue` and `pipe grant` take a mod and refuse any other scope (slice review 4, 20).
  `pipe off` and `pipe on` also take a mod not yet in the pipeline whose shipping folder exists
  (`src/RimMandrake|RimStarWars|RimUtinni/<Mod>/About/About.xml`), so an admitted mod is switched off before it is
  seeded (WreckedMachines, 2026-11-19, read "no mod in the pipeline"; item
  `RIMMANDRAKE_HOLD_NEW_CONCEPT_DISABLED_DESIGNER_CHAINS`).
- **stop-target.** A scope, or one unit named `rm-...` with or without `.service`. A unit with another name (the
  testq wake) is named `unit:NAME`. Exactly one stop mode.
- **why-on-every-write.** Every command that changes something carries `--why`. A granted look carries his words;
  lifting his hold carries his words or the Conductor's lift (below).
- **his-hold-as-a-file-row.** His hold is a row (mod, date, his words) in the store, written by `mod_owner_hold.py
  hold|lift|allow-design` with his words (a lift may instead be the Conductor's, below). `mod_owner_hold.json` is its mirror: the store rewrites it after each of
  those writes (`mod_owner_hold.py mirror` rewrites it by hand), and a clone publishes it. A file row the store lacks
  (a hand edit, a clone not yet synced) is learned into the store by `pipe init --import` or the next mirror; a mod the
  store already holds keeps the store's words. The import may be run any number of times. Added 2026-11-19 by
  `RIMMANDRAKE_BUILD_HOLD_FILE_MIRROR_HE_SAID_COMMISSION_ALL`.
- **plain-paths.** Paths of clones and of the store are made of letters, digits, `-`, `_`, `.` and `/` (259 of 259
  pool clone names [measured 2026-11-19]). A launch with a `$` in one is refused by name before it is admitted. A
  deadline is 1 whole second or more.
- **one-machine.** One user on one Linux machine, the store on its ext4 disk, units under that user's systemd.

Anything else is outside. Some outside inputs are refused by name today; refusing the rest is owed work.

## DOES NOT SURVIVE (not promised; where the store notices, it says so and stops)

- **two-failures-at-once.** A kill that fails while the cgroup also cannot be read. A failed escalation while a second
  kill finishes the same run.
- **cgroup-folder-that-cannot-be-listed.** Linux does not do this for our own user's units: 0 of 66 folders under
  `user.slice` failed to list, and every `cgroup.procs` under our `user@1000.service` was readable [measured 2026-11-19].
  If one ever could not be listed, the kill's walk skips it and reads its processes as none: a folder made
  unlistable on purpose read `empty` (finding 16 of RIMMANDRAKE_FIX_SLICE_REVIEW_TWENTY_FINDINGS_QUEUE_FIRST, 2026-11-19).
- **hand-command-in-a-run's-own-second.** A `pipe void` typed in the instant between a judge's start and its
  reservation. The held look is freed when that judge's process ends.
- **deliberate-bypass.** An agent that calls `systemd-run` by hand. The store is not a security wall.
- **launch-code-in-a-new-shape.** The census of launch sites finds a list whose first word is `systemd-run`; one
  built another way is not seen.
- **corrupt-or-lost-store.** It is not repaired. Nothing launches (a promise below) and `pipe doctor` names the fix.
- **a-store-locked-over-3-seconds.** The command says it could not look and exits 3. A unit kill does not wait.
- **a-unit-launched-with-its-suffix.** A `spec["unit"]` ending in `.service`. `pipe stop` strips the suffix, so
  the stop order is written for the bare name and that run's hook never sees it (finding 14 of
  RIMMANDRAKE_FIX_SLICE_REVIEW_TWENTY_FINDINGS_QUEUE_FIRST, run on real systemd 2026-11-19). No launcher writes one:
  every `launch_unit` call site builds a bare name, and 0 of 170 runs in the live store carry the suffix
  [measured 2026-11-19].
- **an-old-counter-journal.** The old `pipeline_control` journal (`control.jsonl` in its control folder) changed
  after its import, unreadable at `pipe init --import`, or holding a `pc_` count act that `pipe undo` is asked to
  reverse. Then a changed count is imported on top of the first import, a failed import still exits 0, and the `pc_`
  undo reports success while the store's count is unchanged (findings 9, 10 and 11 of RIMMANDRAKE_FIX_SLICE_REVIEW_TWENTY_FINDINGS_QUEUE_FIRST, each reproduced on a
  throwaway store 2026-11-19). No such journal exists on this machine, and the only code that writes one is that
  `pc_` undo [measured 2026-11-19].
- **a-permit-sync-overtaken-by-off-all.** A permit sync that read ON, then `pipe off all` commits and removes the
  permit, then the first sync writes it back; two syncs at once may also share one temp file (finding 12 of RIMMANDRAKE_FIX_SLICE_REVIEW_TWENTY_FINDINGS_QUEUE_FIRST,
  forced by a hook on a throwaway store 2026-11-19). Admission still refuses in the store: only a drop-in-gated
  unit could start in that instant.

Rare failures the code handles today but does not promise to (owner card 2026-11-19, `standing_rulings.md` §A
boundary page before pipeline code, Decision 4: a rare failure is listed here, not fixed and not reviewed):

- **a-fork-while-a-kill-fails.** `systemctl kill` fails and a child forks before the fallback kill (review claim 2.4).
  Today the fallback reads the cgroup again (be673ed895).
- **a-lock-while-a-killed-run-ends.** A kill made on a locked store is booked later, and the run ended in between
  (claim 3.2). Today it is booked by run id (53cb713db1).
- **a-keyed-kill-repeated-on-a-locked-store.** `stop --idem` sent again while the store is locked (claim 3.3). Today
  the replay is read before the kill (53cb713db1); a second SIGKILL to a dead run changes nothing.
- **two-timers-in-one-second.** Two escalation timers of one run come due in the same second (claim 3.5). Today the
  run is reaped once (53cb713db1, 9a8593dc91).
- **a-child-cgroup.** No pipeline unit sets `Delegate=`, so no unit has a child cgroup [measured 2026-11-19, grep of
  `src`]. Today the kill reads the whole subtree (53cb713db1; claim 3.8).
- **a-path-with-a-space.** Outside plain-paths (claim 3.10). Today hook paths are quoted (53cb713db1).
- **a-permit-write-that-fails-after-admission.** The permit's folder cannot be written in the instant after a run is
  admitted. The launch raises and its run waits for `reconcile`, which closes it abandoned.
- **two-threads-one-name.** Outside one-name-one-run (claim 2.1). Today each admission gets its own run id
  (be673ed895).
- **a-crash-between-the-hold-and-its-mirror.** The process dies after the store commits his hold, lift or allowance
  and before the file is rewritten. The store binds; the file is stale until the next mirror; `pipe doctor` prints the
  drift and its fix (`mod_owner_hold.py mirror`). No alarm is raised.
- **a-forged-conductor-window.** A process that sets `AGENT_SEAT=BENCH` and clears `RM_ROLE_UNIT` itself passes
  conductor-lift-only-from-its-window. The seat is a mark, not authentication; no launcher in this estate writes that
  pair into a run [measured 2026-11-19: `detached_helper.py` and `role_clones.py` set `RM_ROLE_UNIT` on every launch].
  No fix (owner 2026-11-19: a rare failure gets none).
- **a-crash-between-the-digest-note-and-the-lift.** The process dies after the Conductor's `delegated: scope` note
  is written and before the store lifts. His digest shows a lift that did not happen; the mod stays held, and the
  next lift notes again and lifts. No fix (a split-second crash).
- **a-run-record-unreadable-right-after-its-kill-mark.** `reap_detached` reads the detached run's record just after
  `mark_killed` wrote it in the same call; if that read fails, the `-return` unit gets this machine's dispatcher state
  dir and seat BENCH instead of the record's (could-not-look lint read, 2026-11-19,
  `RIMMANDRAKE_READ_ONLY_FILES_THAT_FAILED_PILOT_FOUND_ZERO`). No fix (owner by card 2026-11-19: a rare failure gets none).

## PROMISES (each one is owed a test of the same name)

- **off-blocks-starts.** After `pipe off` returns, nothing that had not begun can begin. Tested by `t_race`.
- **a-design-only-switch-admits-the-designer-alone.** `pipe off <Mod> --design-ok` writes the mod's control switch with a
  design-only allowance (`extra.design_ok`). Admission, the start check, `blocked` and the cancel at `off` let through
  the mod's Designer (family `role`, a role of `DESIGNER_ROLES`: Designer, DesignerCodex; `design_passes`), and
  `role_launch.owner_held` and `pipeline_held` do not hold it (the hold row of `mod_holds` and the pause entry of
  `pipeline_pause.store_entries` carry the allowance). Every other run of the mod (a build, a deploy, an in-game run,
  another role) is refused as before, and `pipeline_pause.blocks` still reads the mod paused. A plain `pipe off` over it
  drops the allowance and cancels an admitted Designer; `--design-ok` on a scope that is not one mod is refused. His
  owner hold is never opened by it, whatever its row carries. Why: a switch on the whole mod refused the Designer too
  (DirectSun, `design/concepts/DirectSun/admission_proposal.md`), and the Conductor lifted the switch by hand for design
  text (act ct_000302). Item RIMMANDRAKE_BUILD_DESIGN_ONLY_SWITCH_DESIGNER_STOPS_WITH_BUILDS. Tested by
  `t_a_design_only_switch_admits_the_designer_alone`.
- **a-conductor-launch-passes-all-off-by-its-own-act.** A launch spec that carries `despite_off` (the Conductor's
  WHY, from `detached_helper.py launch --despite-off`) passes the control-layer off of `all` and of the run's own family
  at admission, at the start check and at a later off's cancel (`despite_off_passes`). Admission writes one act of kind
  `despite_off` on `unit:<unit>` that names the offs it passed; no switch moves, so a tick's launch beside it is still
  refused. His owner hold, the one-mod rule and every narrow off (a mod, a game, an item, a unit, a stage, a role) still
  refuse it. Admission refuses a `despite_off` spec from a launched run (`RM_ROLE_UNIT` set). Why: a hand launch was
  refused by `all` off (2026-11-29 12:03 PM PST), so the Conductor switched `all` on, launched and switched it off, and
  in those two gaps the ticket lane started two runs his order had stopped. Item
  RIMMANDRAKE_LET_CONDUCTOR_LAUNCH_PAST_ALL_OFF_LANE_LEAKED_TWO. The launcher's half: `detached_helper.py launch
  --despite-off "<why>"` from the Conductor window (or the owner) keeps WHY on the run's record and hands it to control
  in the launch spec (`hand_off_pass`, `control_spec`); a launch on another host carries the flag to that host's
  launcher (`run_host.plan`); a launched run (`RM_ROLE_UNIT`), another seat, or a program's launch (`--by-program`)
  with the flag is refused before any start (`t_a_conductor_hand_launch_passes_all_off_and_a_helper_is_refused` in
  `src/RimMandrake/rimflow/selftest_detached_helper.py`). Tested by `t_a_conductor_launch_passes_all_off_by_its_own_act`.
- **an-ordered-fix-passes-its-mod-off-by-its-own-act.** A launch spec that carries `ordered_fix` ({why, by}: the
  Conductor window's or the owner's order, from `detached_helper.py launch --ordered-fix "<why>"`) passes the
  control-layer off of the mods the spec names, of `all` and of its own family, and the one-mod rule, at admission and
  at the start check (`ordered_fix_passes`, `blocking_run`). Admission writes one act of kind `ordered_fix` on
  `unit:<unit>` that names who ordered it, why and the offs and rule it passed; no switch moves. Inside that run a gate
  (./tweak, the fresh reader) gets the same order from the run's admitted spec in the store (`gate_order`, by
  `RM_DETACHED_UNIT`/`RM_ROLE_UNIT`), only for the mods the spec names; a principal's hand WHY passes the same way; a
  launched run's hand WHY is refused with the path to pass. Each gate's pass is its own `ordered_fix` act
  (`record_order_pass`). A run with no order, or an order with no WHY, is refused as before; a standing hold, his owner hold and every
  narrow off (an item, a unit, a game, a stage, a role) still refuse it; admission refuses an `ordered_fix` spec from a
  launched run (`RM_ROLE_UNIT` set). Why: on 2026-12-05 the owner ordered a two-line FlowWorks guard landed while `pipe
  off FlowWorks` (act ct_000395) stood, and the launcher, ./tweak and the fresh reader each refused it. Item
  RIMMANDRAKE_LET_ORDERED_FIX_PASS_GATES_ON_SWITCHED_OFF_MOD. The launcher's half: `hand_order_pass` refuses the flag
  from a launched run, another seat or a program's launch before any start, and `control_spec` carries the order; a
  launch on another host carries the flag (`run_host.plan`) (`t_an_ordered_fix_launch_passes_its_mod_off` in
  `src/RimMandrake/rimflow/selftest_detached_helper.py`). Tested by `t_an_ordered_fix_passes_its_mod_off_by_its_own_act`; standing holds by
  `selftest_whole_jobs.py::t_hand_send_order_never_passes_standing_or_owner_hold`.
- **an-order-covers-the-mods-its-brief-names.** A hand launch from the Conductor window (or the owner's) whose brief
  names files of a mod that `pipe off <Mod>` holds (a repo path `src/<Tier>/<Mod>/...` or `design/concepts/<Mod>/...`,
  read by the fresh reader's own `_mod_of_rel`), with no `--ordered-fix`, prints a NOTE at launch that names the
  mod, its off, that the launch's own launch order passes it (promise a-conductor-launch-is-its-own-order), and the
  Conductor window's hand read (`fresh_reader.py read --ordered`) for an off with his words; a mod he holds is
  named too, with or without an order. The launch goes on either way. A hold store that cannot be read is said, never
  read as no off; a program's launch and a launched run get no note (`brief_off_note`). With `--ordered-fix` the
  order carries the brief's mods (`ordered_fix.mods`), and `gate_order` covers them besides the mods the spec names, so
  the gates inside a run whose spec names no mod (a direct line) pass the off. Why: three workers on 2026-12-14 landed
  a fix on a switched-off mod (GimmeSomeSlack, LeaningScrub) and could not run their own fresh read, and the
  Conductor read each by hand (acts ct_001064 to ct_001074); the lesson of 2026-12-05 did not prevent it, and the one
  ordered direct line of that night carried an order that covered no mod. Item
  RIMMANDRAKE_MAKE_DETACHED_HELPER_PY_LAUNCH_FROM_THE_CONDUCTOR. The launcher's half is
  `t_a_brief_naming_an_off_mod_is_said_at_launch` in `src/RimMandrake/rimflow/selftest_detached_helper.py`. Tested by
  `t_an_order_covers_the_mods_its_brief_names`.
- **a-conductor-launch-is-its-own-order.** A hand launch from the Conductor window (or the owner's) with no
  `--ordered-fix` and no `--by-program` IS the order of the run's own fix: its record and control spec carry
  `launch_order` ({why, by, mods}: WHY is "Conductor launch: " and the direct line's one-line job or the item's title,
  `mods` the brief's mods) (`detached_helper.launch_order`). Inside that run `gate_order` gives ./tweak and the fresh
  reader that order, marked `auto`, for the spec's and the brief's mods, so the run's own fresh read of a fix on a
  `pipe off <Mod>` mod passes; each pass is an `ordered_fix` act marked `launch_order`. Admission, the start check and
  a later off never read `launch_order`: a launch that admission refused before is refused now, with the same path.
  An auto order never passes an off that carries his words (`pipe off --owner-said`, `ordered_fix_passes`); his owner
  hold, every narrow off, a launch from another seat or a launched run, and a program's launch get no pass. Why: two
  runs that the Conductor window launched on 2026-12-15 (Pyrelands, LeaningScrub) ended `FRESH READ: NOT RUN` for want
  of the flag, and the Conductor ordered each read by hand (both offs carry his words, so only `--ordered-fix` passes
  them, measured on Archmagi's copy rev 1139). A launch that the router places on another host gets its launch order
  from that host's launcher, by the same rule: the remote command carries the caller's `RM_ROLE_UNIT`
  (`run_host.plan(role_unit=)`), so a launched run's launch gets none there, as here (an ssh login carries no
  environment, and before this the host read every `--seat BENCH` launch as the Conductor window's). A launch order
  whose spec and brief name no mod (a direct line whose brief names no repo path) covers the mods of the files that
  the run's fresh reader reads (`gate_order(own_fix=True)`; the fresh reader only, never ./tweak). A launch order is
  no order to assert (`conductor_assert.authority`: only `--ordered-fix`). Items
  RIMMANDRAKE_A_WORKER_THE_CONDUCTOR_WINDOW_LAUNCHES_ON_A_PIPE, RIMMANDRAKE_THE_CONDUCTOR_S_LAUNCH_ORDER_OF_5A1EF942F55E.
  The launcher's half is `t_a_conductor_launch_carries_its_own_order_for_its_gates` and
  `t_a_launch_on_another_host_carries_the_order_of_its_caller` in `src/RimMandrake/rimflow/selftest_detached_helper.py`;
  the assertion's half is `t_only_the_conductor_or_its_order_asserts` in
  `src/RimMandrake/rimflow/selftest_conductor_assert.py`. Tested by `t_a_conductor_launch_is_its_own_order`.
- **every-gate-reads-the-run-order-and-says-what-it-covers.** A look of `judge_beside.py` inside a run whose order
  (an ordered fix or a launch order) covers the look's mod passes that mod's control off by the order, and the pass is
  one `ordered_fix` act (`blocked_with_order`, gate `judge_beside`). A gate (./tweak, the fresh reader, the look)
  inside a run whose order does not cover the mod names what the order covers (`order_gap`), never the launch flag as
  if the run carried no order; a run with no order is refused as before. The launcher's half: the brief's mods also
  count a mod folder written with its trailing slash (`src/RimMandrake/Ignition/`) and a switched-off mod named in
  prose by its name or its CamelCase words, any case (`Gimme Some Slack`; `ignitions` names no mod) (`brief_mods`,
  `_names_mod`); a launch with `--ordered-fix` whose order covers no switched-off mod while some are off prints a
  WARNING that names the offs; the record that this machine keeps of a run launched on another host carries the order
  (`HOST_RECORD_PASSES`: `ordered_fix`, `despite_off`, `despite_park`)
  (`t_an_ordered_fix_covers_the_mod_its_brief_names_and_rides_the_remote_record` in
  `src/RimMandrake/rimflow/selftest_detached_helper.py`, and `t_ordered` in
  `src/RimMandrake/rimflow/selftest_judge_beside_despite_hold.py`). Why: three ordered runs on SteveDesktop on
  2026-12-15 (1797348177, 1797348499, 1797348384) had their fresh reads and looks refused by the mod's `pipe off`:
  their orders covered no mod, the looks never read an order, the refusals told the workers they carried none, and
  Archmagi's records held no trace of the flag. Item RIMMANDRAKE_A_HAND_LAUNCH_WITH_ORDERED_FIX_THAT_RUNS_REMOTE.
  Tested by `t_every_gate_reads_the_run_order_and_says_what_it_covers`.
- **a-refusal-names-the-ordered-fix-path.** A refusal that an ordered fix would pass names that path. Admission adds
  `ORDER_PATH` (the launch flag `--ordered-fix "<why>"`, and the hand flags of ./tweak and the fresh reader) to the
  refusal of a run with no order, when the refusing row is a control off of `all`, of the run's family or of one of
  its mods, or the one-mod rule's row (`order_path`). A refusal that no order passes (his owner hold, a narrow off)
  does not name the path. ./tweak and the fresh reader add the same text to their refusals (their own promises). Why:
  on 2026-12-05 the launcher refused two fixes that the owner had ordered (FlowWorks "OFF", the Oddu "NOT ADVANCING")
  and named only how to switch the mod on; after the flag was built (`ac5ca8b0c949`) it stood in no refusal and on no
  Conductor card. Item RIMMANDRAKE_REPLAY_THREE_WEEKS_OF_CRISES_AGAINST_CONDUCTOR_NOW_CODEX_SECOND. Tested by
  `t_a_refusal_names_the_ordered_fix_path`.
- **one-admission-point.** Every pipeline launch site goes through `launch_unit`, and a site that does not turns the
  selftest red. Tested by `t_sites`.
- **his-hold-refuses-launch.** A launch that names a mod he holds is refused, with his words, until he or the Conductor lifts it.
  `pipe on all` never lifts it. A new hold after a lift holds again. Tested by `t_owner_import`, `t_scope`.
- **three-named-stops.** `pipe stop` is `--write-now`, `--at-easy-spot` or `--kill`. With none named it uses
  at-easy-spot and says so. A live write-now order becomes a kill at its deadline. Tested by `t_stop`.
- **stop-reaches-the-agent.** A writing stop order is shown to the running agent after its next tool call, from the
  run's own clone. If the order is withdrawn, the hook tells the agent when the stop's void still applies and a
  counted result needs a fresh run. Tested by `t_stop_reaches_the_agent`, `t_stop`, `t_hooks_in_run_clone`. Drilled on a real
  `claude -p` (sonnet) in a throwaway unit by `control_agent_drill.py`: it heard `--at-easy-spot` 3.1 s and
  `--write-now` 3.8 s after the order, wrote its note and ended by itself 10-11 s after it [measured 2026-11-19].
- **kill-verified-dead.** `--kill` sends SIGKILL to the run's whole process group and its claude scope at once. It
  reports "killed" only after every process is seen gone. A survivor is reported and nothing is recorded killed. (His
  words, 11:28 AM.) Tested by `t_kill_verified_dead`, `t_stop`, `t_stop_review_fixes`.
- **kill-works-without-the-store.** `pipe stop <unit> --kill` kills by unit name when the store is locked or
  unreadable. Tested by `t_review_claims_round_two`.
- **killed-run-needs-no-hand-step.** A killed detached run's record is closed and its clone returned by the command.
  Tested by `t_killed_run_needs_no_hand_step`, `t_kill_bookkeeping`.
- **stopped-run-spends-no-trial.** A stopped or voided run charges nothing, in the store and in the dispatch books.
  Tested by `t_stopped_run_spends_no_trial`, `t_stop_review_fixes`, `t_void_books_by_run_id`.
- **look-charged-only-on-a-verdict.** A granted look is held before its judge runs and charged only on a valid
  verdict. Of two judges racing for the last look, one gets it. A judge that dies gives it back, even if its PID
  remains as a zombie or is reused. An unstarted admission also recognizes a dead launcher. Rows written before
  process identity was recorded can only check PID liveness. Tested by `t_look`, `t_coverage_look`,
  `t_dead_holders_do_not_keep_a_reservation_or_an_admission`.
- **void-gives-back-once.** A voided run's charges come back exactly once. Tested by `t_look`.
- **void-never-moves-a-stage.** A void moves no stage. `pipe show` flags a stage that advanced on a voided run, and
  flags no other run. Tested by `t_void_stage`.
- **unreadable-store-launches-nothing.** With the store missing, corrupt or locked, nothing launches. `pipe show`
  says `CONTROL UNREADABLE` with the cause, or `STORE LOCKED` before the last saved state. Tested by `t_unreadable`.
- **show-on-stevedesktop-reads-archmagis-copy.** On SteveDesktop (`control_snapshot.use_snapshot`), `pipe show` prints
  the switches and the revision of Archmagi's pushed copy, as `pipe why` and the hold readers do, never the switches of
  SteveDesktop's own store, and a design-only off still reads design-only. A copy that is missing, unreadable or stale
  makes each mod's switch read UNMEASURED, never ON. Before the fix, `pipe show` printed MachineLooks ON from the local
  store at rev 39 while `pipe why` read OFF (2026-12-05). Tested by `t_show_on_stevedesktop_reads_archmagis_copy`.
- **gates-on-stevedesktop-read-archmagis-copy.** On SteveDesktop (`control_snapshot.use_snapshot`), the switch read
  of every door (`control.blocking`: `blocked`, `pipe why`, admission, the start check, the fresh reader, `./tweak`), the
  one-mod rule (`one_mod_rule.not_advancing`) and the pause reader (`pipeline_pause.store_entries`) read Archmagi's
  copy: its switches and its advancing list. A hold, an off or an advancing list that only SteveDesktop's own store keeps
  refuses nothing. The local store's stops of its own runs (`item:`, `unit:` scopes) still bind beside the copy. A copy
  that is missing, unreadable or stale raises Unreadable, never falls back to the local store. On Archmagi the store's
  own rows bind as before. Before the fix, SteveDesktop's store kept his Graffiti hold (ct_000030) after the Conductor
  lifted it on Archmagi (ct_000630), and the launcher and the fresh reader there refused Graffiti work (2026-12-05).
  Tested by `t_gates_on_stevedesktop_read_archmagis_copy`.
- **archmagis-game-hold-never-binds-on-stevedesktop.** A `game:` switch scope carries a machine-local game letter
  (`game:a` on Archmagi is ArchBig; `game:a` on SteveDesktop is Steve1). On SteveDesktop (`control_snapshot.use_snapshot`),
  `_switches_of_copy` excludes `game:` rows from Archmagi's copy, so an ArchBig or ArchSmall hold on Archmagi never
  blocks Steve1 or Steve2 in `blocking`, `game_held`, `game_lock.pipe_hold`, `game_instance.hold_refusal`, or `pipe show`.
  SteveDesktop's own local `game:` switches (`LOCAL_SCOPES` includes `game:`) still bind on SteveDesktop, even when
  Archmagi's copy is stale, while non-`game:` scopes still read Archmagi's copy and raise Unreadable when the copy is
  stale. Before the fix, `pipe off game:ArchBig` (act ct_000944) refused `rw_game.sh down` on Steve1 and ended testq job
  J20261211T221839Z-28e13b.a1 as INVALID/DEPLOY (2026-12-11, HARNESS_REPAIR_CAUSE_4847DE7F). Tested by
  `t_archmagis_game_hold_never_binds_on_stevedesktop`.
- **probe-never-lies.** A failed `systemctl` call, an unreadable store or an unreadable `cgroup.procs` file is
  reported as "could not look". A failed `systemctl` call keeps its whole cause. It never reads as "nothing there".
  `pipe doctor` on a store whose write lock is held says locked and exits 3,
  never ok (slice review 17). Tested by `t_probe_never_lies`,
  `t_review_round_four_p1`.
- **same-command-twice.** A void, a settlement, an import or a keyed command sent twice has the effect of once.
  Tested by `t_same_command_twice`, `t_look`, `t_scope`, `t_owner_import`.
- **why-names-a-list-tickets-row.** `pipe why <ticket>` gives a list ticket the ticket lane's newest row for it: when the
  tick wrote it, its decision and its why (a ticket that the switch `ticket_lane.claude_for_mod_builds_only` holds for
  Gemini room says so; item RIMMANDRAKE_ROUTE_LIST_TICKETS_TO_GEMINI_CLAUDE_KEEPS_MOD_BUILDS). A name with no row, or a
  reading that cannot be read, is read as a mod, as before (`list_dispatch.ticket_line`, the lane's one reader of its reading).
- **every-change-is-an-act.** Each change is one record: who, when (Pacific), why, before, after. A write prints at
  most 3 lines. `pipe undo` reverses an act or refuses with the later acts in its way. Tested by
  `t_every_change_is_an_act`, `t_verbs`, `t_accounts`.
- **before-is-read.** `pipe log` prints each act's before beside its after. `pipe undo` of an OFF puts back the switch
  row its before held: an off laid over an earlier off undoes to that earlier off (its why and act), not to ON. A
  count, limit or grant is undone by a compensating act, never by writing its before back: that before is a snapshot,
  and writing it back would erase what was counted since. Added 2026-11-19 by
  `RIMMANDRAKE_USE_OR_DROP_ACT_BEFORE_VALUE_NOBODY_READS` (the before was written and read by nothing). Tested by
  `t_before_is_read`.
- **binds-at-once-from-any-clone.** An act binds when its command returns. It needs no git, publish or tick. Tested
  by `t_clones`.
- **verbs-answer-in-a-second.** A `pipe` verb usually answers in under 1 second on this machine: "usually" is each
  verb's own 95th-percentile time over its calls in `t_verbs` (`p95_of`), not every call. Tested by `t_verbs`.
  The time is the call's OWN time (`pipe_own`): wall time less the time its process waited for a CPU (the kernel's
  `run_delay`, `/proc/self/schedstat`). The promise is about the speed of `pipe`, not the load of the machine: on
  2026-12-06 load 16 to 20 read a 0.2 s verb at 3.2 to 3.7 s of wall time, the check was red on origin/main and held two
  publishes for about an hour each. A verb that sleeps, waits on git, a clone or a test door, or burns CPU still reads
  slow (that time is not `run_delay`): a planted sleep of 1.1 s reads RED in `t_verbs` on any load. If the kernel gives
  no `run_delay`, the call's own time is its wall time.
  The timed `why` names a mod that only the test's store knows (`ProbeMod`): `pipe why <real mod>` reads that mod's
  in-game state from the real repo, and a mod mid-visit costs about 70 git reads (1 to 4 s, measured 2026-12-06 for
  Graffiti), an input the test does not control. Readings, 2026-12-06, 28 CPU burners on top of load 17 to 43: old
  wall-time check RED (p95 9.7 s, max 15 s); this check GREEN (worst p95 0.42 s, max 0.63 s); the same check RED with
  a 1.1 s sleep planted in `control.main` (p95 1.17 to 1.24 s).
- **queue-order-is-the-store's.** `pipe queue` sets the order the tick advances mods in, and every view of the
  queue reads it (`pipeline_control.py show` too: slice review 18). Tested by `t_queue`.
- **counts-and-limits-are-adjustments.** `pipe set`, `add`, `reset` and `limit` write a change at a moment; a run
  that finishes afterwards still counts. A look count binds at admission as it reads: a look `pipe set|add` gives
  back can be reserved, and an undone look grant reports the balance admission reads (slice review 7, 8).
  `subjects(res)` lists exactly the accounts holding a live adjustment of `res`, for a reader that judges many in one
  read (`testpilot_route.routed`). Tested by `t_accounts`.
- **a-test-never-touches-the-live-store.** Tested by `t_stop_review_fixes`.
- **a-test-process-starts-no-real-unit.** A test process is defined in one place, `rimflow/test_process.py`: a
  program named `selftest*.py` or `run_selftests.py`, a process with `RM_UNDER_SELFTEST`, or any descendant of one.
  `launch_unit` from a test process, with no runner of its own, is refused before `systemd-run`. A unit of the `probe`
  family (a drill's throwaway) and a launch that passes `runner=` go through. On 2026-11-21 a selftest's helper with a
  clean environment reached the real launcher: two real runs and real items on a fixture mod.
- **a-test-process-never-writes-the-real-ledger.** `model.append` from a test process refuses a write into the ledger
  of the checkout that the code is in, before any byte. A ledger of the test's own (a path, `RIMFLOW_LEDGER`, a
  rebound `model.EVENTS`) takes the event.
- **ended-run-is-recorded-ended.** A unit that ends by itself is recorded ended: its end receipt runs the first
  `control.py` still on disk (the run's clone, the launcher's, then the seat clones'), and its start check the first of
  the launcher's, the run's clone's, then the seat clones', so a clone returned before the receipt does not leave its
  run `started`. A run whose receipt still never ran (systemd reads its unit gone)
  is ended by `pipe doctor`, its stop orders done; a unit systemd cannot read is left started and named UNREADABLE.
  `ops_watch` reads `flow.ghost_runs` every run and alarms on any (`RIMMANDRAKE_END_GHOST_RUN_RECEIPT_NEVER_RAN_LUVL`). Added 2026-11-19 by
  `RIMMANDRAKE_END_GHOST_RUNS_STORE_SAYS_STARTED_SYSTEMD_GONE` (4 runs stayed started for good). Tested by
  `t_end_receipt_outlives_its_clone`.
- **start-check-runs-the-admitting-code.** A unit's start check (ExecCondition, the `condition` verb) runs the
  launcher's `control.py` first: the code that admitted the run. It never runs a run clone's older copy while the
  launcher's is on disk. systemd runs the start check before ExecStart, so before a role clone's `./sync`. Added
  2026-11-28 by `RIMMANDRAKE_FIX_ROLE_START_CHECK_RUNS_STALE_CLONE_CODE`: the Designer clone stood 153 commits behind,
  its `control.py` did not know `pipe off --design-ok`, and it refused 22 admitted Designer starts on DirectSun; a
  refused unit never reaches `./sync`, so the clone stayed stale. A mod that is plain `pipe off` still refuses its
  Designer at the start. Tested by `t_start_check_runs_the_admitting_code`.
- **permit-never-ghosts.** The containment permit beside the store follows every `all` switch, from `pipe`, `pipe stop
  all`, `pipe undo` or any caller of `switch()` (slice review 13), and every admitted launch re-writes it, so a timed all-off that lapsed by itself never leaves a
  drop-in-gated unit skipped while its run sits `admitted`. Added 2026-11-19 by
  `RIMMANDRAKE_FORECAST_ON_SHARED_PLANNER_DROPIN_MIRROR_DEADMAN`. Tested by `t_permit_never_ghosts`.
- **reused-name-runs-again.** A `reuse_name` launch is admitted again once its earlier run is over, and refused while
  that run is live. Tested by `t_reused_name_runs_again`.
- **deadline-is-wall-clock.** A write-now order's escalation timer is due at the wall-clock deadline the order
  states (`--on-calendar`, UTC, rounded up to the second), never after a monotonic count: on this WSL2 VM the wall
  clock jumps ahead of the monotonic one, and a 2-minute `--on-active` deadline fired 105 s late, a 30 s one 58.8 s
  late [measured 2026-11-19]. Added by `RIMMANDRAKE_DRILL_REAL_AGENT_WRITING_STOP_ONLY_STANDIN_TESTED`. Tested by
  `t_deadline_is_wall_clock`.
- **undo-disarms-escalation.** `pipe undo` of a write-now stop withdraws its order and disarms that order's timer,
  including when creation of the timer crosses the undo. Other orders keep their timers. If stopping the timer
  fails, the command reports it and the withdrawn order stays ineligible for escalation. Tested by `t_undo_disarms_escalation`.
- **next-fits-a-screen.** `pipe next` prints fewer than 1,500 characters: each start with its time and rule (five at
  most, then a count), one line per reason the other mods wait naming every mod, and each UNMEASURED part and role cut
  to one short line. `pipe next --full` prints the dispatch tree's text whole. An unreadable forecast is a failure
  named. Added 2026-11-19 by `RIMMANDRAKE_DRILL_REAL_AGENT_WRITING_STOP_ONLY_STANDIN_TESTED` (the default printed 3,894
  characters). Tested by `t_next_fits_a_screen`.

- **hold-file-mirrors-the-store.** `mod_owner_hold.py hold`, `lift` and `allow-design` write the store first, then
  rewrite `mod_owner_hold.json` from the store's rows of his hold (his order kept, his lifts recorded with his
  words, the Conductor's with `lifted_by CONDUCTOR`). A mirror never drops a row the store lacks: it learns it first. A second mirror changes no byte. `pipe
  doctor` says whether the file is in step. Tested by `t_hold_file_mirrors_the_store`.
- **his-hold-lifts-by-him-or-the-conductor.** Only `mod_owner_hold.py lift <Mod>` lifts his hold: with his words
  (`--said "<his words>"`) or as the Conductor's lift (`--per-ruling RIMMANDRAKE_ENACT_CONDUCTOR_MAY_LIFT_HOLD_NOT_HIM_ALONE
  --why "<reason>"`; owner, by card 2026-11-19: *"yes... but Conductor should also be able to lift a Hold. We work
  together, don't use me as a bottleneck alone."*). `pipe on <Mod>`, `pipe on all`, `pipe undo` of the hold, a lift
  with no or blank words, one citing another ruling, one with no or a blank reason, one carrying both his words and
  the ruling, a hand edit deleting the file's row and an import of that edited file each leave the mod held. A lifted
  mod still does not run while its readiness list is not READY (No mod runs forward on a broken pipeline, owner
  2026-11-19). Tested by `t_his_hold_lifts_by_him_or_the_conductor`.
- **conductor-lift-only-from-its-window.** The Conductor's lift is taken only from the Conductor window: seat BENCH
  (`AGENT_SEAT`, else `RIMFLOW_SEAT`) and no `RM_ROLE_UNIT`. From a launched run (a detached helper, a role run),
  another seat or no seat it is refused, writes no note, and the mod stays held. The Dispatch tick never calls a lift.
  Tested by `t_conductor_lift_only_from_its_window`.
- **conductors-lift-is-its-own-act.** The Conductor's lift is recorded as the Conductor's act, never as his words:
  the store act carries `per_ruling` the ruling's item and no `owner_said`; the mirror's `lifted` row says `lifted_by
  CONDUCTOR` with its reason and no `lifted_said`; a BENCH ledger note whose why starts `delegated: scope:` is written
  first, so his daily digest (`delegated_digest.py`, class scope) shows it. A lift whose note cannot be written lifts
  nothing. Tested by `t_conductors_lift_is_its_own_act`.
- **mirror-failure-is-an-alarm.** A mirror that cannot be written raises the alarm `control:owner_hold_mirror`, says
  ALARM and exits 5. It lifts nothing: a new hold holds from the store, the file is left whole, a lift lifts only the
  mod he named. The next mirror that is written clears the alarm. Tested by `t_mirror_failure_is_an_alarm`.
- **an-unseeded-mod-can-be-switched-off.** `pipe off <Mod>` on a mod with a shipping folder but no concept folder and
  no place on the advancing list writes its OFF row, which every hold reader (`mod_owner_hold.load`) and every launch
  check honours at once; `pipe on <Mod>` then lifts it. A name with neither a concept nor a shipping folder is still
  refused with the nearest names, and `pipe queue` and `pipe grant` still refuse an unseeded mod. Added 2026-11-19 by
  `RIMMANDRAKE_HOLD_NEW_CONCEPT_DISABLED_DESIGNER_CHAINS`. Tested by `t_an_unseeded_mod_can_be_switched_off`.
- **held-stays-held-across-the-mirror.** The shipped hold file, learned into an empty store and mirrored back, holds
  the same mods with the same words, dates and allowances, row for row. Tested by
  `t_held_stays_held_across_the_mirror`.

- **a-write-now-order-says-write-then-end.** The write-now order asks for the `LEFT OPEN:` note now (with
  `--publish`, which lands only the note's shard) and then the end of the turn; it asks for no `./publish` of code
  first. `WRITE_NOW_DEADLINE_S` is at least 10 times the longest measured order-to-end time (599 s), written beside
  it; the account end keeps its own `ACCOUNT_STOP_DEADLINE_S` (300 s), so an account at its line is not spent longer.
  Why: 3 of 6 write-now orders in the 7 days to 2026-11-26 ended in a kill at 300 s
  (RIMMANDRAKE_BUILD_STUCK_STOP_REPAIRS_HE_RULED_SIX part 8).

## LIFE CYCLES (a move not listed here is a defect)

- **run:** admitted → started → ended or killed. admitted → cancelled (an off came first), refused (at its start
  check), failed-to-launch, or abandoned (its launcher died). ended → killed only when a kill and the run's own end
  crossed. A name that never ran, or a `reuse_name` name whose run is over, may be admitted again under a new run id.
- **held look:** held → charged or released. charged → voided.
- **stop order:** pending → seen → done or escalated. escalated → back to pending or seen when the kill failed.
  On withdrawal, pending → withdrawn and seen → withdrawn_owed → withdrawn once the run's hook tells it.
- **switch:** on ↔ off, one row per scope and layer (ours, his). His layer moves only with his words, through
  `mod_owner_hold.py`, and each move rewrites his file's mirror. A timed off
  (`maturation_dispatch.py pause --until`) turns on by itself at its time, with no new act.

The acts' copy in git (`infrastructure/state/control/acts.jsonl`, written by a timer) has its own page:
`design/specs/2026-11-19-control-acts-export/boundary.md`.

Later lists beside this page: `polish.md` (outside claims, not fixed) and `next_version.md` (what 0.2.0 might add).
