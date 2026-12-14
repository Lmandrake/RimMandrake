# Disposition of the companion part of the Bridge code review of 2026-12-13

Line `RIMMANDRAKE_BRIDGE_REVIEW_COMPANION_PART_FIX_FALSE_SUCCESS_IN` (seat BENCH, detached run on SteveDesktop),
on the user's order of 2026-12-13, "Read it and decide what to do with its contents.", relayed by the Conductor:
fix now what makes a live verdict wrong, in tools that have a caller; leave a tool with no caller; delete what says
it is removed.

The evidence is `MERGED_FINDINGS_v3.json` and `MERGED_REPORT_v3.md` in this folder. Each cited line was read again
at HEAD before the fix. The tier of a tool is its row in `fable/tables/tool_tiers.csv`
(tier 5 = no Python caller). Every fix has a source-shape test in
`src/RimMandrake/bridgetools/selftest_review_false_success.py`, seen red on the source before the fix and green after,
or a C# selftest unit named below. The companion DLL was built (`build.py --gm`: 0 errors, 0 warnings) and was not
deployed.

## The landed commits

| sha | what |
|---|---|
| `c7e4d32d42` | batch 1: the six top-20 causes that have a caller |
| `2d5e6fa0a2` | batch 1: `style_door.py` `_materialise`, needed for the publish of batch 1 |
| `07aaa3f4b5` | fresh read of batch 1: the reader's repairs |
| `22a0cc3351` | batch 2: the three data-loss exceptions and the false-success fixes in tiers 1 to 3 |
| `3ba76f7d53` | fresh read of batch 2: the reader's repairs |
| `c6ae43ed34` | batch 3: the remaining behaviour Problems, `battery_set`, `set_roof_batch` |
| `e80ff83856` | fresh read of batch 3: the reader's repairs |
| `87ba7a4136` | batch 4: Candidate 2 of `fable/REPORT.md` (the removed tools and the dead code) and the description mismatches in the files already changed |

## Fixed

