# BOUNDARY: the visit goes first (visit_first.py), Design Version 0.1.0

Item: `RIMMANDRAKE_RUN_OWED_VISIT_BEFORE_OLD_TICKETS_WAITED_DAY`. Why: from about 6 PM PST 2026-11-27, FlowWorks stood at
Stage 6 with in-game visit 14 owed, and 12 work-bundle sessions on old FlowWorks tickets ran one after another
(31.7 M weighted tokens). The tick starts no visit while a run is live on the mod, so the visit never started, and each
commit sent the in-game checks that it touched back to "owed". Census:
`design/concepts/FlowWorks/version/why_still_0_1_0_2026-11-28.md`. The Conductor's design is the six lines of the
item's brief (`D:\ClaudeWork\rimmandrake\conductor\briefs\visit_before_old_tickets_20261128.md`).

Code: `src/RimMandrake/rimflow/visit_first.py` (all of it); the road back's and the holder's cannot-start filter
(`maturation_autonomy.cannot_start_reader`, `_road_back`; `maturation_dispatch.pilot_holders`); the walk-prep step
(`maturation_autonomy.walk_prep_tickets`, `_walk_prep`, its call in `_route` at `pre_human`); the bundle's restart gate in `work_bundle.loc_plan`; the
`walk_wait` row of `list_dispatch` (`gather` reads `visit_first.Waits`, `_decide` puts the row) and its readers
(`list_pipeline._NOT_RUN`, `maturation_nonmod.page_class` and `OLD_MOD_ROWS`, `list_dispatch._mod_fields`); the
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
  - (a ticket that **waits**, below, is not on the path);
  - **road back**: the stage record's road back holds it open (`work_bundle.road_back_ids`): the stage's exit refuses
    while it is open;
  - **filed by a visit or a steward**: its cause chain (`caused_by`, followed to its root) reaches an item that the
    stage record names on a move out of a stage other than `his_walk`, or an item whose id names the mod's visit
    driver, steward, route or confirm run (`DRIVE_<MOD>_IN_GAME`, `STEWARD_<MOD>`, `ROUTE_<MOD>`, `CONFIRM_<MOD>`; a
    `ROUTE_<MOD>_WALK` run is his walk's);
  - **his words**: an `ownerSaid` or `byCard` on any event of it, dated after the end of the mod's last walk (the last
    move out of `his_walk`), or after the version's lock when he never walked it; or it is a fast add
    (`infrastructure/state/fast_adds/<ID>.json`);
  - **a red decider**: its title or prose names a test id of `version/test_table.json` that decides a locked bar
    (`bars[].decides`, the bar in `locked_bars.json`), and that test's newest reading is not PASS (an offline test:
    `runs_today.result`; an in-game check: the newest row of `in_game/visit_*/rows.jsonl` and `early_rows.jsonl`, PASS
    or SUCCESS). The rows are read in the order the stage reads them (`build_match._visit_rows`): for each visit k, the
    early rows of visit k (`before_visit` k), then visit k's own rows. A spoiled row (COULD NOT LOOK, an apparatus or
    environment fault) never replaces a real one (`live_kinds.later`). A check that is only owed again after a change
    is not red;
  - **from his walk, and it names a check of the visit**: its cause chain reaches an item that a move out of
    `his_walk` names or that a `walk_brief/walk_*_result.md` names, and its title or prose names a live check of
    `version/test_table.json` (kind `live...`): the visit must see its result;
  - **from his walk, after the visit starts**: the same walk origin and no check named. It is on the path once the
    owed visit has started (a ledger item of the mod's visit driver, `DRIVE_<MOD>_IN_GAME...`, filed at or after the
    move that opened the visit), or when no visit is owed (`pre_human`, `his_walk`). Before that it **waits**.
