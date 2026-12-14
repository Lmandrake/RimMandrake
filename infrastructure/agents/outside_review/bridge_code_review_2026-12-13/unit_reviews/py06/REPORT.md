# Code review: RimMandrake Bridge unit py06: 25 files listed in /Users/mandrake/ClaudeWork/scratch/bridge-scan/units/py06.txt (live proofs, offline selftests, launch_ready, bridge_holder, rimbridge_lineup, tooltip_detect)

- Level and mode: standard, repo
- Reviewer and date: Claude Opus 5.5 subagent (bridge-scan unit py06), 2026-12-12
- Who waits: SteveDesktop testq worker (infrastructure/stevedesktop/worker.py proof_verdict): runs a live-proof line and reads its exit code as 0 PASS, 1 FAIL, else UNMEASURED; budget per clause max(60 s, job timeout / clauses)
- Who waits: run_selftests.py nightly and pre-commit sweep: runs every selftest_*.py, classifies by exit code plus the phrase 'UNMEASURED, not a pass or a fail'
- Who waits: an agent driving a live game by hand (python.exe prove_*.py); waits minutes per proof; the game thread waits on every bridge call
- Who waits: launch_and_wait.sh / launch_ready.py: an agent waits up to the load_policy deadline (minutes) for one verdict line
- Done means: report; findings only
- Token lens: not applicable; the program makes no model call
- Problem/polish line: A Problem here is a verdict (exit code or verdict line) that comes out wrong in a case the file's own docstring names, where an automated consumer (the testq worker, run_selftests, a ledger verify) or the documented exit contract acts on it; a manual-only diagnostic that fails loudly, or a rare failure the promise does not name, is polish by RimMandrake's rule (code_review.md, 'A rare failure is not a Problem'); a cost becomes a Problem only on a recurring path with a count, and nothing in this unit runs on a timer except through testq.
- Polish/pedantic line: Polish has a plausible effect on a later run or a reader of the output (a misleading SITE instruction, a could-not-look that reads as FAIL, a crash in place of a verdict); a choice with no effect on any run or reader (an unclosed handle CPython closes at once, a duplicate import, a leaked second connection in a one-shot proof) is pedantic.

**Verdict: 1 Problem to act on, 0 declined Problems for a decision, 0 open questions, 10 polish lines (none acted on alone), 4 pedantic.**

## Coverage

- Read: all 25 files of the unit, whole, in this checkout (HEAD a61911e73b): prove_tap_certificate.py, selftest_run_until.py, launch_ready.py, prove_three_tools.py, nulltex_probe.py, prove_run_life_cycle.py, prove_deepfire_status_thoughts.py, selftest_deviation_record.py, prove_stage_ops.py, selftest_tool_metadata_stale.py, prove_level_nodrain.py, selftest_patch_switch.py, prove_biome_timelapse.py, prove_levelling_life.py, prove_bridge_stall_dump.py, Utils/rimbridge_lineup.py, selftest_prove_level_alloc.py, tooltip_detect.py, prove_trade_price_probe.py, selftest_designate_harvest_wood.py, Utils/selftest_bridge_lock_crossing.py, Utils/bridge_holder.py, selftest_prove_load_stall_probe.py, spawn_test_colonists.py, launch_and_wait.sh; byte comparison of every unit file against origin/main (54c6dde062): 23 identical; selftest_run_until.py and selftest_tool_metadata_stale.py differ, and their origin/main diffs were read whole; callers and consumers on origin/main: infrastructure/stevedesktop/worker.py proof_verdict (lines 705-728) and its proofs loop (1836-1870); src/RimMandrake/Utils/run_selftests.py classify (609-648) and its header contract; prove_scene_tick_wiring.connect (172-178); rimbridge_client.resolve_endpoint (1148-1162); game_instance.stop (659-720); promise sources: each file's docstring; infrastructure/state/live_proofs/RIMMANDRAKE_BUILD_BRIDGE_RECEIPT_CALM_AND_TAP_EITHER_WAY.txt and PERF_SCENE_REMEASURE_BASINS_OFF_EDGE.txt; skills/rimbridge-companion/SKILL.md lines 65-99 (launch_and_wait exit codes); boundary pages grepped for exit promises (loaded-receipt, calm-map, first-exception-tap, bridge-v2, bridge-v2-life-cycle); project rules: src/RimMandrake/rimflow/roles/code_review.md (this checkout) and CODE_REVIEW_STANDARD.md at origin/main; polish record design/specs/2026-11-23-bridge-v2/polish.md; lesson infrastructure/state/lessons/20261127T150203Z-BENCH-bare-raise-systemexit-unmeasured-exits-1.md
- Ran: python3 -c 'raise SystemExit("UNMEASURED: x")'; echo rc -> rc=1 (a string SystemExit exits 1); origin/main worker.proof_verdict, extracted to agent storage and run with python3 -I: proof_verdict(1, 'UNMEASURED: no bridge token') -> ('FAIL', None); proof_verdict(1, <traceback ending RimBridgeError>) -> ('UNMEASURED', ...)
- COULD NOT LOOK: every live proof's behaviour against a game; done = report forbids launching the game; needed: one run of each proof on a TEST-profile game; the selftests' verdicts; not run (several need dotnet.exe under WSL, which this Mac lacks); needed: run_selftests.py on Archmagi; game-thread cost of prove_biome_timelapse's whole-map terrain census every 20 s; no timing exists; needed: jawa/health tick timing during one timelapse; whether the testq worker ever runs prove_three_tools against a game whose Player.log holds no token line after its tier-exact load check passed; needed: a search of testq job results for 'no bridge token'

