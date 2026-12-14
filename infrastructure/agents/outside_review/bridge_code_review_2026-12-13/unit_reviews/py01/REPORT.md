# Code review: Bridge unit py01: 21 Python files (bridge_bundle_proof.py, bridgetools prove_*/selftest_*/tool_metadata/regen/repair, Utils selftest_bridge_relay and selftest_rimbridge_client_logs_folder)

- Level and mode: standard, repo
- Reviewer and date: claude-opus-5.5 subagent (bridge scan unit py01), 2026-12-12
- Who waits: an agent or the live test lane running one proof clause on a live game: minutes per clause, hours for TPSC3; it branches on the exit code (0/1/2)
- Who waits: the ledger verify that records a proof's PASS: acts on the printed verdict
- Who waits: run_selftests.py worker: 6000 s default deadline per selftest
- Who waits: the game's main thread during each bridge call (paused by the proofs; TPSC3 and HOOKS hold or run it on purpose)
- Done means: report; findings only
- Token lens: not applicable; the program makes no model call
- Problem/polish line: A Problem is a proof that prints PASS (and so lets a ledger verify stand) on a half of its stated promise it cannot see or a broken implementation it would pass, or a documented exit code that comes out wrong on the very input the docstring names; a crash, leak or misleading message on input that no call site or lane produces, or that the lane already reads correctly, is polish. Evidence of a recorded run where the rare input happened would move a polish line up.
- Polish/pedantic line: Polish has a plausible effect on a later run, a lane reading or the next editor (a stale docstring line, a no-op limit tag, a crash on a rare reply); pedantic changes no run and misleads no reader (import placement, one-line semicolon style, sys.path idioms).

**Verdict: 3 Problems to act on, 0 declined Problems for a decision, 1 open question, 9 polish lines (none acted on alone), 3 pedantic.**

## Coverage

- Read: all 21 files of /Users/mandrake/ClaudeWork/scratch/bridge-scan/units/py01.txt, each whole, bridge_bundle_proof.py lines 1-2091 included; callees read in part to trace claims: Utils/rimbridge_client.py (resolve_endpoint, connect, call, _call_one, _evidence, _inflight_write/_inflight_clear, looks_read_only, READ_ONLY_TOOLS, log defaults), JawaBenchCompanionSafety.cs Effective() profile cache, rimflow/proof_lint.py could_not_ask and EXIT1_HARNESS, prove_scene_tick_wiring.connect/call, prove_run_until.closing/start_map, selftest_bridge_bundle_proof.py, selftest_biome_twins_retired.py TOOLS, winbuild.run_interop_captured, run_selftests.py timeout tag; promise sources: skills/rimbridge/SKILL.md and skills/rimbridge-companion/SKILL.md (envelope, payload success, prove-it opening), live_proofs files of the probes, rimflow/roles/code_review.md
- Ran: offline selftests, each rc 0: selftest_tilemap_faction_parent, selftest_log_autoopen_startup, selftest_review_companion (8 tests), selftest_hover_probe_stage_spot, selftest_rimbridge_client_logs_folder, selftest_destroy_pawns (19 checks), selftest_prove_noncolonist_ability, selftest_cond_probes, selftest_bridge_relay (9/9), selftest_bridge_bundle_proof; prove_act_batch.py --selfcheck (11/11); prove_thing_tick_timing.py --selftest; prove_true_tool_outcomes, prove_thing_tick_timing, prove_terrain_overlays_cleared, prove_act_batch against a closed port (GABP_SERVER_PORT=59999, stale GABP_TOKEN, evidence and session logs disabled): each rc 1 with a RimBridgeError traceback; bridge_bundle_proof.verdict() on constructed inputs: PROFILE with flipS 0.0 and 0.6; EVIDENCE with a <cid>.json marker after the pid filter; EVIDENCE with start rows for one of three calls
- COULD NOT LOOK: live behaviour of every proof clause; no game on this Mac and the brief is read-only; a recorded live run per clause would settle it; selftest_run_life_cycle.py and selftest_cast_tracks.py; they build C# harnesses through winbuild and dotnet.exe (Windows only); a run on the Windows host would settle it; how often PROFILE's first poll after the restore reads test (flipS 0.0); no recorded PROFILE log with flipS values was found in the ledger grep; the bundle logs on the Windows data root would settle it; prove_deepfire_firstcoat.py behaviour on a closed port; its sys.path insert is a Windows-relative path, so it cannot import rimbridge_client on this Mac; traced from source only

