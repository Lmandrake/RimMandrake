# Graffiti 0.1.0: an adversary predicts how its pipeline run can fail

Item `RIMMANDRAKE_REVIEW_PREPARED_GRAFFITI_ADVERSARIALLY_PREDICT_FAILURES`. Written 2026-12-05 between 2:30 AM and
3:30 AM PST by one Opus 5.5 run that did not write Graffiti or its preparation. Read against origin/main `82d07b95f1`.
No live game was used. Each reading is one of three: **SAFE** (a probe shows that the failure will not happen, or that
the bundle's own plan removes it), **WILL FAIL** (a probe shows that it will happen as things stand), **UNMEASURED** (no
offline probe can decide it). A WILL FAIL that this run repaired says so.

## The answer in one paragraph

Graffiti repeats Ignition's most costly trap, for a different reason. Ignition's checks shared one staging file and a
wide declaration. Graffiti's checks share three hub files in the mod itself: `Filth_Mark`, `GraffitiSocial` and the
kernel `RM_GraffitiKernel`. Ten typical fixes went through the real change relation with the planned re-key. The median
fix sends back **31 of 31 checks, all 5 scenarios**. A call graph by unique member name agrees that 21 to 31 checks reach
each hub fix, so the coupling is real and no key can remove it. Only a leaf fix (a job giver, a Harmony hook, the raid
pressure clock) sends back 2 or 3 checks in 1 or 2 scenarios. So the re-key of bundle step 2 is still needed (today a C#
change relates to no check), but it does not make reruns cheap. The order of the work decides the cost: every hub fix
before the counted pass. The probes also found one fault in the relation (a stale PASS, repaired in this run), two
refusals that the bundle did not name (repaired in its text), and one planned second full pass.

## Counts

| reading | predictions |
|---|---|
| SAFE | 13 |
| WILL FAIL, repaired in this run | 5 |
| WILL FAIL, left to its owner | 4 |
| UNMEASURED | 4 |
| total | 26 |

## The predictions, by stage

### Launch and holds

| prediction | from | probe | reading |
|---|---|---|---|
| The hold readers disagree, so a lift does not take | `readiness.md` row "Owner hold", 11:40 PM 12-04 | `./pipe why Graffiti`, `maturation.py next Graffiti`, `mod_owner_hold.py show`, 2:40 AM | **SAFE**: all three read the same OFF by pipe (act ct_000633). Readiness text repaired. |
| The Conductor's hold lines of 2026-11-18 on stages 3, 4+5 and 6 refuse each stage exit after `./pipe on` | `journal.md`, three "kind hold" lines of 10:22 AM 2026-11-18 ("until the Wednesday 2026-11-18 token resets"), no release | `maturation.py next Graffiti`: "refused hold" | **WILL FAIL, left to its owner**: the gate asks for "a CONDUCTOR INTERVENED line of kind release" (`maturation.py` line 1106). A helper does not write the Conductor's words. Smallest act: the Conductor writes three release lines. |
| The Dispatch tick launches blind-cycle work on Graffiti beside the bundle worker, two writers on `test_table.json` | `maturation.py next`: "launch: none: blind cycle 2 is blocked"; the blocks are the hold and `L1_TRIBUTE_RIVAL_BAND`, which bundle step 5 also settles | none without writing the Conductor's release lines | **UNMEASURED**. Look first at what `maturation.py next Graffiti` would launch the moment the holds are released and the pipe is on. |

### The bundle's build and offline tests

