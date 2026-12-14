# Code review: RimMandrake Bridge unit py05: 24 Python files (Utils/preflight_bridge.py, bridgetools/tap_certificate.py, 15 prove_/shoot_/time_/census scripts, 7 selftests), listed in /Users/mandrake/ClaudeWork/scratch/bridge-scan/units/py05.txt

- Level and mode: standard, repo
- Reviewer and date: claude-opus-5.5 (bridge-scan unit agent py05), 2026-12-12
- Who waits: preflight_bridge.py: an agent before a cold load (offline, seconds; O13 about 60 s, O14 up to 25 min with --deep) and in the first live minutes; LAST_REPORT is read by experiment_manifest complete
- Who waits: tap_certificate.arm_check: a scene arm, reads only (jawa/running_mods, jawa/harmony_patches)
- Who waits: selftests: run_selftests.py, one 6000 s hang guard per test (run_selftests.py:83 on origin/main), skipped when unchanged
- Who waits: prove_*/shoot_*/time_formation/terrain_census: an agent driving one live game under its driver lock; bridge calls run on the game's main thread through the companion, minutes per run, occasional and manual
- Done means: report; findings only
- Token lens: not applicable; the program makes no model call
- Problem/polish line: A Problem is a verdict, exit code or record that an agent or testq gate acts on and that comes out wrong in ordinary operation on the games in use now (ArchBig, Steve1, Steve2 on 1.7; ArchSmall on 1.6), or a proof that cannot run at all on them; a wrong row the overall verdict still catches, a crash on an input nothing produces, or a cost with no recurring caller is polish. A recorded run where the wrong reading was acted on moves polish up; a page line or test that pins the behaviour as deliberate moves a Problem down.
- Polish/pedantic line: Polish has a plausible effect on a later run, on a reader of a verdict, or on the next editor (a false docstring, a misleading row, a crash with a traceback instead of a verdict); a choice with no effect on any run or reader (a shared temp path, a sys.path insert per call, a fixed log name) is pedantic.

**Verdict: 2 Problems to act on, 0 declined Problems for a decision, 0 open questions, 9 polish lines (none acted on alone), 5 pedantic.**

## Coverage

- Read: all 24 unit files whole, at the checkout's HEAD a61911e73b (2026-12-07); origin/main 54c6dde062 (2026-12-12): 21 of the 24 files are byte-identical; the diffs of preflight_bridge.py, prove_gravship.py and selftest_tool_metadata.py were read, and every cited line was re-read with git show origin/main:<path>; promise sources: design/specs/2026-11-23-bridge-v2/boundary.md section TAP CERTIFICATE (origin/main lines 320-381) and the docstrings of each file; no boundary page names preflight_bridge.py, the fish, forge or contagion proofs (searched design/specs/*/boundary.md); skill and docs relied on: skills/rimbridge-companion/SKILL.md:238-262 (section 5, the prove_ opening at the main menu); skills/rimbridge/references/traps/lifecycle.md:123-124 (start_debug_game_ready from a loaded game times out, then map_ready reads the old game); infrastructure/state/lessons/20261204T001155Z-BENCH-rimworld-1-7-exe-log-modsconfig.md (1.7 moves Player.log into Logs and removes the root one); design/specs/2026-12-03-rimworld-1-7-move/strategy.md:95-150; callees traced: game_paths.py (PLAYER_LOG, _log_folder), game_lock.py (query, mine), JawaBenchInit.cs:116, JawaBenchTpsSampler.cs:117-182, JawaBenchWorld.cs:80-100, JawaBenchGates.cs:58-70 and 156-178, JawaBenchTerrainTools.cs world_neighbors writer, rimbridge_client.py in-flight markers, run_selftests.py:76-88 and 143
- Ran: python3 src/RimMandrake/bridgetools/selftest_prove_fish_bestiary_shore.py from the agent scratch folder: RESULT PASS, exit 0; exit_code() and passed() extracted from origin/main prove_fish_bestiary_live.py, on three result shapes (shore verdict UNMEASURED, a void tile, a sea with no shore tile); tap_certificate.arm_check on a fake read where QuestManager.Add carries only a jawabench.gates prefix: ARMED CERTIFIED
- COULD NOT LOOK: every live behaviour of the 15 live scripts; no game was started (done=report, read-only brief); needed: a run on a 1.7 game; the C# harness selftests (selftest_calm_profile, selftest_scene_force, selftest_draw_order) and their wall time; they need dotnet.exe through winbuild on Windows; needed: run_selftests.py --slowest on Archmagi; whether RimWorld 1.7 also logs the words 'Resetting mods config' on a version reset; no 1.7 Player.log in this checkout was read; needed: grep a 1.7 reset log; whether the companion's campaign policy refuses jawa/world_tile_set on a loaded save; JawaBenchCompanionSafety family lists not read; needed: read S.FamilyReasons

