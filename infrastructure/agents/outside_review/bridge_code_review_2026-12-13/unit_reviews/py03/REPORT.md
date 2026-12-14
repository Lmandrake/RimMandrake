# Code review: Bridge unit py03: 23 Python proof and selftest files under src/RimMandrake/bridgetools and src/RimMandrake/Utils (list in /Users/mandrake/ClaudeWork/scratch/bridge-scan/units/py03.txt)

- Level and mode: standard, repo
- Reviewer and date: Claude Opus 5.5 subagent (bridge scan, unit py03), 2026-12-12
- Who waits: an agent running a live proof (prove_*.py) by hand or in a detached run, on a game it holds; it waits minutes and closes a ticket on the printed rows and exit code
- Who waits: the nightly run_selftests.py sweep (6000 s per test) and agents running one selftest_*.py before a commit; minutes
- Who waits: the live game itself only through the tools these scripts call; no script here adds main-thread work beyond the tool it proves
- Done means: report; findings only
- Token lens: not applicable; the program makes no model call
- Problem/polish line: A Problem is a proof row or selftest that cannot go red for the promise it names (a named broken implementation passes), a verdict a ticket close rests on that is wrong, or code proven dead by a complete search; a loud FAIL or crash a person reads and reruns, a missing guard no recorded run tripped, and (by RimMandrake's rule) every rare failure and every unproved concern are polish. A recorded run where the missing guard cost a map or closed an item wrongly would move a polish line to a Problem.
- Polish/pedantic line: Polish would mislead the next agent who runs or edits a proof (a stale count, an exit code that means something other than its docstring says, a guard that is absent, a timeout that crashes instead of reporting); pedantic has no effect on any run, verdict or reader (unclosed file handles in a test, unused imports, an import placed mid-file).

**Verdict: 3 Problems to act on, 0 declined Problems for a decision, 0 open questions, 11 polish lines (none acted on alone), 3 pedantic.**

## Coverage

- Read: all 23 files of the unit, whole (5037 lines); callees read to trace claims: JawaBenchHealthTools.cs (jawa/health reply shape), JawaBenchHealthCore.cs commit bc6032c051, JawaBenchSafetyCore.cs campaign lists, JawaBenchCanonicalSaves.cs, scene.py open(), winbuild.py dotnet_exe and _interop_tries, build.py plan_deploy and ARTIFACT_DIR, rimbench/core.py Session, prove_run_until.py tick, selftest_review_companion.py source/section, selftest_tool_metadata_stale.py, run_selftests.py timeouts; ledger rows for RIMMANDRAKE_DEPLOY_COMPANION_SAFETY_FIXES_FOUR_COMMITS_WAIT, RIMMANDRAKE_FIX_FRAMEHIST_JSON_SLOW_ARRAY, DEEPFIRE_PROXY_BLOCKS_STORAGE_1; skill pages skills/rimbridge/SKILL.md and infrastructure/state/CANONICAL_SAVE.md (canonical-save guard)
- Ran: prove_new_tools.py --selftest on this Mac: rc 1, 'SELFTEST FAILED -- 1 scenario(s) misbehaved', every scenario 'CANNOT MEASURE -- could not read C:\...\JawaBench.BridgeTools.dll'; prove_new_tools.selftest() with ALL_TOOLS replaced by the 461 [Tool] names declared in source: rc 0, and the 'STALE companion -- only the old 7' scenario printed 'Unexpected subset', never 'Only the old seven'; prove_ordered_rescue.py --selfcheck: 7 of 7, rc 0; selftest_bridge_hooks.py --no-cs: 31 files, 68 sites, 151 hooks, mutants 13/13 caught, RESULT PASS; selftest_deepfire_log_check.py, selftest_prove_stage_map_rows.py, Utils/selftest_bridge_hours.py, selftest_prove_alloc_probe_paths.py, selftest_prove_middenshell_home.py, selftest_review_policy.py (7 tests), selftest_review_tools.py (8 tests), Utils/selftest_bridge_reconcile_auto.py (20/20): all rc 0; reference search for companion_identity.known across every .py in /Users/mandrake/dev/RimMandrake and every file in /Users/mandrake/dev naming companion_identity; check of all 26 selftest_wreck_reads plant anchors: each occurs once in the core; all 22 plant unit names exist in the harness
- COULD NOT LOOK: every live row of the 12 prove_*.py scripts; no RimWorld or bridge on this Mac; a live run on a test-profile game; the C# harness builds and units of selftest_scene_gates.py, selftest_wreck_reads.py, selftest_order_wait.py and selftest_bridge_hooks.py without --no-cs; no WSL or dotnet.exe here; a run on Archmagi WSL; selftest_build_deploy.py; needs the WSL staged route and spawns processes, not plainly read-only and fast; a run on Archmagi WSL; the tool list inside the deployed JawaBench DLL; the game install is not on this Mac; source-declared names were used as its stand-in; the Windows user name on SteveDesktop, which decides whether selftest_bridge_hooks.py's fixed dotnet.exe paths ever miss; a directory listing there

## Problems

### framehist-row-cannot-fail

- Reason and action: promise-untested, **fix**
- Where: `src/RimMandrake/bridgetools/prove_companion_safety_fixes.py`:87-100 (`main`)
- Promise: "framehist_json_parses: health's frameHist parses as JSON (module docstring, line 15)"
- Concrete case: Revert bc6032c051 (drop the closing ']' of FrameHist.Json's slow array): frameHist.merged becomes invalid JSON text, but frameHist itself still arrives as a dict, so the isinstance branch sets ok=True and the row prints PASS. The row never parses the string the bug lived in. RIMMANDRAKE_FIX_FRAMEHIST_JSON_SLOW_ARRAY's close names this row as its live proof, and RIMMANDRAKE_DEPLOY_COMPANION_SAFETY_FIXES_FOUR_COMMITS_WAIT is closed on this script's output.
- Evidence: source-trace, read the row (lines 87-100) against the jawa/health reply in JawaBenchHealthTools.cs lines 81-90 (frameHist is an anonymous object whose `merged` member is a JSON string), and against bc6032c051, the fix the row was written to prove live (one `sb.Append(']')` in FrameHist.Json, which feeds `merged`)
- Why this class and action: the docstring states the promise to the agent that closes the deploy item, a reader outside this file, and a named broken implementation passes, so this is promise-untested under the 2026-12-12 ruling; the offline HealthSelfTest still guards the bug, which keeps it below a wrong-result Problem
- Smallest fix: make the row json.loads(frameHist['merged']) (and every other string member), PASS only when those parse, UNMEASURED when frameHist or merged is absent
- Cost of the change: touches lines; revert-commit; regression risk: the script has no offline selftest; the fix needs a stub reply with a broken merged string seen red first

```
for v in (r.get("frameHist"), (r.get("window") or {}).get("frameHist") if isinstance(r.get("window"), dict) else None):
        if isinstance(v, (dict, list)):
            ok = True
```

### selftest-takes-tool-list-from-the-game

- Reason and action: promise-untested, **fix**
- Where: `src/RimMandrake/bridgetools/prove_new_tools.py`:1116-1121 (`selftest`)
- Promise: "`python3 ... --selftest    # no game needed` (line 80); `--selftest: run against a stub. No game, no socket.` (line 1180); header lines 38-40: 'a subset matching the old seven means a stale companion'"
- Concrete case: Two effects of one cause, the stub reading the deployed DLL: (1) on any machine without the game install the selftest fails, rc 1, against correct code (measured here). (2) Where the DLL is present, ALL_TOOLS is sorted, so ALL_TOOLS[:7] is jawa/act_batch .. jawa/animal_train, none of OLD_SEVEN; delete the `elif jawa <= OLD_SEVEN` diagnosis branch (lines 259-263) and the selftest still passes, because the scenario needs only one failure and never checks its fourth field 'old seven' (bound to `_`). The file's own comment at lines 164-167 warns that a slice of the sorted list 'would silently mean something else'.
- Evidence: runtime-measurement, ran `prove_new_tools.py --selftest` on this Mac (rc 1, every scenario CANNOT MEASURE); then ran selftest() with ALL_TOOLS set to the 461 [Tool] names declared in source: rc 0, and the stale scenario printed 'Unexpected subset', not 'Only the old seven'
- Smallest fix: give _StubSession a fixed fixture list (OLD_SEVEN plus a few newer names) when the selftest runs, use sorted(OLD_SEVEN) for the stale scenario, and assert each scenario's expected text appears in its captured output
- Cost of the change: touches function; revert-commit; regression risk: the selftest is the only test of this file; the fix is seen red by deleting the OLD_SEVEN branch before and after

```
ALL_TOOLS = tools_in_binary()
...
self._tools = ALL_TOOLS if tools is None else tools
...
("STALE companion -- only the old 7", dict(tools=ALL_TOOLS[:7]), 1,
         "old seven"),
```

### companion-identity-known-is-dead

- Reason and action: dead, **return**
- Where: `src/RimMandrake/bridgetools/companion_identity.py`:144-150 (`known`)
- Concrete case: Complete reference search, scope stated in verified_how: the only caller of companion_identity.known is the fail-closed assertion in selftest_tool_metadata_stale.py line 148, which keeps it alive. design/specs/2026-11-23-bridge-v2/review_2026-12-01_python_dispositions.md still describes it as called by verdict(..., cover=True), which it is not.
- Evidence: source-trace, grep for `.known(` over every .py in /Users/mandrake/dev/RimMandrake (one hit: selftest_tool_metadata_stale.py:148), every import of companion_identity (14 importers, none calls CI.known), no getattr/string dispatch of the name, no CLI verb, and no file in /Users/mandrake/dev outside RimMandrake names companion_identity; the production call `CI.known(self.books, bc)` added with it in 4ca2cfb99d no longer exists in the tree
- Why this class and action: returned, not fixed in place, because the test that keeps it alive is another component's selftest, not companion_identity's own test file
- Smallest fix: delete known() and the `k_ok` half of the assertion in selftest_tool_metadata_stale.py lines 147-149
- Cost of the change: touches several-files; revert-commit; regression risk: selftest_tool_metadata_stale.py and the stevedesktop companion selftests cover the remaining functions; nothing exercises known() beyond its own assertion

```
def known(repo_root, rev):
    """True when `rev` names a commit repo_root's object store holds."""
```


## Polish (reported once, not acted on alone)

- **dotnet-probe-duplicates-winbuild** at `src/RimMandrake/bridgetools/selftest_bridge_hooks.py`:327-328 (`cs_units`): cs_units decides 'no dotnet.exe' from two fixed paths, while winbuild.dotnet_exe also honours WINBUILD_DOTNET, any user's .dotnet and PATH; a machine with only those reads UNMEASURED (and scene_gates with it).
- **deepfire-proxy-blind-exits-as-failed** at `src/RimMandrake/bridgetools/prove_deepfire_proxy_storage.py`:77-111: Its docstring says exit 2 = could not run, but raise SystemExit('<text>') (no debug actions, unparseable report, a blind deepfire_log_check) exits 1, the code for 'an assertion failed'; no automated reader of the code found.
- **deepfire-proxy-header-says-not-run** at `src/RimMandrake/bridgetools/prove_deepfire_proxy_storage.py`:1: The first line reads 'NOT YET RUN'; the ledger records 'LIVE 2026-09-30: prove_deepfire_proxy_storage.py 17/17 PASS'.
- **stat-and-room-header-quotes-233** at `src/RimMandrake/bridgetools/prove_stat_and_room.py`:20: The header says 'Expect 233 jawa/ tools' while line 45 says the number is measured and the literal rotted; source now declares 461.
- **no-throwaway-guard-before-destroying** at `src/RimMandrake/bridgetools/prove_debug_action_menu.py`:57: not handled: prove_debug_action_menu, prove_destroy_pawns_live and prove_deepfire_proxy_storage clear map cells with no test-profile or canonical-save check; no recorded run hit a colony. (classed: rare misuse, polish by RimMandrake's rule; destroy_batch stays on under CAMPAIGN (MustStayInCampaign))
- **startup-types-replaces-the-loaded-game** at `src/RimMandrake/bridgetools/prove_startup_types.py`:29-67: With no docstring or flag it always calls rimworld/start_debug_game_ready, discarding whatever game is loaded, and exits 0 even when jawa/startup_types fails; its --selftest prints OK and tests nothing.
- **harness-timeout-crashes-not-unmeasured** at `src/RimMandrake/bridgetools/selftest_wreck_reads.py`:112-116: not handled: the timeout=180 hang guard raises TimeoutExpired, which except (OSError, SystemExit) misses, so a looping plant ends in a traceback, not UNMEASURED; same at selftest_scene_gates.py:73.
- **order-wait-temp-dirs-at-repo-root** at `src/RimMandrake/bridgetools/selftest_order_wait.py`:157: not handled: TemporaryDirectory(prefix='order-wait-', dir=ROOT) builds in the shared checkout's root, which no .gitignore covers (git check-ignore rc 1); a killed run leaves an untracked tree there.
- **census-cannot-measure-recorded-as-fail** at `src/RimMandrake/bridgetools/prove_new_tools.py`:195-199: The comment says an unreadable DLL is 'Not a pass and not a fail', but the code records check(..., False), so summarise prints it as one FAIL and exits 1, the same code as a real deploy gap.
- **destroy-pawns-pause-unchecked** at `src/RimMandrake/bridgetools/prove_destroy_pawns_live.py`:46: The comment says the game is paused so the pawn cannot leave RECT, but the jawa/set_game_speed reply is never read; a refused pause would show up later as a confusing row FAIL.
- **ordered-rescue-crash-exits-as-row-fail** at `src/RimMandrake/bridgetools/prove_ordered_rescue.py`:241-336 (`run`): not handled: an exception inside the session block (a bridge error in R.run or read_trace) propagates as a traceback with exit 1, which the docstring defines as 'a row FAIL', not 2, 'no verdict'.

## Pedantic (3, never acted on)

- unclosed-file-handles-in-tests; unused-imports; import-mid-module

## Rejected claims

- **walk-unpauses-with-a-live-hostile** at `src/RimMandrake/bridgetools/prove_new_tools.py`:849-865 (`prove_pawns`): on record as deliberate: the prove_order_pawn docstring (lines 708-712) and the --walk help name exactly this risk and keep it opt-in
- **dll-scan-counts-prose-names** at `src/RimMandrake/bridgetools/prove_new_tools.py`:142-159 (`tools_in_binary`): measured: every jawa/[a-z_]{3,40} token inside a [Tool(...)] attribute in source is a declared tool (0 of 461 undeclared), and all 461 names fit the regex; the 5 undeclared tokens sit outside [Tool] attributes (comments, or method-body strings stored UTF-16 in #US), which the 7-bit scan does not read
- **patch-switch-canonical-name-stale** at `src/RimMandrake/bridgetools/prove_patch_switch.py`:26: canonical_saves.read() still lists ASHKARR_DEV_START_2026-10-20 first, as does JawaBenchCanonicalSaves.Names; the last recorded run reads row 6 PASS CANONICAL_SAVE

## Skill friction

- The RimMandrake appendix (follow `src/RimMandrake/rimflow/roles/code_review.md`: every rare failure is polish, an unproved concern is polish) was applied; it moved four `not handled:` lines to polish that this skill alone would have weighed by impact. No finding here was unverified, so the second difference did not bite.
- The one-file rule for `fix` sends `companion-identity-known-is-dead`, a deletion of about ten lines, to `return`, only because the test keeping the dead function alive lives in another component's selftest file.
- The 240-character limit on polish lines made lint refuse two lines that named three affected files; they were shortened, so the per-file detail lives only in `class_reason`.
- Done mode `report` (read only) means the false statement found in `design/specs/2026-11-23-bridge-v2/review_2026-12-01_python_dispositions.md` (it says `known()` is called by `verdict(..., cover=True)`) was not corrected here, although the global rule says to fix a false statement on sight; it is recorded under `companion-identity-known-is-dead`.
