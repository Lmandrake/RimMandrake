# BOUNDARY: the visit goes first (visit_first.py), Design Version 0.1.0

Item: `RIMMANDRAKE_RUN_OWED_VISIT_BEFORE_OLD_TICKETS_WAITED_DAY`. Why: from about 6 PM PST 2026-11-27, FlowWorks stood at
Stage 6 with in-game visit 14 owed, and 12 work-bundle sessions on old FlowWorks tickets ran one after another
(31.7 M weighted tokens). The tick starts no visit while a run is live on the mod, so the visit never started, and each
commit sent the in-game checks that it touched back to "owed". Census:
`design/concepts/FlowWorks/version/why_still_0_1_0_2026-11-28.md`. The Conductor's design is the six lines of the
item's brief (`D:\ClaudeWork\rimmandrake\conductor\briefs\visit_before_old_tickets_20261128.md`).

Code: `src/RimMandrake/rimflow/visit_first.py` (all of it); the bundle's restart gate in `work_bundle.loc_plan`; the
`walk_wait` row of `list_dispatch` (`gather` reads `visit_first.Waits`, `_decide` puts the row) and its readers
(`list_pipeline._NOT_RUN`, `maturation_nonmod.GROUP_OF` and its group `walk`, `list_dispatch._mod_fields`); the
visit-launch reading in `maturation_dispatch.gather` (`visit_writers`, `add_visit_writers`) and `decide_ingame`; the
read-only declaration `detached_helper.py launch --read-only` (`env_of`); the in-game headline and the helper-launch
split in `src/RimMandrake/Utils/maturation_now.py` (`launch_job`, `launches_line`, `visit_head`, `conductor_needs`,
`conductor_short`, `box_lines`). Each promise has a test of its name in
`src/RimMandrake/rimflow/selftest_visit_first.py`.

## Words

- **locked version**: the mod's `version/VERSION.json` with `state` `locked`.
- **the window**: the mod's stage record (`version/stage_record.json`) stands at `in_game`, `pre_human` or `his_walk`
  of the locked version. A visit is **owed** in the window when the stage is `in_game` and visit N (N = the count of
  moves into `in_game`) has no `## Exit` section in `in_game/visit_N/SUMMARY.md`. It is owed since the move that opened
  visit N.
- **on the path**: a ticket whose home is the mod (`mod_work.of`) and one of these holds, read by this program in
  this order:
  - **marked**: the Conductor put it on the path (`visit_first.py on-path <ID> --why "..."`, a ledger note that starts
    `ON PATH:`). This is the one command; it is never refused for its words;
  - (a ticket that the mod's next-version list names, `version/next_version/*.md`, is off the path: it is the next
    version's work, even when a walk result names it);
  - **road back**: the stage record's road back holds it open (`work_bundle.road_back_ids`): the stage's exit refuses
    while it is open;
  - **filed by a visit, a steward or his walk**: its cause chain (`caused_by`, followed to its root) reaches an item
    that the stage record names on a move, an item named in a `walk_brief/walk_*_result.md`, or an item whose id names
    the mod's visit driver, steward, route or confirm run (`DRIVE_<MOD>_IN_GAME`, `STEWARD_<MOD>`, `ROUTE_<MOD>`,
    `CONFIRM_<MOD>`);
  - **his words**: an `ownerSaid` or `byCard` on any event of it, dated after the end of the mod's last walk (the last
    move out of `his_walk`), or after the version's lock when he never walked it; or it is a fast add
    (`infrastructure/state/fast_adds/<ID>.json`);
  - **a red decider**: its title or prose names a test id of `version/test_table.json` that decides a locked bar
    (`bars[].decides`, the bar in `locked_bars.json`), and that test's newest reading is not PASS (an offline test:
    `runs_today.result`; an in-game check: the newest row of `in_game/visit_*/rows.jsonl` and `early_rows.jsonl`, PASS
    or SUCCESS). The rows are read in the order the stage reads them (`build_match._visit_rows`): for each visit k, the
    early rows of visit k (`before_visit` k), then visit k's own rows. A spoiled row (COULD NOT LOOK, an apparatus or
    environment fault) never replaces a real one (`live_kinds.later`). A check that is only owed again after a change
    is not red.
- **off the path**: every other ticket of that mod.
- **cannot class**: the ticket's events, prose or the mod's files cannot be read. Such a ticket **waits** (it is not
  started, as off the path), and it **holds no visit**. Why: "nothing launches on a blind reading" binds the lane, and
  an off-path ticket never holds a visit (line 1). An on-path ticket wrongly held waits only until the visit, which
  files its fault again; an off-path ticket wrongly started moves the build that the visit reads, the fault this page
  repairs. The row says what could not be read and names the on-path command.

## Offline simulation: yes

The real `visit_first` functions run against a fake mod folder (stage record, VERSION.json, test table, locked bars,
visit rows), a fake ledger (items and events) and a fake clock. The bundle's restart gate runs the real
`work_bundle.plan_restart`/`loc_plan` path on a fake bundle record. The visit-launch reading runs the real
`maturation_dispatch.visit_writers` and `decide_ingame` on fake run records. The page runs the real `conductor_needs`
on 52 fixed launch records. The replay of 2026-11-27/28 (`visit_first.py replay FlowWorks`) reads the real records,
read-only.

## ACCEPTS (the only inputs this is built for)

