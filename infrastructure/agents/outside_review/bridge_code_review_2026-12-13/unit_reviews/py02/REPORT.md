# Code review: RimMandrake Bridge unit py02: Utils/rimbridge_client.py, Utils/bridge_latency.py, Utils/selftest_rimbridge_reserved_args.py and 18 bridgetools proof/selftest/watch scripts (unit file /Users/mandrake/ClaudeWork/scratch/bridge-scan/units/py02.txt)

- Level and mode: standard, repo
- Reviewer and date: Claude Opus 5.5 subagent, bridge-scan unit py02, 2026-12-12
- Who waits: an agent driving a live game through RimBridge.call: every call, client timeout 30 s by default, 120-600 s in the proofs; a stalled main thread stalls the whole game
- Who waits: the relentless live lane, which runs the registered live proofs (prove_scene_tick_wiring A1, prove_excavation_rect_fields A1, prove_batch_reads A1/A2) and records exit 0/1/2 as pass/fail/UNMEASURED
- Who waits: an agent or person running a hand proof or the client CLI; minutes
- Done means: report; findings only
- Token lens: not applicable; the program makes no model call
- Problem/polish line: A Problem is a verdict or exit word that the live lane or ledger records wrongly, a page or command in the code that steers an agent into a call measured to wedge or kill a live game, or a proof step that provably does not do what the script relies on; a wrong exit code that only a person reads beside a correct printed word, a loud crash, or a not-handled case whose loss is a regenerable quicktest map is polish; a client cost is polish until it is measured on a path a proof hits hundreds of times.
- Polish/pedantic line: Polish has a plausible effect on a proof's verdict, on a live game, or on the next agent that runs or edits the script; import placement, repeated sys.path inserts, one-line statement style and similar choices with no effect on any run or reader are pedantic.

**Verdict: 3 Problems to act on, 0 declined Problems for a decision, 1 open question, 12 polish lines (none acted on alone), 3 pedantic.**

## Coverage

