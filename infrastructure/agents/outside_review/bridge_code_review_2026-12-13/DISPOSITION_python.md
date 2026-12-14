# Disposition of the Python part (proofs that book the wrong verdict)

Line `RIMMANDRAKE_BRIDGE_REVIEW_PYTHON_PART_PROOFS_BOOK_THE_WRONG`, on the Conductor's decision of 2026-12-13: "fix now
what makes a live verdict wrong; count use before any tool is deleted". The review read commit `2f6fbda88c`; each
line below was re-read at the tip before it was changed. Each fix has a test that was seen red and then green. Each
landed batch had one fresh read, and the reader's own repairs are named with the batch.

The landed batches and the reader repairs:

| batch | what | fresh-read repair |
|---|---|---|
| `5c357f41b7` | read-only tool list | `14e86ecf93` |
| `5fd6f783be` | `proof_exit` and the could-not-look family | `f8febedaa3` |
| `1ffa1a9979` | `bridge_bundle_proof` EVIDENCE and PROFILE | `75546152fc` |
| `d1f9e1cfb5` | lifecycle stops, startup types, own-logic causes | `695a8520ad` |
| `6b8293ecab` | gravship calm, TPS blind, scene repeats, launch ready | `e051d66e5c` |
| `581dbdf8b8` | hardwired logs and the other py01-py08 Problems | `414e404684` |
| `5b723ca011`, `99eb1158d7` | per-tool call counts | `ce7c9556be` (a fallback log the census could not find reads PARTIAL, never COMPLETE) |

## Verdict faults (top-20 ranks 1, 2, 3, 12, 13, 16)

- `read-tools-refused-as-mutations`: fixed in `5c357f41b7`. `READ_ONLY_TOOLS` holds every companion tool whose
  description says READ ONLY, and a selftest parses the C# and fails on a miss or a stale entry.
- `rimbridge-client-docstring-lists-debug-discovery-safe` (the docstring twin): fixed in `5c357f41b7`.
- `exit-one-scene-tick-wiring-connect`, `exit-one-deepfire-log-check-blind`, `exit-one-three-tools-connect`: fixed in
  `5fd6f783be`, through the shared `bridgetools/proof_exit.py`.
- `proofs-drive-old-map-after-failed-start`: fixed in `d1f9e1cfb5`. In the six lifecycle proofs, `if not lc.ok`
  exits 2 through `proof_exit.could_not_look`.
- `startup-types-replaces-the-loaded-game`: fixed in `d1f9e1cfb5`. A game is started only with `--new-game`.
- `evidence-marker-filter-never-matches`: fixed in `1ffa1a9979`. The marker filter keeps `<cid>.json`, the name the
  client writes.

## family-could-not-look-exits-one (30 causes)

The route is one: a proof that could not look exits 2. The worker's `proof_verdict`
(`infrastructure/stevedesktop/worker.py`) already books exit 2 as UNMEASURED, so it stays unchanged.
`selftest_proof_exit.py` runs each of the 30 proofs with no bridge and reads exit 2 and an UNMEASURED line.

- Fixed in `5fd6f783be` (shared connect `proof_exit.connect`, or `proof_exit.run(main)`, or `could_not_look`):
  - `exit-one-wreck-reads-connect`, `exit-one-sea-dive-floor-set`, `exit-one-tap-certificate-no-game`;
  - `exit-one-deepfire-floor-own-raises`, `exit-one-deepfire-status-thoughts-own-raises`,
    `exit-one-deepfire-proxy-storage-own-raises`, `exit-one-deepfire-worn-glow-own-raises`,
    `exit-one-deepfire-firstcoat-own-raises`;
  - `exit-one-flowworks-pulse-site`, `exit-one-true-tool-outcomes-connect-traceback`,
    `exit-one-thing-tick-timing-connect-traceback`, `exit-one-terrain-overlays-connect-traceback`,
    `exit-one-excavation-rect-fields-traceback`, `exit-one-list-pawns-hostile-mad-import-connect`,
    `exit-one-ordered-rescue-session-traceback`, `exit-one-colony-holds-keyerror`,
    `exit-one-stage-ops-no-bridge-traceback`, `exit-one-nulltex-bad-json-traceback`.
- Fixed in `d1f9e1cfb5`:
  - `exit-one-new-tools-census-unreadable-dll`: an unreadable DLL exits 2.
  - `exit-one-load-session-failed-call-scored`: a call that did not answer is an ERROR row and exits 2.
  - `exit-one-fish-bestiary-unmeasured-shore`: an unmeasured shore is kept apart from a reading.
  - `exit-one-deviation-record-selftest-no-sdk`, `exit-one-patch-switch-selftest-no-sdk`: the line carries the
    UNMEASURED phrase that `run_selftests.classify` reads.
