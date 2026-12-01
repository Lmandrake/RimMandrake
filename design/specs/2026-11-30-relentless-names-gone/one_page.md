# The retired name is gone from live things (2026-11-30)

HISTORY: retired era, see design/RimMandrake/retired_eras_index_2026-11-18.md. This file's mentions of Relentless, Artisan, Whittle, FOUNDRY, RimPulse or rimflow v3 are history (that machinery no longer runs); the rest is as current as its own status says.

Item `RIMMANDRAKE_RETIRE_RELENTLESS_NAMES_RENAME_LIVE_ONES_TO_MODERN_PIPELINES`. The owner, about 6:04 PM PST
2026-11-30, word for word:

> I see "launch family relentless is switched off." Please retire anything about relentless that isn't still used for
> Maturation and Workbench pipelines... then rename them to be part of our modern pipelines formally so it absolutely
> isn't relentless anymore, ok? No more confusing Relentless verbiage.

"Workbench" is the Workshop Pipeline. Run by a detached BENCH helper on the Conductor's brief; every call that was this
run's own is logged `--per-ruling CONDUCTOR_AUTHORITY_DECIDE_NO_ASKING_MOM`.

## census

Searched on Archmagi and SteveDesktop: the tracked tree (`git ls-files`, every file in `src/`, `.claude/`, `skills/`,
`infrastructure/agents/`, `infrastructure/stevedesktop/`, the root files), `systemctl --user list-unit-files`, the
control store (`control.switches()`), `~/rm/`, `~/.local/state/rimmandrake/`, `D:\ClaudeWork\rimmandrake\`, the user
units' text, `ps`, and the other repos that could name the old paths (Lodestar, MandrakeWorkflows, Hestia: none did).
The tree census found 204 live hits in 74 files with the first version of the check (log
`D:\ClaudeWork\scratch\rl_census\red_before.txt`, not kept in git).

Classes: **USED** (a pipeline reads, writes or runs it today), **UNUSED** (the search that found no reader is named),
**HISTORY** (a record; never rewritten).

| thing | where | what reads it today | class | done |
|---|---|---|---|---|
| launch family `relentless`, and its store row `family:relentless` OFF | `rimflow/control.py` `FAMILIES`, `import_live`; `~/.local/state/rimmandrake/control/control.db` | `item_exam.py` only (below) | UNUSED | deleted; the row went by act `ct_000380` (`pipe show` no longer prints it) |
| the exam and dispute seams that launched as that family | `rimflow/item_exam.py`, `stage_dispute.py`, `.json`, settings fixtures | nothing (`git grep item_exam\|stage_dispute`: only each other, `settings_source`, one test list) | UNUSED | deleted |
| the bridge holder name `RELENTLESS` and its process env | `Utils/bridge_holder.py` (`RELENTLESS`, `process_env`), `model.py` (`RELENTLESS_HOLDER`, `write_name`), `proof_lint.Fx.rimflow` | nothing sets `RIMFLOW_BRIDGE_SEAT=RELENTLESS` (no caller of `process_env`; `Fx.rimflow` had no caller) | UNUSED | deleted |
| ledger writes `"for":"RELENTLESS"` on every BENCH filing (3,089 lines in `BENCH.jsonl`) | `model.to_disk` | the Workshop Pipeline's filings | USED | renamed: new lines say `CONDUCTOR`; old lines still fold to BENCH through `model.RETIRED_RUN_SEAT` (read only) |
| callers that typed the seat `RELENTLESS` | `maturation_dispatch.py` spawn `--for`, `FlowWorks/northstar/site_spec.py` + `trial_site.py` default seat, `tickburst_bench.py`, `repair_torn_ledger.py`, `slot_allocator.seat_key`, `dispatcher.py` | the Maturation Pipeline (spawn), the live proofs | USED | renamed to BENCH / CONDUCTOR; the slot fold deleted (the live override holds no such key) |
| status-board reader `fleet_mods.relentless_states` and its lines ("Relentless stopped trying", waits "Relentless") | `Utils/fleet_mods.py`, `ledger_state.py`, `maturation_now.py`, `owner_queue.py` | the Maturation page and the owner queue | USED | renamed `run_store_states`; lines say "its runs", "the pipeline" |
| run store words: committer `relentless@localhost`, notes "relentless: your clone…", `--store-dir` help | `rimflow/run_store.py`, `evidence.py`, `detached_helper.py` | detached runs' clone parking | USED | renamed `run-store@localhost`, "run store:" |
| fence file `.git/relentless.json` and its removers | `Utils/scratch_clone.py`, `rimflow/clone_park.py` | no writer; 0 such files in the pool | UNUSED | deleted |
| pool path `rm/relentless/clones` in readers | `art/serve_gated.py`, `push_refusal_census.py`, `bottleneck_measure.py`, `clone_mem_probe.py` | the art gate; two census tools | USED | renamed to `rm/runs/clones` and "pool clone" |
| link `~/rm/relentless -> runs` | Archmagi and SteveDesktop | no process, unit or repo names it (ps, units, Lodestar, MandrakeWorkflows, Hestia) | UNUSED | deleted on both |
| state folder `D:\ClaudeWork\rimmandrake\relentless_agent\` | Archmagi | `seeds\` read by `seed_trust.PRIVATE` (the daily findings judge); the rest (build notes, 2026-11-01..06) nothing | USED (seeds) / UNUSED (rest) | `seeds\` moved to `D:\ClaudeWork\rimmandrake\seed_trust\seeds\` (reader and the box wall in `run_rules.json` changed in the same commit, read back after the move); the rest deleted |
| 7 masks `rm-relentless{,-release,-wake,-job@}.*` | `~/.config/systemd/user/` on Archmagi | none (no unit file behind a mask) | UNUSED | deleted after deadman's copy took phase A of the guard (below) |
| the Pipeline window (14 tabs, one per station of the retired tick) | `rimflow/pipeline_watch.{py,sh}`, PIPELINE seat in `Utils/launch_fleet.ps1` | it watched `rm-relentless-*` units, which do not exist | UNUSED | deleted; the open window's processes ended; `launch_fleet.ps1` parses and `-Survey` lists 5 windows |
| register of lives | `Utils/ops_lives.py` | no caller or unit; output last written 2026-11-04 | UNUSED | deleted |
| jam classes (12, all jams of the retired tick, remedies in deleted code) | `rimflow/jam_classes.json` | `evidence_metrics` counts by class | UNUSED (the classes) | emptied; the lint takes an empty list; `default_journal` reads `RM_RUNS_ROOT` or the run store, not a `relentless` settings key |
| role name `relentless` and its carried wrap-up | `rimflow/role_launch.py` `wrapup_argv` | no role has that name | UNUSED | deleted |
| printed lines and help texts | `cli.py` (3), `maturation.py`, `maturation_autonomy.py`, `seat_restart.py`, `testpilot_route.py`, `preflight_backtest.py`, `evidence_metrics.py`, `incident.py`, `ops_watch.py`, `live_site.py`, `situational_pass.py`, `raid_trench_proof.py`, `model.py` | the two pipelines' tools | USED | reworded |
| setting texts | `ops_watch_rules.json` (4 `why` values), `run_rules.json` wall paths, `checker_box.py` script text | ops_watch, the checker box | USED | reworded / repointed |
| test lists naming deleted tests | `Utils/mutation/run_mutation.py` | the mutation harness | UNUSED (the rows) | deleted |
| simulation parameter labels | `Utils/sim/fanout_sim.py` | the simulator's printout | USED | reworded |
| rule and pointer lines | `CLAUDE.md`, `standing_rulings.md`, the retired-eras index, `LEXICON.md`, SteveDesktop `RUNBOOK.md`, `roles/conductor.md` | every reader | USED | rewritten |
| readers of records written before 2026-11-30 | `model.RETIRED_RUN_SEAT`, `queue_lint.py` and `handoff.py` folds, `incident.NOT_READERS`, `REMOVED_FAMILIES` (ops_watch, incident), `evidence_gate.TICK_WHY`, `wrapup.TICK_START_WHY`, `modledger_backfill` note prefix, `delivery_metrics` and `proof_cost` unit-name keys | old ledger lines, old alarm ids, old spend and stage records | HISTORY (read only) | kept, each as one named constant or pattern, each an ALLOW row with its reason in the check |
| the guards that refuse the word | `era_text.py`, `era_reach.py`, `retired_loops_check.py`, `entrypoint_inventory.py`, `live_retired.txt`, `ops_clocks.json` | the publish and deadman guards | USED | kept (a guard names what it refuses) |
| a skill override that hides the MandrakeWorkflows skill `relentless-pipeline` | `.claude/settings.json` | Claude Code | USED | kept: removing it would show that skill here |
| the English word in lore | `worldmap_effects.py` ("relentless sandstorms"), mod Defs, his own quote in `roles/designer_examples.md` | the game; the Designer | not the name | kept |
| comments and docstrings that cite where code came from | many files | nobody runs them | HISTORY | kept (the check reads them as provenance) |
| ledger shard `RELENTLESS.jsonl`, closed items, handoffs, dated design docs, lessons, transcripts, commit messages, item names | `infrastructure/state/`, `design/`, `conversations/` | replay and readers of history | HISTORY | not rewritten |
| this run's own transient units (the item's name holds the word) | systemd | systemd | HISTORY (an item name) | end with the run |

Counts: 27 rows; 12 deleted outright, 10 renamed or reworded, 5 kept as history, guards or plain English. No systemd
unit or timer was USED, so no unit was renamed.

## The widened check

`src/RimMandrake/rimflow/selftest_retired_word_gone.py`, a whole-tree check at `./publish` (boundary page
`design/specs/2026-11-30-retired-word-gone/boundary.md`). Its host half is `src/RimMandrake/Utils/retired_loops_check.py`
(deadman, every 15 min).

- Red, before the renames: the final check over the tree of `d631f70a7d9` (the commit before this run's first), read
  from git objects: **188 hits, FAIL** (log `D:\ClaudeWork\scratch\rl_census\red_at_d631f70a7d9.txt`).
- Green, after: the same check on this run's final tree: **PASS, 10,674 files read, 20 allow rows** (and again on the
  landed commit, in the item's close note).
- Its seven tests (one per promise) plant each kind of remnant (red) and each kind of history (green) on every run.
- Host half, red before: `retired_loops_check.py` with phase B read **9 problems** on the live host before the
  deletions (7 masks, the link, the old folder). Green after the deletions, at 7:32 PM PST: "retired loops stay off: 7 units
  masked, none loaded, no worker process, the deleted tick's units and folders absent". Its new cases 5e and 5f go red
  when their branch is removed (planted fault, seen) and green on the real code.
- The guard landed in two phases so deadman never saw a half state: phase A (the 7 masks no longer required) reached
  deadman's copy (`/home/mandrake/rm/dispatch` at `1f989feb4f`) before the masks were deleted; phase B (alarm on any of
  them) lands with this page.

## Units

No unit was renamed. The 7 `rm-relentless*` masks were deleted. Last reading of the deadman arm that keeps them gone:
see the close note of the item (it is read after this page lands).

## What is left of FOUNDRY and pulse (for the Conductor; not in his order)

- FOUNDRY in machinery: 120 files in `rimflow/`, `Utils/`, `.claude/` and the root scripts name it. The live ones: the
  seat key in `model.SEATS` and `RETIRED_SEATS` (old events replay), `cli.py`, `seat_restart.py`, `dispatcher.py`,
  `launch_fleet.ps1` and `install_wt_seat_profiles.py` (the FOUNDRY tile and placement), `slot_rules.json` and
  `slot_allocator` (a FOUNDRY seat key, item `RIMMANDRAKE_RETIRE_FOUNDRY_SLOT_KEY_INDEX_NAMED_A_GHOST`),
  `ops_watch_rules.json` texts, `modset_builder.py`. Mod content also uses the English word "foundry" (lore buildings).
- pulse in machinery: the deploy clone `/home/mandrake/rm/pulse-deploy` that `rm-deploy-update`, `rm-clone-pack` and
  other units run from; `rmpaths.py`, `scratch_clone.py`, `scratch_reap.py`, `ops_core/*` name it; the `rm-pulse.service`
  mask on Archmagi; `ops_clocks.json`. FlowWorks' water physics uses "pulse" as a plain word (not the name).

## What is not done, and why

- Comments and docstrings that cite where code came from still say the word (the check reads them as provenance, by
  design). A reader that prints its module docstring as help text can show it (`owner_queue.py --help` was reworded;
  others were not searched one by one).
- SteveDesktop has no host guard: nothing rechecks that its link stays deleted (`retired_loops_check.py` reads
  Archmagi only).
- `selftest_designer_exam_slots.py` is red (5 hook cases read None) on the tree of this run's first commit
  `104060295f`, which only deleted modules the test does not import, and on the final tree. Not on this run's path,
  not touched, not proven to be older than this run.
