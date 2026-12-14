# Disposition of the remainder of the companion part of the Bridge code review of 2026-12-13

Line `RIMMANDRAKE_BRIDGE_REVIEW_REMAINDER_ONE_CANCELLATION_TOKEN` (seat BENCH, detached run on SteveDesktop), on the
Conductor's decision: fix what makes a live verdict wrong, in code that has a caller; fix nothing in a tool with no
Python caller (tier 5); leave polish, except on lines this run changed.

The inputs are `MEASURED_NO_GAME.md` (the two Problems that HOLD with a caller) and the "Left" list of
`DISPOSITION_companion_part.md`. Each cited line was read again at HEAD before the fix. The tier of a tool is its row
in `fable/tables/tool_tiers.csv`. Every fix has a test that was seen red on the old source and green after. The
companion DLL was built (`build.py --gm`: 0 errors, 0 warnings) after each batch and was not deployed.

## The landed commits

| sha | what |
|---|---|
| `d5ee936bde` | batch 1: `JawaBenchMainQueue.cs`, the one door to the main thread, and the move of every site to it |
| `ebc3a3142e` | fresh read of batch 1: the reader's repairs (see below) |
| `34c72be8a2` | batch 2: `lineage-fate-misreads-nested-destroy` |
| `f43668518d` | batch 3: the thirteen description mismatches |
| `40f0febd3f` | fresh read of batch 2: the reader's repairs (see below) |
| `27a92f43a3` | fresh read of batch 3: the reader's repairs (see below) |

## Fixed

- `family-invokeasync-omits-cancellation-token` — fixed `d5ee936bde`. Every companion tool reaches the main thread
  through `ctx.OnMain(body, cancellationToken)` (`JawaBenchMainQueue.cs`); the token is a required parameter. The
  wrapper checks the token again when the body is dequeued, so a body whose client gave up does not run even on a
  queue that ignores the token. 364 sites gained the token by a mechanical change; 122 sites that already passed one
  now go through the same door. Seven cleanup bodies in `finally` blocks (game speed, timer and suite restores) go
  through `ctx.OnMainEvenIfCancelled`, which takes no token on purpose. Tests:
  `src/RimMandrake/bridgetools/selftest_main_queue.py` (C# harness `MainQueueSelfTest/Program.cs` on a copy of the
  server's queue: a cancelled call does not run, a retry after a stall runs one body; a mutant wrapper with no token
  fails four units) and its source guard (no `MainThread.InvokeAsync` outside the wrapper; `OnMainEvenIfCancelled`
  only inside a `finally`). Eight source-shape selftests that pinned the text `MainThread.InvokeAsync` now read
  `ctx.OnMain`.
- The fresh reader of batch 1 repaired, in `ebc3a3142e`: `selftest_world_tile_import.py` returned its process object
  instead of the exit code (a fault this run made); `jawa/pawn_flight` restored the speed of a game loaded meanwhile;
  `jawa/game_comp_timing` and `jawa/run_scenes` waited for a report or cleanup dispatch past their own deadline;
  `WaitForGameTicks` ignored a first poll that met the target on the deadline; and five test gaps.