- `set-forbidden-release-allows-what-was-forbidden` — fixed `c7e4d32d42`: `jawa/set_forbidden` takes `ids` and returns `flipped`; `colony_holds.py` frees only the flipped ids, and against an older companion it frees the whole station with a named NOT RESTORED line.
- `tryrect-clips-rect-silently` — fixed `c7e4d32d42`: `TryRect` refuses a sizeless rect or a rect wholly off the map; replies carry `cellsOffMap`.
- `cell-temperature-fallback-reads-as-a-number` — fixed `c7e4d32d42`: `jawa/cell_temperature` returns null when no reading exists; the Warcasket and ExplosiveGrowth site checks were repaired in the same commit.
- `map-generate-success-ignores-failed-finalize` — fixed `c7e4d32d42`: `success = finalizeFailed == 0`.
- `pit-report-promises-fillraw-it-no-longer-sends` — fixed `c7e4d32d42`: `jawa/flowworks_pit_report` sends `waterDl`; `pit_exposure_live.py` and `validation_v2.py` read it.
- `campaign-per-operation-gate-untested` — fixed `c7e4d32d42`: `UnitsSafety.cs` tests the six per-operation refusals of the CAMPAIGN gate.
- `container-fill-success-after-every-entry-failed` — fixed `22a0cc3351` (tier 5, kept in scope as data destroyed under a false success): every entry is parsed before the clear; the CompQuality check came in `07aaa3f4b5`.
- `research-reset-ungated-no-opt-in` — fixed `22a0cc3351` (tier 5, in scope): `jawa/research_reinvented_reset` needs `confirm` and is in FTestOnly.
- `texture-export-overwrites-any-path` — fixed `22a0cc3351` (tier 5, in scope): refuses an existing file and a path that is not `.png`.
- `pawn-force-incapacitate-success-ignores-changed` — fixed `22a0cc3351`.
- `pawn-resurrect-success-ignores-tryresurrect` — fixed `22a0cc3351`.
- `pawn-force-mental-break-success-ignores-started` — fixed `22a0cc3351`.
- `pawn-mental-success-true-when-not-started` — fixed `22a0cc3351`.
- `pawn-gear-unknown-stuff-becomes-default` — fixed `22a0cc3351`: an unknown stuff is refused.
- `build-check-unknown-stuff-becomes-default` — fixed `22a0cc3351`: an unknown stuff is refused.
- `thing-props-success-when-all-skipped` — fixed `22a0cc3351`.
- `player-settings-success-ignores-refusal` — fixed `22a0cc3351`.
- `set-plants-success-comment-contradicts-code` — fixed `22a0cc3351`.
- `set-pawn-rotation-laying-pawn-reports-turned` — fixed `22a0cc3351`.
- `make-empty-room-success-ignores-unplaced-walls` — fixed `22a0cc3351`: `refusedCells`, `success = refusedCells.Count == 0`.
- `make-empty-room-floors-the-edge` — fixed `22a0cc3351`: the description says the wall cells are floored too.
- `clear-area-live-result-is-the-prediction` — fixed `22a0cc3351`: `notDestroyed` is read back.
- `deepfire-success-without-readback` — fixed `22a0cc3351`: `add_coat`, `remove_coats`, `designate`, `paint_building` and `force_apply_job` read back.
- `objects-add-drops-name-for-other-defs` — fixed `22a0cc3351`: `SetGenericWorldObjectName`, `nameApplied`.
- `tile-validate-unchecked-reads-zero-percent` — fixed `22a0cc3351`: `success = checkedRows > 0`, `matchPct` null when nothing was compared; `first_light.py` reports "tiles: nothing compared".
- `processor-dryrun-still-adds` — fixed `22a0cc3351`: the dry run returns `wouldAdd` before `AddProcess`.
- `tap-fixture-refuses-most-of-our-owners` — fixed `22a0cc3351`: three owner prefixes.
- `precept-edit-exact-name-refused-as-ambiguous` — fixed `c6ae43ed34`: an exact defName wins.
- `spawn-flood-test-only-not-gated` — fixed `c6ae43ed34`: `jawa/flowworks_spawn_flood` is in FTestOnly.
- `effect-mode-false-still-runs-the-wait` — fixed `c6ae43ed34`.
- `settings-flip-check-cannot-fail-for-unchanged-fields` — fixed `c6ae43ed34`: every flipped field changes; `notRead` lists the fields not read; the check is renamed.
- `aborted-scene-iterator-never-disposed` — fixed `c6ae43ed34`: disposed in Abort and EndScenario; the restore runs in try/finally.
- `gss-stage-end-typo-becomes-open` — fixed `c6ae43ed34`: an unknown hose `end` is refused.
- `flowworks-pulse-moves-sheet-water-once-per-call` — fixed `c6ae43ed34`: returns `sheetPulsedEachPulse`.
- `artboard-stage-all-success-ignores-ground` — fixed `c6ae43ed34`.
- `get-defs-names-existing-object-field-as-absent` — fixed `c6ae43ed34`.
- `yielder-limit-drops-rows-past-resume` — fixed `c6ae43ed34`.
- `find-pawn-ambiguous-name-first-wins` — fixed `c6ae43ed34`: a name shared by several pawns is refused.
- `sluice-scene-still-expected-fail` — fixed `c6ae43ed34`: `QSetExpectedFail` deleted.
- `review-label-stale-sidecar-on-empty-resave` — fixed `c6ae43ed34`; the `SavePrefix` hook that `e80ff83856` added was entered in `HOOKS.md` by `87ba7a4136`.
- `deviation-clean-ignores-journal` — fixed `c6ae43ed34`: C# unit `DeviationSelfTest` `prior_journal`.
- `stale-sink-counter-never-counts` — fixed `c6ae43ed34`: C# unit `a_sink_left_set_is_counted_stale_at_arm`.
- `target-comparison-test-cannot-fail` — fixed `c6ae43ed34`: the ForceSelfTest Python check reads `res.Job.targetA == t`.
- `battery-set-omitted-value-empties-battery` — fixed `c6ae43ed34`: an omitted `value` is refused.
- `set-roof-batch-unnamed-op-removes-roof` — fixed `c6ae43ed34`: an op that names no roof is refused.
- `yielder-budget-sentence-garbled` — fixed `e80ff83856` (lines 291–292 of `JawaBenchDebugActionTools.cs`).
- `canal-dig-stub-is-dead` — deleted `87ba7a4136` (Candidate 2 of `fable/REPORT.md`; v3 had rejected it as a Problem, but the tool says it is removed).
- `jawa/bill_add_legacy` (Candidate 2) — deleted `87ba7a4136`; the docstrings of `Cuisine/validation.py`, `Droidworks/validation.py` and `extensions.py` name `jawa/bill_add`.
- `calm-breaches-dead-members` — deleted `87ba7a4136`.
- `cast-reconciled-property-has-no-reader` — deleted `87ba7a4136`.
- `lock-refusals-counter-never-read` — deleted `87ba7a4136`.
- `pen-stash-tick-never-read` — deleted `87ba7a4136`.
- `profiler-main-thread-id-write-only` — deleted `87ba7a4136`, with its write in `JawaBenchTpsSampler.cs`.
- `safe-advance-prevspeed-never-read` — deleted `87ba7a4136`.
- `safe-advance-unreachable-null-return` — deleted `87ba7a4136`.
- `safety-core-dead-members` — deleted `87ba7a4136` (`ExpiresUtc`, `GameEpochs.Last`; the TryParse stays as a validity check).
- `stall-dump-write-overload-uncalled` — deleted `87ba7a4136`.
- `threat-detail-dead-ternary` — deleted `87ba7a4136`.
- `tps-stages-count-uncalled` — deleted `87ba7a4136`.
- `wantunder-unused-local` — deleted `87ba7a4136`.
- `excavation-rect-getter-disagreements-can-never-be-nonzero` — deleted `87ba7a4136`, with its ResultDescription.
- `flowworks-run-guard-checked-twice` — deleted `87ba7a4136`.
- `jobwatch-dead-counter` — deleted `87ba7a4136`.
- `material-queue-refused-field-always-null` — deleted `87ba7a4136`.
- `hot-reload-description-sells-retired-tool` — fixed `87ba7a4136`: the description says RETIRED.
- `gathering-start-result-description-names-started-not-returned` — fixed `87ba7a4136`.
- `raid-preview-result-description-names-strategies-not-returned` — fixed `87ba7a4136`.
- `read-only-raid-preview-advances-verse-rand` — fixed `87ba7a4136`: the preview's faction pick runs inside `Rand.PushState()`/`PopState()`; `fire_raid` keeps its draw because it acts.
- `weather-set-description-names-a-missing-parameter` — fixed `87ba7a4136`.
- `work-priority-initializes-before-refusal` — fixed `87ba7a4136`: the disabled check runs before the work settings are initialised.
- `prefab-place-result-description-names-placed-not-returned` — fixed `87ba7a4136`.
- `substructure-markdirty-note-unconditional` — fixed `87ba7a4136`.
- `vitals-result-description-names-counters-not-returned` — fixed `87ba7a4136`.
- `mutator-conflict-count-unit` — fixed `87ba7a4136`: counted once per tile.
- `mutator-histogram-capped-at-sixty` — fixed `87ba7a4136`.
- `damage-skips-all-player-faction` — fixed `87ba7a4136`.
- `set-pawn-style-haircolor-always-ok` — fixed `87ba7a4136`.
- `spawn-batch-per-def-top-12` — fixed `87ba7a4136`.
- `severity-state-check-claim-overstated` — fixed `87ba7a4136`.