## Problems

### unmeasured-shore-reading-exits-as-fail

- Reason and action: promise-not-kept, **fix**
- Where: `src/RimMandrake/bridgetools/prove_fish_bestiary_live.py`:321-324, 358-362, 369-387 (`try_shore, main, exit_code, passed`)
- Promise: "module docstring, lines 26-28: "Exit 0 every label PASS, 1 a label measured FAIL, 2 a label could not be measured""
- Concrete case: a shore row whose jawa/fishing read answers hasFish false (the game's fish-size roll; hasFish false bodies are recorded in design/concepts/FlowWorks/version/previous/0.1.0/in_game/visit_10 and visit_11 evidence) or hasBody false: try_shore prints 'VERDICT: UNMEASURED', returns water True, main stops trying further shore tiles, the summary prints FAIL and the script exits 1, which the docstring defines as a measured FAIL of the sea's catch
- Evidence: runtime-measurement, ran exit_code() and passed() taken from origin/main on {'Twilight': {'water': True, 'verdict': 'UNMEASURED', 'body': {'hasBody': False}}}: exit 1 and summary FAIL; the file is identical at HEAD and origin/main; selftest_prove_fish_bestiary_shore.py PASSes and its exit table (origin/main lines 64-68) has no such row
- Why this class and action: RimMandrake reason 1 (promise not kept in ordinary operation) and reason 2 (no exit row would go red); hasFish false is the world answering, not a failure; the void-tile None->1 mapping is pinned by the selftest and is not part of this finding
- Smallest fix: in passed()/exit_code() treat r.get('verdict') == 'UNMEASURED' as a non-reading (or have try_shore return {'unmeasured': ...} for it, so main also tries the next tile); add the row ({'A': {'water': True, 'verdict': 'UNMEASURED'}}, 2) to selftest_prove_fish_bestiary_shore.py and see it red first
- Cost of the change: touches file; revert-commit; regression risk: low: selftest_prove_fish_bestiary_shore.py holds the exit table and can fail; the new row is the red test

```
verdict = "PASS" if hit else ("UNMEASURED" if not body.get("hasBody") or not body.get("hasFish") else "FAIL")
...
return {"tile": tile, "water": True, "verdict": verdict, "catches": hit, "body": body}
...
if any(not passed(r) and not (r and "unmeasured" in r) for r in res.values()):
    return 1
...
if "verdict" in r:
    return r["verdict"] == "PASS"
```

### proofs-read-the-retired-player-log

- Reason and action: promise-not-kept, **return**
- Where: `src/RimMandrake/bridgetools/prove_forge_cycle_ticks.py; src/RimMandrake/bridgetools/prove_contagion_burn.py`:8 (`LOG`)
- Promise: "prove_forge_cycle_ticks.py lines 1-2 and 24-25: "sample ... Forge-related log lines"; "an empty forgeLog is only clean if the log could be seen" (the same words in prove_contagion_burn.py lines 18-19, for "new log errors")"
- Concrete case: python.exe prove_forge_cycle_ticks.py out.json on ArchBig (1.7.5028): os.path.getsize(LOG) at line 46 raises FileNotFoundError before any sample (prove_contagion_burn.py line 29, before the Burn starts); where a stale 1.6 root Player.log remains, since is its size, the final read finds nothing new, the shrink test passes and jawa/health reads the live log as emitting, so forgeLog and errors come out empty with logBlind None: a clean cycle that read no log. Under RM_GAME_INSTANCE=b both read game a's log.
- Evidence: source-trace, read prove_forge_cycle_ticks.py lines 8, 23-30, 46, 64-72 and prove_contagion_burn.py lines 8, 17-24, 29, 61-69 on origin/main (identical to HEAD); game_paths.py:183-221 resolves the 1.7 Logs folder and the named game; the measured lesson 20261204T001155Z says 1.7 removes the root Player.log. Not run live.
- Why this class and action: one cause at two sites, so return rather than fix; the strategy page's list of root-Player.log readers (strategy.md:136-142) does not name these two, so nothing tracks them
- Smallest fix: LOG = game_paths.PLAYER_LOG in both files (game_paths.py follows RM_GAME_INSTANCE and the 1.7 Logs folder; it sits in the src/RimMandrake/Utils folder these scripts already put on sys.path)
- Cost of the change: touches several-files; revert-commit; regression risk: no offline test covers either script; the fix is a one-line import in each and would be checked by one live run

```
LOG = os.path.expandvars(r"%USERPROFILE%\AppData\LocalLow\Ludeon Studios\RimWorld by Ludeon Studios\Player.log")
...
since = os.path.getsize(LOG)
```


## Polish (reported once, not acted on alone)

- **live-reset-markers-miss-version-reset** at `src/RimMandrake/Utils/preflight_bridge.py`:75, 588-594 (`c_live_reset`): risk: L02 looks only for 'Resetting mods config'; 1.7's version reset logs '... while we are running 1.7 ... Resetting.' (modset_builder.py:1683), so L02 may read PASS; L04 still fails the verdict. (classed: the overall verdict stays NO-GO through L04, and whether 1.7 also logs the old words is unchecked)
- **dependency-fingerprint-names-the-1-6-managed-folder** at `src/RimMandrake/Utils/preflight_bridge.py`:435 (`dependency_fingerprint`): O10 reads Assembly-CSharp.dll from RimWorldWin64_Data, absent on 1.7, so O10 reads UNMEASURED there; optional, honest, and already listed in strategy.md:128.
- **docstring-claims-one-declared-write** at `src/RimMandrake/Utils/preflight_bridge.py`:22-24 (`module docstring`): The CONTRACT says ONE declared write, but every run writes LAST_REPORT (line 879), O14 makes a temp dir in SCRATCH, and --accept-deps writes the repo baseline (line 452).
- **arm-check-counts-any-owner-of-ours-per-method** at `src/RimMandrake/bridgetools/tap_certificate.py`:249 (`arm_check`): not handled: a jawabench.gates prefix on QuestManager.Add or TryStartMentalState counts as the world tap's hook, so quest.added arms CERTIFIED with jawabench.world off (ran it); the page's every-owner rule allows this. (classed: the page (boundary.md every-owner-of-our-companion-is-ours) says any owner of ours counts at arm; the world-off, gates-on state needs a failed or unpatched world hook)
- **selftest-timeout-tags-below-the-default** at `src/RimMandrake/bridgetools/selftest_calm_profile.py; src/RimMandrake/bridgetools/selftest_scene_force.py`:2: Tags 3600 and 1800 sit below run_selftests' 6000 s default, which a tag only raises, so neither has effect; the calm tag counts seventeen builds where the code runs 20 (1 clean + 19 plants).
- **cache-audit-repaints-a-loaded-save** at `src/RimMandrake/bridgetools/prove_world_cache_audit.py`:41-47, 101: not handled: run with a save loaded, start_debug_game_ready times out (traps/lifecycle.md:123-124), map_ready reads the old game, and hilliness of tiles 100-104 is repainted on that save until reload. (classed: closed item kept as a procedure, run rarely; whether the companion's campaign policy refuses world_tile_set is unchecked)
- **deepfire-missing-delta-crashes-the-report** at `src/RimMandrake/bridgetools/prove_deepfire_god_deltas.py`:167-170 (`expect_deltas`): not handled: a god row with no 'b' or 'd' raises TypeError in the arithmetic or the %+.2f format, so the run ends in a traceback instead of FAIL or UNMEASURED; the script is marked NOT YET RUN.
- **time-formation-exit-ignores-its-verify** at `src/RimMandrake/bridgetools/time_formation.py`:164-168, 250-288: The verify and restore read-backs only print; the script exits 0 whatever they find, and has_batch_tool reads a failed list_tools as 'NOT registered'. A manual timing tool, no gate reads its exit.
- **gravship-calm-failure-reads-as-fail** at `src/RimMandrake/bridgetools/prove_gravship.py`:91-96 (origin/main) (`calm_site`): A quiet_site calm that fails is need(), exit 1 FAIL, while a harness that could not prepare the map elsewhere in this script exits 2 UNMEASURED; the site, not the gravship, failed. Origin/main only.

## Pedantic (5, never acted on)

- read-identity-inserts-sys-path-per-call; nulltex-selftest-shares-tmp-output; harness-logs-use-fixed-names; time-formation-computes-rects-twice; shoot-planet-window-count-default

## Rejected claims

- **order-pawn-wait-outlives-the-bridge-cap** at `src/RimMandrake/bridgetools/prove_gravship.py`:286-293 (HEAD): holds only on the stale checkout: origin/main lines 298-318 order in 2000-tick steps with timeoutSeconds 55, three steps at most
- **void-tile-exits-as-fail** at `src/RimMandrake/bridgetools/prove_fish_bestiary_live.py`:369-375 (`exit_code`): on record as deliberate: selftest_prove_fish_bestiary_shore.py pins ({'A': None}, 1) on origin/main line 66

## Addendum (written by hand, not rendered)

### Origin/main check for each Problem

- **unmeasured-shore-reading-exits-as-fail**: still holds on origin/main 54c6dde062. `prove_fish_bestiary_live.py` is byte-identical at HEAD and origin/main; the cited lines are 321-324, 358-362 and 369-387 in both.
- **proofs-read-the-retired-player-log**: still holds on origin/main. `prove_forge_cycle_ticks.py` and `prove_contagion_burn.py` are byte-identical; line 8 of each still names `%USERPROFILE%\...\Player.log`. The list of root-Player.log readers in `design/specs/2026-12-03-rimworld-1-7-move/strategy.md:136-142` does not name either file.
- **Rejected** `order-pawn-wait-outlives-the-bridge-cap`: holds only at HEAD. Origin/main fixed it (`prove_gravship.py` lines 298-318).

### RimMandrake six-field objects (per `src/RimMandrake/rimflow/roles/code_review.md`, which wins where it conflicts)

```json
{"id":"unmeasured-shore-reading-exits-as-fail","class":"problem","reason":"promise-not-kept","page_entry":"no boundary page; module docstring lines 26-28: \"Exit 0 every label PASS, 1 a label measured FAIL, 2 a label could not be measured\"","why":"A shore body that reads hasFish false or hasBody false is printed VERDICT UNMEASURED but exits 1 (summary FAIL): passed() checks verdict == PASS and exit_code() exempts only an 'unmeasured' key. Ran exit_code on that shape: 1. Smallest fix: count verdict UNMEASURED as a non-reading and add that row to the exit table of selftest_prove_fish_bestiary_shore.py.","fix":null}
{"id":"proofs-read-the-retired-player-log","class":"problem","reason":"promise-not-kept","page_entry":"no boundary page; prove_forge_cycle_ticks.py lines 24-25 / prove_contagion_burn.py lines 18-19: \"an empty forgeLog [log/errors read] is only clean if the log could be seen\"","why":"Line 8 of both scripts hard-codes game a's 1.6 root Player.log, which 1.7 removes (lesson 20261204T001155Z). On ArchBig, Steve1 or Steve2, getsize raises before the first sample, and a stale root copy would give an empty log with logBlind None. Smallest fix: LOG = game_paths.PLAYER_LOG in both files.","fix":null}
```

Under the RimMandrake method, polish lines go on `polish.md` beside the page. None of these files has a page, so the polish stays in this report. Done = report: nothing was fixed or flagged, `fresh_reader.py` was not started, and no refusal record was written.

### Notes on classing

- For two of the polish lines, the skill alone would keep an `unverified` Problem: `live-reset-markers-miss-version-reset` and `cache-audit-repaints-a-loaded-save`. RimMandrake returns an unproved concern as polish (`references/project-appendices.md`, RimMandrake section), so both are polish here, and each names the evidence it still needs.
- `arm-check-counts-any-owner-of-ours-per-method`: the page promise `every-owner-of-our-companion-is-ours` (boundary.md, origin/main line 377) makes this accepted behaviour. A change would be a page change and belongs to the page's owner. If the page owner wants it, one line for next_version: "a tap counts as hooked only when its own Harmony owner is on each method".

## Summary

1. Counts: 2 Problems (both verified, neither run live: one `fix`, one `return`), 0 open questions, 9 polish, 5 pedantic, 2 rejected. All 24 files were read whole. The live scripts and the C# harness selftests were not run (COULD NOT LOOK).
2. Top Problem: `unmeasured-shore-reading-exits-as-fail`. `prove_fish_bestiary_live.py` exits 1, a measured FAIL, on a shore reading that the script itself prints as UNMEASURED. It still holds on origin/main.
3. Token lens: not applicable. No file in the unit calls a model.

## Skill friction

- The skill's findings schema has no top-level `pedantic` or `rejected` lists. My first draft had them, and lint still passed, so lint did not refuse the unknown keys. Lint only counted them once they sat in `findings` with class `pedantic` or status `rejected`. Lint may ignore unknown top-level keys silently; this is unverified.
- The rendered report has no place for the brief's two extra asks: the origin/main check for each Problem, and the RimMandrake six-field object. Both are in this addendum, written by hand.
- Several scripts here have no boundary page. The RimMandrake method says "the page is the whole bar" and does not say what the bar is when there is no page. I used the docstrings as the promise source, which the skill allows (`significance-and-calibration.md`, rulings: a docstring names its own reader). A RimMandrake reader could argue that a script with no page has no promise to break.
