# Bridge scan, merged report v3: 26 unit reviews of the RimMandrake Bridge, with the owner's four rulings of 2026-12-13

Merged on 2026-12-13 at 16:08 PST. This report replaces `MERGED_REPORT_v2.md`. The inputs are unchanged: `out/<unit>/{REPORT.md,findings.json}` for cs01 to cs18 and py01 to py08. The units read the local checkout `a61911e73b`.

- **origin/main is now at `2f6fbda88c`** (2026-12-13 13:25 PST), fetched today. That is 304 commits past v2's tip `1b6f041a7d`.
- **None of the 236 cited files changed between the two tips**, and none of the 45 extra files the v3 split cites changed either (`git diff --name-only`).
- **The machine document is `MERGED_FINDINGS_v3.json`, with 508 findings.**
  - It passes a scratch copy of the skill checker that the skill agent is editing now (`merge/v3/review_findings_copy.py`): `VERDICT lint: PASS -- 508 findings, 0 violations` (`merge/v3/lint_v3.txt`).
  - The render is `merge/v3/MERGED_RENDERED_v3.md`.
- **To re-run:** `python3 merge/v3/merge_v3.py`. It imports `merge/v2/merge_v2.py`, which imports `merge/merge.py`. Neither file was edited. Every v3 decision is a table in `merge_v3.py`: `DM_RECLASS`, `DM_TAG`, `DM_BORDERLINE`, `CE_RECLASS`, `CE_BORDERLINE`, `NEW`, `CONTRACT_LEADS`, `SPLIT`, `UNABSORB`, `BRIEF_DEPENDENT` and `TOP3`.

## The checker's newest rules reject v2's fields

I report this here and did not wait for the skill agent. Linted with today's checker, `MERGED_FINDINGS_v2.json` fails with 51 violations (`merge/v3/lint_v2_under_new_rules.txt`):

- **40 are `unknown-key`.** The new schema refuses every key outside the schema unless the key starts with `x_`. v2's `subclass` and `measure_where` are such keys. v3 writes them as `x_subclass` and `x_measure_where`, and every false success carries `reason: false-success`, the reason the checker now defines.
- **11 are `sites-span-code-paths`.** These are the v2 one-cause families. Ruling 2 resolves them below.

The checker also counts sub-classes by `reason` alone, whatever the status. Its verdict line reads 37 false success, 19 dead and 50 description mismatch. Those totals include 9 unverified false-success findings and 1 unverified description mismatch. The table below splits the counts by status.

## Totals by sub-class

| | verified behaviour | false success (verified) | description mismatch (verified) | caller error (verified) | dead code | unverified / measure | **Problems** | polish | pedantic | rejected | next version |
|---|---|---|---|---|---|---|---|---|---|---|---|
| v2 merged | 51 | 9 | (in behaviour) | — | 19 | 26 | **105** | 241 | 70 | 23 | 1 |
| **v3 merged** (one cause = one code path) | **68** | **28** | **49** | **2** | **19** | **33** | **199** | **217** | **68** | **23** | **1** |

- **The 33 unverified Problems by sub-class:** 9 false success, 1 description mismatch, 23 behaviour. By where their measurement runs: SDK source 1, Archmagi 10, live game 22 (`OPEN_MEASUREMENTS.md`).
- **What moved from 105 to 199 (+94):**
  - +59 from the code-path split. 12 one-cause families held 11 Problems in v2. They now hold 70 Problems and 3 polish lines.
  - +27 from the description-mismatch reclass.
  - +1 from the caller-error reclass.
  - +7 new findings that the merger verified at the tip: 6 contract-diff leads and the `battery_set` case.
- **Reclasses, 106 rows** in `merge/v3/reclass_log_v3.json`:
  - 27 description mismatch (26 verified, 1 unverified);
  - 1 caller error, plus 1 new caller-error finding;
  - 6 new description-mismatch findings;
  - 71 split rows: 45 new cause rows and 26 un-absorbed members.

  v2's 64 reclasses carry over, unchanged.
- **Polish per Problem:** 1.09 merged (217 / 199). It was 2.3 in v2, and 4.5 as the units filed it.

## Ruling 1: a description mismatch is always a Problem

**What qualifies.** A tool `Description`, `ResultDescription`, parameter text, docstring, help text or reply text that a caller reads, and that does not match what the code takes or returns.

**What does not.** File headers and code comments read only by the next editor. Each of the 11 excluded lines is named in `DM_EXCLUDED_HEADERS`.

**Verification.** I re-read the contract text and the code lines of every row at `2f6fbda88c`. Each row's `quote` holds both, and is taken from the tip.

**27 polish or pedantic lines reclassed to Problem:**