The fresh reader of batch 1 also repaired, in `07aaa3f4b5`, `spawn_fill_area` (`success = filled == r.Area`), the
pit traversal limit, the kcsg footprint check, the paint tools' `cellsOutsideList`, `set_pollution`'s
`cellsMatching` and the Warcasket `_build_room` pollution check.

## No longer holds

- `alloc-tolerance-unit-misses-low-side` — the verdict at `JawaBenchAllocCore.cs:73` is two-sided, and the `accept_undercount` mutant at `selftest_alloc_probe.py:37` kills CalInclusiveTolerance.
- `build-staged-dead-dotnet-branch` — `build.py` has no `if dn:` branch at HEAD; `dotnet_for` returns or exits.
- `gm-gate-scanner-red-on-rw17-blocks` — already fixed at HEAD before this run.
- `kcsg-sizes-guard-fails-open` — measured DOES NOT HOLD by `bd6968b46d` (another run).
- `reimplant-success-true-if-already-same`, `pawn-portrait-forcedirty-swallowed`, `pawn-portrait-stale-file-passes-read-back` — measured DOES NOT HOLD by `bd6968b46d`.

## Left

### Tier 5: the tool has no Python caller (waits for a count of use, then goes)

- `basegen-unknown-symbol-succeeds` — left: tier 5 (`jawa/run_basegen_symbol`).
- `connect-cells-unknown-stuff-becomes-default` — left: tier 5 (`jawa/connect_cells`); the same fix as `build_check` when a caller appears.
- `faction-rename-drops-unmatched-defname` — left: tier 5.
- `only-generated-description-says-label` — left: tier 5.
- `links-set-success-on-partial-path` — left: tier 5.
- `links-validate-success-on-unread-csv` — left: tier 5.
- `social-cancel-success-ignores-remove-errors` — left: tier 5.
- `social-marry-reports-success-when-no-ceremony-started` — left: tier 5.
- `cathedral-stage-present-on-every-map` — left: tier 5.
- `kcsg-structure-recentred-on-clipped-rect` — left: tier 5.
- `ritual-obligation-exact-name-refused-as-ambiguous` — left: tier 5; the same fix as `precept-edit-exact-name-refused-as-ambiguous` when a caller appears.
- `ritual-obligation-remove-exact-name-refused-as-ambiguous` — left: tier 5.
- `type-visibility-not-found-hides-load-failure` — left: tier 5.
- `lore-stage-fail-shape-not-described` — left: tier 5.
- `transporter-dry-run-skips-gates-on-spawn-path` — left: tier 5.
- `gene-set-apply-not-read-back`, `droid-format-tier-set-unchecked`, `anomaly-knowledge-nowhere-to-go-message-incomplete`, `thing-screen-rects-drops-multicell-things` — left: tier 5 and unverified (the last two measured HOLDS by `bd6968b46d`).