## Problems

### evidence-marker-filter-never-matches

- Reason and action: false-report, **fix**
- Where: `/Users/mandrake/dev/RimMandrake/src/RimMandrake/Utils/modcheck/live_queue/bridge_bundle_proof.py`:711-712 (`g_EVIDENCE`)
- Promise: "EVIDENCE ... A1: every call of this python.exe session writes a start row and an end row to the bridge call evidence log, and no in-flight marker of this process is left"
- Concrete case: the clause's jawa/tps_report call is mutating by the client's heuristic, so it writes bridge_inflight/<cid>.json (e.g. 3f2a9c01d4e5b6a7.json); if the clear fails, that file holds no pid digits, the filter drops it, and v_EVIDENCE prints PASS 'no in-flight marker' (reproduced on the verdict); the selftest plants 'a.1.json' straight into the verdict and never runs the filter
- Evidence: source-trace, read the marker writer (rimbridge_client.py 393-401: file name is '<cid>.json') beside the gatherer's filter (bridge_bundle_proof.py 711-712: keeps names holding the decimal pid); ran verdict('EVIDENCE') on a marker list built by that filter from a real-shaped name: rc 0 'no in-flight marker'
- Why this class and action: RimMandrake mapping: reason promise-not-kept with the A1 live-proof line quoted; the recorded verify PASS is the consumer
- Smallest fix: keep a marker when its name is one of this run's cids: [n for n in listdir(idir) if n.endswith('.json') and n[:-5] in cids], and add a gatherer test with a fake inflight dir
- Cost of the change: touches lines; revert-commit; regression risk: selftest_bridge_bundle_proof.py covers v_EVIDENCE only; the gatherer has no test, so the fix needs one written first (fake evidence log and inflight dir, a planted <cid>.json must read FAIL)

```
    idir = RC._inflight_dir()
    inflight = [n for n in (os.listdir(idir) if os.path.isdir(idir) else []) if str(os.getpid()) in n]
...
    p = os.path.join(_inflight_dir(), "%s.json" % rec["cid"])
```

### evidence-checks-only-calls-it-found

- Reason and action: promise-untested, **fix**
- Where: `/Users/mandrake/dev/RimMandrake/src/RimMandrake/Utils/modcheck/live_queue/bridge_bundle_proof.py`:697-709 (`g_EVIDENCE`)
- Promise: "every call of this python.exe session writes a start row and an end row to the bridge call evidence log"
- Concrete case: a client that writes start rows only for mutating calls (map_info and companion_handshake are READ_ONLY_TOOLS) yields cids = [the tps_report cid] and the verdict prints PASS '1 calls, each with start and end rows' for a three-call run (reproduced on the verdict)
- Evidence: source-trace, read g_EVIDENCE line 709 (the cids come only from start rows of this pid) and rimbridge_client _call_one (_evidence(start, required=mutating) swallows a failed start-row write for read-only calls); ran verdict('EVIDENCE') with start rows for one of the three calls: rc 0
- Smallest fix: return the number of calls made and have v_EVIDENCE FAIL when fewer cids than calls were found ('N of 3 calls wrote a start row')
- Cost of the change: touches lines; revert-commit; regression risk: add one verdict case to selftest_bridge_bundle_proof.py (3 calls, 1 cid -> 1) and see it red before the fix

```
    for t in ("jawa/map_info", "jawa/companion_handshake", "jawa/tps_report"):
        L.call(t) if t != "jawa/tps_report" else L.call(t, last=1)
...
    cids = sorted({r.get("cid") for r in rows if r.get("ev") == "start" and r.get("pid") == os.getpid()})
```

