# Code review: RimMandrake Bridge unit py07: 24 Python files listed in /Users/mandrake/ClaudeWork/scratch/bridge-scan/units/py07.txt (bridgetools build/proof/selftest scripts, Utils bridge selftests, northstar_driver/bridge_utilization.py)

- Level and mode: standard, repo
- Reviewer and date: Claude Opus 5.5 subagent (bridge-scan unit py07), 2026-12-12
- Who waits: build.py: a person or agent deploying the companion with the game closed; minutes, once per deploy
- Who waits: prove_*.py, check_map_biomes_live.py, probe_now.py: an agent holding the game lock; every bridge call waits on the game's main thread, and the run's exit code is the verdict that agent records
- Who waits: selftest_*.py: lane and CI runs that branch on exit 0/1; seconds (Python-only) to an hour (selftest_world_taps' eleven C# harness builds)
- Who waits: bridge_utilization.py: a person reading a metric, and rimflow/proof_cost.py's 'bridge driven share'; occasional
- Done means: report; findings only
- Token lens: not applicable; the program makes no model call
- Problem/polish line: A Problem is a verdict a run reports wrongly against the file's own stated exit contract or a page (could-not-look read as FAIL, a blind check read as PASS) in ordinary operation, a build or deploy that ships or refuses wrongly, or a selftest that writes live state; every cost here is polish, because no file in the unit runs on a timer or hook; a consumer branching on the wrong verdict would harden a polish line into a Problem.
- Polish/pedantic line: Polish has a plausible effect on an agent reading a run's output or exit code, a metric someone reads, or the next editor of a shared script; a choice with no effect on any run or reader (an unclosed read handle, a repeated import, a duplicate path candidate) is pedantic.

**Verdict: 1 Problem to act on, 0 declined Problems for a decision, 0 open questions, 10 polish lines (none acted on alone), 3 pedantic.**

## Coverage

- Read: all 24 unit files whole, at origin/main (54c6dde062); 23 are byte-identical to the local checkout a61911e73b, build.py differs (22+/15-: the 1.6 route removed) and was read at origin/main plus the diff; rules: src/RimMandrake/rimflow/roles/code_review.md (local), CODE_REVIEW_STANDARD.md at origin/main, the code-review-standard skill SKILL.md and its significance, output-formats, done-modes, tests-by-kind-of-code, failure-behaviour and project-appendices references; promise sources: design/specs/2026-11-27-vitals-proof-exit-contract/boundary.md (origin/main), each file's own docstring exit contract, skills/rimbridge/SKILL.md:58 (origin/main); callers and callees traced at origin/main: rimbridge_client.py (call, looks_read_only, _driver_crossing, SESSION_LOG, _inflight_dir), await_lifecycle.Lifecycle, host_guard.crossing, companion_identity, canonical_saves.write, winbuild.run_interop_captured, rimflow/proof_cost.driven_share, northstar_driver/cli.py, the five sibling prove_deepfire_*.py, selftest_deepfire_log_check.py, JawaBenchTpsSampler.cs manifest write; reference search per unit file across origin/main (git grep, all paths): every file has at least one other reference, so no dead-file claim is made
- Ran: on a git-archive export of origin/main under the agent storage root, RM_DATA_ROOT pointed at a scratch folder: selftest_bridge_reconcile_read.py (exit 0), selftest_bridge_evidence.py (0), selftest_bridge_stall_client.py (0), selftest_rimbridge_logdir_env.py (0, 3 passed), selftest_prove_levelling_life.py (0, 26/26), selftest_live_type_resolution.py (0, 4/4 mutations caught), selftest_prove_fish_bestiary_shore.py (0), prove_drawn_positions.py --selfcheck (0, 17/17); the scratch data root and the real ~/ClaudeWork/rimmandrake/scratch showed no new file afterwards; deepfire_log_check.baseline() against a fake bridge whose jawa/health log.state is 'suppressed': exit status 1 with the 'is blind' message; bridge_utilization.held_intervals over every origin/main ledger 'bridge' event (4,344 events, 2026-09-24..2026-12-12), compared with a per-host timeline; a shape count of the ts field of 6,165 origin/main ledger bridge/game events: one shape, whole-second Z (what bridge_utilization._utc parses)
- COULD NOT LOOK: selftest_stage_ops.py and selftest_world_taps.py verdicts; they build C# harnesses through winbuild and dotnet.exe, which this Mac does not have; a run on the Windows build host; every live proof (prove_*.py, check_map_biomes_live.py, probe_now.py, build.py --apply); a live game is out of scope for a read-only review; a live run under the game lock; closure_scan.py on a real DLL; dnfile and a built companion DLL are not on this machine; python3 closure_scan.py <dll> on the build host; whether any automated runner branches on a prove_deepfire_*.py exit code; the git grep of origin/main items, Utils, rimflow, design and skills found none, but a lane config outside the repo would not show; a search of the testq and lane configs on the hosts

## Problems

### deepfire-could-not-look-exits-as-failed

- Reason and action: promise-not-kept, **return**
- Where: `src/RimMandrake/bridgetools/deepfire_log_check.py`:36-37 (`_blind`)
- Promise: "prove_deepfire_floor.py docstring, line 25: "Exit 0 = every assertion passed, 1 = at least one failed, 2 = could not run." The same words open prove_deepfire_firstcoat, _proxy_storage, _status_thoughts and _worn_glow; prove_deepfire_god_deltas adds "2 = could not run / something UNMEASURED"."
- Concrete case: A run of prove_deepfire_floor.py on a game whose Verse.Log has reached its 10,000-message cap (log.state not 'emitting'; design/RimMandrake/game_health_record.md rule 7 names the cap and the reading owed after it, and deepfire_log_check.py lines 41-47 were written to refuse exactly that state) stops in deepfire_log_check.baseline() with exit 1, which the file's contract reads as 'at least one failed'; the same exit 1 comes from no bridge (S.connect at import raises), an empty debug-action tree, and a report action that prints no line. Measured: the fake-bridge run exited 1. All five sibling proofs share _blind, so each reads a blind log as FAILED.
- Evidence: runtime-measurement, Ran deepfire_log_check.baseline() (origin/main) against a fake bridge reporting log.state 'suppressed': the process exited 1. Read the three raise SystemExit(str) sites and the import-time connect in prove_deepfire_floor.py; Python exits 1 for SystemExit with a string. Lines are identical on origin/main and the local checkout.
- Why this class and action: No boundary page covers these proofs; the promise is each script's own exit contract, which the project treated as the promise when it fixed the same shape in prove_vitals_governor.py (infrastructure/bundles/WB-item-RIMMANDRAKE-READ-FIX-D6853E5036-WITH-FRESH-EYES-20261127-144400.md: 'exited 1, which the file's own exit contract ... read as FAILED'). The contract names 'could not run' as its own subject, so under code_review.md lines 99-101 a blind log is ordinary operation, not a rare failure. Returned, not fixed in one file, because deepfire_log_check.py is shared by six proofs and prove_deepfire_floor.py needs its own edits. If the owner holds that a false FAIL read only by a person is not a Problem, this becomes polish; no automated consumer was found (coverage).
- Smallest fix: In deepfire_log_check._blind print the message to stderr and sys.exit(2); in prove_deepfire_floor.py turn the three raise SystemExit(msg) into print + sys.exit(2) and wrap the import-time connect so a connect error exits 2. Test first: in selftest_deepfire_log_check.py assert e.code == 2 for every blind case (red today, code is the message string).
- Cost of the change: touches several-files; revert-commit; regression risk: selftest_deepfire_log_check.py catches SystemExit generically, so it stays green before and after; it can only go red once the code-2 assert is added. The five sibling proofs change from exit 1 to exit 2 on a blind log, which is what each of their docstrings already says.