## Problems

### unmeasured-exit-reads-as-fail

- Reason and action: promise-not-kept, **return**
- Where: `src/RimMandrake/bridgetools/prove_three_tools.py`:37-40 (`connect`)
- Promise: "prove_three_tools.py docstring: "Exit 0 = every row PASS, 1 = a FAIL, 2 = UNMEASURED (no bridge, or a row that could not look)."; prove_tap_certificate.py docstring: "Exit: 0 every row holds, 1 a row failed, 2 unmeasured (no game, no session, a refusal before any fixture ran)."; prove_run_life_cycle.py: "Exit 0 = every row PASS, 1 = a FAIL, 2 = UNMEASURED."; prove_deepfire_status_thoughts.py: "2 = could not run.""
- Concrete case: Input: no bridge token, the failure each docstring names as exit 2 (resolve_endpoint returns DEFAULT_TOKEN "" when Player.log has no token line: a game still loading, or a log launch_ready archived with no game after it). prove_three_tools.connect raises SystemExit(str), so the process exits 1. Its live-proof line (live_proofs/RIMMANDRAKE_BUILD_BRIDGE_RECEIPT_CALM_AND_TAP_EITHER_WAY.txt A1) is run by the testq worker, whose proof_verdict(1, 'UNMEASURED: no bridge token') returns FAIL: the row is recorded as a mod FAIL instead of UNMEASURED. The same exit 1 comes from prove_tap_certificate --host with a game that is not up, from prove_run_life_cycle through W.connect, and from prove_deepfire's three could-not-run exits, each breaking its stated 2.
- Evidence: runtime-measurement, read each site and its docstring in this checkout and at origin/main (files identical there); ran python3 raise SystemExit(str) -> rc 1; ran origin/main worker.proof_verdict(1, 'UNMEASURED: no bridge token') -> FAIL
- Why this class and action: Classed a Problem, not a rare failure: each docstring names 'no bridge'/'no game' as its own exit-2 subject, which RimMandrake's method counts as ordinary operation (code_review.md, 'Ordinary operation also holds the one failure that a promise names as its own subject'). The worker path is narrower than a manual run, because the worker's tier-exact load check runs first (see COULD NOT LOOK). Returned, not fixed: the cause spans four files, one outside the unit (prove_scene_tick_wiring.py). Still holds at origin/main: all four unit files are byte-identical there, and prove_scene_tick_wiring.py:175-176 holds the same raise.
- Smallest fix: at each site print the UNMEASURED line and sys.exit(2) (or raise SystemExit(2) after printing); in prove_scene_tick_wiring.connect the same, which fixes prove_run_life_cycle and the default branch of prove_tap_certificate.connect
- Cost of the change: touches several-files; revert-commit; regression risk: no selftest covers these exits; each fix needs a small test that runs connect() with resolve_endpoint stubbed to return an empty token and checks exit 2, seen red first. The lesson 20261127T150203Z-BENCH-bare-raise-systemexit-unmeasured-exits-1.md already names this trap.