### Unverified: the Problem waits for its measurement (`OPEN_MEASUREMENTS.md`, `MEASURED_NO_GAME.md`)

- `destroy-batch-pawn-guard-covers-spawned-pawns-only`, `objects-remove-no-map-guard`, `spawn-batch-stuffless-op-logs-red-error`, `get-defs-list-cap-cuts-silently`, `terrain-capture-top-reads-overlay` — left: tier 1, unverified.
- `select-things-success-not-read-back`, `send-letter-no-read-back`, `drive-deepen-levels-has-no-default`, `flowworks-pulse-abandons-a-pulse-in-flight` — left: tier 2, unverified.
- `lineage-fate-misreads-nested-destroy` — left: tier 2; measured HOLDS by `bd6968b46d`, its smallest fix is on that page; for the next part.
- `scene-slice-wait-is-the-run-budget`, `deepfire-binds-first-type-copy` — left: tier 3, unverified.
- `family-invokeasync-omits-cancellation-token` — left: tier 3; measured HOLDS by `bd6968b46d`; for the next part.
- `tick-timing-cleanup-through-main-thread` — left: tier 4, unverified.
- `deviation-undo-deletes-prior-journal`, `alloc-landings-cap-reads-none`, `tick-wait-timeout-blind-during-stall`, `mod-hooks-prepatcher-twin-takes-plain-name`, `tps-explained-open-scope-double-counts` — left: no tool tier, unverified.