- Fixed in `6b8293ecab`:
  - `exit-one-gravship-calm-failure`: a failed calm exits 2.
  - `exit-one-tps-startup-blind`: no heartbeat file exits 2.
  - `exit-one-scene-repeats-no-verdict-text`: the judge of the twenty-orders repeat and the judge of the planted-order repeat say COULD NOT LOOK when the stage refused the orders.
  - `exit-one-launch-ready-listener-unknown`: verdict `LISTENER_UNKNOWN`.

## family-hardwired-one-six-player-log (4 causes)

All four are fixed in `581dbdf8b8`. `LOG` is `game_paths.PLAYER_LOG`, which follows 1.7's `Logs` folder and a named
game's own folder. `selftest_no_hardwired_player_log.py` fails on any such literal in `src/`.

- `forge-cycle-ticks-reads-retired-player-log`, `contagion-burn-reads-retired-player-log`,
  `biome-timelapse-reads-retired-player-log`: fixed.
- `biome-quicktest-reads-retired-player-log` (unverified in the review): fixed the same way.

## The other verified Problems of py01-py08

- Fixed in `1ffa1a9979`:
  - `evidence-checks-only-calls-it-found`: EVIDENCE fails when it has fewer markers than calls made.
  - `bundle-docstring-profile-order-stale`: the PROFILE sentence is corrected.
- Fixed in `d1f9e1cfb5`:
  - `selftest-takes-tool-list-from-the-game`: `prove_new_tools --selftest` uses a fixed tool fixture.
- Fixed in `f8febedaa3` (the fresh reader of `5fd6f783be`):
  - `colony-holds-h3-cannot-fail`: H3 reads the painted area back.
- Fixed in `581dbdf8b8`:
  - `swale-clear-area-is-dry-run`: `dryRun=False`; a clear that fails exits 2.
  - `swallowed-timeouts-keep-600s-calls-going`: a timed-out call exits 2.
  - `framehist-row-cannot-fail`: the row parses `frameHist.merged` and `session`.
  - `census-misses-tool-in-second-argument`: the caller-args census (`selftest_bridge_caller_args.py`) reads a tool named in the second argument, which adds 864
    checked calls with 0 mismatches. The call the finding named now sends `kindDef`.
  - `bridge-utilization-one-timeline-for-all-games`: there is one hold timeline per game host.
  - `biome-check-exits-0-on-missing-biomes`: exit 1 on MISSING, exit 2 on a refused `get_defs`, and an unmarked row
    is not found.
  - `lease-check-asserts-only-not-pass`: the test asserts each exact verdict. A planted mutation went red.
  - `latency-samples-include-client-overhead`: the docstring says the samples include the client's own work.
  - `guard-skips-rows-without-pid`: a row with no pid is foreign and presumed alive. The callers' guard runs only
    before `go_to_main_menu`, and every client start row carries a pid.
  - `stage-map-unrun-row-printed`: only the rows asked for are printed.
  - `docstring-claims-one-declared-write`: every write is listed.
  - `nodrain-site-hint-names-wrong-save`: the hint names `stage_proof_site.py`.
  - `companion-identity-known-is-dead`: `known()` and its test assertion are deleted.
  - `build-staged-dead-dotnet-branch`: the dead `if dn:` is gone.
- No longer holds: `selftest-takes-inherited-driver-lock`. At the tip, `selftest_bridge_gate.py` lines 28-29 drop
  `RM_GAME_INSTANCE` and `RIMFLOW_DRIVER_LOCK`. Under its test ledger, game a has no driver-lock path without
  `RIMFLOW_DRIVER_LOCK` (`game_lock.py` lines 145-154), so no real lock is written.
- Left, because `load_session.py` has no caller in the tree (outside its own file, only comments and `scene.py`'s
  list of old layers name it): `ledger-overwritten-by-second-run`, `aborted-run-writes-no-ledger`, `unregistered-items-are-dead`.

## Candidate 1 of fable/REPORT.md: the per-tool count

Landed in `5b723ca011` and `99eb1158d7`:
- Each session row in `rimbridge_client.py` carries `"tools": {tool: calls}`. `scene.py`'s sessions go through the
  same client (`client_name="scene.py"`), so the same row counts them.
- A session still open at process exit writes its row then, marked `"unclosed"`. Before this, such a session wrote
  no row.
- The census reads both session logs of its own box by default: the log of the process's data root, and the log
  under the agent-storage fallback that `rmpaths` takes when `RM_DATA_ROOT` is unset. On SteveDesktop the two are
  `D:\RimTest\data\scratch` (9606 rows) and `D:\ClaudeWork\rimmandrake\scratch` (22 rows).
