# Bridge review verdicts

Finding numbers are from the two Significant lists in [00_synthesis.md](00_synthesis.md). The Python and C# lists each start at 1. Open low-impact findings are on [polish.md](polish.md).

## Python

| Finding | Verdict | Evidence |
| --- | --- | --- |
| 1 | FIXED b689d8709b47 | A planted large tick request rejected a misspelled key, carried its map guard and timeout, and returned the content envelope. |
| 2 | FIXED b689d8709b47 | A 90 s advance got a longer socket wait and restored the client timeout. A step with pauseFirst false used the legacy tool. |
| 3 | FIXED b689d8709b47 | A busy status read fell back for that call. The next status read recovered safe advance. |
| 4 | FIXED b689d8709b47 | The watchdog still called the worker terminator when the pause callback threw. |
| 5 | FIXED b689d8709b47 | Send and receive resets closed the connection and raised RimBridgeError. |
| 6 | FIXED b689d8709b47 | A completed same-tool journal row in the same second could not attest to a later lost call. Whole-second markers with an ambiguous match stay unresolved. |
| 7 | FIXED b689d8709b47 | A two-second settle budget gave the successive polls 2 s and 0.5 s rather than the caller's 600 s. |
| 8 | FIXED 980a871c9598 | A named second game selects port 5175 without a port override. |
| 9 | FIXED 980a871c9598 | A late reply leaves all current batch replies matched and the stream drained. |
| 10 | FIXED 980a871c9598 | A reconnect resolves a fresh endpoint token and uses a new transport. |
| 11 | FIXED 980a871c9598 | A lost open reply triggers cleanup. End-session can identify and drain a session whose process record is gone. |
| 12 | FIXED 980a871c9598 | A planted station restoration exception did not prevent the session, calm, socket or driver lock cleanup. |
| 13 | FIXED 980a871c9598 | A failed session status read raises COULD_NOT_LOOK and writes a run receipt. Start still resolves a lost reply by request ID. |
| 14 | FIXED 980a871c9598 | A receipt write fault releases resources for both open and attach. |
| 15 | FIXED 3cc27dffd970 | A failed stop or deploy cannot start a proof. The launcher uses the named game and its hold checks. |
| 16 | FIXED 3cc27dffd970 | A cropped or unreadable census, a moving or unpaused clock, stale deployed files, and unreadable game state no longer report a pass. |
| 17 | FIXED 3cc27dffd970 | Removed tools and arguments disappear from the snapshot. The staged hook finds changed argument lists and required flags. |
| 18 | FIXED a80b56ec9ccd | Equal generations on different games cannot transfer an inherited hold. A Windows Python fixture sees a planted Steve2 pipe stop through WSL. A forced release judged on an unreadable lock preserves a replacement holder. Steve1 userdata follows game selection. |
| 19 | FIXED a80b56ec9ccd | A driver's process identity and the pipe switch decide the lease. The def lint uses a private report and the requested tier. |
| 20 | FIXED a80b56ec9ccd | A different BENCH process cannot deploy. A blind driver lock refuses, and the owner hold still applies with the override flag. The Steve1 dry build selected D:\SteamLibrary. |
| 21 | FIXED a80b56ec9ccd | Invalid flat grant fields, duplicate keys and null expiry report LAPSED. The reader uses the selected game's userdata. |
| 22 | FIXED a80b56ec9ccd | The fake launcher recovers from an unreadable listener and process timestamp and never selects the default port for a named game. |
| 23 | FIXED a80b56ec9ccd | A held driver returns its refusal immediately. A transient game-info error cannot prove Playing ended. |
| 24 | FIXED a80b56ec9ccd | A fresh Steve1 copy cannot mask a stale shared inbox. Git or SSH blindness is returned as unreadable evidence. |
| 25 | FIXED 6bfd55f59698 | A Playing map is checked with map_info. A failed faction census does not score a pass, and the picture path unlocks rotation on exit. |
| 26 | Fixed in part (6bfd55f59698) | The latency and lineup regressions cover null fields, failed tool replies, and incomplete cleanup. LeaningScrub validation still calls the nonexistent `jawa/get_game_info`. The owner holds LeaningScrub. Its validation can switch to `rimworld/get_game_info` when that hold lifts. |

## C#