```
src/RimMandrake/bridgetools/prove_three_tools.py:37-40
def connect():
    host, port, token = rb.resolve_endpoint()
    if not token:
        raise SystemExit("UNMEASURED: no bridge token")
...
src/RimMandrake/bridgetools/prove_tap_certificate.py:339-340, 348-349
    if not letter:
        raise SystemExit("UNMEASURED: no game named %r" % game)
    if not token:
        raise SystemExit("UNMEASURED: no bridge token for %s: it is not up" % game)
...
src/RimMandrake/bridgetools/prove_scene_tick_wiring.py:175-176 (out of unit; reached by prove_run_life_cycle.py:173 W.connect() and prove_tap_certificate.py:333)
    if not token:
        raise SystemExit("UNMEASURED: no bridge token")
...
src/RimMandrake/bridgetools/prove_deepfire_status_thoughts.py:85, 99, 119
        raise SystemExit("debug tree will not enumerate: %s" % json.dumps(r)[:300])
        raise SystemExit("no Deepfire debug action matching %r (have: %s)" % (label_part, list(actions)))
        raise SystemExit("pair report returned nothing parseable")
```


## Polish (reported once, not acted on alone)

- **listener-unknown-reads-as-foreign** at `src/RimMandrake/bridgetools/launch_ready.py`:225-226 (`_run`): When the listener's pid cannot be read within the budget, launch_ready reports LISTENER_NOT_OURS (a foreign listener) for what is a could-not-look; exit 1 either way and the why text says 'could not identify'.
- **selftest-could-not-look-reads-fail** at `src/RimMandrake/bridgetools/selftest_deviation_record.py`:241-243 (`main`): With no .NET SDK both selftests print 'COULD NOT LOOK' and exit 1 without run_selftests' unmeasured phrase, so the sweep counts them FAIL rather than UNMEASURED (same in selftest_patch_switch.py 188-190); loud red, not a false clean.
- **nodrain-site-hint-names-wrong-save** at `src/RimMandrake/bridgetools/prove_level_nodrain.py`:61 (`judge`): The SITE message says 'load BENCH_r17_midrain, map1' while the docstring says the site is the staged fresh 325 scene and every r17 reading peaks at links=50; risk: a reader who follows it loads r17 and reads SITE again.
- **stage-ops-no-bridge-is-traceback** at `src/RimMandrake/bridgetools/prove_stage_ops.py`:105-107 (`main`): not handled: with no bridge the connect raises and the script dies with a traceback (exit 1) instead of its stated exit 2; manual-only, and the testq worker would read a traceback as UNMEASURED anyway.
- **trade-probe-no-exit-verdict** at `src/RimMandrake/bridgetools/prove_trade_price_probe.py`:34-108: After printing 'UNMEASURED' for a map that never got ready it carries on, a failed probe exits 1 labelled UNMEASURED, and a completed delta exits 0 with no PASS/FAIL; the reader must judge the printed ratios.
- **nulltex-bad-json-escapes-instrument-error** at `src/RimMandrake/bridgetools/nulltex_probe.py`:151-155 (`read_probe`): not handled: an unparseable probe reply escapes as a traceback (exit 1) instead of the INSTRUMENT ERROR exit 2 the docstring states for an instrument error.
- **timelapse-log-missing-crashes** at `src/RimMandrake/bridgetools/prove_biome_timelapse.py`:8-58: not handled: the Player.log path is the default game's LocalLow log, so a named game (RM_GAME_LOGDIR) or a moved log crashes the timelapse at line 58 or in its finally, with no verdict line.
- **timelapse-census-cost-unmeasured** at `src/RimMandrake/bridgetools/prove_biome_timelapse.py`:17-35 (`terrain`): Every 20 s sample re-reads the whole map's terrain (2 get_terrain_batch calls of up to 70,000 cells on a 325 map) plus list_pawns limit 5000 on the game thread; manual use only, cost unknown.
- **lineup-reply-not-dict-crashes** at `src/RimMandrake/Utils/rimbridge_lineup.py`:38-40 (`kinds`): not handled: a non-dict bridge reply makes kinds() or the placement loop raise AttributeError; the god-mode restore in finally still runs, so nothing is left changed.
- **spawn-colonists-no-map-keyerror** at `src/RimMandrake/bridgetools/spawn_test_colonists.py`:14-15: not handled: with no map jawa/map_info has no sizeX and the script dies with KeyError before any spawn; manual helper, loud.