| prediction | from | probe | reading |
|---|---|---|---|
| The re-key of step 2 makes reruns small | `readiness.md` row "Declarations": "Repaired by bundle step 2" | replay of 10 fixes through the real `rerun_relation.py` (`replay/`) | **WILL FAIL, repaired** (the claim): the median fix sends back 31 of 31. The readiness row and `read_keys_plan.md` now say so. |
| The builder narrows the keys to cut the count (members without the type name, or the parts moved to `exercises`) and a stale PASS follows | the same pressure narrowed Ignition's `reads` on 12-04 (c3c3acdd) | replay of the four key forms against a call graph by unique name (`replay/truth.py`) | **WILL FAIL if taken, repaired**: members without types miss 120 relations; `exercises` misses 40 or 160. `read_keys_plan.md` now says keep the type names and keep `reads`. |
| The relation itself misses a relation in the planned form | the call graph: `Filth_Mark.MakeMark` calls `GraffitiSocial.Notify_WentOver`, and `sc_weathered_raid_mark` declares `GraffitiSocial.cs` by other parts | the replay: a change of `Notify_WentOver` left that check untouched; a check that declared no part of the file reran | **WILL FAIL, repaired** in `rerun_relation.py` (below). After the repair the replay finds 0 missed relations. |
| A DLL rebuilt in a later commit than its source sends back more than the source change | `simulation.md`, finding on 2cf6a73d ("recompiled into the DLL, related whole") | the replay with the `.srchash` line left stale | **SAFE** for Graffiti: the same counts both ways (the hub fixes are 31 either way). |
| An edit of a scene's own `decide()` keeps the old PASS (finding F1) | `simulation.md` F1; `rerun_relation.own_scripts` (a84c6594b5) | `sim/test_replay.py --strict` | **SAFE**: PASS, 0 of 5 fail. A scene module named for its scenario is read whole for each check of that scenario, so one scene edit sends back one scenario (6 to 8 checks). |
| The offline test `T_MSG_COUNTERS_RESET` stays red | its file `selftest_graffiti_message_counters.py` is absent on main | `ls` | **SAFE** as planned: bundle step 3 writes it. |
| An edit of a shared harness helper in `validation.py` sends back every check, many times | Ignition: the scenes changed in 26 commits on 12-04 (`adversary.md` Part 3) | none: the harness is not split yet | **UNMEASURED**. Expect it; batch harness edits like hub fixes. |

### The blind challenge exit (Stages 4 and 5)

| prediction | from | probe | reading |
|---|---|---|---|
| The certificate refuses on 5 offline deciders never seen red and 4 runs on an old build | `maturation.py next` | `judge_certificate.certify('.', 'Graffiti')` | **SAFE** as planned: 7 of 7 refused bars are exactly bundle step 8's list. |
| The Stage 6 certificate refuses two deciders whose rows read PASS on an empty game | `judge_certificate.py` runs `asks_on_empty_game` only `to="in_game"` (line 819) | `certify(..., to="in_game")`; `scene_empty_game.py --suite validation.py` | **WILL FAIL, repaired** in bundle step 8's text: `site_ready_spree_wall`, `site_ready_beauty_pair` (and `site_ready_forced_paint`, `site_ready_mental_break`) read PASS with nothing on the map. The bundle had not named them. |
| The scene modules of step 2 lose the empty-game adapter | `_asks_on_empty_game` reads a file only through a module-level modcheck suite | code read | **WILL FAIL if a module has no suite, repaired** in bundle step 2's text. |
| A judge's refusal sends nothing back, because the judge briefs read UNTESTED | `readiness.md` row "Judge briefs" | `refusal_contract.status` for `blind_round`, `live_game`, `code_fix`, `repaired_check` | **WILL FAIL, left to its owner**: all four read UNTESTED. `RIMMANDRAKE_CALIBRATE_JUDGE_BRIEFS_THEN_BUILD_IGNITION_AT_RESET` owns the calibration runs. |
| Lane 1 row `L1_TRIBUTE_RIVAL_BAND` holds the cycle 2 exit | `maturation.py next` | the same | **WILL FAIL until step 5, left to the bundle**: step 5 settles it, and a reader of the fix writes the row. |

### The live plan and the live gate

| prediction | from | probe | reading |
|---|---|---|---|
| `live_plan.py check` refuses | the plan names 9 checks that the table does not hold | `live_plan.py check Graffiti`, `report_cards.py live-gate Graffiti` | **SAFE** as planned: both refuse by naming exactly the checks of bundle step 3. |
| The raid pause stops a scenario | 5 rows carry `stages_raid` today | `live_plan.md`; the plan sends no raid | **SAFE** as planned, once step 3 takes `stages_raid` off the rows. Read `raid_pause.py show` against the table after the build. |

### In-game acceptance (Stage 6)