| Finding | Verdict | Evidence |
| --- | --- | --- |
| 1. Calm clear keep rules | Fixed (205732fcb3ec) | Two compiled arm callbacks saw neither keep on the original and saw both the requested definition and ID on the fix. Arm and rearm load their own keep sets before applying controls. |
| 2. Session take and overlays | Fixed (319a50f7a69a) | A compiled take fixture reproduced a journal left with the old driver. Taking the session moves the journal to the new driver, who can revert and read back the original value. |
| 3. Batch settings write guards | Fixed (205732fcb3ec) | The original callback overwrote an arbitrary static field. The fixed callback refused that write, CAMPAIGN and a second driver, journaled one settings write, and posted one mailbox request without replacing it while pending. The Python debt regression also proved a mailbox post previously looked like an owed settings restore. |
| 4. Profile cache after a load | Fixed (205732fcb3ec) | A compiled callback fixture stayed TEST for a hot hook and the first tool on a canonical replacement. With the fix both see CAMPAIGN at once, and a subsequent TEST replacement reads TEST. |
| 5. Rand trace arm | Fixed (205732fcb3ec) | The compiled run-lock and profile fixtures rejected arm and allowed read. The Python wiring test checks the same split. |
| 6. Unguarded ticks without `until` | Fixed (319a50f7a69a) | Both steppers now consult the existing clock owner and session before the optional condition branch. The compiled run-lock tests and Python wiring regression cover the shared guard and its two callers. |
| 7. Full tick count with a failed finish | Fixed (319a50f7a69a) | The compiled scorer used to pass 900 of 900 ticks with a map-change reason. It now reports UNMEASURED and keeps the reason. A condition can reduce the requested count only after a clean close. |
| 8. Unnamed vitals renewal | Fixed (319a50f7a69a) | The compiled renewal fixture retained a prior trigger on a second unnamed arm. It now starts a fresh latch, while the same named row can still renew. |
| 9. Tick wait elapsed time | Fixed (205732fcb3ec) | A dispatcher that took 350 ms per read previously needed ten 100 ms polls to spend a one-second wait budget. The compiled wait now charges dispatch time and reports wall elapsed time. |
| 10. Safe advance reply ownership | Fixed (319a50f7a69a) | A compiled dispatcher replaced a completed 11-tick run before its reply. The old code reported the new run's 99 ticks. Each reply now keeps its own run. A zero-wait call uses the standard 1,200 s run bound. |
| 11. Suite cancellation and cleanup | Fixed (319a50f7a69a) | The compiled blocked dispatcher answered cancellation within the 300 ms fixture window. The wiring checks keep clock ownership through SuiteEnd and read the tick in the main-thread callback. |
| 12. Calm lease across loads | Fixed (205732fcb3ec) | A compiled lease fixture restored the storyteller switch while identity was pending. CAMPAIGN kept it restored and ended the lease. TEST reapplied the profile at the original deadline. The calm profile suite passed all 11 checks and rejected the planted faults. |
| 13. Closing samples after an epoch change | Fixed (319a50f7a69a) | The compiled fixture stopped taking last samples from the replacement game and retained the closing tick of the old run. |
| 14. Partial settings type loads | Fixed (205732fcb3ec) | The compiled partial type-load fixture threw before the fix. The guard now short-circuits for settings subclasses and accepts settings types the runtime could load. |
| 15. Faction relation write path | Fixed (205732fcb3ec) | The older tool reached RimWorld's refusing setter on a goodwill pair. The Python wiring regression requires the established goodwill-aware setter and both mirror readings. |
| 16. Retained games and maps | Fixed (205732fcb3ec) | Compiled fixtures could collect the replaced map and abandoned label game after the fix. The awareness and TPS lifecycle keep weak identity. The static state census passed. |
| 17. Native load-stall threads | Fixed (205732fcb3ec) | A fixture of Unity Mono's null ProcessThread entries produced no rows. The compiled Windows collector found a busy native thread and its CPU time. |
| 18. Event journal epochs | Fixed (205732fcb3ec) | Compiled callbacks repeated old damage and destruction in a new game with the same IDs and tick. The new epoch starts both journals fresh. |
| 19. Concurrent log drain | Fixed (205732fcb3ec) | Against SteveDesktop's Verse queue the callback read during a write before the fix. It now reports the held lock and reads both entries once the writer releases it. |
| 20. Null texture flood | Fixed (205732fcb3ec), follow-up a9406f6a7592 | A compiled fixture exercised 19,519 null calls. The original walked 19,519 stacks. The fixed callback walked one and counted the other 19,518 as unsampled. CAMPAIGN and unknown save identity disable recording. The follow-up counts a finalized TEST game once its identity is known. |
| 21. Raid origin context | Fixed (205732fcb3ec) | The Python regression found no context around the original TryExecute. The new scope closes even on a worker exception. The compiled awareness suite exercises recording through a bridge scope. |

## Live checks

UNRUN. The offline build and tests used SteveDesktop. A live check here needs the companion deployed to the chosen scratch game and its driver lock held. This review run was authorized only for offline work. The recorded raid pause also applies to finding 21. The commands below are for a later authorized sitting.

**UNRUN — Python review live admission.** The earlier run refreshed both SteveDesktop host facts and dry-ran the queue admission. It returned CANNOT because this item has no registered live proof. Both commands below are read or dry admission steps.

```sh
python3 src/RimMandrake/Utils/testq/host_facts.py refresh
python3 src/RimMandrake/Utils/testq/testq.py ask RIMMANDRAKE_FIX_BRIDGE_FAULTS_GEMINI_DEEP_REVIEW_FOUND_SIGNIFICANT_ONES --purpose fix --by BENCH --sha b689d8709b47 --dry
```

The commands use a Windows-readable checkout at the landed revision. `br` abbreviates the Windows Python client below. Use values from the scratch fixture for the uppercase shell variables.