- **a-mod-folder-with-a-stage-record.** `design/concepts/<Mod>/version/` with `stage_record.json` and `VERSION.json`.
  A mod with no version folder, or one whose version is not locked, has no window: nothing is held.
- **the-ledger.** `model.read()` events and `model.replay().items`.
- **the-run-records.** `detached_helper.all_records()`; a record's `env` (`RM_CONTROL_MOD`, `RM_CONTROL_STAGE`,
  `RM_READ_ONLY`, `RM_WORK_BUNDLE`), `item`, `clone`, `next_act_owner`.

## DOES NOT SURVIVE (not promised)

- **a-run-before-its-first-edit.** A detached run on a ticket with no home, no fast-add record and no mod in its launch
  record counts as live on the mod only once its clone touches the mod's files (`lane_on_mod_files`). Before its
  first edit the tick can start the visit beside it. Launch such a run with `--env RM_CONTROL_MOD=<Mod>`.
- **a-read-only-run-that-writes.** A run declared read-only at launch holds no visit, even if it edits the mod.
- **a-session-that-works-on-past-its-last-on-path-member.** The rule acts at a bundle's restart. A session that
  closes its last on-path member and works on off-path members until its own end holds the visit until that end.
- **the-replay-is-not-the-tick.** `visit_first.py replay <Mod>` reads the run records, the bundle record and the ledger
  at each restart's time, and today's walk results, next-version list and test rows. It does not model a free game,
  `ingame_enabled`, the account or the spend limit.
- **a-cause-chain-through-an-unrecorded-parent.** A ticket that a visit found but that was filed with no `caused_by`
  and no mention in a walk result is off the path. The Conductor's on-path command puts it on.
- **an-unreadable-fast-add-record.** One record in `infrastructure/state/fast_adds/` that exists and cannot be read,
  of any mod, makes the mod's reading unread: every open ticket of the mod waits, and its row says what could not be
  read.

## PROMISES (each one is owed a test of the same name)

- **an-off-path-ticket-waits-while-a-visit-is-owed.** In the window, with no on-path ticket of the mod open, `gate`
  holds every off-path ticket, each with a reason that names the walk, the locked version and the visit (line 1).
- **off-path-rides-along-while-an-on-path-fix-is-open.** In the window, while one on-path ticket of the mod is open,
  `gate` holds nothing; when it closes, `gate` holds the off-path ones again (line 2).
- **off-path-work-returns-after-his-walk.** Out of the window (the walk ended and the record moved on, or the version
  passed), `gate` holds nothing (line 3).
- **a-bundle-restart-waits-for-the-visit.** `work_bundle.loc_plan` restarts a mod bundle in the window only while an
  on-path member is open, and then targets an on-path member first; with only off-path members open it does not
  restart, and its reason says that they wait for the walk (lines 1 and 2).
- **a-waiting-ticket-says-why.** `list_dispatch` gives such a ticket the decision `walk_wait`, a state of its own, with
  the words "waits for the walk of <Mod> <version>: it decides no bar of the locked version" and the on-path command;
  the page's open-ticket groups show it in a group of its own, `walk` ("waiting for its mod's walk") (line 4).
- **a-ticket-it-cannot-class-waits-and-holds-no-visit.** A ticket whose events or prose cannot be read is `unread`:
  `gate` holds it and names the cause; the visit reading does not count it.
- **a-writer-on-the-mod-holds-the-visit.** At `in_game`, a live run with no mod in its launch record holds the visit
  when its item is a fast add of the mod, its item's home is the mod, or its clone touches the mod's files (line 5).
  The row names those runs as its wait (`waits_on`), so a held visit never reads as stalled.
- **a-read-only-run-holds-no-visit.** A run launched with `--read-only` (env `RM_READ_ONLY=1`) is not live on the mod
  for the visit launch, wherever the record places it (line 5).
- **the-page-names-the-unit.** For the in-game stage, the page's line says the visit number and its state (owed since,
  running, ended) and "helper launches: N", split into visit drivers, stewards, fixers, ticket sessions and died; no
  line reads "has run N times" (line 6).
- **an-owed-visit-with-nothing-live-is-a-need.** When a visit is owed and nothing that changes the mod is live, the
  page's "Needs the Conductor" says so with the time since it was owed, with no threshold (line 6).
- **the-replay-reads-each-restart-at-its-time.** `visit_first.py replay <Mod>` classes each bundle restart on the
  members open at that restart and the ledger events written by then: a member that closed after the restart still
  counts as open there, so an on-path fix that was open then lets the restart go on.

- **an-item-that-cannot-start-holds-no-visit.** A ticket that cannot start now (`visit_first.cannot_start`: kind
  `owed`, a dated wait still ahead, a `./pipe off item:<ID>` switch) gets no road-back fixer and no holder run
  (`maturation_autonomy._road_back` with `cannot_start_reader`, `maturation_dispatch.pilot_holders`). With no other
  road-back item left to work, the row keeps the stage's own decision (at `in_game`, the owed visit or its certificate
  rerun), names each such item and its reason in `cannot_start_items`, and the road back stays open. An item that can
  start still gets its one fixer. Why: at 2:05 PM PST 2026-11-28 the tick ran a holder on an owed reading of visit 14
  in place of visit 14; at 2:20 PM the Conductor's `pipe off item:` on that reading held the whole mod.

## LIMITS

None. The rule adds no time limit and no count limit.