## Pedantic (4, never acted on)

- timelapse-unclosed-dump-handle; duplicate-os-import; second-caller-connection-left-open; temp-build-under-dot-git

## RimMandrake mapping (code_review.md decides where it differs)

RimMandrake six-field object for the one Problem (static review, so `fix` is null):

```json
{"id": "unmeasured-exit-reads-as-fail", "class": "problem", "reason": "promise-not-kept",
 "page_entry": "prove_three_tools.py docstring: \"Exit 0 = every row PASS, 1 = a FAIL, 2 = UNMEASURED (no bridge, or a row that could not look).\" (and the same exit-2 promise in prove_tap_certificate.py, prove_run_life_cycle.py, prove_deepfire_status_thoughts.py)",
 "why": "With no bridge token, connect() raises SystemExit(\"UNMEASURED: ...\"), which exits 1 (measured), and the testq worker's proof_verdict(1, ...) records the live-proof row as FAIL instead of UNMEASURED (measured on origin/main worker.py:709-728); smallest fix: print the line and exit 2 at each site, including prove_scene_tick_wiring.connect.",
 "fix": null}
```

- **Still holds at origin/main (54c6dde062):** yes. prove_three_tools.py, prove_tap_certificate.py, prove_run_life_cycle.py and prove_deepfire_status_thoughts.py are byte-identical to this checkout there, and origin/main prove_scene_tick_wiring.py:175-176 has the same `raise SystemExit("UNMEASURED: no bridge token")`. The consumer is origin/main infrastructure/stevedesktop/worker.py:709-728 (`proof_verdict`: rc 1 with no traceback means FAIL).
- **Origin/main status of the polish lines:** every polish file is byte-identical at origin/main, so each line holds there. The two files that differ (selftest_run_until.py, selftest_tool_metadata_stale.py) produced no finding in either version.
- **Rare failures:** per RimMandrake, each `not handled:` polish line belongs on its page's DOES NOT SURVIVE, written by the page's owner. No fix is built.

## Docs relied on for promises

- Exit contracts: the module docstrings: prove_three_tools.py:14, prove_tap_certificate.py:41, prove_run_life_cycle.py:18, prove_deepfire_status_thoughts.py:29, prove_stage_ops.py:19, nulltex_probe.py:48, prove_level_nodrain.py:12 and :29.
- Live-proof line that puts prove_three_tools under the worker: infrastructure/state/live_proofs/RIMMANDRAKE_BUILD_BRIDGE_RECEIPT_CALM_AND_TAP_EITHER_WAY.txt:4 (origin/main).
- Worker exit reading: infrastructure/stevedesktop/worker.py:709-728 (origin/main), docstring "exit 0 PASS, 1 FAIL, else UNMEASURED".
- Selftest sweep reading: src/RimMandrake/Utils/run_selftests.py:143 (the UNMEASURED phrase) and :609-648 `classify` (origin/main).
- launch_and_wait exit meanings: skills/rimbridge-companion/SKILL.md:91-99 (origin/main). launch_ready.py keeps them.
- Ordinary versus rare: src/RimMandrake/rimflow/roles/code_review.md, section "A Problem", the paragraphs on "Ordinary operation" and "Rare".
- Prior record of the trap: infrastructure/state/lessons/20261127T150203Z-BENCH-bare-raise-systemexit-unmeasured-exits-1.md (origin/main).
- Polish record checked so that no line repeats: design/specs/2026-11-23-bridge-v2/polish.md (origin/main). None of the lines above appears there.

## Outcome ledger

Nothing is settled yet. When the Problem is settled, append its outcome to `/Users/mandrake/ClaudeWork/scratch/bridge-scan/out/py06/outcomes.jsonl` (the target has no review-records home in this scan).