- `bridge_tool_census.py --since <date>` prints the companion tools with zero calls since that date. The census exits 2
  (PARTIAL, UNMEASURED or COULD NOT READ) until every counted session carries per-tool counts.
- Retiring the tools with no caller waits for this count, on Archmagi and on SteveDesktop.

The command, and what it printed on SteveDesktop at 2026-12-13 9:48 PM PST (exit 2):

```
python3 src/RimMandrake/Utils/bridge_tool_census.py --since 2026-12-14 \
    --remote mandrake@archmagi-wsl=/mnt/d/ClaudeWork/rimmandrake/scratch/bridge_sessions.jsonl
read /mnt/d/RimTest/data/scratch/bridge_sessions.jsonl: 127 session(s) since 2026-12-14, 0 with per-tool counts
read /mnt/d/ClaudeWork/rimmandrake/scratch/bridge_sessions.jsonl: 0 session(s) since 2026-12-14, 0 with per-tool counts
read mandrake@archmagi-wsl:/mnt/d/ClaudeWork/rimmandrake/scratch/bridge_sessions.jsonl: 85 session(s) since 2026-12-14, 0 with per-tool counts
companion tools with zero calls since 2026-12-14: 473 of 473
UNMEASURED: no session row since 2026-12-14 carries per-tool counts; the zero list above proves nothing
```

UNMEASURED is the expected reading: the clones that drive the games (`~/rm/runner` here, `~/rm/archrunner` on
Archmagi) run the client from before `5b723ca011` until they next sync. The census reads COMPLETE once every row since
the date carries counts.

## Checks that could not go red and now can: the PASS rows that rested on them

No mod's rows rest on these checks. Each one belongs to a bridge item. No row is changed here.