```bash
br() { python.exe src/RimMandrake/Utils/rimbridge_client.py --yes-i-know-this-is-live --call "$@"; }
```

- **UNRUN — 1 and 12.** On the scratch map, read each kept and unkept target before and after `br jawa/calm_profile --json "$KEEP_ARM_JSON"`. Supply `action=arm`, the driver's name and a `spec` with `clear`, `keepDefs` and `keepIds`. Use `br jawa/list_things --json '{"includePawns":true}'` and `br jawa/weather_get` for read-back. For the lease check, arm without clearing, then `br rimworld/load_game --json "$CANONICAL_COPY_JSON"` and immediately read `br jawa/calm_profile --json '{"action":"read"}'` and `br jawa/debug_settings --json '{"action":"list"}'`. The save is a renamed scratch copy. Run `python.exe src/RimMandrake/bridgetools/prove_calm_profile.py --game Steve1` for the separate same-profile rearm check.
- **UNRUN — 2.** Start an overlay with `br jawa/session --json "$OVERLAY_OPEN_JSON"`, take it with `br jawa/session --json "$TAKE_JSON"` after the original driver exits, abort as the new driver with `br jawa/session --json "$ABORT_JSON"`, then read the original setting with `br jawa/mod_settings_field --json "$SETTING_GET_JSON"`.
- **UNRUN — 3, 5 and 14.** Use `br jawa/mod_settings_fields --json "$BATCH_SET_JSON"` on the same setting under TEST and CAMPAIGN, with the proper driver and a second driver. In TEST, check close restores the original and that an actual loaded probe consumes its one request and increments `serial`. Use `br jawa/mod_settings_field --json "$SETTING_SET_JSON"` on a settings subclass and on a supported static settings type with a missing soft dependency. During a running scene or on the CAMPAIGN copy, use `br jawa/rand_trace --json '{"action":"arm"}'` and `br jawa/rand_trace --json '{"action":"read"}'` to compare refusal and read.
- **UNRUN — 4.** Run `python.exe src/RimMandrake/bridgetools/prove_canonical_guard.py` on a scratch game, with `br jawa/companion_handshake` immediately after the replacement reaches Playing. The offline compiled fixture covers the earlier hook before the first bridge call.
- **UNRUN — 6 and 11.** With a scratch session open and then again while a scratch suite owns the clock, use `br jawa/safe_advance --json '{"action":"start","ticks":1,"timeoutMs":0}'` and `br jawa/run_scenes --json "$SUITE_JSON"` without `until`. Use a suite with delayed `SuiteEnd` for the cleanup case. Cancel the first RPC during a blocked dispatch and repeat the advance before and after cleanup.
- **UNRUN — 7, 8, 9, 10 and 13.** Use `br jawa/run_scenes --json "$FAULT_ON_FINAL_TICK_JSON"` on a scratch suite with a fault on its final tick. Use `br jawa/vitals --json '{"action":"arm"}'` twice with a trigger between arms. Run `br jawa/safe_advance --json '{"action":"start","ticks":1,"timeoutMs":0}'` with a second advance scheduled after completion, and `br jawa/scene_slice --json "$SLICE_JSON"` across a scratch reload. `br jawa/order_pawn --json "$WAIT_TICKS_JSON"` on a slow scratch map measures an in-game tick wait.
- **UNRUN — 15.** Use `br jawa/set_faction_relation --json "$RELATION_KIND_JSON"` and `br jawa/set_faction_relation --json "$RELATION_KIND_AND_GOODWILL_JSON"` on a goodwill-bearing pair in a scratch save. Read both directions with `br jawa/faction_relations_get --json "$RELATION_PAIR_JSON"` and read `br jawa/drain_log --json '{"errorsOnly":true}'`. Restore the scratch save.
- **UNRUN — 16, 17, 18 and 19.** After a scratch reload, use `br jawa/tps_report` and check that game-scoped readings name the new game. Run `python.exe src/RimMandrake/bridgetools/prove_load_stall_probe.py` for the two native thread readings. Use `br jawa/damage_log --json '{"action":"status"}'` and `br jawa/thing_lineage --json "$REUSED_THING_IDS_JSON"` before and after a scratch reload with repeated IDs. Use `br jawa/drain_log` while a test writer holds the log lock and after it releases it.
- **UNRUN — 20.** Reproduce the same draw flood with the probe enabled and disabled. Use `br jawa/nulltex_probe --json '{"action":"get"}'` and `python.exe src/RimMandrake/bridgetools/nulltex_probe.py --live A1` to read total null calls and sampled stacks. During the CAMPAIGN case, the probe must report `armed=false`. Captures made before identity is known come from the separate load log.
- **UNRUN — 21.** After the raid pause is lifted, use `br jawa/fire_raid --json "$SCRATCH_RAID_JSON"`, then `br jawa/incident_journal` and `br jawa/pawn_origin --json "$ARRIVED_PAWN_JSON"`. The incident should have root `bridge:jawa/fire_raid` and the arriving pawn should have confirmed indirect involvement.