### Another run owns the file

- `mapcomp-cleanup-via-main-thread` — left: `JawaBenchMapCompTiming.cs` belongs to the LeaningScrub run.

### Description mismatches in files this part did not change (for the next part)

- `arg-guard-first-call-caveat-stale`, `arg-report-unknown-action-omits-own` (`JawaBenchArgGuard.cs`).
- `room-get-zero-rooms-inference-wrong-with-errors` (`JawaBenchStatTools.cs`).
- `bed-read-mode-not-in-result-description` (`JawaBenchBedTools.cs`).
- `cache-audit-result-description-names-stalecount-not-returned` (`JawaBenchCacheTools.cs`).
- `engine-state-reports-setting-not-engine` (`JawaBenchFlowWorksNorthstarTools.cs`).
- `log-suppress-param-omits-testerror` (`JawaBenchLogAutoOpenSuppress.cs`).
- `tile-cache-verify-skips-one-field` (`JawaBenchHostileTools.cs`).
- `awareness-result-description-names-counts-not-returned` (`JawaBenchAwarenessTools.cs`).
- `gravship-land-pause-claim-not-enforced`, `gravship-launch-negative-outcome-description-false` (`JawaBenchGravshipTools.cs`).
- `lord-set-job-offers-impossible-route` (`JawaBenchLordJobTools.cs`).
- `tile-cache-audit-says-every-disagreement-but-skips-temperatures` (`JawaBenchDiagnosticTools.cs`).

### Python files: the Python part

- `companion-identity-known-is-dead` (`companion_identity.py`), `unregistered-items-are-dead` (`load_session.py`), `repair-lost-biomes-is-dead`, `read-tools-refused-as-mutations` (`rimbridge_client.py`) — left for the Python part.

### Rejected by the v3 verification

- `debug-actions-off-main-thread`, `extinguish-leaves-a-stale-ember-arrival`, `feature-ctor-leaves-id-zero`, `harmony-inspect-off-main-thread`, `heap-census-freezes-main-thread`, `ignition-reflection-names-have-drifted`, `research-reapply-called-twice-is-waste`, `start-flow-harness-exits-zero-on-fail`, `spawn-pawn-fails-mid-batch`, `debug-action-menu-not-compile-gated`, `stages-units-assert-nothing`, `calm-apply-restore-drops-lease` — left: v3 rejected each.

## Skill lines that still offer a removed or retired tool (not edited, by the brief)

- `skills/rimbridge/references/tool_census.txt:33` lists `jawa/bill_add_legacy` as present; `:43` lists `jawa/canal_dig`; `:126` lists `jawa/hot_reload_defs`.
- `skills/rimbridge/SKILL.md:228` — `jawa/hot_reload_defs`.
- `skills/live-debugging-proof-harness/SKILL.md:544` — `jawa/hot_reload_defs`.
- `skills/live-debugging-proof-harness/references/lightspeed-authoring.md:124`, `:126` — `jawa/hot_reload_defs`.
- `skills/rimworld-load-round/SKILL.md:48`, `:55` — `jawa/hot_reload_defs`.
- `skills/rimworld-modding/SKILL.md:140`, `:164` — `jawa/hot_reload_defs`.
- Most of the `hot_reload_defs` lines warn that the tool is retired; `tool_census.txt` lists all three tools as present.
  `src/RimMandrake/FlowWorks/northstar/player_missions_spec.json:89` keeps `canal_dig` as "retired".
  `src/RimMandrake/Utils/northstar_driver/lint_calls.py` (named by fable for `hot_reload_defs`) was not read.

## Checks that can now go red, and the PASS rows that rested on a false reading (no mod's rows were changed)

