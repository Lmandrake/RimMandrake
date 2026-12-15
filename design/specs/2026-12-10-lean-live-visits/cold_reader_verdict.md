# Cold-reader verdict: the live-test skills stage a scene on the quiet range

Item: `RIMMANDRAKE_UPGRADE_LIVE_TEST_SKILLS_FOR_QUIET_RANGE`, part `cold_reader_stages_a_scene_from_the_skills_alone`.
Judge: `rm-detached-bench-rimmandrake-upgrade-live-test-skills-for-1797318211` (ticket-lane judge run 1, 2026-12-14). The
judge did not make the work it judges (commits a035c85548 and add27a95bc are another run's).

The ask: "A cold reader with only the four skills and two roles stages one scene of a ported mod on its built range and
reports each step the skills did not tell it." The four skills: `skills/rimworld-live-review`, `skills/rimbridge`,
`skills/live-debugging-proof-harness` (with `references/quiet-range.md`) and `skills/rimworld-load-round`. The two roles:
`src/RimMandrake/rimflow/roles/builder.md` and `src/RimMandrake/rimflow/roles/designer_scene_contract.md`.

VERDICT: PASS

## What ran

- No range was current at 23:05 PST (`range_live.py check`: UtilityCreatures and WreckedMachines stale, DirectSun and
  Ignition with no measured mod list, LeaningScrub COULD NOT LOOK). The skills' own path for that state is a rehearsal,
  and the cheapest one that stages one scene is `--scene`. The judge took it.
- `report_cards.py live-gate UtilityCreatures` read OPEN.
- On SteveDesktop, in a run clone, under one `game_lock.py run Steve2`: deploy, small list
  (`modset_builder.py --tier utilitycreatures_list --apply`), launch, then
  `range_live.py rehearse UtilityCreatures --game Steve2 --scene command_yard`.
- Reading: state PARTIAL (what a `--scene` diagnostic records, as the skill says), 14 of 14 bars of `command_yard` gave a
  reading (all PASS; a rehearsal gives no mod verdict), the null run before save, before the first scene, after the
  final load and the restored-range null all PASS at 250 ticks, 0 faults, the scene 815 s, the job 986 s. Summary:
  `design/specs/2026-12-10-lean-live-visits/evidence/cold_reader_command_yard_steve2.json`.

## The steps the skills did not tell

1. How to put a game on the mod's small list for a rehearsal. `quiet-range.md` said "a free game running the mod's small
   list" with no command; `rimworld-live-review` §7 named `modset_builder.py --tier`, and the range program's refusal
   named `modlist_swap.py --enable`. Nothing gave the order (deploy before the list) or said to hold the game through one
   `game_lock.py run` (the judge lost Steve1 to another run in the gap between two calls). Repaired: `quiet-range.md`
   §The commands, "Put the game on the mod's small list first", a six-step sequence.
2. Where to run the range program for a SteveDesktop game. From Archmagi the scene library refuses Steve games
   `GAME_HELD`; the builder role says only "drive by ssh". Repaired in the same paragraph: run it on SteveDesktop in a
   run clone under `~/rm/runs/clones`.
3. `modset_builder.py --apply` refused a run that held Steve1 through `game_lock.py run` ("holder: nobody") and told it
   to take Archmagi's bridge: its gate read `ambient_bridge_host()`, which maps an unset `RM_GAME_INSTANCE` (what
   `game_instance.py env Steve1` gives) to ArchBig. A tool fault, not a skill gap. Repaired in code:
   `model.written_game_bridge_host()` and `modset_builder.bridge_ok`, test `selftest_bridge_gate.py` (red before the fix,
   green after; read live on SteveDesktop: the gate now names Steve1's holder).
4. The skill said "The one-scene staging was not yet run live: time your first one" and put `diagnostic.json` in the
   repository's `scratch/`. Repaired: the measured time, and the file's real place under the machine's data root.

Every other step came from the skills and roles as written: live-gate first, `rehearse --scene` for one scene, PARTIAL
for a diagnostic, the null run and its four readings, where a SITE fault is read, and the hold of the game.

## Limits of this reading

- The judge was not a pure cold reader: it also had the root `CLAUDE.md` and its brief, and it read code to attribute
  refusals 2 and 3.
- The scene was staged by a `--scene` diagnostic on a range built in the same run, not loaded from a saved current
  range: no range was current on any game. A `visit` of a saved range was not exercised.