| prediction | from | probe | reading |
|---|---|---|---|
| The batch-fix gate (6a0084964b) holds the counted pass for good on the bundle's tickets that wait for the live pass or the walk | `GRAFFITI_SUITE_DIAGNOSE_QUIET_KILLS`, `RIMMANDRAKE_REFUSE_HIDDEN_FACE_PAINT_ORDER_OUTLIVED_ITS_WALL`, `GRAFFITI_PUNK_ART_REVIEW_1` stay open by plan | code read of `maturation.open_fix_set` | **SAFE**: only tickets caused by the mod's own visits, or cited by a failed visit line, hold the pass. |
| The fix of `Filth_Mark.ExposeData` after the live pass voids the whole pass | bundle step 4: "expect the live row to read red first, then fix in the batch after the live pass" | the replay: 31 of 31, 5 scenarios | **WILL FAIL, left to its owner**: this order plans a second full pass. Bundle step 4 now names the cost and the alternative (the guard in the bundle, before the counted pass). The choice is the Conductor's, because it touches the order rule of the live tests. |
| A message count carries over from an earlier game in the same process | `GraffitiSocial.messagesSent`, `messagesKept` are static | code read | **SAFE** as planned: bundle step 3 resets them, test first. |
| Other static state leaks from one scenario into the next | static fields in `Source/` | grep: `RM_GraffitiStage.oldWeather` and `smearOver` change how a mark draws, and no scene sets them; the settings scene restores each switch in `finally` | **SAFE**. |
| A Harmony patch binds nothing on RimWorld 1.7 | bundle step 7 adds 1.7; the mod has never loaded on 1.7 | the 7 targets read in RimSage 1.7 | **SAFE** for the targets (names and arguments match). The DLL's build against the 1.7 assemblies is **UNMEASURED**. |
| No free 1.7 game | `readiness.md` row "Game version" | `game_lock.py query all`, 2:58 AM | **SAFE**: ArchBig and ArchSmall FREE (ArchSmall is 1.6; after step 7 the visit needs ArchBig or a Steve game). |
| A picture fault reaches his walk after every row is green | Ignition: two faults that his 5-minute look named, with 17 of 17 green in four passes | `plan.md` has no `Early look:` line; half of Graffiti's bars are pictures (`punk_register`, `no_english`, `not_dirt`, `reads_at_play_zoom`) | **UNMEASURED**. Recommended: the Designer adds the `Early look:` line (design text runs while Graffiti is OFF). |
| The counted pass is the first contact of 9 new checks and 4 new probes with the game | bundle steps 3 and 4; Ignition's live passes 1 to 3 found 7 faults at first contact | none offline | **UNMEASURED**. Expect scene repairs in the first pass; each repair sends back its own scenario. |

### His walk

| prediction | from | probe | reading |
|---|---|---|---|
| No walk station shows the art | no `version/walk_stage.json` | `ls` | **SAFE** as planned: bundle step 10 adds the gallery grid after an art judge. |

## The finding that matters most: what one fix sends back

The measurement asked for by the brief. The method is in `replay/replay_graffiti.py`: the 31 live checks of
`read_keys_plan.md` become a test table; each fix is one real commit in a throwaway clone; the real `Relation.touches`
answers each check.

| fix | form of the plan (types first, `reads`) | members only, `reads` | types first, `exercises` | members only, `exercises` | call graph by unique name |
|---|---|---|---|---|---|
| `Filth_Mark.RebuildSigilMats` | 31 | 27 | 21 | 17 | 31 |
| `Filth_Mark.ExposeData` | 31 | 18 | 21 | 8 | 21 |
| `RM_GraffitiKernel.ReactionOf` | 31 | 11 | 24 | 4 | 27 |
| `RM_GraffitiKernel.PressurePoints` | 31 | 8 | 24 | 1 | 25 |
| `RM_GraffitiKernel.MarkBeauty` | 31 | 9 | 24 | 2 | 28 |
| `RM_GraffitiKernel.WeatherFade` | 31 | 8 | 24 | 1 | 31 |
| `GraffitiSocial.Notify_WentOver` | 30 (31 after the repair) | 16 | 15 (16 after) | 1 | 31 |
| `GameComponent_RaiderPressure.FireReturn` | 3 | 3 | 3 | 3 | 3 |
| `JobGiver_AnswerMark.TryGiveJob` | 2 | 2 | 2 | 2 | 2 |
| `BreachBiasHookMod.FindEligibleBuildingNear` | 2 | 2 | 2 | 2 | 2 |
| median | **31** | 8.5 | 21 | 2 | 26 |
| relations missed against the call graph | 1, then 0 after the repair | 120 | 41, then 40 | 160 | (the reference) |