- `lineage-fate-misreads-nested-destroy` — fixed `34c72be8a2`. The ingest and absorb postfixes mark the event
  `whole` when the thing was destroyed inside the call, and the fate rule (`JawaBenchLineageFateCore.cs`) links a
  whole ingest or absorb to its destroy in either order. A meal eaten whole counts its whole stack, not 0. The
  rimdrive fake records the engine's order (destroy first) and uses the same rule. Test:
  `selftest_lineage_fate.py` (C# harness `LineageFateSelfTest/Program.cs`, four units red on the old rule).
- The fresh reader of batch 2 repaired, in `40f0febd3f`: an older partial absorb no longer outranks a later whole
  ingest of the same stack (a fate rule fault this run made), with its harness case and a source check that the tool
  returns the core's fate.
- `arg-guard-first-call-caveat-stale` — fixed `f43668518d`: `firstCallCaveat` deleted (no reader); the file header
  and `JawaBenchInit.cs` say the guard installs at bridge registration.
- `arg-report-unknown-action-omits-own` — fixed `f43668518d`.
- `room-get-zero-rooms-inference-wrong-with-errors` — fixed `f43668518d`: the zero-rooms reading names
  `outdoorsCheckErrors`; the ResultDescription names `outdoorsSkipped` and `outdoorsCheckErrors`.
- `bed-read-mode-not-in-result-description` — fixed `f43668518d`.
- `cache-audit-result-description-names-stalecount-not-returned` — fixed `f43668518d`: the ResultDescription names
  the returned `{cached, stale}` objects.
- `engine-state-reports-setting-not-engine` — fixed `f43668518d`: `jawa/flowworks_engine_state` returns
  `depthEngineActive` (FlowWorks' `DepthEngineActive`, the running game's switch) beside `depthEngineEnabled` (the
  saved setting, which applies from the next load).
- `log-suppress-param-omits-testerror` — fixed `f43668518d`.
- `tile-cache-verify-skips-one-field` — fixed `f43668518d`: `verifiedNull` reads back all five fields.
- `awareness-result-description-names-counts-not-returned` — fixed `f43668518d`.
- `gravship-launch-negative-outcome-description-false` — fixed `f43668518d`: the description says a launch through
  the tool never has a negative landing outcome.
- `gravship-land-pause-claim-not-enforced` — fixed `f43668518d`: the description says the speed is left as it was.
- `lord-set-job-offers-impossible-route` — fixed `f43668518d`: the refusal no longer offers a route that is always
  refused.
- `tile-cache-audit-says-every-disagreement-but-skips-temperatures` — fixed `f43668518d`: the description and note
  say the temperature caches are counted, not compared, and name `jawa/world_cache_audit includeTemps=true`.

Test for the thirteen: `src/RimMandrake/bridgetools/selftest_review_remainder.py`, 13 of 13 green, 0 of 13 on the
old source.

The fresh reader of batch 3 repaired, in `27a92f43a3`, faults in the files this run changed: `jawa/bridge_arg_report`
did not count a stale-refused call in `callsObserved`; `jawa/world_cache_audit` counted a tile twice when `tiles` and
`range` overlap; `jawa/tile_cache_audit` read an earlier hilliness override as "by design"; a FlowWorks body report
claimed `indexAgrees` without a check; `jawa/gravship_launch_check` said `wouldLaunch` while a landing was pending;
`jawa/lord_set_job`'s failure message contradicted its read-back; `jawa/room_get` with `limit=0` read as impassable.
The test now has 21 checks.

## Left

- `family-invokeasync-omits-cancellation-token` in `JawaBenchMapCompTiming.cs` (two sites without the token, one
  cleanup in a `finally`) — left: the LeaningScrub run owns that file. `selftest_main_queue.py` names the file as
  the one exception; remove its `LEFT` row when the file moves to `ctx.OnMain`.
- `mapcomp-cleanup-via-main-thread` — left: the LeaningScrub run owns `JawaBenchMapCompTiming.cs`.
- Tier 5, no Python caller (the Conductor's decision): `basegen-unknown-symbol-succeeds`,
  `connect-cells-unknown-stuff-becomes-default`, `faction-rename-drops-unmatched-defname`,
  `only-generated-description-says-label`, `links-set-success-on-partial-path`, `links-validate-success-on-unread-csv`,
  `social-cancel-success-ignores-remove-errors`, `social-marry-reports-success-when-no-ceremony-started`,
  `cathedral-stage-present-on-every-map`, `kcsg-structure-recentred-on-clipped-rect`,
  `ritual-obligation-exact-name-refused-as-ambiguous`, `ritual-obligation-remove-exact-name-refused-as-ambiguous`,
  `type-visibility-not-found-hides-load-failure`, `lore-stage-fail-shape-not-described`,
  `transporter-dry-run-skips-gates-on-spawn-path`, `gene-set-apply-not-read-back`, `droid-format-tier-set-unchecked`,
  `anomaly-knowledge-nowhere-to-go-message-incomplete` (HOLDS), `thing-screen-rects-drops-multicell-things` (HOLDS) —
  each left: tier 5.
- Unverified, waiting for a live measurement (`MEASURED_NO_GAME.md` §The 22 live-game measurements; this run took no
  game): `destroy-batch-pawn-guard-covers-spawned-pawns-only`, `objects-remove-no-map-guard`,
  `spawn-batch-stuffless-op-logs-red-error`, `get-defs-list-cap-cuts-silently`, `terrain-capture-top-reads-overlay`,
  `select-things-success-not-read-back`, `send-letter-no-read-back`, `drive-deepen-levels-has-no-default`,
  `flowworks-pulse-abandons-a-pulse-in-flight`, `scene-slice-wait-is-the-run-budget`, `deepfire-binds-first-type-copy`,
  `tick-timing-cleanup-through-main-thread`, `deviation-undo-deletes-prior-journal`, `alloc-landings-cap-reads-none`,
  `tick-wait-timeout-blind-during-stall`, `mod-hooks-prepatcher-twin-takes-plain-name`,
  `tps-explained-open-scope-double-counts` — each left: unverified, no game taken.
- Polish not on a changed line — left by the Conductor's decision.

## Skill lines for the skill curation pass (not edited, by the brief)

- `skills/rimbridge/references/tool_census.txt:33` lists `jawa/bill_add_legacy` and `:43` lists `jawa/canal_dig`;
  both tools were deleted in `87ba7a4136`. `:126` lists `jawa/hot_reload_defs`, which still exists and says RETIRED.
- `skills/rimbridge/SKILL.md:228`, `skills/live-debugging-proof-harness/SKILL.md:544`,
  `skills/live-debugging-proof-harness/references/lightspeed-authoring.md:124`, `:126`,
  `skills/rimworld-load-round/SKILL.md:48`, `:55`, `skills/rimworld-modding/SKILL.md:140`, `:164` — each names
  `jawa/hot_reload_defs` as retired, which is true; no line offers it as a step.
- New from this run: `skills/rimbridge-companion/SKILL.md:131-142` shows the `[Tool]` pattern as
  `ctx.MainThread.InvokeAsync(..., cancellationToken)` and `skills/rimbridge-companion/references/traps.md:10` says to
  pass the token to `InvokeAsync`. A new tool written that way now fails `selftest_main_queue.py`; the pattern is
  `ctx.OnMain(() => ..., cancellationToken)`, and a `finally` restore is `ctx.OnMainEvenIfCancelled(...)`.

## Live readings on Steve2 (2026-12-14)

Game: Steve2 (SteveDesktop, instance b), RimWorld 1.7, Steve2's small list plus `mandrake.rm.explosiveknockback` and
`lwm.deepstorage` for the Explosive Knockback suite. Companion built from `824805a87d`, then `cfe43483b7` and
`4a647eba91` of this run; census 463 of 463 jawa tools registered after each deploy. Scripts:
`Transient/live/*.py` of run `RIMMANDRAKE_RUN_THE_BRIDGE_REVIEW_S_LIVE_READINGS_ON_ONE`.

- The cancellation token: PASS. A 75 s main-thread block (`jawa/tps_test_block`), then `jawa/spawn_batch`
  `Gold:x,z,3`, which reached the server's 60 000 ms deadline (`_rimBridgeTimeoutMs` is accepted only by tools that
  declare it). With no retry, 0 Gold landed at (120,100). With one retry while frames were still stopped, exactly one
  stack of 3 landed at (100,100), and the retry returned after 12.9 s.
- A gave-up call leaves nothing changed: PASS.
  - Speed: `jawa/order_pawn` was cancelled at 60 s, and the game read Paused again (tick 3805).
  - Timer: a cancelled `jawa/game_comp_timing` run read `armed=false` and `uninstallError` null afterwards.
  - Suite: `jawa/run_scenes` on the Explosive Knockback suite (ticks 30000, frameBudget 5) was cancelled at 60 s.
    The player's `maxThrowCells` read 9 again (the suite sets 6), and a second run ran to an overall PASS, so the
    step owner was released.
- `jawa/thing_lineage` fates: PASS. `MealSimple40314` reads `eatenBy:Human412` (ingest event `whole:true`), and
  `Steel40315` reads `absorbedInto:Steel40316` (the merged stack holds 30). Seen, not changed: each `detach` event is
  journalled twice at the same tick; `fate` is unchanged by it.
- `jawa/flowworks_engine_state`: PASS, `depthEngineActive: true`, a bool.
- `jawa/world_tile_cache_reset`: PASS. `prove_world_cache_audit.py` passed all its checks but does not call the reset,
  so the reset was called directly on tiles 100-104: `tilesReset 5`, `verifiedNull true` with 5 `secondaryBiome`
  values set before, and the audit's `staleTotal` went from 5 to 0.
- `jawa/gravship_launch` and `jawa/gravship_land`: PASS. `python.exe src/RimMandrake/bridgetools/prove_gravship.py`
  read rc 0 in 72 s, "ALL CHECKS PASSED": launch, travel, landing on tile 946, 3 colonists alive, all parts present.
- Smoke of ordinary use: PASS. The 20 `jawa/*` tools that `src/RimMandrake/Utils/` and the mods' scenes, validation
  and northstar code name most, by the count of files: static_call, list_things, spawn_pawn, mod_settings_field,
  list_pawns, destroy_batch, set_terrain_batch, flowworks_excavation_drive, map_info, build_batch,
  pawn_force_incapacitate, weather_set, get_defs, spawn_batch, set_roof_batch, set_draft, clear_ui, ordered_job,
  kill_hostiles and running_mods. Each answered one normal call (21 calls, 0 failed, every one under 0.2 s), and
  `Player.log` past the smoke's byte mark holds 0 exceptions, 0 `OperationCanceledException` and 0
  `TaskCanceledException`.
- `Player.log`: one companion fault was found and fixed. `jawa/mod_settings_field` asked GimmeSomeSlack's first Mod
  handle for `AerialSettings`, and `Verse.Mod.GetSettings` logged a red "attempted to read two different settings
  classes" (6 lines over two GSS runs). Fixed in `4a647eba91`, with `selftest_settings_handle_skips_other_class.py`
  red, then green. Live after the redeploy: three `list` reads (Aerial, GSS, Aerial) and a full GSS ui run logged 0
  ERROR lines and 0 exceptions; a marker line written through `Verse.Log.Warning` proved the log was being written.

- The fresh read of this run's code (`fresh_reader.py read --fix 542ba7ed4f`) repaired it in `3c0a2df736`.
  - `jawa/mod_settings_field` now finds an exact cached match on any handle before it creates the class on an uncached one.
  - The awareness generation hook is not installed twice.
  - `own_preset_check` compares a whole user string; `prove_stat_and_room` requires each indoor temperature.
  - Five test gaps are closed.
  Companion `3c0a2df736` was deployed to Steve2 and read again on a fresh quicktest colony:
  - census 463 of 463;
  - the 20-tool smoke answered every call, 20 of 21 with `success:true`. `jawa/ordered_job` read a true `success:false`:
    the Goto ended at once and the pawn's job read `Wait`; a reachable cell read `success:true`;
  - three settings `list` reads (Aerial, GSS, Aerial) succeeded;
  - the GSS abort and `jawa/gss_stage` readings PASS again;
  - `Player.log` past the mark: 0 ERROR, 0 exceptions, 0 `OperationCanceledException` and 0 `TaskCanceledException`,
    with a marker line seen.
- Steve2 was left closed, with companion `3c0a2df736` deployed, the release Explosive Knockback DLL back in its Mods
  folder and its original `ModsConfig.xml` restored.

## Instruments that could not look on SteveDesktop (not caused by this run)

- `selftest_clear_ui_hud.py` fails its engine half because `Assembly-CSharp.dll` is not at
  `/mnt/d/SteamLibrary/steamapps/common/RimWorld/RimWorldWin64_Data/Managed/`; the test declares this as a failure on
  purpose.
- `selftest_world_tile_import.py` died in the Linux .NET SDK, which has no libicu here; the test now sets
  `DOTNET_SYSTEM_GLOBALIZATION_INVARIANT=1` and passes.
