# BOUNDARY: the one-mod rule (his ruling of 9:28 AM PST 2026-12-02)

His words: "ONLY one mod first (Ignition), no other game content (art exempted). But all pipeline work, all platforms,
including game access." The noon rehearsal ([runbook.md](runbook.md)) found the places where a starter of work would
start a mod that is not on the advancing list once the owner holds and the per-mod `OFF:` switches are lifted. This page
holds the promises of the fixes. Item `RIMMANDRAKE_REHEARSE_NOON_HOLDS_OFF_ONLY_IGNITION_STARTS`.

Code: `src/RimMandrake/rimflow/maturation_dispatch.py` (`_tick`, `one_mod_gate`), `src/RimMandrake/rimflow/maturation_autonomy.py` (`widen`, `_klass`), `src/RimMandrake/rimflow/mod_work.py`
(`heading_mod`, `heading_head`, `of`, `parent_reading`, `hold_reading`), `src/RimMandrake/rimflow/model.py` (`link_parent_homes`), `src/RimMandrake/rimflow/list_dispatch.py` (`game_work`, `intake_pause`, `_game_paused`),
`src/RimMandrake/rimflow/list_home.py` (`offer`), `src/RimMandrake/rimflow/left_open_continue.py` (`_not_advancing`, `gate_why`),
`src/RimMandrake/rimflow/fast_add.py` (`advancing_refusal`, `open_fast_add`), `src/RimMandrake/rimflow/tweak.py`
(`control_read`, `require_idle`, `fence`, `run`), `src/RimMandrake/rimflow/one_mod_rule.py` (the one reader:
`game_mods`, `not_advancing`, `advancing_why`), `src/RimMandrake/rimflow/control.py` (`blocking_run`, `blocked`,
`_admit`, the start check), `src/RimMandrake/rimflow/detached_helper.py` (`control_spec`, `hand_game_mods`),
`src/RimMandrake/rimflow/stop_resume.py` (`resume`), `src/RimMandrake/rimflow/list_dispatch.py` (`work_mods`, `_off`,
the lane's launch), `src/RimMandrake/rimflow/gemini_worker.py` (`refusal_reason`), `src/RimMandrake/Utils/testq/testq.py`
(`hold_refusal`, `advancing_refusal`, `pending_refusals`, `admit`, `held_fill`),
`src/RimMandrake/Utils/testq/pipeline_admit.py` (`advancing_refusal`, `live_mod`). Tests: each promise has a test of the
same name in `src/RimMandrake/rimflow/selftest_one_mod_rule.py`.

Offline simulation: yes. The tests run the real tick (`maturation_dispatch.tick` with the fixture world of
`selftest_maturation_autonomy.py`: fake launchers, a temp state folder, a temp control store) and the real ticket-lane rule
(`list_dispatch.game_work` over `mod_work.reading`) on the real ticket shapes that the rehearsal found.

## Words

- **The advancing list**: `mod_pipeline.advancing` in the control store, in the order and membership of `pipe queue`
  (`control.advancing_mods`, `control_settings.read_snapshot_and_advancing`). The ticket lane reads the same list
  (`ticket_lane.game_work_pause.advancing_mods` is retired; item
  `RIMMANDRAKE_MERGE_TICKET_LANE_ADVANCING_LIST_INTO_ONE_STORE_KEY`).
- **A mod that waits**: a mod with a concept folder that is not on the advancing list.
- **The one reader**: `one_mod_rule.not_advancing`, which `control.blocking_run` reads for every admission, start check
  and `control.blocked` call. A run is game work of the mods its spec names (`mod`, `mods`) unless its spec says its
  work is art, design text or pipeline work (`work`, from `RM_CONTROL_WORK`), or it is the Designer, a designer cleanse
  or a selftest probe.

## ACCEPTS

- A tick configuration whose `advancing` is the store's list (`load_cfg`), widened by `maturation_autonomy.widen` with
  the concepts it discovers.
- A ledger item (model.Item or dict) with a title, a check (`effect`), an optional home, and its prose.

## DOES NOT SURVIVE

- **a-mod-named-only-in-prose.** A ticket with no home, no path inside one mod and no single-mod heading, whose title
  names held mods in running words ("Held biomes (Stillsand, Fever Wood, Contagion) strip ..."), is not read as game
  work: a mention stays eligible (the fixture of an incidental FlowWorks mention). Such a ticket needs a `game:` or
  `mod:` home.
- **a-run-already-live.** A run that is live on a mod that waits is allowed to finish; nothing here stops it.
- **a-hand-launch-of-a-game-home.** A hand launch of a ticket with a `game:` home names no one mod, so it records no
  `game_mods` and the one read does not hold it. The ticket lane holds such tickets (`game_work`); a hand launch of one
  is the launcher's explicit act.
- **an-unmigrated-store.** A control store with no `mod_pipeline.advancing` row refuses all game work of every mod,
  naming the missing list (could not look). Art, design text, pipeline work and probes still pass.

## PROMISES

- **a-mod-off-the-advancing-list-gets-no-tick-launch.** The Maturation tick starts no run and does no act (a builder, a
  blind judge, a live driver, a steward, a fixer, a certificate rerun, a game deploy, an autolock, an autocard) on a mod
  that is not on the advancing list, also when `widen` discovered its concept and no hold and no `OFF:` switch stands.
  Its row reads decision `not_advancing`, class `held`, and its why names the advancing list and the command that adds
  the mod. A mod that waits never takes a concurrency slot from an advancing mod (also when `ingame_queue` holds it
  and `max_live` is 1). A mod on the list launches as before. A row that starts nothing (a Designer wait, an owner card,
  a rested version) is not changed.
- **a-single-mod-heading-is-game-work.** The ticket lane's game work rule (`list_dispatch.game_work`) reads a ticket
  with no home (or `unplaced`) whose title opens with a single mod's heading (`LeaningScrub (held, locked): ...`, or its
  spaced CamelCase form `Wrecked Machines: ...`, `mod_work.heading_mod`) as that mod's game work, so the game work pause
  holds it while the mod is not on its advancing list. A `fix:<Mod>` home (a patch of a passed mod sorted to the lane,
  such as `fix:GimmeSomeSlack`) is also that mod's game work while `<Mod>` is not on the advancing list. The heading and
  `fix:` home never make the ticket the Maturation Pipeline's (`mod_work.of` keeps `mod` None). A title that only
  mentions a mod stays eligible.