- Read: /Users/mandrake/dev/RimMandrake/src/RimMandrake/Utils/rimbridge_client.py (all 1925 lines); /Users/mandrake/dev/RimMandrake/src/RimMandrake/Utils/bridge_latency.py (whole); /Users/mandrake/dev/RimMandrake/src/RimMandrake/Utils/selftest_rimbridge_reserved_args.py (whole); every file of /Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/ named in the unit file, whole: prove_scene_tick_wiring, prove_venomvine_flyer, prove_deepfire_worn_glow, prove_batch_reads, prove_calm_profile, selftest_test_hooks, prove_harmony_patches, selftest_terrain_overlays, selftest_stage_colony_holds, selftest_shotsettle, prove_biome_quicktest, prove_mod_hooks, prove_excavation_rect_fields, prove_plant_predator, prove_list_pawns_hostile_mad, shoot_swale_canal, selftest_prove_terrain_overlays_nomap, crash_watch.sh; traced outside the unit: Utils/load_policy.py (Deadline, game_alive, deadline_exceeded), Utils/await_lifecycle.py (await_lifecycle), Utils/rimdrive/session.py (call, cell), Utils/rimbench/core.py (head), Utils/validation_core.py (call), Utils/game_paths.py (log folder rule), bridgetools/prove_tap_certificate.py (connect), bridgetools/prove_run_until.py (start_map), bridgetools/JawaBench.BridgeTools/JawaBenchDebugGems1.cs (jawa/clear_area), JawaBenchTerrainTools.cs (jawa/list_things reply), Utils/northstar_driver/lint_calls.py (BANNED_TOOLS); promise sources: skills/rimbridge/SKILL.md (connect, debug-action discovery, timeouts), skills/rimbridge/references/traps/debug-actions-ui.md, traps/lifecycle.md, silent-failures.md, design/specs/2026-12-04-one-log-per-game/boundary.md, design/specs/2026-12-03-rimworld-1-7-move/strategy.md section 4 and residual_one_six_census.md, infrastructure/state/live_proofs/*.txt for the three registered proofs, ledger verify/note rows for FW_PROOF_TOOLS_HARDEN_READ_GAPS and BATCHREADS_BUILD_ROUND_TRIP_CUT
- Ran: python3 -B Utils/selftest_rimbridge_reserved_args.py: PASS, exit 0; python3 -B bridgetools/prove_scene_tick_wiring.py --selfcheck: 21 of 21, exit 0; python3 -B bridgetools/prove_mod_hooks.py --selfcheck: exit 0; python3 -B bridgetools/prove_harmony_patches.py --selftest: SELFTEST OK, exit 0; python3 -B bridgetools/selftest_shotsettle.py: ALL PASS, exit 0; python3 -B bridgetools/selftest_stage_colony_holds.py: 9/9, exit 0; python3 -B bridgetools/selftest_terrain_overlays.py: all ok, exit 0; python3 -B bridgetools/selftest_prove_terrain_overlays_nomap.py: SELFTEST PASS, exit 0; dead-bridge runs (GABP_SERVER_PORT=1, evidence and session logs off, Mac, no game): prove_excavation_rect_fields exit 1, prove_list_pawns_hostile_mad exit 1, prove_scene_tick_wiring with no token exit 1 printing 'UNMEASURED: no bridge token', prove_batch_reads --clause A1 exit 2 (control); RimBridge.looks_read_only on rimworld/search_debug_actions, list_debug_action_roots, list_debug_action_children, get_debug_action: all read-only; import probe with prove_harmony_patches' own sys.path (bridgetools + Utils): `import core` -> ModuleNotFoundError
- COULD NOT LOOK: every live-game behaviour; the brief is read-only and launches no game; needed: the owed live runs named in each finding; selftest_test_hooks.py was read, not run; it needs dotnet.exe and winbuild on Archmagi/WSL; needed: one run there; the reply envelope of rimworld/* tools on the live bridge; inferred from live-measured callers that read replies bare (rimdrive.Session.cell, prove_batch_reads, prove_excavation_rect_fields); needed: one raw reply logged; the per-call client overhead inside bridge_latency's samples (two evidence-log appends, guards, stall-dir checks); needed: time RimBridge.call against a fake socket server on Windows; whether a stale RimWorld 1.6 Player.log still sits in the LocalLow base folder on ArchBig; needed: stat it there

## Problems

### debug-discovery-listed-safe

- Reason and action: page-or-test-wrong, **fix**
- Where: `/Users/mandrake/dev/RimMandrake/src/RimMandrake/Utils/rimbridge_client.py`:12-17, 73-76 (`module docstring (SAFE list, USAGE)`)
- Promise: "the same file, lines 28-31: 'on a heavily modded install, treat the four `*_debug_action*` discovery tools as dangerous, not as reads'; skills/rimbridge/SKILL.md: 'NEVER call `search_debug_actions` against the full mod stack - with or without a `limit`'; traps/debug-actions-ui.md: it 'timed out at 30 s even on a 13-mod list'"
- Concrete case: An agent copies the module's own USAGE example `python rimbridge_client.py --call rimworld/search_debug_actions --json '{"query": "pawn", "limit": 50}'`. The CLI runs it without the live acknowledgment, because the tool name passes the read-only heuristic. Measured results of that call: a 562-mod colony killed and its 23-minute load lost (2026-08-10), a 568-mod game livelocked (2026-08-12), and the bridge wedged for about 11 minutes on 582 mods (2026-08-26).
- Evidence: source-trace, read lines 12-17, 28-31 and 73-76 of rimbridge_client.py; ran RimBridge.looks_read_only('rimworld/search_debug_actions'): read-only, so `--call` needs no --yes-i-know-this-is-live and the call skips the driver-lock and UNKNOWN-outcome guards
- Why this class and action: A Problem, not polish: the page is in the client every bridge session imports, its example is a runnable command, and the harm of that command is measured on live games.
- Smallest fix: In the docstring, drop search_debug_actions from SAFE, name the four *_debug_action* discovery tools beside NEVER, and change the USAGE example to `rimworld/list_debug_action_children` with a `path`.
- Cost of the change: touches lines; revert-commit; regression risk: none for the docstring change. A further change that refuses search_debug_actions and list_debug_action_roots in the CLI without --yes-i-know-this-is-live would also stay in this file (the _main guard), but making looks_read_only call them mutating changes the driver-lock and UNKNOWN-outcome gating for every caller (shared-interface), so it is not part of the smallest fix.

```
  SAFE   rimbridge/ping, get_bridge_status, list_capabilities, list_logs,
         rimworld/get_game_info, list_*, get_*, search_debug_actions
...
    python rimbridge_client.py --call rimworld/search_debug_actions \
        --json '{"query": "pawn", "limit": 50}'
```

### excavation-proof-bridge-error-exits-one

- Reason and action: promise-not-kept, **fix**
- Where: `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/prove_excavation_rect_fields.py`:63-78 (`main`)
- Promise: "docstring line 9: 'Exit 2: no verdict (no game in Playing, the call failed).'"
- Concrete case: Any RimBridgeError while the proof runs: connection refused (measured here: exit 1), or a 120 s call timeout on a busy FlowWorks map, which is measured on this project (rimbridge_client _recv_response comment, 2026-10-01: FlowWorks flood ticks outran the call timeout). The proof exits 1, the exit the docstring gives to 'a row lacks one'. The live lane runs this file as FW_PROOF_TOOLS_HARDEN_READ_GAPS A1 (infrastructure/state/live_proofs/FW_PROOF_TOOLS_HARDEN_READ_GAPS.txt) and records exit 1 as `verify result fail` (ledger row of 2026-11-06T11:26:18Z).
- Evidence: runtime-measurement, ran prove_excavation_rect_fields.py against a dead port (GABP_SERVER_PORT=1): uncaught RimBridgeError traceback, exit 1; read main(), which has no handler around connect() or the three calls
- Why this class and action: The lane pings the bridge before the proof, so a dead bridge at the start is mostly caught there. A call that fails during the proof is not caught, and the promise names 'the call failed' itself, so that failure counts as ordinary operation (significance step 5).
- Smallest fix: Wrap the body of main() in `try: ... except rb.RimBridgeError as e: print('NO VERDICT: bridge: %s' % e); return 2`, as prove_batch_reads.main does.
- Cost of the change: touches function; revert-commit; regression risk: judge() is untouched; no test covers main(). The fix needs a test first: a fake rimbridge_client whose call raises RimBridgeError, expecting exit 2 (the pattern of selftest_prove_terrain_overlays_nomap.py).

```
    h, p, t = rb.resolve_endpoint()
    c = rb.RimBridge(host=h, port=p, token=t, timeout=120)
    c.connect()
    mi = c.call("jawa/map_info", {}, check=False) or {}
```

### swale-clear-area-is-dry-run

- Reason and action: wrong-result, **fix**
- Where: `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/shoot_swale_canal.py`:53 (`module body`)
- Concrete case: Every run on the regenerated RM_FloodedCanyon map: jawa/clear_area answers dryRun:true and destroys nothing. Whatever stands in the 36x14 rect (plants, rock chunks, mineable rock) is still there when the 81 flowworks_excavation_drive calls run and when the four review screenshots are taken. The sibling prove_venomvine_flyer.py passes dryRun=False for the same tool.
- Evidence: source-trace, read shoot_swale_canal.py line 53 (no dryRun argument) and JawaBenchDebugGems1.cs ClearArea: `bool dryRun = true`, 'Destructive default is OFF: dryRun defaults true and only reports what would be destroyed'; that default dates from 2026-08-29 (ebaefd1548), before the script was written (2026-09-30)
- Why this class and action: The no-op itself is verified from source. What it costs the output (debris in the shots, refused dig cells) is not measured; the class rests on the step not doing what the script relies on, as the threshold says.
- Smallest fix: Pass dryRun=False on line 53 (the map was regenerated as a scratch map two steps earlier), and check that the reply's destroyedCount is not an error.
- Cost of the change: touches lines; revert-commit; regression risk: no test covers this script; a live run is the check (read clear_area's dryRun:false and destroyedCount in its reply)

```
call("jawa/clear_area", rect="%d,%d,%d,%d" % (X0 - 3, Z0 - 6, 36, 14))
```


## Open questions (a measurement comes before any fix)

- **biome-quicktest-reads-stale-log** (false-report, unverified) at `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/prove_biome_quicktest.py`:7, 18-38 (`LOG, new_errors, log_blind`): The biome census reads a hard-wired 1.6 Player.log path. On 1.7 it may read a dead file and report a clean generation while the game's real log is in Logs\. Needed: stat the base Player.log on ArchBig and compare its mtime with Logs\Player.log or Logs.a\Player.log; if the stale file exists, one census run that plants a known error line in the live log shows the false 'errors 0'
  Why this class: RimMandrake's own method returns an unproved concern as polish (project-appendices.md). This standard keeps a concrete case as an unverified Problem to measure. The fix, if proved, is to read game_paths.PLAYER_LOG; prove_contagion_burn, prove_biome_timelapse and prove_forge_cycle_ticks (outside this unit) hard-wire the same path, and the 1.7 move census (strategy.md section 4) grepped only RimWorldWin64 and Player-prev.log, so it did not list these four.

## Polish (reported once, not acted on alone)

- **shared-connect-unmeasured-exits-one** at `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/prove_scene_tick_wiring.py`:172-178 (`connect`): connect() raises SystemExit('UNMEASURED: ...') (exit 1) and lets RimBridgeError escape (exit 1), against '2 = UNMEASURED'; prove_mod_hooks and prove_calm_profile inherit it; the lane's ping check catches the start case first. (classed: polish: the printed word is right, and the only lane consumer pings the bridge before it starts the proof)
- **hand-proofs-exit-one-on-bridge-errors** at `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/prove_list_pawns_hostile_mad.py`:20-22: prove_list_pawns_hostile_mad (connect at import) and prove_deepfire_worn_glow (connect at import, SystemExit(str)) exit 1 when the bridge or the stage fails, where each docstring promises exit 2; both are run by hand.
- **harmony-proof-live-import-fails** at `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/prove_harmony_patches.py`:24, 184 (`main`): The documented live command dies on `from core import Session` (Utils/rimbench is not on sys.path), and its green --selftest never reaches that import; one sys.path line fixes it. (classed: polish: the failure is loud and immediate, and its item WILD_ANIMALS_PADDED_LISTS_1 is closed with no lane running the proof)
- **latency-samples-include-client-overhead** at `/Users/mandrake/dev/RimMandrake/src/RimMandrake/Utils/bridge_latency.py`:127-131 (`timed`): timed() wraps all of RimBridge.call, so each read sample also counts two evidence-log appends, the guards and the stall checks; the docstring says the read class 'Isolates transport + main-thread handoff'.
- **proofs-drive-old-map-after-failed-start** at `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/prove_venomvine_flyer.py`:141-160 (`main`): not handled: on a loaded map start_debug_game_ready keeps the old map; prove_venomvine_flyer prints UNMEASURED, then destroy_bulks every wild animal and clears 30x30 there, exiting 1 (plant_predator goes on too).
- **swallowed-timeouts-keep-600s-calls-going** at `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/prove_scene_tick_wiring.py`:177-191 (`call`): not handled: call() turns a timeout into {'success': False}, so on a wedged bridge each later call waits up to 600 s again and the game lane is held for the wedge's length plus one timeout (the 582-mod wedge lasted about 11 min).
- **batch-proof-fault-reads-unmeasured** at `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/prove_batch_reads.py`:215-223 (`main`): `except Exception` maps every fault to UNMEASURED, so a batch tool that regresses to rows without `id` reads as no verdict (exit 2), never FAIL; catching only RimBridgeError and OSError keeps a dead bridge at 2.
- **calm-child-connect-failure-reads-fail** at `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/prove_calm_profile.py`:194-207 (`main`): If the --child process cannot connect, readline() returns '' and row a_killed_driver_leaves_no_control_on reads FAIL; it should read UNMEASURED, because the lease was never armed.
- **test-hooks-builds-harness-ten-times** at `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/selftest_test_hooks.py`:158-174 (`plants`): units() does a full winbuild.stage_build plus a dotnet run for the clean texts and again for each of the 9 plants: 10 builds per selftest run, wall time unmeasured.
- **cli-exit-one-for-two-causes** at `/Users/mandrake/dev/RimMandrake/src/RimMandrake/Utils/rimbridge_client.py`:1903-1921 (`_main`): The CLI exits 1 both for 'bridge error' (unreachable, timeout) and for a tool answering success:false, so a caller that branches on the code cannot tell 'could not look' from 'looked, refused'.
- **journal-read-none-timeout** at `/Users/mandrake/dev/RimMandrake/src/RimMandrake/Utils/rimbridge_client.py`:721-722 (`journal_read`): not handled: a client built with timeout=None, which _request supports as 'block', makes min(None, 10.0) raise TypeError inside reconcile_read; the TypeError ends as a refusal, never as a settled marker.
- **scene-tick-none-ticks-crash** at `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/prove_scene_tick_wiring.py`:264-265 (`main`): not handled: a jawa/map_info reply without ticksGame makes `t0 + n` raise TypeError, and the registered live proof ends in a traceback (exit 1), not an UNMEASURED row.

## Pedantic (3, never acted on)

- repeated-path-inserts-and-inline-imports; semicolon-one-liners; cli-bad-json-traceback

## Rejected claims

- **bridge-latency-reads-wrapped-replies** at `/Users/mandrake/dev/RimMandrake/src/RimMandrake/Utils/bridge_latency.py`:112-123, 161-191 (`find_designator, _workload`): Callers that ran live read the same kind of replies bare and saw the fields: rimdrive.Session.cell reads rimworld/get_cell_info `success` and `cell` raw ('MEASURED live 2026-09-12'), and prove_batch_reads and prove_excavation_rect_fields read jawa replies raw and passed on the live lane 2026-11-06. The unwrap in other scripts is defensive.
- **crash-watch-wrong-exe-on-one-seven** at `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/crash_watch.sh`:15, 20-28: Decision on record: design/specs/2026-12-03-rimworld-1-7-move/residual_one_six_census.md lists crash_watch.sh under 'DEAD or not worth the touch (one line each, no ticket)' as a hunt tool of 2026-09-05, and bridge_debugging_system.md marks it superseded by the observers.
