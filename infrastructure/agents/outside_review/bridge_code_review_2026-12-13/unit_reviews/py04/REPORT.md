# Code review: unit py04 of the RimMandrake Bridge scan: 25 Python files (load_session.py, bridge_concurrency_guard.py, calm_profile.py, bridge_latency_bench.py, nine prove_* live proofs, fourteen selftests)

- Level and mode: standard, repo
- Reviewer and date: claude-opus-5.5 subagent (bridge-scan unit py04), 2026-12-12
- Who waits: load_session.py: the owner or an agent at a live session, after a 23-30 min cold load; the ledger is the session's deliverable
- Who waits: bridge_concurrency_guard.refuse_if_foreign_activity: live_site.py, northstar_site.py and GimmeSomeSlack validation, once before each go_to_main_menu; seconds
- Who waits: prove_*.py: one agent driving one live game, minutes per run, by hand
- Who waits: selftests: agents running run_selftests.py or one test by hand; minutes
- Done means: report; findings only
- Token lens: not applicable; the program makes no model call
- Problem/polish line: A Problem is a wrong or lost verdict, or a write to live state, that an agent or the owner acts on during the documented workflow (a live session, a selftest run from a shell the skills prescribe), shown on a named input, or provably dead code; a rare failure, or a case whose producer is unshown, is polish here, by RimMandrake's own rule; a measured producer would move it up.
- Polish/pedantic line: Polish could plausibly mislead a later reader or a run, or cost a live session minutes; pedantic changes nothing any reader, run or verdict would notice.

**Verdict: 5 Problems to act on, 0 declined Problems for a decision, 0 open questions, 13 polish lines (none acted on alone), 2 pedantic.**

## Coverage

- Read: all 25 files of /Users/mandrake/ClaudeWork/scratch/bridge-scan/units/py04.txt, whole; callees read by section to trace claims: Utils/rimbridge_client.py (evidence rows 1575-1595, _pid_alive, _proc_start, call/_call_one), Utils/rimdrive/session.py call, Utils/scene.py raw, Utils/scene_world.py call, rimflow/driver_lock.py (lock_path, owner_pid, process_alive), rimflow/model.py (bridge_gate, append, shard_dir), rimflow/cli.py _bind_paths, Utils/game_instance.py env, bridgetools/launch_ready.py RealEnv.launch, Utils/colony_holds.py hold; promise sources: skills/rimbridge/SKILL.md (grep), CLAUDE.md line 530, design/specs/2026-11-23-bridge-v2/review_2026-12-01_python_dispositions.md finding 25, infrastructure/agents/outside_review/bridge_review/polish.md
- Ran: offline selftests, from the repo root, output kept in /Users/mandrake/ClaudeWork/scratch/bridge-scan-py04/: selftest_tap_certificate (13/13, plants all red, rc 0), selftest_rand_trace (18/18, rc 0), selftest_bridge_utilization (9/9, rc 0), selftest_social_marry (rc 0), selftest_bridge_deadlines (69 checks, 0 failed, rc 0), selftest_launch_ready (32/32, rc 0), selftest_flight_scene_window (OK, rc 0), selftest_prove_stall_dump_site (rc 0), selftest_bridge_concurrency_guard (1 FAIL on this Mac, rc 1), selftest_bridge_gate (5 FAIL on this Mac, rc 1), selftest_bridge_caller_args (5 MISMATCH, rc 1), selftest_clear_ui_hud (UNMEASURED: no game DLL on this Mac, rc 1); probe_items.py: load_session item functions on a FakeSession whose tools reply success:false 'Timed out waiting for main-thread work after 5000ms'; probe_ledger.py: load_session.ledger() twice on one date in a temp root; probe_art.py: i_art_rows with a failing execute_debug_action reply; probe_census.py and probe_census2.py: the caller-args census on a planted file, and a count of calls with the tool literal in the second argument; selftest_bridge_gate.py with RIMFLOW_DRIVER_LOCK pointing at a stand-in path in scratch
- COULD NOT LOOK: every prove_* script's live behaviour; no game on this Mac and the brief is read-only; a run of each on ArchSmall; load_session.py --selftest; it writes observed/0000-00-00_load_session.md into the checkout, which the read-only brief forbids; ledger() was run against a temp root instead; selftest_bridge_instance_key.py and selftest_bridge_take_pipe_hold.py; not run (they start rimflow CLIs and lock machinery); a run in a disposable clone; on WSL, which pid a lock leaked by selftest_bridge_gate records; driver_lock.owner_pid walks /proc to a claude ancestor and this Mac has no /proc; one run on Archmagi with RIMFLOW_DRIVER_LOCK set to a stand-in; the longest bridge call duration; no bridge_calls.jsonl exists on this Mac; the max start-to-end span in Archmagi's scratch/bridge_calls.jsonl; what rimworld/execute_debug_action replies for a Wear apparel path whose def is not loaded; one live call