- **a-homeless-child-reads-its-parents-home.** A ticket with no home (or `unplaced`), no path inside a mod, no
  single-mod heading and no repo path in its title or prose reads the home of its nearest `caused_by` ancestor with a
  placed home (`model.link_parent_homes`, run at every replay; `mod_work.of` key `parent`). A `mod:<X>` or `fix:<X>`
  parent home makes it X's game work and puts it under X's owner hold (`mod_work.hold_reading`); a `game:` parent home
  makes it game work. So the hold, the game work pause and `list_home.offer` hold it before the lane offers it, and the
  held line names the parent and its home. The parent's home never makes the ticket the Maturation Pipeline's
  (`mod` stays None). The ticket's own home, path or heading outranks the parent's. An art parent (`group: art`) and a
  `pipeline:` or `machine:` parent leave the child list work. A `caused_by` loop or a cause that names no item reads
  no parent. Item `RIMMANDRAKE_SEE_MOD_WORK_WITHOUT_MOD_HOME_BEFORE_LANE_OFFERS_IT`.
- **a-heading-mods-stop-holds-a-title-that-mentions-another.** `mod_work.hold_reading` (read by
  `list_dispatch.held_work`) takes the mod of a homeless ticket's title heading (`mod_work.heading_head`) as its hold
  target even when the title also mentions another mod, so an owner hold or a `pipe off` on that mod holds the ticket.
  A mod that the title only mentions, and a title with no mod heading, add no hold target. `game_work` keeps
  `heading_mod`, where a title that names two mods stays eligible under the game work pause. The real case:
  `RIMMANDRAKE_SHOW_UTILITYCREATURES_SCENE_REPAIRS_BOTH_WAYS_LIVE` (heading `UtilityCreatures:`, the title also names
  FlowWorks) was launched by the ticket lane on 2026-12-08 while `pipe off UtilityCreatures` stood.
- **a-heading-that-opens-with-a-mod-holds-it.** `mod_work.heading_head` reads the heading of a homeless ticket's title
  (up to six words before the first colon; a word may hold `_` or `-`) as its hold target when the heading's first
  word is a mod's name, or its first words are the mod's spaced CamelCase form. A longer mod name wins over its prefix
  (`PyrelandsMechanics ...:` is PyrelandsMechanics), and a word that only begins with a mod's name (`FlowWorksX`) is
  no mod. The real case: `RIMMANDRAKE_REDRAW_FLOWWORKS_WALK_LOOK_ART_FAULTS_WITH_CODEX` (no home, no prose, heading
  `FlowWorks walk_look arrival 4:`) was launched by the Workshop dispatcher on 2026-12-16 while `pipe off FlowWorks`
  stood. Test: `selftest_one_mod_rule.py::t_a_heading_that_opens_with_a_mod_holds_it`.
- **a-reopened-items-prose-in-closed-holds-it.** `mod_work.prose_of` reads an item's prose where it is: `items/<ID>.md`
  first, then `items/closed/<ID>.md` (as `model.item_path`). A reopened item keeps its prose in `closed/`, so the hold
  reading still sees the mod paths in it, and an owner hold or a `pipe off` on that mod holds the ticket. The live prose
  wins over a closed copy. The real case: `RIMMANDRAKE_BUILD_COLDSTORAGE_SCENES_ON_THE_LIBRARY`, reopened by the tip
  check, was launched by the Workshop dispatcher on 2026-12-10 while `pipe off ColdStorage` stood.