- FlowWorks `PEX_A2_open_pit_tracks_noon` — 15 PASS runs read `fillA` None (`pit-report-promises-fillraw-it-no-longer-sends`), in `~/rm/runner/src/RimMandrake/FlowWorks/northstar/pit_exposure_result_<run>.json` on SteveDesktop: 20261114T015817, 20261114T022120, 20261114T064121, 20261122T015521, 20261122T040829, 20261123T021532, 20261123T072620, 20261123T074331, 20261123T173916, 20261123T175715, 20261123T182119, 20261123T193032, 20261124T053840, 20261124T065614, 20261124T143932.
- ExplosiveGrowth `northstar_site.preflight` centre check (8–38 C) could pass on the 21 C fallback of `jawa/cell_temperature`; its rows were not searched.
- GimmeSomeSlack ui scene check (now "every bool, float, int and enum settings field changed and restored without a red error") — PASS with detail `[]` in `design/concepts/GimmeSomeSlack/version/previous/0.1.0/in_game/visit_3/evidence/gsspt_20261120T153543_s1.jsonl` and `gsspt_20261120T154517_s1.jsonl`, and in visit_1 and visit_2; `cordsPerConnection` 1→1 could not fail.
- FlowWorks sluice scene — the XFAIL verdict counted as exit 0; `record.json` shows the bar's proof as stale and its accept as the C# selftest `Sluice_shut_seals_grate_passes`; no live PASS row was found that rested on it.
- `prove_mod_hooks` stale-sink check — could never fail (`staleAtArm` was always 0).

## Callers that a refusal can turn red

- `colony_holds.py` on an older companion DLL — prints a named NOT RESTORED line; repaired in `c7e4d32d42`.
- Warcasket and ExplosiveGrowth site checks on a null `cell_temperature` — repaired in `c7e4d32d42`.
- `pit_exposure_live.py`, `validation_v2.py` — read `waterDl`; repaired in `c7e4d32d42`.
- `first_light.py` — reports "tiles: nothing compared"; repaired in `22a0cc3351`.
- LuminousPigment `validation.py` — its `_ok` on `add_coat`, `remove_coats`, `designate`, `paint_building` and `force_apply_job` now needs the read-back; the fourth coat was never checked with `_ok`, so no row of that file depends on a read-back that cannot pass. Live read-backs: PASS (§Live readings on Steve2).
- `stage_map` and other callers of `world_tile_map_generate` turn red on a thrown finalize; mental-break callers turn red when no break starts; `pawn_in_liquid_matrix` and `titanoslime_gates` turn red on a laying pawn that does not turn; `clear_area` callers turn red when a thing is not destroyed. Each is a true red: the old green was false.
- `FindPawn` on a shared name — no caller passes a literal shared name.
- `battery_set`, `set_roof_batch` — every caller passes a value or a named roof.
- `jawa/flowworks_spawn_flood` in FTestOnly — its callers (`proof_tar_fire_gate.py`, `suspension_bridge_proof.py`) run on test saves only.
- `jawa/texture_export` keeps "READ ONLY" in its description, because `scene.py` and `rimbridge_client` classify a tool by that prefix.

## Live readings on Steve2 (2026-12-14)

Game, list and build: see `DISPOSITION_remainder.md` §Live readings on Steve2.

- `python.exe src/RimMandrake/bridgetools/prove_companion_safety_fixes.py`: PASS, 8 PASS and 1 INFO, after a fix of
  this run. The settings row first read FAIL on the companion's correct refusal: it matched the wording "does not
  derive", which `17f34d0150` changed. The row now reads its verdict through `settings_refusal_verdict` in
  `824805a87d`, with cases in `selftest_framehist_row.py`.
