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

Run 2026-12-02 on ArchSmall, item RIMMANDRAKE_RUN_UNRUN_LIVE_CHECKS_OF_BRIDGE_REVIEW_FIXES. The companion was built at
63469961b5d5 (`build.py --gm --apply`) and deployed before launch. The list had 21 mods, all five expansions included.
Each check ran on a quicktest map or on two scratch saves made from it: `blc_test` (TEST) and its copy
`CANONICAL_blc_campaign`, which the companion reads as CAMPAIGN. The scripts and their logs are in
`D:\ClaudeWork\scratch\bridge_live_checks` (agent storage, not committed). The driver lock was held throughout.

**NOT NEEDED — Python review live admission.** The queue admission was the route to a game. This sitting held the
ArchSmall driver lock itself, so no queue admission was needed.

- **PASS — 1 and 12.** First arm with `clear`, `keepDefs=Cougar` and `keepIds=Warg21219`: both Cougars and Warg21219
  stayed and Warg21220 was cleared. The second arm used its own keep set (`keepDefs=Warg`): both Cougars were cleared
  and Warg21219 stayed. Lease: with the profile armed in TEST (storyteller switch off), a load of the CAMPAIGN copy ended
  the lease. `leaseEnd` read "re-arm refused: calm controls are off in CAMPAIGN". The first read on the next TEST load
  showed `armed=false` and `enableStoryteller=true`. A TEST reload re-armed the profile on the new game
  (`rearmPolicy` test, switch off). `prove_calm_profile.py --game ArchSmall`: 7 PASS, 0 FAIL. No bridge reader of the
  switch is allowed under CAMPAIGN, so the value during the CAMPAIGN load itself is UNMEASURED. The reading comes from
  the first TEST load after it.
- **PASS — 2.** A opened a session with an overlay that set `slimeSlipEnabled` False. B took the session from A and
  aborted it. The value read back True, the original. A new session by C could overlay the same field and close
  cleanly, with no NOT_THE_DRIVER wedge.
- **PASS — 3, 5 and 14.** In TEST, the session driver's batch set worked. A second driver got NOT_THE_DRIVER.
  `Verse.DebugSettings.godMode` and the probe's `result` field were refused. Close restored the original value. Each
  post of the GimmeSomeSlack probe mailbox was consumed once (`serial` 0 → 1 → 2, `request` emptied). There was no
  further service after 3 more ticks. The mailbox is serviced every frame, so the "pending" case did not arise. In
  CAMPAIGN, the batch set, the single set and `rand_trace` arm were refused, and the batch read and `rand_trace` read
  worked. During a live `scene_slice` run, `rand_trace` arm was refused RUN_ACTIVE and read was allowed. `set` on the
  ModSettings subclass `GimmeSomeSlackSettings.tangles` succeeded, and close put it back. COULD NOT LOOK: a settings
  type in an assembly with a missing soft dependency. No assembly on this list fails a partial type load. The offline
  fixture covers that case.
- **PASS — 4.** `prove_canonical_guard.py`: 3 PASS. Strict case: TEST, then `quiet_site` read to warm the cache, then
  a load of the CAMPAIGN copy. The first tool at Playing was refused "loaded save 'CANONICAL_blc_campaign' is a listed
  canonical save: campaign". The next TEST load's first tool ran in TEST.
- **PASS — 6, and 11 without a suite.** With a session open, `safe_advance` (no `until`) and `run_scenes` were
  refused "a session is open". During a live `scene_slice` run, both were refused RUN_ACTIVE. With nothing open, the
  control `run_scenes` reached "Type not found". COULD NOT LOOK — the suite parts of 11 (SuiteEnd ordering, and a
  cancelled RPC during a blocked dispatch). No `[RMTest]` suite is loaded on this list. The only suite is
  ExplosiveKnockback's RM_PROOFS build. Next command: deploy that proof build, then
  `python.exe src/RimMandrake/ExplosiveKnockback/knockback_runner.py`.
- **COULD NOT LOOK — 7.** A fault on a suite's final tick needs a `[RMTest]` suite. None is loaded on this list (as
  above).
- **PASS — 8, 9, 10 and 13.**
  - 8: the first unnamed arm, then a hostile Megaspider arrival, latched seq 3 ("arrived"). A second unnamed arm started
    a fresh latch, seq 4 ("present at arm"). A same-row renew of `blc_row` kept count 2 after a second arrival.
  - 9: a concurrent `safe_advance` with `frameBudgetMs=200` made the frames slow. `order_pawn` with
    `timeoutSeconds=2` and `waitTicks=1000000` ended on the wall bound after 8 polls, 3089 ms of client wall time in
    all. The old accounting needed 20 polls, about 7 s.
  - 10: a zero-wait start of 11 ticks replied `requested 11`. The next start of 99 ticks replied
    `requested 99, executed 99`. The 1,200 s bound of a zero-wait run is not in the reply, so it is UNMEASURED live.
  - 13: `scene_slice` running at tick 71, then a reload of `blc_test` (tick 3). The run closed with `state epoch`,
    `tickTo 72` and `endTick 72`. That is the old game's closing tick, not the new game's 3.
- **PASS — 15.** `set_faction_relation` OutlanderCivil `kind=Hostile` alone: both directions read Hostile (0). Then
  `kind=Ally goodwill=80`: both directions read Ally (80). `drain_log errorsOnly` showed no new line.
- **PASS — 16, 17 and 18. 19 in part.**
  - 16: after a reload, the TPS record wrote a `game` line that named the new game (game 35, save `blc_test`,
    ticksGame 2). The handshake epoch moved 33 → 34.
  - 17: `jawa/load_stall_probe` `topThreads` returned 8 native rows with cpuSeconds. `prove_load_stall_probe.py` then
    died in its own delta step on `KeyError('state')`, because the native rows carry no state. That was a fault of the
    check, not of the fix. It was repaired test first (`selftest_prove_load_stall_probe.py`, red on the import, then
    green). The repaired script was shown on ArchSmall: "thread 52804: +26.9s" over 30 s.
  - 18: a colonist was damaged and a ComponentIndustrial stack was destroyed at tick 3. Before the reload,
    `damage_log` had the event and `thing_lineage` had `destroy`. After a reload of the same save (same ids, same tick),
    `damage_log` was empty at epoch 34. The lineage showed the item present, with no events.
  - 19: `drain_log` read 54 of 301 messages. COULD NOT LOOK: the case where a writer holds `Verse.Log`'s lock. No
    tool can hold that lock on a live game. The offline fixture covers that case.
- **PASS — 20, in part.** In TEST the probe read `installed=true, armed=true`, and its selftest captured the stack of
  its own deliberate null call. On the CAMPAIGN copy it read `armed=false`. On the next TEST load it read `armed=true`.
  COULD NOT LOOK: the flood, with the probe enabled and disabled. The flood source (RimThemes' animated menu background)
  is not on this list. 0 null calls were seen.
- **UNRUN — 21.** After the raid pause is lifted, use `br jawa/fire_raid --json "$SCRATCH_RAID_JSON"`, then `br jawa/incident_journal` and `br jawa/pawn_origin --json "$ARRIVED_PAWN_JSON"`. The incident should have root `bridge:jawa/fire_raid` and the arriving pawn should have confirmed indirect involvement.
