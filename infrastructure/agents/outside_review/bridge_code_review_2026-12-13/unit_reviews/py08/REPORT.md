# Code review: RimMandrake Bridge unit py08 (24 Python files: live proofs, scenes and selftests of the GABP bridge and JawaBench companion)

- Level and mode: standard, repo
- Reviewer and date: opus (Claude agent, bridge-scan unit py08), 2026-12-12
- Who waits: SteveDesktop worker.run_proofs (infrastructure/stevedesktop/worker.py:1825) runs live-proof A1 lines for prove_wreck_reads.py, prove_run_until.py, prove_build_batch_replace.py, prove_level_alloc.py and books 0 PASS, 1 FAIL, else UNMEASURED; minutes per row
- Who waits: an agent at a live game runs the other prove_*/scene_* scripts by hand and waits minutes (scene_repeats R1: 20 copies plus 3 single sessions)
- Who waits: an agent diagnosing a cold-load stall runs prove_load_stall_probe.py while the game's main thread is wedged; it waits 30 s plus each call's 60 s timeout
- Who waits: the door and ./publish run the selftests offline; seconds each
- Done means: report; findings only
- Token lens: not applicable; the program makes no model call
- Problem/polish line: A Problem here is a verdict a consumer acts on that is wrong in kind (a could-not-look booked FAIL, so a healthy mod takes a game_fail strike and is sent back to a builder) or a diagnostic that refuses in the one situation it exists for; a cost or crash an agent at the console sees and reruns is polish unless worker.run_proofs or another program books it.
- Polish/pedantic line: Polish could mislead the next editor of a proof or let a selftest pass a broken implementation nobody has named yet; formatting, one-letter names and import placement in these scripts are pedantic.

**Verdict: 2 Problems to act on, 0 declined Problems for a decision, 1 open question, 6 polish lines (none acted on alone), 0 pedantic.**

## Coverage

- Read: src/RimMandrake/bridgetools/prove_scene_repeats.py; src/RimMandrake/Utils/selftest_preflight_bridge.py; src/RimMandrake/Utils/modcheck/live_queue/selftest_bridge_bundle_proof.py; src/RimMandrake/bridgetools/prove_run_until.py; src/RimMandrake/Utils/selftest_rimbridge_client_rough_edges.py; src/RimMandrake/rimflow/selftest_bridge_lock_owner_holes.py; src/RimMandrake/bridgetools/prove_wreck_reads.py; src/RimMandrake/bridgetools/prove_sea_dive_floor.py; src/RimMandrake/bridgetools/prove_flowworks_pulse.py; src/RimMandrake/bridgetools/selftest_debug_action_menu.py; src/RimMandrake/bridgetools/selftest_scene_tick_wiring.py; src/RimMandrake/bridgetools/own_preset_check.py; src/RimMandrake/bridgetools/selftest_prove_gravship_fuel.py; src/RimMandrake/bridgetools/selftest_stage_stations.py; src/RimMandrake/bridgetools/prove_level_alloc.py; src/RimMandrake/bridgetools/prove_middenshell.py; src/RimMandrake/bridgetools/prove_build_batch_replace.py; src/RimMandrake/bridgetools/scene_flight_takeoff_and_flap.py; src/RimMandrake/bridgetools/prove_middenshell_home.py; src/RimMandrake/Utils/selftest_rimbridge_game_starts_both_exes.py; src/RimMandrake/bridgetools/scene_smoke_run.py; src/RimMandrake/bridgetools/prove_load_stall_probe.py; src/RimMandrake/Utils/bridge_hours.py; src/RimMandrake/bridgetools/selftest_prove_startup_types.py; callees, in part: Utils/rimbridge_client.py (connect, resolve_endpoint, call, _call_one mutation gate 1515-1600, reconcile_read, READ_ONLY_TOOLS), bridgetools/prove_scene_tick_wiring.py connect/call/row, infrastructure/stevedesktop/worker.py proof_verdict and run_proofs, skills/live-debugging-proof-harness/references/lightspeed-authoring.md 0/1/2 contract
- Ran: 9 offline selftests, each exit 0: selftest_bridge_hours, selftest_stage_stations (8), prove_run_until --selfcheck (17/17), prove_scene_repeats --selfcheck (22/22), selftest_prove_load_stall_probe, own_preset_check --self-test, selftest_debug_action_menu, selftest_prove_gravship_fuel (25/25), selftest_bridge_bundle_proof; worker.proof_verdict extracted by ast and run: (1, 'UNMEASURED: no bridge token') -> FAIL; (2, x) -> UNMEASURED; (1, traceback) -> UNMEASURED; python3 -c 'raise SystemExit("text")' -> exit 1; prove_scene_repeats.judge_r1 on 15 APPARATUS FAULT + 5 SUCCESS -> 'only 5 of 20 orders were given: the stage is wrong', which main() words FAIL; RimBridge.looks_read_only('jawa/load_stall_probe') -> False (classed mutating); git show origin/main for every cited line; only selftest_prove_gravship_fuel.py and scene_flight_takeoff_and_flap.py differ from origin/main, neither at a cited line
- COULD NOT LOOK: whether rimbridge/list_operations (the journal read reconcile_read makes before a mutation when a marker is outstanding) marshals to the main thread; it is RimBridgeServer's tool, its source is not in this repo; read RimBridgeServer's source or call it during a stall; live behaviour of every prove_* and scene_* script; done=report forbids launching the game; a live run of each on a test game; selftest_preflight_bridge, selftest_rimbridge_client_rough_edges, selftest_bridge_lock_owner_holes, selftest_scene_tick_wiring and selftest_rimbridge_game_starts_both_exes were read, not run (they patch shared modules, need dotnet or Windows python, or spawn processes); run each under its owning door