### no-bridge-exits-one-not-two

- Reason and action: promise-not-kept, **return**
- Where: `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/prove_true_tool_outcomes.py`:39-44 (`main`)
- Promise: "prove_true_tool_outcomes: "Exit 0 = every row PASS, 1 = a FAIL, 2 = UNMEASURED (no bridge, no map, or a row that could not look)"; prove_thing_tick_timing: "2 = UNMEASURED (no bridge or no map)"; prove_terrain_overlays_cleared: "2 no verdict (no map, a call failed)"; prove_act_batch: "2 = UNMEASURED"; prove_deepfire_firstcoat: "2 = could not run""
- Concrete case: with no game on the endpoint (closed port) each proof exits 1, the code its docstring reserves for a FAIL of the product: prove_true_tool_outcomes, prove_thing_tick_timing, prove_terrain_overlays_cleared and prove_act_batch measured rc 1; prove_deepfire_firstcoat lines 61-63 connect at import with no handler
- Evidence: runtime-measurement, ran four proofs against a closed port (GABP_SERVER_PORT=59999): each exit 1 with a RimBridgeError traceback; prove_deepfire_firstcoat traced from source (module-level connect, no handler); prove_act_batch's no-token path raises SystemExit with a string, which exits 1 (checked)
- Why this class and action: the live lane is protected: rimflow/proof_lint.py EXIT1_HARNESS matches 'ConnectionRefusedError' in the traceback and books a harness fault, not a FAIL; the harm is to direct callers (agents and people) who read the docstring's codes, so it stays a Problem by the ruling that a docstring promise names its own reader
- Smallest fix: in each proof, catch (OSError, rimbridge_client.RimBridgeError) around resolve_endpoint/connect, print 'UNMEASURED: <why>' and exit 2 (prove_act_batch: in prove_scene_tick_wiring.connect's caller)
- Cost of the change: touches several-files; revert-commit; regression risk: no test covers the connect path; selftest_prove_terrain_overlays_nomap.py shows the fake-bridge pattern for a refusal test per proof

```
    S = rb.RimBridge(host=host, port=port, token=token, timeout=120.0)
    S.connect()
...
    S = rb.RimBridge(host=host, port=port, token=token, timeout=CALL_TIMEOUT_S)
    S.connect()
...
    c = rb.RimBridge(host=h, port=p, token=t, timeout=120)
    c.connect()
...
    W.connect()
...
S = rb.RimBridge(host=host, port=port, token=token, timeout=600.0)
S.connect()
```


## Open questions (a measurement comes before any fix)

- **profile-instant-flip-reads-fail** (false-report, reproduced, reachability unknown) at `/Users/mandrake/dev/RimMandrake/src/RimMandrake/Utils/modcheck/live_queue/bridge_bundle_proof.py`:160 (`v_PROFILE`): The fastest possible flip (0.0 s) is turned into 99 s by `or 99`, so the clause FAILs a companion that kept the promise best; how often the first poll lands in that window is not yet measured. Reproduced: reproduced on the verdict: v_PROFILE with flipS 0.0 returns 1 'test file back reads test after 0.0 s, want test within 2 s'; flipS 0.6 returns 0. _wait_profile (1011-1021) takes ts before the call, so a first poll that reads test gives round(ts - t0, 2) = 0.0. Needed: read flipS from the recorded b_PROFILE.log bundle runs on the Windows data root (WB-pipeline-bridge-20261125-192133), or run the PROFILE clause 20 times on a test game and count first-poll flips
  Why this class: inside RimMandrake an unproved concern returns as polish (project appendix); kept here as an unverified Problem because the case is reproduced and only its reachability is open. Smallest fix once proved: `d.get("flipS") is None or d["flipS"] > 2.0`, one line

## Polish (reported once, not acted on alone)

- **evidence-rotation-reads-as-no-calls** at `/Users/mandrake/dev/RimMandrake/src/RimMandrake/Utils/modcheck/live_queue/bridge_bundle_proof.py`:696-703 (`g_EVIDENCE`): not handled: when the clause's first write rotates the 20 MB evidence log, seek(size0) on the new file reads nothing and the UNMEASURED line says 'no calls were made: None', which misnames the cause.
- **harness-timeout-escapes-selftest** at `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/selftest_run_life_cycle.py`:72-75 (`units`): not handled: a planted core that hangs (the comment's own 'may never end') raises TimeoutExpired out of units(), so the run crashes instead of counting the plant red; selftest_cast_tracks.py units() lines 69 and 148 are the same.
- **cast-tracks-timeout-tag-is-noop** at `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/selftest_cast_tracks.py`:2: `# selftest-timeout: 1800` sits below the runner's 6000 s default so it changes nothing, and its comment counts three harness builds where the run makes seven.
- **deepfire-missing-report-crashes** at `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/prove_deepfire_firstcoat.py`:171-192: not handled: when a dev action prints no [DeepfireFirstCoat] line, r0["beauty"] and r1["coats"] raise TypeError, so the proof crashes mid-run instead of writing FAIL rows and the step-8 log check.
- **terrain-restore-can-be-skipped-silently** at `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/prove_terrain_overlays_cleared.py`:50-59 (`live`): not handled: a failed get_terrain_batch read (before=None) or a transport error mid-run leaves the three cells as Soil with no line saying the promised paint-back did not happen.
- **bundle-docstring-profile-order-stale** at `/Users/mandrake/dev/RimMandrake/src/RimMandrake/Utils/modcheck/live_queue/bridge_bundle_proof.py`:69: The docstring says PROFILE needs a loaded save and must run after EPOCH, but g_PROFILE now saves and loads the bundle save itself; a reader orders clauses by a rule that no longer applies.
- **envelope-unwrap-copies-have-no-live-input** at `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/regen_current_map.py`:8-13 (`call`): The content[0].text unwrap is copied into regen_current_map, prove_deepfire_firstcoat, repair_lost_biomes and prove_true_tool_outcomes while sibling proofs that never unwrap have recorded PASS runs; search owed for any wrapped live reply.
- **regen-waits-five-minutes-on-a-failed-action** at `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/regen_current_map.py`:19-27: not handled: a refused Regenerate Current Map (a wrong debug path) is not read, so the caller waits about 5 minutes of polls before exit 1 with 'regenerated: mapId X -> X'.
- **logs-folder-selftest-leaks-temp-dir** at `/Users/mandrake/dev/RimMandrake/src/RimMandrake/Utils/selftest_rimbridge_client_logs_folder.py`:29 (`main`): Each run leaves an rbc_logs_* folder with two Player.log files in the temp dir.

## Pedantic (3, never acted on)

- import-placement-style; semicolon-one-liners; relative-windows-sys-path

## Rejected claims

- **repair-lost-biomes-is-dead** at `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/repair_lost_biomes_2026-10-18.py`: Its targets RUT_Abyss and RUT_Cauldron no longer exist as BiomeDefs, but the decision record keeps it: selftest_biome_twins_retired.py TOOLS lists it as 'dated one-off on the 10-18 saves' (BIOME_TWINS_RETIRE_TWENTY_FIVE_FROZEN, ee7c219b70).
- **source-shape-selftests-pass-broken-behaviour** at `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/selftest_review_companion.py`: Deliberate and stated: these selftests (also tilemap_faction_parent, log_autoopen_startup, destroy_pawns A1) say they pin the C# source shape offline because the behaviour needs a game, and each has a live half; tilemap's mutation probes show its checks can fail.
- **hover-empty-rows-read-not-drawn** at `/Users/mandrake/dev/RimMandrake/src/RimMandrake/bridgetools/prove_hover_tooltip.py`:225-234 (`verdict`): verdict([]) would return False (NOT_DRAWN), but every clause either returns at least one row or raises NoVerdict first (clause_gizmo 168-170, clause_bill 207-209, clause_mapthing always two rows).