- LuminousPigment deepfire read-backs: PASS, read with `Transient/live/deepfire_readbacks.py`, one call each on a fresh
  steel wall and a spawned colonist.
  - `deepfire/add_coat`: 0→1 `success:true`; coats 2 and 3 true; the fourth coat reads `success:false` 3→3.
  - `deepfire/remove_coats`: 1→0 true, and 0→0 true.
  - `deepfire/paint_building`: reads `Structure_Blue` back, true; an unknown ColorDef is refused.
  - `deepfire/designate`: true, `designated:true`.
  - `deepfire/force_apply_job`: true, `curJobDefName RM_ApplyDeepfire`.
  - `python3 src/RimMandrake/LuminousPigment/validation.py` run bare is its static check only. Its live chain runs
    under `modcheck` on tier `luminouspigment_ns`, which needs Ninefold; that chain was not run (COULD NOT LOOK: no
    Ninefold on Steve2's list).
- The six `prove_deepfire_*` proofs first read COULD NOT LOOK, "no 'Deepfire' category under Actions", on a list that
  holds every Deepfire action. The cause: `rimworld/list_debug_action_children` answers in pages (40 of 443 children
  under Actions on 1.7, with `page.nextOffset`), and every caller read page one only. Fixed in `cfe43483b7`:
  `RimBridge.call` reads every page when the caller gives no offset (`selftest_debug_children_all_pages.py`, red, then
  green). This one fix serves the six proofs, LuminousPigment and TheForge `validation.py`, `rimbridge_lineup.py`,
  `stage_map.py` and `inhabited_soak.py`. Re-run after the fix:
  - floor 22/22, firstcoat 10/10 and proxy_storage 17/17 PASS;
  - status_thoughts 25/26: `RM_SawCommonerInDeepfire` stays inactive on the titled pawn (a mod behaviour on 1.7);
  - worn_glow: the styling-station lacquer job is queued, but the pawn wanders for 10 000 ticks, and the parka keeps
    0 coats (a mod or AI behaviour on 1.7);
  - god_deltas 7/10 with 9 UNMEASURED: Ninefold is not loaded, and the idol and diminish rows that read FAIL need
    Ninefold too.
  None of these remaining rows reads a wrapper or companion fault: each tool answered, and the proofs' own log row
  found no new Error line.
- GimmeSomeSlack ui scene (`jawa/gss_playtest_start` recipe `ui`), with `Transient/live/gss.py`:
  - The changed check, "every bool, float, int and enum settings field changed and restored without a red error",
    reads ok with detail `{"flips": [], "notRead": ["GimmeSomeSlackSettings.excludedConduits (List`1: not flipped)",
    "RM_HoseSettings.defaultLook (String: not flipped)"]}`: PASS. The detail was first written as a C# `ToString`
    of an anonymous object; fixed in `cfe43483b7` to a PD dictionary (`selftest_review_false_success.py`).
  - The scene's verdict is FAIL from 2 of 24 interface checks, "Choose style opens a menu of looks and a pick restyles
    the reel" (look Scrapper→Scrapper) and "Unlink wire -> menu of partners -> unlinked" ("targeting began, no target
    given options 4"). These are GimmeSomeSlack UI behaviours on 1.7 that passed on 1.6 in visit_3 (2026-11-20). They
    are not the wrapper's: the 84 settings fields read the same before and after each run.
- GimmeSomeSlack abort: PASS. A ui run aborted by a forced second start reads `aborted`; the second run completed, and
  the 84 settings fields read unchanged.
- `jawa/gss_stage`: PASS. The hose end `opne` is refused with `unknown hose end 'opne' (open | nozzle | cap)`, and
  `end=cap` lays.
- `jawa/flowworks_pulse` sheet reading: PASS. Three natural game pulses on one site gave `[5000,0,0,0]`,
  `[2803,2803,0,0]` and `[2101,2101,2101,0]` with stock 1.2101, identical to the tool's. `prove_flowworks_pulse.py`
  still reads 2 FAIL in P2: its oracle has no sheet pass (`RIMMANDRAKE_TEACH_PULSE_ORACLE_THE_SHEET_PASS`).
- `jawa/raid_preview` with the Rand state: PASS. `Rand.iterations` read 2389726 before and after idle frames and the
  preview (5 factions listed). A `Rand.RangeInclusive` control moved it to 2389727.
- `Settlement.Label` after `SetGenericWorldObjectName`: PASS. `jawa/world_objects_add` of a Settlement "Bridgereview
  Holt" on tile 80714 reads `nameApplied true`, and `jawa/world_objects_get` reads that label back. A Camp reads
  `nameApplied false` with its reason.