| unit | finding | was | now | contract text vs code (re-read at 2f6fbda88c) |
|---|---|---|---|---|
| cs01 | `set-pawn-style-haircolor-always-ok` | polish/verified | problem/verified | set_pawn_style hairColor=<a colour> on a corpse or mutant: the getter filters the colour, the read-back differs, and hairColor still reports ok:true, so success:true against the ResultDescription |
| cs01 | `damage-skips-all-player-faction` | polish/verified | problem/verified | jawa/damage on a rect holding a player-faction animal or mech with allowColonists omitted skips it (skipped++) though the parameter names colonists only |
| cs01 | `spawn-batch-per-def-top-12` | polish/verified | problem/verified | a spawn_batch of 13 defs returns perDef with 12 keys and no marker; the 13th def reads as absent from a reply described as per-def totals |
| cs02 | `mutator-conflict-count-unit` | polish/verified | problem/verified | one tile with two prior mutators of the requested category counts 2, so the reply's count of tiles is a count of pairs |
| cs03 | `substructure-markdirty-note-unconditional` | polish/verified | problem/verified | a null substructureGrid or a throw in MarkDirty is swallowed at 338 and the reply still says MarkDirty() called |
| cs05 | `yielder-budget-sentence-garbled` | polish/verified | problem/verified | a caller reads 'a budget still applies per yielder invocation' and expects a hanging yielder to be cut; the budget is checked between yielders only (344), so one hanging yielder hangs the call |
| cs05 | `work-priority-initializes-before-refusal` | polish/verified | problem/verified | on a pawn whose work settings were never initialized, EnableAndInitializeIfNotAlreadyInitialized writes them (1521) and the refusal then says Nothing was written |
| cs06 | `read-only-raid-preview-advances-verse-rand` | polish/unverified | problem/unverified | raid_preview with no faction resolves one with RandomElementWithFallback (268) outside any Rand.PushState, unlike manhunter_preview (IncidentTools 1019-1022), so a 'Read-only' preview may advance the game's RNG stream that determinism-sensitive scene runs track |
| cs07 | `severity-state-check-claim-overstated` | polish/verified | problem/verified | a negative offset that removes the hediff returns at 1459-1468 before CheckForStateChange (1478), so a removal that should change Downed is not checked |
| cs07 | `room-get-zero-rooms-inference-wrong-with-errors` | polish/verified | problem/verified | a room whose PsychologicallyOutdoors throws is skipped into outdoorsCheckErrors (311), so roomsFound 0 and outdoorsSkipped 0 can mean a throw, not impassable cells |
| cs08 | `only-generated-description-says-label` | polish/verified | problem/verified | a faction whose stored name equals its fixedName (not its label) is refused 'already wearing its def label'; the test compares against AuthoredName (260-261) |
| cs10 | `lore-stage-fail-shape-not-described` | polish/verified | problem/verified | with the lorestages mod absent the reply is Fail(...) with no present key, so a caller testing present == false reads None |
| cs10 | `lord-set-job-offers-impossible-route` | polish/verified | problem/verified | the guard refuses whenever supplied.Count == 0 (414), and the parameterless constructor's own args are none, so the route the refusal offers is refused again |
| cs13 | `transporter-dry-run-skips-gates-on-spawn-path` | polish/verified | problem/verified | the default dry run on the spawn path returns only the cell verdict, with no canLaunch, distance or range (140-157) |
| cs13 | `arg-guard-first-call-caveat-stale` | polish/verified | problem/verified | the reply field tells every caller its first call is unguarded; JawaBenchTpsSampler.cs:902 installs the guard at bridge registration and JawaBenchInit.cs 27-31 measures the initializer firing at load |
| cs13 | `arg-report-unknown-action-omits-own` | polish/verified | problem/verified | action=lenent is refused with a list that omits 'own', the one action (330) that restores the default |
| cs13 | `tile-cache-verify-skips-one-field` | polish/verified | problem/verified | verifiedNull tests four of the five nulled fields; tmpSecondaryBiome (156) is never read back |
| cs14 | `gravship-land-pause-claim-not-enforced` | polish/verified | problem/verified | the tool body sets no TimeSpeed and calls no Pause; a caller who lands at speed 1 is left at speed 1 |
| cs15 | `make-empty-room-floors-the-edge` | polish/verified | problem/verified | a 4x3 rect floors and roofs all 12 cells, walls included (the loop runs over r, not its interior), so cellsFloored is 12 where the interior is 2 |
| cs16 | `bed-read-mode-not-in-result-description` | pedantic/verified | problem/verified | a call with nothing to write returns mode='read', a value the ResultDescription does not name |
| cs12 | `log-suppress-param-omits-testerror` | pedantic/verified | problem/verified | the action parameter's text lists three actions; the code takes a fourth, testerror (152), which raises a real red error |
| py01 | `bundle-docstring-profile-order-stale` | polish/verified | problem/verified | an operator orders clauses by the docstring; g_PROFILE now saves and loads the bundle's own save (831-833), so the order rule no longer applies |
| py02 | `latency-samples-include-client-overhead` | polish/could_not_look | problem/verified | timed() wraps the whole RimBridge.call (127-131), which appends two evidence-log rows and runs the guards (rimbridge_client 1700, 1757), so the 'isolated' read samples include client overhead |
| py04 | `guard-skips-rows-without-pid` | polish/verified | problem/verified | a start row with no pid is skipped as the caller's own at 135 (pid in (None, own_pid)), so the guard does not refuse on it |
| py04 | `stage-map-unrun-row-printed` | polish/verified | problem/verified | --rows R2 enters the R1/R2 block (194) and prints the R1 row (232), judged on the settlement stage alone |
| py05 | `docstring-claims-one-declared-write` | polish/verified | problem/verified | every run also writes LAST_REPORT (879); O14 makes a temp dir and --accept-deps writes the repo baseline |
| py06 | `nodrain-site-hint-names-wrong-save` | polish/verified | problem/verified | the SITE hint tells the operator to load BENCH_r17_midrain; the docstring (11-12) says the site is the fresh 325 scene and every r17 reading peaks at links=50 |


**7 v2 Problems re-tagged `description-mismatch`, status unchanged:** `weather-set-description-names-a-missing-parameter`, `pit-report-promises-fillraw-it-no-longer-sends`, `hot-reload-description-sells-retired-tool`, `gravship-launch-negative-outcome-description-false`, `engine-state-reports-setting-not-engine`, `tile-cache-audit-says-every-disagreement-but-skips-temperatures`, `mutator-histogram-capped-at-sixty`.

**The split adds 10 more description-mismatch causes** (see ruling 2): 9 exit-one paths whose only wrong is a docstring's "exit 2", and the `rimbridge_client` docstring SAFE list.

### Contract-diff leads: 34 read, 11 kept, 23 false positives

I verified every hit of the two description checks in `contract/local.json` against the tip, one by one. The verdict for each is in `CONTRACT_LEADS`.