## Problems

### no-token-exit-books-fail

- Reason and action: false-report, **return**
- Where: `src/RimMandrake/bridgetools/prove_wreck_reads.py`:32-37 (`connect`)
- Sites: 3 (listed: `src/RimMandrake/bridgetools/prove_scene_tick_wiring.py`:172-178 (`connect (used by prove_run_until.py:230)`); `src/RimMandrake/bridgetools/prove_sea_dive_floor.py`:87 (`module top`))
- Promise: "prove_wreck_reads.py:11 'Exit 0 = every row PASS, 1 = a FAIL, 2 = UNMEASURED (no bridge, or a row that could not look)'; prove_run_until.py:14 'Exit 0 = every row PASS, 1 = a FAIL, 2 = UNMEASURED.'; prove_sea_dive_floor.py:179 '2 = no FAIL but something UNMEASURED'; skills/live-debugging-proof-harness/references/lightspeed-authoring.md:14 'Exit 0 = PASS, 1 = FAIL, 2 = UNMEASURED.'"
- Concrete case: resolve_endpoint returns token '' (DEFAULT_TOKEN, rimbridge_client.py:115) when Player.log carries no token line; SystemExit with a string exits 1 (measured); worker.proof_verdict(1, 'UNMEASURED: no bridge token') returns FAIL (measured), so live-proof A1 of RIMMANDRAKE_SCRIPT_WRECKED_MACHINES_SCENES_EVERY_REPAIR_A_FOIL and of RIMMANDRAKE_WIDEN_SLICE_INTO_RUN_UNTIL_AND_ACT_BATCH books FAIL on a run that never reached the game.
- Evidence: runtime-measurement, ran SystemExit('text') -> rc 1; ran worker.proof_verdict extracted from infrastructure/stevedesktop/worker.py:701-718 on that exit and text -> ('FAIL', None); live-proof lines read in infrastructure/state/live_proofs/*.txt
- Why this class and action: the no-token input is unmeasured in frequency, but it is ordinary whenever the log has no token yet; the sea-dive site has no live-proof line, so its consumer is the agent at the console
- Smallest fix: print the UNMEASURED line, then sys.exit(2), at each of the three sites
- Cost of the change: touches several-files; revert-commit; regression risk: no selftest covers connect(); a fake resolve_endpoint returning '' and an exit-code assert would go red before the fix

```
    if not token:
        raise SystemExit("UNMEASURED: no bridge token")
...
        sys.exit("UNMEASURED: could not set %s=%s: %s" % (_f, _v, json.dumps(_r)[:300]))
```

### no-verdict-judged-as-fail

- Reason and action: promise-not-kept, **fix**
- Where: `src/RimMandrake/bridgetools/prove_scene_repeats.py`:130-131 (`judge_r1`)
- Sites: 3 (listed: `src/RimMandrake/bridgetools/prove_scene_repeats.py`:142-143 (`judge_r2`); `src/RimMandrake/bridgetools/prove_scene_repeats.py`:569 (`main`))
- Promise: "prove_scene_repeats.py:27 'Exit 0 every row PASS, 1 a row FAIL, 2 no verdict (no game, no stage, no jawa/order, a row that could not look)'; its own selfcheck comment at line 214 'the plant not taken: no verdict for the row'"
- Concrete case: R1 with 15 of 20 orders refused (APPARATUS FAULT, a stage whose rescuer cannot path) and 5 SUCCESS: judge_r1 returns 'only 5 of 20 orders were given: the stage is wrong', main words it FAIL and exits 1, though the docstring makes a wrong stage exit 2. R2 with the planted order refused reads FAIL the same way.
- Evidence: runtime-measurement, imported prove_scene_repeats and ran judge_r1 on that input, then main's word expression: 'FAIL'
- Why this class and action: no live-proof line names this script today (only design/specs/2026-11-23-bridge-v2/boundary.md), so the consumer is the agent reading the exit and the stamp-again reading it records under LIVE READINGS
- Smallest fix: prefix both returns with 'COULD NOT LOOK: ' and add the two cases to selfcheck as startswith('COULD NOT LOOK') asserts
- Cost of the change: touches file; revert-commit; regression risk: selfcheck lines 200-214 cover the judges; the two new asserts go red before the fix

```
    if len(given) < COPIES // 2:
        return "only %d of %d orders were given: the stage is wrong" % (len(given), COPIES)
...
    if plant is not None and plant.get("success") is not True:
        return "the planted order was not taken: %s" % short(plant)
...
        word = "PASS" if bad is None else ("UNRUN" if bad == "UNRUN" else ("COULD NOT LOOK" if str(bad).startswith("COULD NOT LOOK") else "FAIL"))
```


## Open questions (a measurement comes before any fix)

- **stall-probe-gated-as-mutation** (promise-not-kept, unverified) at `src/RimMandrake/bridgetools/prove_load_stall_probe.py`:39-56 (`main`): The stall probe goes through the mutation gate, so a held driver lock or a stale marker can refuse it in the very stall it is meant to read. Needed: run prove_load_stall_probe.py against a fake bridge with a held driver lock file (RIMFLOW_DRIVER_LOCK) and with one planted in-flight marker, and read whether jawa/load_stall_probe is sent; read RimBridgeServer's rimbridge/list_operations for a main-thread hop
  Sites: 2 (listed: `src/RimMandrake/Utils/rimbridge_client.py`:854-856 (`READ_ONLY_TOOLS`))

## Polish (reported once, not acted on alone)

- **pulse-site-defect-exits-fail** at `src/RimMandrake/bridgetools/prove_flowworks_pulse.py`:61,85: Engine unreachable and no dry strip exit 1 (string sys.exit) though line 57 uses 2 for UNMEASURED; no live-proof line runs it, so nobody books it yet.
- **refill-restore-defaults-true** at `src/RimMandrake/bridgetools/prove_flowworks_pulse.py`:113-118: A failed get of refillEnabled restores 'True' rather than skipping the restore; P2 'refill restored' then compares None to the read; no failed get has been seen.
- **lease-check-asserts-only-not-pass** at `src/RimMandrake/Utils/selftest_preflight_bridge.py`:476-483 (`t_reviewed_preflight_lease`): The lease check asserts only status != PASS, so a crash read as UNMEASURED or a wrong FAIL both stay green; no broken implementation named yet.
- **middenshell-proof-superseded** at `src/RimMandrake/bridgetools/prove_middenshell.py`: git grep finds no caller or live-proof line, only a 2026-10-26 transcript; prove_middenshell_home.py says side maps get culled. Owner decision owed before calling it dead.
- **middenshell-cwd-relative-path** at `src/RimMandrake/bridgetools/prove_middenshell.py`:15: sys.path takes the Windows-relative 'src\RimMandrake\Utils', so the script imports only from the repo root under python.exe; the docstring says so.
- **eval-of-child-output** at `src/RimMandrake/Utils/selftest_rimbridge_game_starts_both_exes.py`:79: eval() parses the probe's printed list; ast.literal_eval does the same without running text; the input is the test's own child.

## origin/main check (instruction 2)

Every cited line was read again on origin/main with `git show origin/main:<path>`. All three Problems still hold there. Only two unit files differ from origin/main, `selftest_prove_gravship_fuel.py` (a `jawa/quiet_site` fake reply was added) and `scene_flight_takeoff_and_flap.py` ("five acts" became "six acts"), and neither change touches a finding.

## Where each promise is written (instruction 3)

- `no-token-exit-books-fail`: the docstrings at `prove_wreck_reads.py:11`, `prove_run_until.py:14` and `prove_sea_dive_floor.py:179`, and `skills/live-debugging-proof-harness/references/lightspeed-authoring.md:14` (the 0/1/2 contract). The consumer is `infrastructure/stevedesktop/worker.py:701-718` (`proof_verdict`).
- `no-verdict-judged-as-fail`: `prove_scene_repeats.py:27`, and its own selfcheck comment at line 214.
- `stall-probe-gated-as-mutation`: `prove_load_stall_probe.py:3-8` and `skills/rimworld-load-round/references/traps.md:38`.

## Summary

Problems 3 (2 verified, 1 unverified to measure), polish 6, pedantic 0, next version 0, rejected 0.
Top Problem: `no-token-exit-books-fail`. Three proofs exit with `SystemExit("UNMEASURED: ...")`, and Python turns that into exit 1. SteveDesktop's `worker.proof_verdict` books exit 1 as FAIL, so two live-proof items can take a FAIL against a healthy mod.
Token lens: not applicable; no file in the unit calls a model.

Skill friction: the card's action table forces `return` for a fix that spans three files, even though each site is the same one-line exit change. Lint accepted a field the schema does not define (`origin_main`) without a word, so a misspelt field would also pass unnoticed.