The call graph follows a name only when one member of the whole mod carries it, so it under-counts calls through shared
names such as `TryGiveJob` and `ExposeData`. It is a floor for what is truly reached, not a ceiling.

So: **one typical fix sends back 31 of 31 checks and all 5 scenarios.** Ignition's figure was 17 of 17. A pass of the 5
dense scenarios is the unit of cost. Its length is UNMEASURED; Ignition's pass of 10 scenarios took 55 to 58 scene
minutes.

## How the pipeline was made wrong, and what was repaired

- **A key plan was called a repair without a count.** `readiness.md` said "Repaired by bundle step 2". The plan was
  checked for missing member names (0 missing, 3 planted fakes caught), but nobody replayed a fix through the relation
  to see what the keys buy. A type name in `F.cs::Type,member` reaches the whole type, so the member names after it
  narrow nothing. Repaired: the readiness row and `read_keys_plan.md` carry the measurement. Lesson filed.
- **The relation could relate less when a check declared more.** `part_hits` followed only the calls inside a
  part-declared file, while a file the check did not declare at all related whole. That is a fault of the narrowing
  feature: it was added after the safe whole-file rule, and no test asked that declaring more never relates less.
  Repaired in `src/RimMandrake/rimflow/rerun_relation.py`: a part-declared file also holds what the check's other
  declared C# names in it, as `~` does. Engine-called members keep the old rule. The test
  `part-file-follows-what-the-other-declared-csharp-calls` was red on the parent and is green on the fix; the promise is
  on `design/specs/2026-11-21-rerun-only-related/boundary.md`. On today's tables the set of checks to rerun did not move
  for Ignition (17), FlowWorks or Pyrelands; Ignition's reasons gain the sky change `HeatAshSky.UpdateSky` that the old
  relation missed. Landed at `c6606f53f9`. Its sealed fresh read (`fresh_reader.py read --fix c6606f53f9`, 2026-12-05
  3:08 AM PST) found no fault in `rerun_relation.py` and one test gap: a call chain over three part-declared files. The
  reader added that case at `b19e9d8360`; the selftest reads 0 of 185 failed. The read is over.
- **A certificate clause that runs at one stage only was read at another.** `asks_on_empty_game` runs only for the
  Stage 6 certificate, so the readiness pass read the blind-exit refusals and missed it in the bundle's step list.
  Repaired in bundle steps 2 and 8.
- **The bundle plans a known red row, fixed after the counted pass, in a hub file.** Ignition's adversary found that every
  void of 12-04 came from a source open before the pass started. Bundle step 4 repeats that shape. Not repaired: the
  choice touches the order rule of the live tests. It is named in the bundle for the Conductor.

## Where to look next

1. What the Dispatch tick launches on Graffiti in the minute that the Conductor's three holds are released and the pipe
   is on, while the bundle worker holds the same files. Read `maturation.py next Graffiti` then, before the worker starts.
2. The split of `validation.py` into scene modules: list the harness helpers that every scene calls. Each one is a hub
   like `Filth_Mark`; an edit there sends back all 5 scenarios.
3. The other mods that declare C# parts in `exercises` (Ignition 65 parts with no `~`, FlowWorks 16, Pyrelands 224): the
   list is trusted there. Run `replay/truth.py`'s call graph against their declarations; the Graffiti replay found 40 to
   160 misses in that form.
4. Graffiti's `Early look:` line, before the first live run.
5. The DLL's first build against the 1.7 assemblies (bundle step 7), before any game run.
6. The judge brief calibration: until it runs, no judge refusal sends Graffiti's work back.
