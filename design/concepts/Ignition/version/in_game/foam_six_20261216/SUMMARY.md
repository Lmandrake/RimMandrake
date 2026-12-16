# Ignition foam: six counted runs, 2026-12-16

Ticket: `RIMMANDRAKE_IGNITION_LAUNCH_THE_FOAM_WORKER_WHEN_A_CLAUDE`.

Result: **6 good runs in 6 counted opportunities; PASS**. One earlier SITE opportunity is preserved and excluded. The Kind B check remains `x_of_y: [5,6]`, `x_of_y_mark: needed`, budget 6. No bar, predicate, threshold, mod source or def changed in the live pass.

The production `dn_fire_rules` bay reads `sc_foam_path_through_fire` on the standing `RM_Range_Ignition` save on ArchBig. The 18-mod list is Ignition's small list with its declared ExplosiveKnockback handoff-contract caller, retaining the standing save's dependencies. All five DLC, Cherry Picker, advanced zoom and Character Editor are present.

## Every opportunity

| Attempt | Counted run | Outcome | Site | Auto casts | Goal | Returned | Health |
|---|---|---|---|---|---|---|---|
| 1 | excluded | ENVIRONMENT FAULT | BREACH | 0.0→2.0 | [15, 8] | [3, 8] | 1.0 |
| 2 | 1 | SUCCESS | QUIET | 0.0→1.0 | [15, 8] | [3, 8] | 1.0 |
| 3 | 2 | SUCCESS | QUIET | 0.0→1.0 | [15, 8] | [3, 8] | 1.0 |
| 4 | 3 | SUCCESS | QUIET | 0.0→1.0 | [15, 8] | [3, 8] | 1.0 |
| 5 | 4 | SUCCESS | QUIET | 0.0→1.0 | [15, 8] | [3, 8] | 1.0 |
| 6 | 5 | SUCCESS | QUIET | 0.0→1.0 | [15, 8] | [3, 8] | 1.0 |
| 7 | 6 | SUCCESS | QUIET | 0.0→2.0 | [15, 8] | [3, 8] | 1.0 |

Every attempt was written through `maturation.py live-row` to [early_rows.jsonl](../early_rows.jsonl). Each `run_XX/reading.json` contains the original bar readings; `record.json` contains their source receipt, and both PNGs and their capture metadata are retained beside them. The successful rows have 52 site readings, no breach and no unread reading. The existing scene's `decide` function was applied to the raw observations again before recording. `acceptance_after.json` uses the existing `live_kinds.reading` reader and requires exactly six valid opportunities in addition to the 5-in-6 decision.

## Build and preparation

`loaded_ready.json` and `loaded_final.json` both read MATCH: Ignition MVID `eea51031-9abf-4b19-8072-80318d1658b5`, game 1.7.5028 rev893. `identity.json` records build `bc53fe8652`, all list members current, and mod hash `sha256:e056541aeb0f498ab339dbc57e60f8effffb91a4417ad166c3c3e972f19486d8`. The old December 11 foam row is on a different build (`foam_prior_build.json`) and is not counted here.

Before any trial, the independent census was brought current at `8c1b77b226b5`; the offline certificate reran two stale deciders, retained 23 valid green results and certified all 12 bars. The certificate/card update landed at `bc53fe86522d`. Required offline and live preflights were green after deploying the committed walk build and companion. The first premature launch was stopped and preflight repeated with the game down. Two derived build-cache files were removed from the deployed composition before the file comparison, which then verified 6,986 files across seven mods.

The shared rehearsal attempted every original bay and retained an unrelated SITE fault in `dn_steady_works`: the range environment pins expired during a 14,921-second interval with zero bridge calls. The cause of that interval is not established. The driver loaded the standing save, restored the quiet controls and continued. The final saved fixture has clean null readings. The full rehearsal is INCOMPLETE for that other bay; the scoped foam acceptance gate reads OK and the targeted visit gate reads FIXTURE_READY. This job does not assert full Ignition acceptance.

## SITE attribution and repair

Attempt 1's raw foam reading was PASS, but its overly broad observation window included the side-map `RM_SheenExposureLock`, the later smoke-sky condition and the storyteller released during cleanup. The official recorder correctly excluded the opportunity as SITE. The automatic ENVIRONMENT FAULT row omitted `spoiled_by`, so the row received the supported `classed` annotation with its recorded cause; its verdict, original outcome, raw observations and site readings were retained.

For attempts 2–7, the unrelated Sheen carrier condition was set aside before observation (`setAside: 1`, `stillActive: 0`) and put back afterward (`putBack: 1`, `notPutBack: []`). Its definition is a Rot spore mechanism, not part of the foam test. The original `LibraryDriver.read` and scene decider ran unchanged. The recorder ran immediately after the original reader returned, while quiet controls remained held and before range restoration or cleanup. The exact passive `RM_SmokySky` sign was declared after reading its class: it displays the mod's smoke tint and has no gameplay tick effect. Storyteller activity was never excused.

The orchestration receipts and helper scripts are retained in `/home/mandrake/rm/runs/conductor_jobs/65cf67c9709d42ffbf9ca8900a0d876f/`. The acceptance command is `python3 /home/mandrake/rm/runs/conductor_jobs/65cf67c9709d42ffbf9ca8900a0d876f/count_foam.py`; `--root` selects another checkout of the published records.

## Cleanup and limits

Pause was read back twice at tick 21510 (`pause_verified.json`). ArchBig was then stopped for list restoration, as the ticket requested. `modset_builder.py --restore` restored the job's before-copy. The original Ignition clone's swap marker was absent, so the documented recovery fallback restored the checksum-verified pre-Ignition 22-mod before-copy. Its MD5 `e15841b4f0ebb4b8b1e62a3cee4bda4a` matches the last launch recorded immediately before the original Ignition swap (`restoration.json`). ArchBig was measured DOWN and released; the bridge release found no remaining hold.

Not seen: ordinary play, automatic-off/manual-aim behavior beyond the four predicates of this scene, or a complete rerun of the unrelated `dn_steady_works` measurements. The current foam check's equipment, casts/foam, goal/return and health predicates all passed on six valid opportunities.

## Recorder producer repair after the live pass

The producer of automatic SITE rows was repaired at `009876231bb6e0bb3ddc954fc18ea7d98ccc4b12`. `site_watch.gate_row` now writes `spoiled_by` from the breach evidence already in `row.site`, so `live_kinds.outcome` reads a valid ENVIRONMENT FAULT without manual annotation. A new integration case, `selftest_site_watch.py::t_site_breach_carries_its_cause_to_the_live_outcome`, failed with UNRESOLVED before the one-line repair and passed afterward. The quiet-site PASS case stays green; the live-kind suite passes 30 tests and catches 27 planted faults. Replaying attempt 1's actual site journal through the repaired producer yields ENVIRONMENT FAULT directly (`recorder_repair/site_cause_replay.json`). The replay is diagnostic evidence, not another opportunity. The six successful game observations and their deciding predicates are unchanged. A new real-time breach after the producer repair was not staged.

The independent Gemini read is sealed in `recorder_repair/c70a8e8ee17d407cb73da0023babfca0.json`. The reader found a missing non-current-map census regression and repaired it at `0a48f8ef1201c3aa03b21df73c0433b09c5d8fda`; its sealed repair is retained beside the decision. No further read was requested.