- **waits** (side `wait`): it is not started, it opens no path for the off-path tickets, and it holds no visit. Its
  reason says why, in this order:
  - **cannot start** (`cannot_start`): kind `owed` ("an owed act of seat <S>: no run starts on it"), a dated wait
    still ahead, a `./pipe off item:<ID>` switch, or routed to him (needs `owner`);
  - **reads the visit's result**: its title says its work starts when the owed visit ends ("When <Mod> in-game visit
    N ends", "after visit N ends");
  - **from his walk, before the visit starts**: "from his walk: before his walk, after the visit starts".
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
- **the-item-fields.** A ledger item's `kind`, `owner`, `needs`, `wait_until`, `wait_reason`, `title` and `caused_by`
  (`model.replay().items`), and the live `item:` rows of control.py's switches (`item_switches`). A control store that
  cannot be read gives no switch to the sides (`switches_unread`); every launch still reads the store and refuses.

## DOES NOT SURVIVE (not promised)

- **a-run-before-its-first-edit.** A detached run on a ticket with no home, no fast-add record and no mod in its launch
  record, whose ticket title (and, for a work bundle, each member's title) names no file of the mod, counts as live on
  the mod only once its clone touches the mod's files (`lane_on_mod_files`). Before its first edit the tick can start
  the visit or the certificate rerun beside it. Launch such a run with `--env RM_CONTROL_MOD=<Mod>`.
- **a-remote-bundles-members.** A work bundle launched on another machine has no record in this store: only its lead
  ticket's title is read for the files that it names.
- **a-read-only-run-that-writes.** A run declared read-only at launch holds no visit, even if it edits the mod.
- **a-session-that-works-on-past-its-last-on-path-member.** The rule acts at a bundle's restart. A session that
  closes its last on-path member and works on off-path members until its own end holds the visit until that end.
- **the-replay-is-not-the-tick.** `visit_first.py replay <Mod>` reads the run records, the bundle record and the ledger
  at each restart's time, and today's walk results, next-version list and test rows. It does not model a free game,
  `ingame_enabled`, the account or the spend limit.
- **a-cause-chain-through-an-unrecorded-parent.** A ticket that a visit found but that was filed with no `caused_by`
  and no mention in a walk result is off the path. The Conductor's on-path command puts it on.
- **a-visit-started-by-hand.** "The visit has started" reads the ledger item of the mod's visit driver. A visit that a
  hand starts under another item name is not seen until its `## Exit` is written; until then a walk ticket waits.
- **a-reading-in-other-words.** "Reads the visit's result" reads the title's words ("when ... visit N ends"). A
  ticket that says so in other words is classed by the other rules. Most such tickets are kind `owed`, which waits.
- **a-walk-ticket-that-changes-a-check-without-naming-it.** A walk ticket that changes code a check of the visit
  exercises, and names no check, waits until the visit starts. The Conductor's on-path command puts it before the
  visit.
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
- **a-waiting-ticket-says-why.** `list_dispatch` gives such a ticket (all but an alarm item that read clear, which it closes:
  2026-11-29-true-reading-ring, cleared-alarm-closes-past-a-walk-wait) the decision `walk_wait`, a state of its own, with
  the words "waits for the walk of <Mod> <version>: it decides no bar of the locked version" and the on-path command;
  the page assigns it to its mod through `maturation_nonmod.page_class`. A historical `walk_wait` row for a
  ticket now in the non-mod block is placed by its current stage (`OLD_MOD_ROWS`), such as `waiting` (line 4).
- **a-ticket-it-cannot-class-waits-and-holds-no-visit.** A ticket whose events or prose cannot be read is `unread`:
  `gate` holds it and names the cause; the visit reading does not count it.
- **a-writer-on-the-mod-holds-the-visit.** At `in_game`, a live run with no mod in its launch record holds the visit
  when its item is a fast add of the mod, its item's home is the mod, or its clone touches the mod's files (line 5).
  The row names those runs as its wait (`waits_on`), so a held visit never reads as stalled.
- **a-run-that-changes-or-names-the-mods-files-holds-its-rerun-and-visit.** A live run that the page placed on no
  mod, whatever its home (a Workshop Pipeline run or a work bundle such as a fresh-reader bundle of home
  `pipeline:read-other` included), is a writer of the mod when its clone touches the mod's files or its ticket title,
  or a title of its bundle's members (`work_bundle.store_read`), names a file of the mod (`title_paths`). A lane run's
  `RM_CONTROL_MOD` is a title word and places it on no mod. A writer holds the owed visit (`decide_ingame`) and the
  zero-token certificate rerun at every gate (`cert_rerun_decide`: offline build, blind challenge, in-game visit);
  the row is `live` and names the run in `waits_on`. `gather` reads the writers of each mod at `in_game` and of each mod
  whose certificate refuses only stale stamps. A lane run that neither touches nor names the mod's files is no writer.
  Why: on 2026-11-28 the certificate rerun `rm-cert-rerun-flowworks-1795907916` ran 3:18 to 5:12 PM PST while bundle
  `WB-pipeline-read-other-20261128-214105` landed FlowWorks commits 464e69c624 and dabe3e0b12; 6 tests were stale again
  at once (item `RIMMANDRAKE_HOLD_CERTIFICATE_WHILE_READER_CHANGES_MOD_FILES`).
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

- **an-owed-item-is-no-path-ticket.** `side` gives a kind `owed` ticket the side `wait` with the words "an owed act
  of seat <S>: no run starts on it"; it opens no path, so the off-path tickets stay held, and it is held itself.
- **a-ticket-that-reads-the-visit-waits-for-its-end.** While visit N is owed, a ticket whose title says that its work
  starts when visit N ends waits ("it reads the result of in-game visit N"); once the visit's `## Exit` is written it
  is classed by the other rules.
- **a-walk-ticket-goes-after-the-visit-starts.** A ticket from his walk that names no check of the visit waits while
  the visit is owed and not started ("from his walk: before his walk, after the visit starts"), and is on the path
  once the visit's driver item is filed after the visit opened, or at `pre_human`. A walk ticket that names a check of
  the visit is on the path. A ticket that a visit or a steward filed is on the path as before.
- **the-records-of-2-08-pm-pick-the-visit.** On the five tickets of FlowWorks at 2:08 PM PST 2026-11-28 (their kinds,
  waits, needs, causes and the five `pipe off item:` switches), none is on the path, each has the side `wait` and a
  reason a person can read, and the tick's in-game decision is the visit.
- **the-replay-names-a-holder-start-the-rule-would-not-make.** `visit_first.py replay <Mod>` classes the tick's holder
  launch of a mod bundle (`launched_by` "maturation_dispatch holder") on its lead at its time: a lead that is not on
  the path, with no member on the path, is named "a fixer start that the repaired rule would not make", and the
  bundle is cut there.
- **a-walk-ticket-is-worked-before-his-walk.** At Stage 7 (`pre_human`), before the walk-brief reader, each open walk
  ticket of the mod that is on the path (`maturation_autonomy.walk_prep_tickets`) gets one fixer run with the
  walk-finding brief (`_walk_prep`, fix_for `walk`), one per tick; once each has had its run, the walk brief runs
  (`walk_prep_spent`). A reading that could not be made is said (`walk_prep_unread`) and the walk brief runs as before.
  Why this stage: the visit's driver holds the mod's one live run until the visit ends, so Stage 7 is the first stage
  after the visit started where such a run can start.
- **an-item-that-cannot-start-holds-no-visit.** A ticket that cannot start now (`visit_first.cannot_start`: kind
  `owed`, a dated wait still ahead, a `./pipe off item:<ID>` switch) gets no road-back fixer and no holder run
  (`maturation_autonomy._road_back` with `cannot_start_reader`, `maturation_dispatch.pilot_holders`). With no other
  road-back item left to work, the row keeps the stage's own decision (at `in_game`, the owed visit or its certificate
  rerun), names each such item and its reason in `cannot_start_items`, and the road back stays open. An item that can
  start still gets its one fixer. Why: at 2:05 PM PST 2026-11-28 the tick ran a holder on an owed reading of visit 14
  in place of visit 14; at 2:20 PM the Conductor's `pipe off item:` on that reading held the whole mod.

- **waits-shares-global-reads-within-one-tick.** A lane `Waits` instance reads the global item switches and parses
  each fast-add record at most once across its window mods. The ticket sides match independent readings of the same
  files. Each new instance reads changed stores afresh; an unreadable fast-add record still makes each mod unread.

## LIMITS

None. The rule adds no time limit and no count limit.