```
def _blind(why):
    raise SystemExit("deepfire_log_check is blind, so 'no new errors' would mean nothing: " + why)
...
(prove_deepfire_floor.py 53-55) host, port, token = rb.resolve_endpoint()
S = rb.RimBridge(host=host, port=port, token=token, timeout=600.0)
S.connect()
...
(prove_deepfire_floor.py 90-91) if not r.get("success", True) and not r.get("children"):
        raise SystemExit("debug tree will not enumerate: %s" % json.dumps(r)[:300])
...
(prove_deepfire_floor.py 105, 124) raise SystemExit("no Deepfire debug action matching ...") / raise SystemExit("report action returned nothing parseable")
```


## Polish (reported once, not acted on alone)

- **bridge-utilization-one-timeline-for-all-games** at `src/RimMandrake/Utils/northstar_driver/bridge_utilization.py`:64-82 (`held_intervals`): held_intervals keeps one hold for every game: 105 takes and 65 releases from another host close the open hold (origin/main ledger), so held reads 48,268 min where per-host holds sum to 63,743 min. (classed: The docstring says a take while held closes the previous hold; its readers (the CLI, proof_cost's driven share) are people, and no gate acts on it; a gate reading driven share would make it a Problem.)
- **build-staged-dead-dotnet-branch** at `src/RimMandrake/bridgetools/build.py`:256-258 (`build_staged`): `if dn:` in build_staged can no longer be false, because dotnet_for exits rather than return None since the 1.6 route was deleted; a reader looks for a None case that does not exist.
- **source-dirty-checks-four-of-six-reference-dirs** at `src/RimMandrake/bridgetools/build.py`:731-734 (`source_dirty`): source_dirty checks 4 of the 6 *_MOD_DIR variables, so a repo-local RIMDEFDUMP_MOD_DIR or DROIDWORKS_MOD_DIR with uncommitted changes would pass the dirty refusal; no caller sets either today.
- **windows-route-lacks-repo-dll-fallback** at `src/RimMandrake/bridgetools/build.py`:341-354 (`build`): build() under Windows python takes only env overrides for our own mods' reference dirs, where build_staged picks the game's copy or the repo DLL; with RM_STEAMAPPS set it falls to the csproj defaults and fails the compile loudly.
- **tps-startup-proof-blind-reads-as-fail** at `src/RimMandrake/bridgetools/prove_tps_startup_no_bg_jit.py`:75-78 (`main`): With no hb_*.json (sampler off, instrument blind) the proof exits 1, the code of a failed clause; its contract has no could-not-look code, so a reader cannot tell blind from broken.
- **harness-timeout-ends-as-traceback** at `src/RimMandrake/bridgetools/selftest_world_taps.py`:70 (`units`): not handled: a harness or nested selftest that hangs past its timeout (selftest_world_taps.py 70 and 165, selftest_stage_ops.py 56) raises TimeoutExpired, uncaught, so the run ends as a traceback rather than FAIL ... UNMEASURED.
- **biome-check-exits-0-on-missing-biomes** at `src/RimMandrake/bridgetools/check_map_biomes_live.py`:70-84: check_map_biomes_live exits 0 even when biomes are MISSING ('Do NOT stamp the planet'), and counts a def row with no `found` key as found (line 71); only a person reads it today.
- **vitals-proof-assumes-two-colonists** at `src/RimMandrake/bridgetools/prove_vitals_governor.py`:262 (`death case`): not handled: the death and hostile cases take cols[1] (lines 262, 304) and clock takes cols[0]; a map with fewer colonists ends in IndexError exit 1, outside the page's listed failures, instead of a could-not-look exit 3.
- **alloc-proof-evidence-path-hardwired** at `src/RimMandrake/bridgetools/prove_alloc_probe.py`:33-34: EVID hardwires D:\ClaudeWork (or /mnt/d) instead of the project's rmpaths data root, so the proof writes its evidence somewhere else, or fails, on a host without that drive.
- **cond-probes-own-crash-reads-unmeasured** at `src/RimMandrake/bridgetools/prove_cond_probes.py`:319-321 (`main`): main maps every exception, the script's own KeyError or TypeError included, to exit 2 UNMEASURED, so a bug in the proof itself reads as could-not-look and never as a failure to fix.

## Pedantic (3, never acted on)

- unclosed-read-handles-in-plan-deploy; duplicate-path-candidates-in-biome-check; repeated-await-lifecycle-import

## RimMandrake mapping (project rules decide; `src/RimMandrake/rimflow/roles/code_review.md` lines 142-151)

```json
{"id": "deepfire-could-not-look-exits-as-failed", "class": "problem", "reason": "promise-not-kept",
 "page_entry": "prove_deepfire_floor.py docstring line 25: \"Exit 0 = every assertion passed, 1 = at least one failed, 2 = could not run.\" (no boundary page covers these proofs; same line in the five sibling prove_deepfire_*.py)",
 "why": "deepfire_log_check._blind (lines 36-37) and prove_deepfire_floor.py's raise SystemExit(msg) at 91, 105, 124 and its import-time connect at 53-55 all exit 1, measured 1 on a fake bridge with log.state 'suppressed', so a blind log, no bridge or an empty debug tree reads as a failed assertion; smallest fix: sys.exit(2) in _blind and at those sites, test first by asserting exit code 2 in selftest_deepfire_log_check.py.",
 "fix": null}
```

Every polish and pedantic line maps to `class: polish` with `reason: null` (RimMandrake has no pedantic class).

## Status on origin/main, and where each promise was read

- 23 of the 24 unit files are byte-identical on origin/main (54c6dde062) and the local checkout (a61911e73b); `build.py`
  differs only by the 1.6 route removal. Every cited line was read at origin/main; the one Problem holds there
  (`git show origin/main:src/RimMandrake/bridgetools/deepfire_log_check.py` lines 36-37, `prove_deepfire_floor.py`
  lines 25, 53-55, 90-91, 105, 124).
- Promise sources relied on: the exit contract in each script's own docstring (cited per finding); for
  `prove_vitals_governor.py`, `design/specs/2026-11-27-vitals-proof-exit-contract/boundary.md` (PROMISES and DOES NOT
  SURVIVE); the fleet-wide "2 is could not look" in `skills/rimbridge/SKILL.md` line 58 (origin/main) supports the
  reading of exit 2; the precedent that a could-not-look exit 1 is a broken promise is
  `infrastructure/bundles/WB-item-RIMMANDRAKE-READ-FIX-D6853E5036-WITH-FRESH-EYES-20261127-144400.md` line 9.
- Rare-failure rule: RimMandrake classes every rare failure as polish (`code_review.md` lines 96-110); the
  `not handled:` lines here follow it. Unproved concerns are returned as polish naming the missing evidence
  (project appendix), so there is no `measure` row.
- Outcome ledger: none written; no Problem is settled yet. A settled outcome goes to
  `/Users/mandrake/ClaudeWork/scratch/bridge-scan/out/py07/outcomes.jsonl`.