- **a-homeless-non-game-ticket-is-not-held-by-intake.** Under the standing one-mod rule, the game work pause never
  lifts. `list_dispatch.intake_pause` and `_game_paused` hold a homeless ticket with no check only when `game_work`
  reads it as game work (or unreadable). Homeless pipeline tickets (such as
  `RIMMANDRAKE_READ_FOUR_SLENDER_COMMITS_NO_READ_ON_RECORD` and
  `RIMMANDRAKE_SLIM_FILING_CLAIM_AND_CLOSE_GATES_FORM_ONLY_REFUSALS`) are not held; homeless game-work tickets (such as
  `RIMMANDRAKE_HUNT_REFURBISHED_SMELTER_STALL_ONE_SILENT_STOP_SEEN` with heading `Wrecked Machines:`) stay held.
- **list-home-offer-applies-the-one-mod-rule.** `list_home.offer` reads the game work pause and keeps game-work tickets
  (`game:` homes, non-advancing mod paths, single-mod headings) out of `offer` and in `parked`. Art work (`group: art`),
  pipeline work and advancing mods stay offered. An unreadable pause keeps non-exempt tickets in `blind`, never offered.
- **hand-doors-and-continuations-read-the-advancing-list.** `left_open_continue.gate_why`, `fast_add.open_fast_add`, and
  `tweak.require_idle`/`tweak.control_read` each refuse a mod that is not on `mod_pipeline.advancing` (in `pipe queue`
  order and membership), naming the advancing list and `./pipe set mod_pipeline.advancing` as the path to pass. Art stays
  past the rule (`tweak` with `art_only=True`, and non-mod/art continuations in `left_open_continue`).

- **the-control-read-refuses-game-work-of-a-waiting-mod.** `control.blocked`, `control.admit` and the start check refuse
  a run that is game work of a mod not on the advancing list, also with no owner hold and no `OFF:` switch, naming the
  list and `./pipe set mod_pipeline.advancing` as the path to pass. So `judge_beside.py`'s card look read and
  `work_bundle.mod_gate` (`./pipe bundle mod:<Mod>`) refuse a waiting mod without a change of their own. A run over
  several mods waits while one of them waits. Art (`work: art`), design text, pipeline work, the Designer, a designer
  cleanse, a probe, the fresh reader of a published fix (role `fresh_reader`; page
  `design/specs/2026-12-01-fresh-read-beside-run/boundary.md`), a run that names no mod and a run whose spec carries an ordered fix (`control.blocking_run`;
  page `design/specs/2026-11-18-pipeline-control-surface/boundary.md`, promise
  an-ordered-fix-passes-its-mod-off-by-its-own-act) pass. A list that cannot be read refuses, could not look.
- **a-resumed-run-of-a-waiting-mod-meets-the-one-read.** `stop_resume.resume` relaunches a run through
  `detached_helper.launch` with the run's env (`RM_CONTROL_MOD`, `RM_CONTROL_WORK`) and the `game_mods` its record
  holds; `detached_helper.control_spec` puts them in the admission spec, so the one read refuses the resume of a waiting
  mod's run and admits Ignition's.
- **a-hand-launch-carries-its-ticket-mods-to-the-one-read.** A hand launch (no `--by-program`) that names neither
  `RM_CONTROL_MOD` nor `RM_CONTROL_WORK` records the mods whose game work its ticket is (`list_dispatch.work_mods`: a
  `mod:` home, a `fix:<Mod>` home, the mods whose files it names, a homeless title heading) as `game_mods`, and the one
  read decides. Art, `pipeline:` and `machine:` homes and Ops items record none. A mod reading that cannot be made
  refuses the hand launch, naming `--env RM_CONTROL_MOD=<Mod>` or `--env RM_CONTROL_WORK=...` as the path to pass.
- **a-test-job-of-a-waiting-mod-is-not-queued-or-started.** On the live test queue, `testq.hold_refusal` (submit, the
  fault-window rerun) and `held_fill` (the filler) refuse a test job of a waiting mod, and admission re-reads every
  pending job (`pending_refusals`): one that its door would refuse now waits in pending, named in `ADMISSION_WAITS`.
  `pipeline_admit.live_mod` reads a mod that is not on the advancing list as not live (a discovered concept is not live
  until it is listed). Ops jobs and `--proofs` jobs pass. A ticket's own test job (`--for-item`, the job's `item`) passes
  while the game work pause lets the ticket lane run that mod's work (`pipeline_admit.game_pause_text_for` reads None:
  the pause is off, or names the mod); a pause that is on or cannot be read leaves the job to this rule.
- **the-gemini-worker-refuses-game-work-of-a-waiting-mod.** `gemini_worker.refusal_reason` (marked, unmarked and
  whole-job selection) refuses a ticket whose game work `list_dispatch.work_mods` reads as a waiting mod's: a
  `fix:<Mod>` home, the files of a waiting mod, a spaced CamelCase heading. Pipeline work and Ignition's work pass.

## LIMITS

None. The rule adds no deadline, count or cap.
