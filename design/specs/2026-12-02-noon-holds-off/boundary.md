# BOUNDARY: the one-mod rule (his ruling of 9:28 AM PST 2026-12-02)

His words: "ONLY one mod first (Ignition), no other game content (art exempted). But all pipeline work, all platforms,
including game access." The noon rehearsal ([runbook.md](runbook.md)) found the places where a starter of work would
start a mod that is not on the advancing list once the owner holds and the per-mod `OFF:` switches are lifted. This page
holds the promises of the fixes. Item `RIMMANDRAKE_REHEARSE_NOON_HOLDS_OFF_ONLY_IGNITION_STARTS`.

Code: `src/RimMandrake/rimflow/maturation_dispatch.py` (`_tick`, `one_mod_gate`), `src/RimMandrake/rimflow/maturation_autonomy.py` (`widen`, `_klass`), `src/RimMandrake/rimflow/mod_work.py`
(`heading_mod`, `of`), `src/RimMandrake/rimflow/list_dispatch.py` (`game_work`, `intake_pause`, `_game_paused`),
`src/RimMandrake/rimflow/list_home.py` (`offer`), `src/RimMandrake/rimflow/left_open_continue.py` (`_not_advancing`, `gate_why`),
`src/RimMandrake/rimflow/fast_add.py` (`advancing_refusal`, `open_fast_add`), `src/RimMandrake/rimflow/tweak.py`
(`control_read`, `require_idle`, `fence`, `run`). Tests: each promise has a test of the same name in
`src/RimMandrake/rimflow/selftest_one_mod_rule.py`.

Offline simulation: yes. The tests run the real tick (`maturation_dispatch.tick` with the fixture world of
`selftest_maturation_autonomy.py`: fake launchers, a temp state folder, a temp control store) and the real ticket-lane rule
(`list_dispatch.game_work` over `mod_work.reading`) on the real ticket shapes that the rehearsal found.

## Words

- **The advancing list**: `mod_pipeline.advancing` in the control store, in the order and membership of `pipe queue`
  (`control.advancing_mods`). The ticket lane's copy is `ticket_lane.game_work_pause.advancing_mods` (kept while
  `selftest_control_settings.py` asserts pre-move file equivalence and is held by live job `b51da2b6` in `hands_off.txt`).
- **A mod that waits**: a mod with a concept folder that is not on the advancing list.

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

## LIMITS

None. The rule adds no deadline, count or cap.