| check | leads | kept | false positive | new findings |
|---|---|---|---|---|
| `described_not_returned` | 9 | 8 (2 already filed) | 1 (`inspect_string position`: the reply carries x and z) | 6 |
| `description_param` | 25 | 3 (all three are `weather_set lock`, already one finding) | 22 (another tool's real parameter, an engine or def field, an ops grammar) | 0 |
| **total** | **34** | **11 (32 %)** | **23 (68 %)** | **6** |

- The 68 % false-positive rate is worse than the hand sample's 40 %. It comes almost entirely from `description_param`, at 22 of 25. `described_not_returned` was right 8 times in 9.
- Even `near_param: true` is weak evidence: 2 of its 5 hits are false (`map_seed_foil group`, `instant_recruit recruit`).
- The 6 new findings:
  - `awareness-result-description-names-counts-not-returned`
  - `prefab-place-result-description-names-placed-not-returned`
  - `raid-preview-result-description-names-strategies-not-returned`
  - `gathering-start-result-description-names-started-not-returned`
  - `vitals-result-description-names-counters-not-returned`
  - `cache-audit-result-description-names-stalecount-not-returned`

  Each is a field named in a ResultDescription that the reply does not carry, so a caller reading that field gets None.
- The other checks (`field_not_returned` with 48 hits, `field_not_described` with 34, `unknown_arg` with 92) are leads for Python callers, not for descriptions. I did not read them.

## Ruling 3: caller error is ordinary on this bridge

| unit | finding | was | now | case (read at `2f6fbda88c`) |
|---|---|---|---|---|
| cs06 | `battery-set-omitted-value-empties-battery` (new) | not filed | problem/verified | `battery_set thing=<battery>` with `value` omitted runs mode `setPct`, the default, with `value = 0f`. That empties the battery and replies `success:true`. The parameter text says "Required", and nothing checks it (WorldEdit2 218-220, 236-238, 262-266) |
| cs01 | `set-roof-batch-unnamed-op-removes-roof` | polish/verified | problem/verified | an op with no roof name, and `roofDef` omitted, parses with the default `"None"` (4676). `IsClearRoofToken` resolves that to null (4704), and `SetRoof(c, null)` removes every roof in the rect, replying `success:true` |

- `drive-deepen-levels-has-no-default` (cs12) was already an unverified Problem. It fits this ruling too.
- **The ruling's premise holds only in part at the tip.** The companion's own `jawa/` tools REFUSE an undeclared key by default: `JawaBenchArgGuard.cs` 114 sets `OwnStrict = true` and 249-253 enforce it, since `b3b8f53c36` (2026-11-15). The guard installs at bridge registration (`JawaBenchTpsSampler.cs` 902).
  - An **omitted** parameter still runs its default on every tool.
  - A **misnamed** parameter runs the default only on non-companion tools (`rimworld/*`), or under `lenient`, which only the TEST profile allows.
  - So both reclasses rest on omission, which the guard does not catch.
- **Considered and kept polish (5), with reasons in `CE_BORDERLINE`:**
  - `kill-hostiles-destructive-default`: the destructive default is documented and intended.
  - `grant-ability-tracker-before-def-check`, `thing-props-partial-write-before-refusal`, `paintarea-label-first-match`, `artifact-ideo-id-and-name-matched-together`: a misspelt *value*, not an omitted parameter, and each refuses loudly or misreads the input without running a default.
- **Leads not filed.** I grepped the tip for `Required` parameters with a numeric or bool default: 14 hits. 11 of them refuse the default in the body (`radius <= 0`, `points <= 0`, `delayTicks <= 0`, `questId < 0`, and so on). `battery_set` is the one that does not. The others are `bool` switches with a safe default.

## Ruling 2: one cause = one code path

A `sites` list now spans only the sites of one code path. Patterns that cross code paths are separate causes, grouped under a family heading (`families`), and each heading carries a total for readers.

| family heading | v2 causes (unit lines) | v3 causes | v3 Problems | how it split |
|---|---|---|---|---|
| `family-could-not-look-exits-one` | 1 (21) | **30** | 30 (21 behaviour, 9 description mismatch) | 3 shared helpers + 27 independent copies (see below) |
| `family-own-failure-count-ignored-by-success` | 1 (9) | 9 | 9 false success | one tool method each |
| `family-unvalidated-input-substituted-under-success` | 1 (7) | 8 | 7 false success + 1 unverified | one method each; cs03's line was two tools (`connect_cells`, `build_check`) |
| `family-engine-refusal-bool-not-in-success` | 1 (3) | 5 | 5 false success | cs16's line was three tools (`pawn_resurrect`, `pawn_force_incapacitate`, `pawn_force_mental_break`) |
| `family-read-back-taken-not-compared` | 1 (4) | 4 | 1 false success + 3 unverified | one method each |
| `family-hardwired-one-six-player-log` | 1 (3) | 4 | 3 verified + 1 unverified | four independent `LOG =` constants |
| `family-exact-name-merged-with-substring` | 1 (2) | 4 | 3 (+1 polish) | four inline copies: SocietyTools 297 and 375, DebugGems1 447, GroupTools 961 |
| `family-validate-reports-success-with-nothing-compared` | 1 (2) | 2 | 2 false success | two tools |
| `family-first-appdomain-type-copy` | 1 (2) | 2 | 2 unverified | two lookups |
| `family-read-tools-missing-from-read-only-list` | 1 (4) | 2 | 1 behaviour + 1 description mismatch | the one `READ_ONLY_TOOLS` set is one path (`one_path`); the docstring SAFE list is another |
| `family-run-id-collides-within-a-second` | 1 (2) | 2 | 0 (polish) | two run classes |
| `family-invokeasync-omits-cancellation-token` | 1 (16) | **1** | 1 unverified | **owner-ruled exception, to be confirmed** (`exception` field) |
| **total** | **12 causes, 11 Problems** | **73 causes** | **70 Problems** | |

**The cancellationToken exception, to be confirmed.** It is kept as one cause, with `exception` naming the ruling. The skill's checker accepts that field. If the family were split:

- by file, it would be **95 causes**: 95 C# files omit the token, 371 of 499 sites (contract `per_file`, local);
- by unit line, 16;
- by tool method, about 371.

One SDK read (`IMainThread.InvokeAsync`) settles all of them, which is the argument for keeping it as one cause.

**The exit-code family: which sites share a code path.**

- **Shared helpers, so one fix covers many proofs (3 causes):**
  - `prove_scene_tick_wiring.connect`: string `SystemExit` at 172-178. It is imported by `prove_run_until`, `prove_act_batch` (through `R.W`), `prove_calm_profile`, `prove_run_life_cycle`, `prove_tap_certificate`, `prove_drawn_positions`, `prove_render_guard` and `prove_ordered_rescue` (through `R`).
  - `prove_three_tools.connect`, imported by `prove_canonical_guard`.
  - `deepfire_log_check._blind`, imported by the 6 `prove_deepfire_*` proofs.
- **The worker mapping is one shared path that every behaviour cause depends on, and it is not itself a cause.** `infrastructure/stevedesktop/worker.py` `proof_verdict` (711-728) books exit 1 as FAIL, unless the tail ends in an uncaught traceback, which it books UNMEASURED. An alternative one-file fix would cover all the copies that print an "UNMEASURED:" line: map an exit 1 whose last line starts with `UNMEASURED` to UNMEASURED. I list it here as an option. It is not a finding.
- **Independent copies of the string exit (9 causes):**
  - `prove_wreck_reads`, `prove_sea_dive_floor`, `prove_tap_certificate`, `prove_flowworks_pulse`;
  - the debug-tree `raise SystemExit` lines in `prove_deepfire_floor`, `_status_thoughts`, `_proxy_storage`, `_worn_glow` and `_firstcoat`. Each has its own lines on top of `_blind`.
- **Own logic, not an exit spelling (9 causes):**
  - `prove_new_tools` census;
  - `load_session`, failed-call scoring;
  - `prove_fish_bestiary_live`, `prove_gravship` calm, `prove_tps_startup_no_bg_jit`;
  - the two `selftest_*` copies, which print COULD NOT LOOK without `run_selftests`' `UNMEASURED_PHRASE`;
  - `prove_scene_repeats` judges, `launch_ready` listener.

  That makes 21 behaviour causes in all.
- **Traceback exits (9 causes):**
  - `prove_true_tool_outcomes`, `prove_thing_tick_timing`, `prove_terrain_overlays_cleared`, `prove_excavation_rect_fields`, `prove_list_pawns_hostile_mad`, `prove_ordered_rescue`, `prove_colony_holds`, `prove_stage_ops`, `nulltex_probe`.
  - The worker books these UNMEASURED, so the live lane is not misled. Only the docstring's "exit 2" is false, so they are **description mismatch**, not behaviour. That makes 9 in all. This is a borderline call for the owner.

**Split table, one row per cause** (generated):


### family-could-not-look-exits-one: 30 causes (30 Problems)
| cause | unit | file | status | sub-class | path note |
|---|---|---|---|---|---|
| `exit-one-scene-tick-wiring-connect` | py02 | prove_scene_tick_wiring.py | problem/verified | - | shared helper: one fix covers its 8 importers |
| `exit-one-deepfire-log-check-blind` | py07 | deepfire_log_check.py | problem/verified | - | shared helper: covers 6 proofs |
| `exit-one-three-tools-connect` | py06 | prove_three_tools.py | problem/verified | - | shared helper: covers prove_canonical_guard too |
| `exit-one-wreck-reads-connect` | py08 | prove_wreck_reads.py | problem/verified | - | independent copy |
| `exit-one-sea-dive-floor-set` | py08 | prove_sea_dive_floor.py | problem/verified | - | independent copy (a site of py08's line) |
| `exit-one-tap-certificate-no-game` | py06 | prove_tap_certificate.py | problem/verified | - | independent copy (in py06's quote) |
| `exit-one-deepfire-floor-own-raises` | py07 | prove_deepfire_floor.py | problem/verified | - | independent copy of the debug-tree raises |
| `exit-one-deepfire-status-thoughts-own-raises` | py06 | prove_deepfire_status_thoughts.py | problem/verified | - | independent copy |
| `exit-one-deepfire-proxy-storage-own-raises` | py03 | prove_deepfire_proxy_storage.py | problem/verified | - | independent copy |
| `exit-one-deepfire-worn-glow-own-raises` | py02 | prove_deepfire_worn_glow.py | problem/verified | - | independent copy |
| `exit-one-deepfire-firstcoat-own-raises` | py01 | prove_deepfire_firstcoat.py | problem/verified | - | independent copy |
| `exit-one-new-tools-census-unreadable-dll` | py03 | prove_new_tools.py | problem/verified | - | own logic |
| `exit-one-load-session-failed-call-scored` | py04 | load_session.py | problem/verified | - | own logic (scoring, not exit) |
| `exit-one-fish-bestiary-unmeasured-shore` | py05 | prove_fish_bestiary_live.py | problem/verified | - | own logic |
| `exit-one-gravship-calm-failure` | py05 | prove_gravship.py | problem/verified | - | this file changed between the units' checkout and the tip, lines are the tip's |
| `exit-one-deviation-record-selftest-no-sdk` | py06 | selftest_deviation_record.py | problem/verified | - | own copy |
| `exit-one-patch-switch-selftest-no-sdk` | py06 | selftest_patch_switch.py | problem/verified | - | own copy (named in py06's line) |
| `exit-one-tps-startup-blind` | py07 | prove_tps_startup_no_bg_jit.py | problem/verified | - | own logic |
| `exit-one-flowworks-pulse-site` | py08 | prove_flowworks_pulse.py | problem/verified | - | own copy |
| `exit-one-scene-repeats-no-verdict-text` | py08 | prove_scene_repeats.py | problem/verified | - | one path: main reads every judge's text |
| `exit-one-launch-ready-listener-unknown` | py06 | launch_ready.py | problem/verified | - | own logic |
| `exit-one-true-tool-outcomes-connect-traceback` | py01 | prove_true_tool_outcomes.py | problem/verified | description-mismatch | the docstring's exit 2 is what is wrong |
| `exit-one-thing-tick-timing-connect-traceback` | py01 | prove_thing_tick_timing.py | problem/verified | description-mismatch | traceback exit |
| `exit-one-terrain-overlays-connect-traceback` | py01 | prove_terrain_overlays_cleared.py | problem/verified | description-mismatch | traceback exit |
| `exit-one-excavation-rect-fields-traceback` | py02 | prove_excavation_rect_fields.py | problem/verified | description-mismatch | traceback exit |
| `exit-one-list-pawns-hostile-mad-import-connect` | py02 | prove_list_pawns_hostile_mad.py | problem/verified | description-mismatch | traceback exit, run by hand |
| `exit-one-ordered-rescue-session-traceback` | py03 | prove_ordered_rescue.py | problem/verified | description-mismatch | traceback exit |
| `exit-one-colony-holds-keyerror` | py04 | prove_colony_holds.py | problem/verified | description-mismatch | traceback exit |
| `exit-one-stage-ops-no-bridge-traceback` | py06 | prove_stage_ops.py | problem/verified | description-mismatch | traceback exit, manual only |
| `exit-one-nulltex-bad-json-traceback` | py06 | nulltex_probe.py | problem/verified | description-mismatch | traceback exit |

### family-engine-refusal-bool-not-in-success: 5 causes (5 Problems)
| cause | unit | file | status | sub-class | path note |
|---|---|---|---|---|---|
| `social-marry-reports-success-when-no-ceremony-started` | cs06 | JawaBenchEventTools.cs | problem/verified | false-success | own tool method (un-absorbed) |
| `pawn-mental-success-true-when-not-started` | cs04 | JawaBenchPawnTools.cs | problem/verified | false-success | own tool method (un-absorbed) |
| `pawn-resurrect-success-ignores-tryresurrect` | cs16 | JawaBenchNeedsTools.cs | problem/verified | false-success | own method |
| `pawn-force-incapacitate-success-ignores-changed` | cs16 | JawaBenchNeedsTools.cs | problem/verified | false-success | own method |
| `pawn-force-mental-break-success-ignores-started` | cs16 | JawaBenchNeedsTools.cs | problem/verified | false-success | own method |

### family-exact-name-merged-with-substring: 4 causes (3 Problems)
| cause | unit | file | status | sub-class | path note |
|---|---|---|---|---|---|
| `ritual-obligation-exact-name-refused-as-ambiguous` | cs07 | JawaBenchSocietyTools.cs | problem/verified | - | inline copy |
| `precept-edit-exact-name-refused-as-ambiguous` | cs07 | JawaBenchSocietyTools.cs | problem/verified | - | inline copy (cs07's case: remove precept=Funeral refuses the same way) |
| `ritual-obligation-remove-exact-name-refused-as-ambiguous` | cs15 | JawaBenchDebugGems1.cs | problem/verified | - | verified by cs07's recorded Funeral / AM_FuneralNoCorpse ideos |
| `role-assign-exact-name-not-preferred` | cs15 | JawaBenchGroupTools.cs | polish/unverified | - | no role pair whose defName is a prefix of another is known |

### family-first-appdomain-type-copy: 2 causes (2 Problems)
| cause | unit | file | status | sub-class | path note |
|---|---|---|---|---|---|
| `deepfire-binds-first-type-copy` | cs11 | JawaBenchDeepfireTools.cs | problem/unverified | - | own lookup |
| `mod-hooks-prepatcher-twin-takes-plain-name` | cs16 | JawaBenchModHooks.cs | problem/unverified | - | own lookup |

### family-hardwired-one-six-player-log: 4 causes (4 Problems)
| cause | unit | file | status | sub-class | path note |
|---|---|---|---|---|---|
| `forge-cycle-ticks-reads-retired-player-log` | py05 | prove_forge_cycle_ticks.py | problem/verified | - | independent copy |
| `contagion-burn-reads-retired-player-log` | py05 | prove_contagion_burn.py | problem/verified | - | independent copy |
| `biome-timelapse-reads-retired-player-log` | py06 | prove_biome_timelapse.py | problem/verified | - | independent copy |
| `biome-quicktest-reads-retired-player-log` | py02 | prove_biome_quicktest.py | problem/unverified | - | independent copy |

### family-own-failure-count-ignored-by-success: 9 causes (9 Problems)
| cause | unit | file | status | sub-class | path note |
|---|---|---|---|---|---|
| `container-fill-success-after-every-entry-failed` | cs16 | JawaBenchExportTools.cs | problem/verified | false-success | own tool method (un-absorbed) |
| `map-generate-success-ignores-failed-finalize` | cs07 | JawaBenchSocietyTools.cs | problem/verified | false-success | own tool method (un-absorbed) |
| `links-set-success-on-partial-path` | cs02 | JawaBenchWorldTools.cs | problem/verified | false-success | own tool method (un-absorbed) |
| `make-empty-room-success-ignores-unplaced-walls` | cs15 | JawaBenchDebugGems1.cs | problem/verified | false-success | own tool method (un-absorbed) |
| `artboard-stage-all-success-ignores-ground` | cs14 | JawaBenchArtboardTools.cs | problem/verified | false-success | own tool method (un-absorbed) |
| `social-cancel-success-ignores-remove-errors` | cs06 | JawaBenchEventTools.cs | problem/verified | false-success | own tool method (un-absorbed) |
| `thing-props-success-when-all-skipped` | cs05 | JawaBenchStorytellerTools2.cs | problem/verified | false-success | own tool method (un-absorbed) |
| `player-settings-success-ignores-refusal` | cs05 | JawaBenchJobTools.cs | problem/verified | false-success | own tool method (un-absorbed) |
| `set-plants-success-comment-contradicts-code` | cs01 | JawaBenchTerrainTools.cs | problem/verified | false-success | own tool method (un-absorbed) |

### family-read-back-taken-not-compared: 4 causes (4 Problems)
| cause | unit | file | status | sub-class | path note |
|---|---|---|---|---|---|
| `deepfire-success-without-readback` | cs11 | JawaBenchDeepfireTools.cs | problem/verified | false-success | own tool method (un-absorbed) |
| `droid-format-tier-set-unchecked` | cs04 | JawaBenchDroidworksTools.cs | problem/unverified | false-success | own tool method (un-absorbed) |
| `gene-set-apply-not-read-back` | cs07 | JawaBenchSocietyTools.cs | problem/unverified | false-success | own tool method (un-absorbed) |
| `select-things-success-not-read-back` | cs16 | JawaBenchAbilityTools.cs | problem/unverified | false-success | own tool method (un-absorbed) |

### family-read-tools-missing-from-read-only-list: 2 causes (2 Problems)
| cause | unit | file | status | sub-class | path note |
|---|---|---|---|---|---|
| `read-tools-refused-as-mutations` | cs07,cs11,py02,py08 | rimbridge_client.py | problem/verified | - | one READ_ONLY_TOOLS set (one_path) |
| `rimbridge-client-docstring-lists-debug-discovery-safe` | py02 | rimbridge_client.py | problem/verified | description-mismatch | the docstring is not the READ_ONLY_TOOLS code path |

### family-run-id-collides-within-a-second: 2 causes (0 Problems)
| cause | unit | file | status | sub-class | path note |
|---|---|---|---|---|---|
| `gss-run-id-collides-within-a-second` | cs08 | JawaBenchGssPlaytest.cs | polish/verified | - | own tool method (un-absorbed) |
| `playtest-run-id-second-collision` | cs13 | JawaBenchFlowWorksPlaytest.cs | polish/verified | - | own tool method (un-absorbed) |

### family-unvalidated-input-substituted-under-success: 8 causes (8 Problems)
| cause | unit | file | status | sub-class | path note |
|---|---|---|---|---|---|
| `faction-rename-drops-unmatched-defname` | cs08 | JawaBenchFactionTools.cs | problem/verified | false-success | own tool method (un-absorbed) |
| `connect-cells-unknown-stuff-becomes-default` | cs03 | JawaBenchMapTools.cs | problem/verified | false-success | own method |
| `pawn-gear-unknown-stuff-becomes-default` | cs04 | JawaBenchPawnTools.cs | problem/verified | false-success | own tool method (un-absorbed) |
| `objects-add-drops-name-for-other-defs` | cs02 | JawaBenchWorldTools.cs | problem/verified | false-success | own tool method (un-absorbed) |
| `basegen-unknown-symbol-succeeds` | cs18 | JawaBenchGenTools2.cs | problem/verified | false-success | own tool method (un-absorbed) |
| `gss-stage-end-typo-becomes-open` | cs08 | JawaBenchGssPlaytest.cs | problem/verified | false-success | own tool method (un-absorbed) |
| `build-check-unknown-stuff-becomes-default` | cs03 | JawaBenchMapTools.cs | problem/verified | false-success | own method |
| `spawn-batch-stuffless-op-logs-red-error` | cs01 | JawaBenchTerrainTools.cs | problem/unverified | false-success | own tool method (un-absorbed) |

### family-validate-reports-success-with-nothing-compared: 2 causes (2 Problems)
| cause | unit | file | status | sub-class | path note |
|---|---|---|---|---|---|
| `tile-validate-unchecked-reads-zero-percent` | cs02 | JawaBenchWorldTools.cs | problem/verified | false-success | own tool method (un-absorbed) |
| `links-validate-success-on-unread-csv` | cs02 | JawaBenchWorldTools.cs | problem/verified | false-success | own tool method (un-absorbed) |


## Ruling 4: brief rules (no finding changed)

These findings rest on rules that live outside the bundled files. A reviewer handed only the unit's files would not have seen them (`BRIEF_DEPENDENT` in `merge_v3.py`):

- **The skill's significance gate supersedes RimMandrake's local "rare or unproved -> polish" rule** (owner, 2026-12-12).
  - 13 units filed under the old rule: cs02, cs04, cs07, cs08, cs09, cs12, cs14, cs16, cs17, py03, py05, py06 and py07.
  - All 43 of v1's reclasses rest on it.
- **Companion design rule 4 (destructive defaults off) and rule 2 (read the effect back)**, from `skills/rimbridge-companion/SKILL.md`. These carry:
  - `research-reset-ungated-no-opt-in`;
  - `set-roof-batch-unnamed-op-removes-roof`;
  - the read-back-taken-not-compared causes;
  - `kill-hostiles-destructive-default`, which stays polish.
- **traps.md section 3, "Always pass cancellationToken to InvokeAsync"**, carries `family-invokeasync-omits-cancellation-token` (16 units).
- **The SteveDesktop worker's `proof_verdict` mapping** (`infrastructure/stevedesktop/worker.py` 711-728) sits outside every unit. Without it, the 21 behaviour causes under the exit-one heading would be docstring mismatches only.
- **The CAMPAIGN gate lists in `JawaBenchSafetyCore.cs`** (`CampaignDenied`, `MustBeOffInCampaign`) carry four findings:
  - `spawn-flood-test-only-not-gated`;
  - `research-reset-ungated-no-opt-in`;
  - `destroy-batch-pawn-guard-covers-spawned-pawns-only`;
  - `cache-audit-repaints-a-loaded-save`.
- **The owner's four rulings of 2026-12-13** carry every `x_subclass` tag (false success, description mismatch, caller error) and every split cause.

## origin/main check at the current tip `2f6fbda88c`

I ran `merge/check_origin.py`, unchanged, against an export of the 236 cited files at `2f6fbda88c` (`merge/v3/tip_tree/`), with `--ref` set to v2's export of `a61911e73b`. Results are in `merge/v3/origin_tip_2f6fbda88c_check.{json,txt}`.

- **Over all 503 unit findings:** 484 hold, 11 changed, 0 gone, 8 could not be checked. That is identical to v2 at `1b6f041a7d`, with no verdict moved.
- **Hold rate over merged Problems at `2f6fbda88c`: 197 of 199 (99 %).** The other 2 are gone, because they are fixed: `gm-gate-scanner-red-on-rw17-blocks` and `selftest-takes-inherited-driver-lock`. These are the same 2 as in v1 and v2, adjudicated by hand.
- **The v3 rows check_origin cannot see** are the 45 split cause rows and the 7 new findings, whose lines are not in any unit's findings. For these I quoted the lines from the tip with `git show 2f6fbda88c:<file>`, and `git diff 1b6f041a7d 2f6fbda88c` is empty for all 45 extra files.
- **Not yet adjudicated:** 6 of the split files changed between the units' checkout and the tip (`worker.py`, `bridge_latency.py`, `rimbridge_client.py`, `JawaBenchMapTools.cs`, `JawaBenchSocietyTools.cs`, `prove_gravship.py`). The cited lines are the tip's.

## Sampled re-verification: 8 new Problems, read at `2f6fbda88c`

| sub-class | Problem | my reading at the tip | verdict |
|---|---|---|---|
| caller error | `battery-set-omitted-value-empties-battery` (new) | `float value = 0f` with the text "Required" (218-220). The setPct branch calls `SetStoredEnergyPct(0)` (238), and the reply is `success = true` (264). No check that a value was given | confirmed |
| caller error | `set-roof-batch-unnamed-op-removes-roof` | `roofDef = null` (4665) becomes `"None"` (4676). `IsClearRoofToken` maps it to null (4704), and `grid.SetRoof(c, want)` clears the roof | confirmed |
| description mismatch | `make-empty-room-floors-the-edge` | the Description says "roof + floor every interior cell" (194). The loop at 249-254 runs over the whole `r` that `TryRect` returned | confirmed |
| description mismatch | `tile-cache-verify-skips-one-field` | five fields are nulled (152-156). The `allNull` test at 157-158 reads four, and leaves out `FiTmpSecondaryBiome`. The ResultDescription says "every targeted cache" (97) | confirmed |
| description mismatch (contract lead) | `raid-preview-result-description-names-strategies-not-returned` | the ResultDescription names `strategies[]` (243). The reply builds `usableStrategies` and `allStrategies` (300-304) and no `strategies` key | confirmed |
| false success (split) | `pawn-force-incapacitate-success-ignores-changed` | `success = true` (208) whatever `changed` is (214) | confirmed |
| **least likely 1:** behaviour (split) | `exit-one-patch-switch-selftest-no-sdk` | prints "COULD NOT LOOK" and `return 1` (188-190). `run_selftests` books UNMEASURED only on `UNMEASURED_PHRASE` = "UNMEASURED, not a pass or a fail" (143, 630), so it books a FAIL. That the no-SDK path reaches this `except` rests on py06's line | confirmed |
| **least likely 2:** description mismatch | `lord-set-job-offers-impossible-route` | `TryParseNamedArgs("")` returns an empty dict (126), so `supplied.Count == 0`. The guard at 414 refuses exactly that, so the route the refusal text offers ("pass args with the parameterless one's own (none)") is refused again | confirmed |

**Precision on this sample: 8 of 8.**

- I also re-read `gravship-land-pause-claim-not-enforced` (no Pause or TimeSpeed in the body), `yielder-budget-sentence-garbled` (the budget is checked between yielders, at 344) and `arg-report-unknown-action-omits-own` (`own` is taken at 330 and missing from the text at 359). All three hold.
- **Cumulative: 39 of 39 read with no false positive.** The 95 % lower bound is about 0.92 by the rule of three [guess ~85 %]. I chose every sample myself, and this one overlaps reclasses I had just read, so the samples are not independent.
- **The weakest description-mismatch reclass** is `latency-samples-include-client-overhead`. It is verified from the code's shape, not from a measured overhead.

## Top 20 causes by payoff (one cause = one code path)

The ranking is by live cost first, then fix size. All 20 hold at `2f6fbda88c`.

| rank | cause | sub-class | units | what it costs today | smallest fix | blast radius | fix or return |
|---|---|---|---|---|---|---|---|
| 1 | `read-tools-refused-as-mutations` | behaviour | cs07, cs11, py08 | 11+ pure reads refused as mutations, including the stall probe; the CLI exits 3 | one read-only decider, or add the reads to `READ_ONLY_TOOLS` | shared interface | return |
| 2 | `exit-one-scene-tick-wiring-connect` | behaviour | py02 | the no-token exit of 8 importing proofs books FAIL on the live lane | `print` + `sys.exit(2)` in `connect` | several files (one edit) | return |
| 3 | `exit-one-deepfire-log-check-blind` | behaviour | py07 | every blind run of 6 Deepfire proofs books FAIL | `_blind`: `sys.exit(2)`, and a selftest asserting rc 2 | one file | fix |
| 4 | `container-fill-success-after-every-entry-failed` | false success | cs16 | `clear=true` destroys the contents, then replies success when every entry failed | parse before clearing; `success = failed` is empty | function | return |
| 5 | `social-marry-reports-success-when-no-ceremony-started` | false success | cs06 | destroys the Spouse relation and replies success with no ceremony | `success = ceremony ? started : married` | lines | fix |
| 6 | `family-invokeasync-omits-cancellation-token` | measure (exception) | 16 C# units | unknown: a timed-out mutation may run later | **measure:** read the SDK's `InvokeAsync` | — | measure |
| 7 | `set-forbidden-release-allows-what-was-forbidden` | behaviour | cs04 | colony-hold scenes un-forbid the colony's own forbidden stacks | return the flipped ids; release only those | several files | return |
| 8 | `tryrect-clips-rect-silently` | false success | cs03 | about 10 rect tools report a clipped write as complete | refuse an off-map rect in `TryRect` | several files | return |
| 9 | `cell-temperature-fallback-reads-as-a-number` | false success | cs16 | a rock cell reads 21 C, so two site checks pass on a reading never taken | `temperature = null` when `ok` is false | function | return |
| 10 | `map-generate-success-ignores-failed-finalize` | false success | cs07 | success with failed finalize steps; `stage_map.py:221` and `validation.py:907` read only `success` | `success = failedSteps` is empty | function | return |
| 11 | `faction-rename-drops-unmatched-defname` | false success | cs08 | an unmatched defName is dropped with 0 refusals (the PirateWaster case) | a refused row per unmatched entry | function | fix |
| 12 | `proofs-drive-old-map-after-failed-start` | behaviour | py02 | after a failed start, destroys every wild animal and clears 30x30 on whatever map is loaded | exit 2 at UNMEASURED | function | return |
| 13 | `startup-types-replaces-the-loaded-game` | behaviour | py03 | discards the loaded game with no flag | refuse unless `--new-game` | function | return |
| 14 | `cathedral-stage-present-on-every-map` | behaviour | cs18 | a stage saved into every non-Cathedral map, with present=true | `GetStage == -1` returns present=false first | lines | fix |
| 15 | `pit-report-promises-fillraw-it-no-longer-sends` | description mismatch | cs17 | the live pit guard reads the missing field as a dry pit, so it can never trip | `waterDl` in the ResultDescription and in 2 readers | several files | return |
| 16 | `evidence-marker-filter-never-matches` | behaviour | py01 | A1's evidence clause cannot go red; 2 CONDUCTOR PASS events rest on it | key markers on this run's cids | lines | fix |
| 17 | `campaign-per-operation-gate-untested` | behaviour | cs13 | the CAMPAIGN per-operation refusals can be deleted with every test green | one `Allowed(tool, Campaign, op)` check per case | file | fix |
| 18 | `research-reset-ungated-no-opt-in` | behaviour | cs03 | one call wipes the save's research; not CAMPAIGN-denied | `confirm=true`, and add it to a denied family | function | return |
| 19 | `texture-export-overwrites-any-path` | behaviour | cs07 | a READ ONLY tool overwrites any file it is given | refuse an existing file unless `overwrite=true` | function | return |
| 20 | `connect-cells-unknown-stuff-becomes-default` | false success | cs03 | a misspelt stuff lays an irreversible wall in the default stuff | refuse an unknown stuff before any write | lines | fix |

- **Sub-classes in the top 20:** 7 false success, 1 description mismatch, 11 behaviour and 1 measure.
- **14 of the 20 are one-file fixes** (lines, function or file). 5 reach past one file. 1 is a measurement.
- **New in the top 20:** ranks 2, 3, 4, 5, 10, 11 and 20.
  - Ranks 2 and 3 are the split heads of the exit-one family.
  - Ranks 4, 5, 10, 11 and 20 were the heads of the v2 false-success families, and are now causes of their own.
- **Out of the top 20:** the five v2 family findings, which no longer exist as findings; `family-hardwired-one-six-player-log`, now 4 causes, each one line; `clear-area-live-result-is-the-prediction`.

## Metrics

- **Precision (sampled):** 8 of 8 new, and 39 of 39 cumulative. The lower bound is about 0.92 [guess ~85 %, selection bias].
- **Contract-diff precision on description leads:** 11 of 34 kept (32 %). `description_param` kept 3 of 25 and `described_not_returned` kept 8 of 9.
- **Cost per confirmed Problem.** The tokens are 8,157,521 raw unit-subagent tokens, unweighted: no weighted price is available for the mix, and this merger's own spend is not counted.

  | measure | v3 | v2 |
  |---|---|---|
  | per verified Problem, including dead code | 49,141 (166) | 103,259 (79) |
  | per verified non-dead Problem | 55,493 (147) | 135,958 (60) |
  | per merged Problem of any status | 40,992 (199) | 77,690 (105) |

  The drop is a counting effect of rulings 1 to 3 (more lines count as Problems, and one cause per path). No new review work went into it.
- **Padding:** 217 polish lines against 199 Problems, 1.09 per Problem.
- **Cross-unit consistency:**
  - Description mismatch was filed as polish in 25 of the 27 reclassed lines, across 18 units.
  - `cs06` and `cs15` filed one each as a Problem: `weather-set` and `hot-reload`.

## Borderline calls for the owner

- **Traceback exits are classed description mismatch, not behaviour (9 causes).** The worker books an uncaught traceback as UNMEASURED, so the live lane is not misled, and only the docstring's "exit 2" is false.
  - If you rule that the docstring's exit code *is* the behaviour, these 9 become behaviour causes.
  - That would make 30 behaviour causes under the exit-one heading.
- **The cancellationToken family stays one cause under `exception`, to be confirmed.** Split by file it would be 95 causes.
- **Two worker-side options for the exit-one family:**
  - The heading's 12 string-exit causes could all be fixed in one place: `worker.proof_verdict` mapping exit 1 plus an "UNMEASURED:" last line to UNMEASURED.
  - That would not fix the 9 own-logic causes.
- **Ruling 3's premise is narrower at the tip than stated.** The companion's own tools refuse misnamed keys (`OwnStrict`, since 2026-11-15). The 2 caller-error Problems rest on an *omitted* parameter. If you meant misnamed keys only, they are still Problems through omission.
- **13 description lines kept below Problem, in `DM_BORDERLINE`.** In each, the text is a file header, a log line, self-inconsistent prose, or an omission rather than a contradiction. Two are the closest to promotion:
  - `harmony-proof-live-import-fails` (py02): the documented live command fails at the import. That is an import bug more than a text mismatch.
  - `stale-column-and-line-counts` (cs01): the format parameter says "nine key names" and the next parameter says "ten writable columns".
- **5 caller-error candidates kept polish, in `CE_BORDERLINE`.** Each is a misspelt value with a loud refusal, or a destructive default that is documented and intended (`kill_hostiles dryRun=false`).
- **11 header and comment lines are excluded from ruling 1** (`DM_EXCLUDED_HEADERS`). The ruling says tool contract text only.
- **The exact-name family.** `role-assign-exact-name-not-preferred` stays polish/unverified. No role pair whose defName is a prefix of another is known.

## What I could not do

- **Measure** any of the 33 unverified Problems. There is no game, SDK, decompiled source or vendored mod source on this Mac.
- **Randomise** the samples.
- **Weight** the tokens: no weighted price is available.
- **Read** the 174 Python-caller contract leads (`field_not_returned`, `field_not_described`, `unknown_arg`).

## Files

- `MERGED_FINDINGS_v3.json` (lint PASS) and `merge/v3/MERGED_RENDERED_v3.md`.
  - A sub-classed Problem carries `x_subclass`, and an unverified one carries `x_measure_where`.
  - A split cause carries `x_split_from` and its family heading in `families`.
  - The cancellationToken family carries `exception`, and `read-tools-refused-as-mutations` carries `one_path`.
- `CHANGES_FROM_V2.md` and `OPEN_MEASUREMENTS.md`. v2's copy of the measurements list is `merge/v2/OPEN_MEASUREMENTS_v2.md`.
- `merge/v3/merge_v3.py`, `merge/v3/metrics_v3.txt` and `merge/v3/reclass_log_v3.json` (106 rows).
- `merge/v3/origin_tip_2f6fbda88c_check.{json,txt}` and `merge/v3/tip_tree/`.
- `merge/v3/review_findings_copy.py` (today's skill checker), `merge/v3/lint_v3.txt` and `merge/v3/lint_v2_under_new_rules.txt`.
- `merge/v3/show.py`, the line viewer used for the reads, and `merge/v3/cands.txt`, the candidate lines.