- `bridge_bundle_proof.py` EVIDENCE (`evidence-marker-filter-never-matches`, `evidence-checks-only-calls-it-found`):
  - item `BRIDGE_CALL_EVIDENCE_WIRE_LOST_REPLY_UNKNOWN`, check A1 (the bundle's EVIDENCE check: every mutating call leaves its evidence);
  - Conductor verify PASS of 2026-11-25T19:46:49Z, sha `04ff1e5aac14` ("Steve1 30-mod targeted load (HAR loaded),
    companion 22e8aa729c19");
  - Conductor verify PASS of 2026-11-25T19:51:25Z, sha `87d8821c20c3`;
  - evidence `/mnt/d/ClaudeWork/rimmandrake/bundles/WB-pipeline-bridge-20261125-192133/b_EVIDENCE.log`.
- `prove_companion_safety_fixes.py` row `framehist_json_parses` (`framehist-row-cannot-fail`):
  - item `RIMMANDRAKE_DEPLOY_COMPANION_SAFETY_FIXES_FOUR_COMMITS_WAIT`, verify and close of 2026-11-15T16:10:58Z and
    16:11:03Z, sha `59228b430c` ("8 PASS + 1 INFO");
  - item `RIMMANDRAKE_FIX_FRAMEHIST_JSON_SLOW_ARRAY`, close of 2026-11-15T14:26:38Z, which names this row as its live
    proof. Its own evidence is the C# HealthSelfTest, which could go red.
- `prove_colony_holds.py` H3 (`colony-holds-h3-cannot-fail`):
  - item `RIMMANDRAKE_BUILD_COLONY_STATION_HOLDS_BYSTANDERS_BY_AREA`, verify of 2026-11-25T09:23:10Z, sha
    `e0babac584de` ("H0-H4 PASS").
- These checks are selftests and carry no ledger PASS rows: `prove_new_tools --selftest`, `selftest_bridge_caller_args`
  and `selftest_preflight_bridge`'s lease test.
- The PROFILE change of `1ffa1a9979` goes the other way: a flip of 0.0 s could only FAIL before and can PASS now.

## Live readings on Steve2 (2026-12-14)

Game, list and build: see `DISPOSITION_remainder.md` §Live readings on Steve2. Each proof ran as
`python.exe src/RimMandrake/bridgetools/<proof>.py` after a reload of one base save (quicktest colony), through
`Transient/live/run_proofs.sh`. A census through `prove_new_tools.py --census` read 463 of 463 after each deploy, once
this run's `824805a87d` made the census follow the named game's companion DLL (`game_paths.COMPANION_DLL`; it had read
a fixed Steam path, so it read UNMEASURED on Steve2; `selftest_companion_dll_follows_game.py`).

PASS (22 of the 30 proofs ran):
- `prove_scene_tick_wiring` (7 PASS), `prove_act_batch` (8), `prove_calm_profile`, `prove_run_until` (13),
  `prove_mod_hooks` (3), `prove_true_tool_outcomes` (4), `prove_thing_tick_timing`, `prove_terrain_overlays_cleared`,
  `prove_excavation_rect_fields`, `prove_list_pawns_hostile_mad`, `prove_ordered_rescue` (5/5),
  `prove_drawn_positions`.
- `prove_run_life_cycle` 3/3, once Explosive Knockback's proof build and `lwm.deepstorage` were on the list (before
  that, its row 3 read UNMEASURED: the suite was not loaded).
- `prove_stage_ops` 5/5, after a fix of this run. R3 had read FAIL, because Cherry Picker on Steve2 removes Hussar; R3 now
  takes the first xenotype `jawa/get_defs` resolves (Sanguophage here) and reads UNMEASURED when none resolves
  (`824805a87d`, `selftest_prove_stage_ops_xenotype.py`).
- `prove_three_tools`: 42 PASS, 0 FAIL, 3 UNMEASURED, after fixes of this run. It had read 5 FAIL on a working companion:
  - Three raid rows: the client refuses raids while raid tests are paused, so the rows now read UNMEASURED (COULD NOT
    LOOK, raid pause).
  - The Unity row: 1.7 sends `Debug.LogException` as an Error, so its source reads `unity Error`.
  - A calm load row read the release reason `campaign-profile`: a real companion fault, fixed in C#. `JawaBenchCalm.Active`
    and `JawaBenchAwareness.WildTickPre` now check the lease before the profile, so a load right after a calm ends
    reads its own release reason.
  The rows are held by `selftest_prove_three_tools_rows.py`, and the C# order by
  `selftest_calm_release_reason_order.py`.
- `prove_deepfire_floor` 22/22, `prove_deepfire_firstcoat` 10/10 and `prove_deepfire_proxy_storage` 17/17. The six
  Deepfire proofs first read UNMEASURED with the log unproven (`jawa/health` was not armed), then COULD NOT LOOK with
  "no 'Deepfire' category": the debug tree answers in pages, and the proofs read page one. Fixed in `cfe43483b7`
  (`RimBridge.call` reads every page; `selftest_debug_children_all_pages.py`).

FAIL that is not the bridge:
- `prove_flowworks_pulse`: 2 FAIL in P2. The oracle has no sheet pass, and the game's natural pulses equal the tool's
  (`RIMMANDRAKE_TEACH_PULSE_ORACLE_THE_SHEET_PASS`).
- `prove_deepfire_status_thoughts` 25/26 and `prove_deepfire_worn_glow` (2 styling rows): LuminousPigment behaviours on
  1.7 (see `DISPOSITION_companion_part.md` §Live readings on Steve2).
- `prove_deepfire_god_deltas` 7/10 with 9 UNMEASURED: Ninefold is not on Steve2's list.

Other live runs:
- `python.exe src/RimMandrake/bridgetools/shoot_swale_canal.py`: PASS. It regenerated the map as RM_FloodedCanyon, dug
  27 cells in each of the dry, half and full segments, and wrote four captures. The capture
  `D:\ClaudeWork\rimmandrake\instances\b\Screenshots\swale_all__cell_rect.png` shows a dry strip and two filled strips.
- `python.exe src/RimMandrake/bridgetools/check_map_biomes_live.py`: the instrument PASS, rc 1. It reads 0 of 27 biomes
  in `world/ASHKARR_WORLDMAP_tiles.csv`: that export names `RUT_` biomes, and Steve2's list ships the `RM_` twins. A
  direct `jawa/get_defs` confirms it: `RM_FloodedCanyon` found, `RUT_Desert` not found. It ran on a loaded game, not at
  the menu (read-only either way, as its docstring says).

Not run (COULD NOT LOOK on this list; each needs a mod, save, flyer or display state that Steve2's small list does not
hold): `prove_middenshell`, `prove_plant_predator`, `prove_trade_price_probe`, `prove_canonical_guard`,
`prove_render_guard`, `prove_quicktest_world`, `prove_startup_types`, `prove_venomvine_flyer`, `prove_sea_dive_floor`,
`prove_wreck_reads`, `prove_tap_certificate`, `nulltex_probe`, `prove_colony_holds`. Command for each:
`python.exe src/RimMandrake/bridgetools/<proof>.py` on a game whose list holds its mod.

## Untested parts

The other parts with no complete test:
- The six lifecycle stops are tested only by an AST shape check (`selftest_proof_exit.lifecycle_failures_stop`) and
  by the Graffiti fresh-quicktest selftest. No lifecycle failure was run live.
- The per-tool count from a live game is untested: the session rows were made offline, through a stubbed
  `_request`.