## Problems

### ledger-overwritten-by-second-run

- Reason and action: promise-not-kept, **fix**
- Where: `src/RimMandrake/bridgetools/load_session.py`:890-891, 924-925 (`ledger`)
- Promise: ""Everything lands in `observed/<date>_load_session.md`: one row per item, its verdict, its evidence, and its screenshot path" and "the ledger prints it at the end, whether the run passed or not. The release message is written FROM that list, not from memory." (module docstring, THE LEDGER IS THE DELIVERABLE and LITTER)"
- Concrete case: The docstring's own order, `--phase any` then `--phase fresh` on the same day, writes one path twice. The fresh run's ledger replaces the any run's: its NEEDS EYES rows and screenshot paths, and its 'Left on the map' list (spawned wearers, drafted pawns), are gone, and the file then says nothing was left on the map. The release message written from that list misses the first run's litter.
- Evidence: runtime-measurement, probe_ledger.py ran ledger() twice with date 2026-12-12 in a temp root: one path; the second file lacks the first run's shot (p5.png) and litter (pawn 123), and reads 'Nothing. Every mutation was reverted in-run.'
- Why this class and action: the second run is the documented workflow, not a rare event
- Smallest fix: Open the ledger with mode "a" and begin each run's block with a header naming the start time and phase, so the day's runs stack in the one file the docs name.
- Cost of the change: touches function; revert-commit; regression risk: selftest() checks ledger strings only; add a two-run check (both runs' litter present) and see it red first

```
    day = cfg.date or datetime.datetime.now().strftime("%Y-%m-%d")
    path = os.path.join(_ROOT, "observed", "%s_load_session.md" % day)
...
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))
```

### failed-call-scored-as-verdict

- Reason and action: promise-not-kept, **fix**
- Where: `src/RimMandrake/bridgetools/load_session.py`:320-328, 381-384, 413-419, 504-509 (`i_pilot_console, i_world_stats, i_dune_seas, i_order_pawn_walk`)
- Promise: "ok(): "Every jawa tool sets `success = true` explicitly, so anything else is a NO-ANSWER, not a no." and line 77: "An unreadable result must never look like a failed one.""
- Concrete case: A main-thread timeout, measured live on 2026-08-14 (playable() docstring), on jawa/order_pawn scores the launch gate NoPathToPilotConsole FAIL ('0 of 0 colonists reach'); on jawa/get_def it scores both dune-sea rows FAIL and tells the reader to check the deploy, a shutdown-window fix; on jawa/list_pawns it scores A4 SKIP 'no standing player pawn'. A7 (world_stats) also records a no-answer as FAIL. Every one should read ERROR, the verdict A1 and A6 already give.
- Evidence: runtime-measurement, probe_items.py: with each tool answering success:false 'Timed out waiting for main-thread work after 5000ms', A2 read FAIL '0 of 0 colonists reach None', A4 read SKIP 'no standing player pawn', A5-Desert and A5-ExtremeDesert read FAIL 'the companion predates the BiomeDef branch... check the deploy'; rimbridge_client returns a success:false reply rather than raising (raise only on ' failed: ' protocol errors, line 1375)
- Smallest fix: After each of those four calls add `if not ok(r): record(<id>, <title>, ERROR, "<tool> could not be read: %s" % msg); return`, as i_factions already does.
- Cost of the change: touches file; revert-commit; regression risk: _item_selftests runs i_pilot_console, playable and i_factions only; add the four timed-out cases to it, red first

```
    r = s.call("jawa/order_pawn", pawnId="colonists", targetId=cid,
               waitTicks=0, unpause=False)
    rows = (r or {}).get("pawns") or []
    reach = [p for p in rows if p.get("canReach")]
    record("A2", "NoPathToPilotConsole", PASS if reach else FAIL,
...
        r = s.call("jawa/get_def", defName=biome, defType="BiomeDef")
        extra = (r or {}).get("extra") or {}
        pms = extra.get("terrainPatchMakers")
        if pms is None:
            record("A5-%s" % biome, "dune seas %s" % biome, FAIL,
                   "get_def returned no terrainPatchMakers -- the companion "
                   "predates the BiomeDef branch. Census said 21; check the deploy.")
...
    lp = s.call("jawa/list_pawns", faction="player")
    cands = [p for p in ((lp or {}).get("pawns") or [])
             if not p.get("dead") and not p.get("downed") and p.get("id")]
    if not cands:
        return record("A4", "order_pawn moves a pawn", SKIP,
                      "no standing player pawn")
```

### selftest-takes-inherited-driver-lock

- Reason and action: page-or-test-wrong, **fix**
- Where: `src/RimMandrake/rimflow/selftest_bridge_gate.py`:28-30, 47 (`main`)
- Promise: "module docstring: "Runs on a throwaway ledger and lock; touches nothing real.""
- Concrete case: A shell aimed at ArchSmall the way CLAUDE.md line 530 and skills/rimbridge/SKILL.md line 73 prescribe (`eval "$(python3 src/RimMandrake/Utils/game_instance.py env ArchSmall)"`) exports RIMFLOW_DRIVER_LOCK to ArchSmall's real lock (game_instance.env, line 410). This test copies that variable into its children, and its first `bridge take` (line 47) writes ArchSmall's real driver lock as FOUNDRY. The test never releases that take, so the real lock is left held for 'swap'. The sibling selftest_bridge_instance_key.py strips the same variables (lines 35-36); this one does not.
- Evidence: runtime-measurement, ran selftest_bridge_gate.py with RIMFLOW_DRIVER_LOCK set to a stand-in path under scratch: the test wrote that file (seat FOUNDRY, purpose swap, clone /Users/mandrake/dev/RimMandrake) and left it there; driver_lock.lock_path() returns RIMFLOW_DRIVER_LOCK before it checks RIMFLOW_LEDGER (lines 53-57)
- Why this class and action: the write is reproduced; the inheriting shell is the prescribed way to drive ArchSmall, so the input is ordinary; whether the leaked lock then blocks a live driver depends on owner_pid on WSL, which is COULD NOT LOOK here
- Smallest fix: Add RIMFLOW_DRIVER_LOCK, RM_GAME_INSTANCE, RM_INSTANCES_ROOT, GABP_SERVER_PORT and GABP_TOKEN to the excluded keys on line 28, as selftest_bridge_instance_key.py does.
- Cost of the change: touches lines; revert-commit; regression risk: a check that runs the test with RIMFLOW_DRIVER_LOCK set to a stand-in and asserts the stand-in was never written goes red today

```
        base = {k: v for k, v in os.environ.items() if k not in ("RIMFLOW_SEAT", "AGENT_SEAT", "CLAUDE_SESSION_ID")}
        base.update(RIMFLOW_LEDGER=os.path.join(tmp, "events.jsonl"), RIMFLOW_ITEMS=os.path.join(tmp, "items"),
                    RIMFLOW_PROBE="no-reading")
...
        rf("FOUNDRY", "bridge", "take", "--for", "swap")
```

### census-misses-tool-in-second-argument

- Reason and action: promise-not-kept, **fix**
- Where: `src/RimMandrake/bridgetools/selftest_bridge_caller_args.py`:109-113 (`calls_in`)
- Promise: ""Blind spots, by construction: tool names or keys built at run time (f-strings, **kwargs from a variable) are not checked; the count of such calls is printed, never folded into \"clean\".""
- Concrete case: UtilityCreatures/validation.py line 205 `_call(bridge, "jawa/spawn_pawn", kind="RM_UtilityDigger", ...)` sends `kind`, which JawaBenchArgGuard now refuses (the tool declares kindDef). The census skips it and does not count it, so once the 5 aerial mismatches are fixed the census prints '0 mismatch(es)' and exits 0 over 61 calls the companion refuses. In this unit, prove_stage_map.py's 19 `raw(s, "jawa/...")` calls are unseen the same way.
- Evidence: runtime-measurement, probe_census.py: on a planted file, `raw(s, "jawa/spawn_pawn", kind=...)` was neither checked nor counted, while `B.call("jawa/spawn_pawn", kind=...)` was reported; probe_census2.py counted 628 calls in 38 files with the tool literal in the second argument, 66 of their keywords undeclared, 61 of them in UtilityCreatures/validation.py (`_call(bridge, "jawa/spawn_pawn", kind=...)`, `jawa/clear_area minX`, `jawa/set_terrain_batch cells`)
- Smallest fix: In calls_in, also take a literal jawa/ string at args[1] when args[0] is not a string, with the keywords the local wrapper does not consume as the keys; failing that, count those calls in the 'not checked' figure.
- Cost of the change: touches function; revert-commit; regression risk: the census has no selftest of its own; a planted second-argument call with an undeclared key is the red-first test

```
        a0 = n.args[0]
        if not (isinstance(a0, ast.Constant) and isinstance(a0.value, str) and re.fullmatch(r"(?:%s)/[a-z0-9_]+" % PREFIXES, a0.value)):
            continue
```

### unregistered-items-are-dead

- Reason and action: dead, **fix**
- Where: `src/RimMandrake/bridgetools/load_session.py`:433-469, 472-495, 694-703 (`i_row5_xenotype, i_salt_crust`)
- Concrete case: Neither function is in ITEMS and nothing else names them; the comment says i_row5_xenotype 'does NOT run by default', but no non-default route exists. Both record under id A3, and both carry live-tool shapes (salt-crust paint, xenotype read) a later editor must keep correct for code nothing runs.
- Evidence: source-trace, grep -rIl of both names over the whole RimMandrake checkout (code, docs, skills, configs) finds them only in load_session.py; ITEMS (lines 690-719) is the only dispatch, with no flag, getattr or globals() lookup
- Smallest fix: Delete both functions and the comment's 'stays in this file' sentence; git keeps them.
- Cost of the change: touches function; revert-commit; regression risk: no test calls either function

```
def i_row5_xenotype(s, cfg):
...
def i_salt_crust(s, cfg):
...
    # measured live from Player.log. `i_row5_xenotype` stays in this file
    # because the read is now free and would turn "measured from the log" into
    # "measured from the pawn", but it does NOT run by default: a closed row
    # must not spend live time.
```


## Polish (reported once, not acted on alone)

- **apparel-wear-result-unread** at `src/RimMandrake/bridgetools/load_session.py`:623-630 (`i_art_rows`): The wear debug action's reply is never read, so a failed wear is shot and labelled 'WORN' (probe_art.py); missing evidence: what execute_debug_action replies for a def not loaded.
- **selftest-writes-into-checkout** at `src/RimMandrake/bridgetools/load_session.py`:1020-1024 (`selftest`): --selftest writes observed/0000-00-00_load_session.md into the checkout (not gitignored); same cause as the output-path line already filed in bridge_review/polish.md.
- **aborted-run-writes-no-ledger** at `src/RimMandrake/bridgetools/load_session.py`:1070-1074 (`main`): A census or readiness abort returns before ledger(), so the A0 FAIL row exists only on the terminal, not in the deliverable.
- **proc-reading-selftests-red-on-macos** at `src/RimMandrake/Utils/selftest_bridge_concurrency_guard.py`:44: This test (1 FAIL) and selftest_bridge_gate.py (5 FAIL) go red on the Mac because the code under them reads /proc; the games run on WSL and Windows.
- **guard-age-cutoff-overrides-live-writer** at `src/RimMandrake/Utils/bridge_concurrency_guard.py`:29, 146: UNENDED_S=900 drops an unended call even when writer_alive says its writer lives, so a >15 min call goes unguarded.
- **guard-skips-rows-without-pid** at `src/RimMandrake/Utils/bridge_concurrency_guard.py`:135: A start row with no pid is skipped as the caller's own, while the docstring says such a writer stays presumed alive; rimbridge_client always writes a pid.
- **guard-pid-compare-ignores-os** at `src/RimMandrake/Utils/bridge_concurrency_guard.py`:135: not handled: a Windows row whose pid equals this WSL process's pid is skipped as own; the row's os field is not compared.
- **stage-map-unrun-row-printed** at `src/RimMandrake/bridgetools/prove_stage_map.py`:194-232: With --rows R2 the R1 row is still printed, judged on the settlement stage alone, though --help says a row not run is not printed.
- **colony-holds-h3-cannot-fail** at `src/RimMandrake/bridgetools/prove_colony_holds.py`:55-56: H3 passes when paint_area answers; it never reads whether the station cell was in the area (selftest_stage_colony_holds covers the arithmetic offline).
- **prove-crash-exits-as-row-failed** at `src/RimMandrake/bridgetools/prove_colony_holds.py`:38-39: An uncaught KeyError on a failed map_info exits 1, the code these scripts give 'a row failed', not 2 'no verdict'; no consumer branching on it was found.
- **overlay-left-tuned-on-error** at `src/RimMandrake/bridgetools/prove_overlay_settings.py`:96-101: not handled: a CouldNotLook between the set and the revert leaves fallDamageMultiplier=2 live; the next run refuses with a named baseline message.
- **seabed-record-written-in-place** at `src/RimMandrake/bridgetools/prove_seabed_descent.py`:69-71: not handled: record() rewrites descent_proof.json with open('w'), so a --read during the write fails on partial JSON.
- **scene-mark-last-poll-reads-fail** at `src/RimMandrake/bridgetools/prove_scene_mark.py`:80-85: `waited < 19` reads FAIL when the dead driver's lock frees on the twentieth poll.

## Pedantic (2, never acted on)

- hardcoded-check-denominator; module-patch-not-restored
