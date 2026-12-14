# Why LeaningScrub has no in-game verdict row after 26 hours of range rehearsals (study, 2026-12-14)

Line: `RIMMANDRAKE_STUDY_WHY_LEANINGSCRUB_HAS_NO_IN_GAME_ROW_AFTER` (a fresh reader; it changed no mod, pipeline code or
gate). Subject: `RIMMANDRAKE_DRIVE_LEANINGSCRUB_IN_GAME_ACCEPTANCE_VISIT_ONE`, LeaningScrub 0.1.0, Stage 6, visit 1, Steve1.
Readings were taken 2026-12-14 between 5:15 and 5:35 AM PST. Rehearsal 53 was still staging then; its result is not in
this page.

## Sources read

- The stdout of every rehearsal, kept by `waitalive.py` on SteveDesktop:
  `/mnt/d/RimTest/data/waitalive/rm-detached-bench-rimmandrake-drive-leaningscrub-in-game-a-1797158619/ls_v1_rehearse{1..46}/out`
  and `.../rm-detached-bench-rimmandrake-drive-leaningscrub-in-game-a-1797186343/{lscrub_rehearse47,lscrub_rehearse47b,r47c..r47h,r48,r49,r50,r51,r51b,r52,r53}/out`
  (the one-pass outs of r49, r50 and r51b are about 1 GB each; the record JSON is most of that).
- The item's 37 ledger events (`rimflow show`), `design/concepts/LeaningScrub/version/in_game/visit_1/SUMMARY.md` in the
  driver clone, the committed gate summaries (`git show <sha>:design/concepts/LeaningScrub/version/range_rehearsal.json`).
- Code: `src/RimMandrake/Utils/scene_range.py` (`rehearse`, `record_reading`), `src/RimMandrake/Utils/range_live.py`
  (`main`, `read_gate`), `src/RimMandrake/Utils/scene_cast.py`. Pages: `design/specs/2026-12-10-quiet-range/boundary.md`,
  `design/specs/2026-12-12-range-check-acceptance/boundary.md`.
- `skills/test-pilot-sitting/SKILL.md`, which the brief names, does not exist in this clone.

## Numbering

The brief counts "rehearsals 13 to 53". The out folders show 61 attempts: `ls_v1_rehearse1`..`46`, eight attempts of 47
(`lscrub_rehearse47`, `47b`, `r47c`..`r47h`), then `r48`, `r49`, `r50`, `r51`, `r51b`, `r52`, `r53` [measured]. This page
covers all 60 finished attempts. They ran from 2026-12-13 02:57 to 2026-12-14 04:45 PST; their summed run time is 902
minutes (15.0 h) of the 26 h [measured: `spec.json` mtime to `out` mtime].

Two eras matter:

- **Stop-at-first-fault, r1 to r48.** Each attempt ended at its first fault. An attempt took 0 to 21 minutes, rising as
  it got further (3 min at r6..r17, 16 to 19 min at r39..r48) [measured].
- **One pass, r49 to r52** (after c7e479e279, 2026-12-13 17:36): each pass stages and reads every scene and lists every
  fault. A pass took 64, 136, 153 and 76 minutes (r52 stopped poisoned) [measured]. Reads are most of it: r50's seven
  scene wall times sum to 103 of its 136 minutes, because every read starts with a load of the 115 MB range save
  [measured: `wall_seconds` in the r50 record; save size `du`].

## What the visit actually waits for

- `range_live.py visit` needs `read_gate(purpose='visit')` to read FIXTURE_READY. In `scene_range.record_reading`, the
  visit purpose does **not** need any bar reading. It needs: every scene staged, the fingerprint current, a confirmed
  save, and **eleven clean nulls**: `null`, `null_before_save`, `null_before_first_scene`, seven `null_after_load` (one
  per scene) and `null_after_final_load`, each over all 24 maps of the save [measured: code lines 417-456; 24 maps in the
  r51b summary].
- One interferer anywhere (one downed pawn, one new apparel item, one log error) on any of the 24 maps in any of the 11
  nulls refuses the whole range, so all 80 checks wait.
- The fingerprint is one hash over every scene module. A fix to one scene's module makes all seven scenes stale
  (`boundary.md`: "The range reader also hashes ... scene modules and their repo imports").
- Over the four one-pass rehearsals, the records hold **0 bar readings with a value of 126 bar slots**. The only
  recorded values are sweetline_economy's 14 bars read UNMEASURED, in r50 and in r51b [measured: grep of `"value":` over
  each whole out file]. Every other scene's read raised before it returned readings.
- `visit_1/rows.jsonl` holds 2 rows, both UNMEASURED / COULD NOT LOOK, from the ArchBig share
  (`RIMMANDRAKE_DRIVE_LEANINGSCRUB_IN_GAME_VISIT_ONE_SHARE_FIVE`); there are 0 PASS or FAIL rows [measured].

## 1. The trend

### Root causes, attempt by attempt

A one-pass list repeats one root in every later restore (r51b lists 15 faults from 2 roots). The table counts roots. The
class is the driver's or the record's own class.

| attempts | root | class | family | needs the whole range? |
|---|---|---|---|---|
| r1 | `rimworld/get_game_info` has no payload `success` | HARNESS | other: instrument contract | no (prep) |
| r2 | a load reads saved ticks + 1 | HARNESS | reload | no (prep) |
| r3 | vanilla load wipes 1058 filth under non-Standable things | HARNESS | reload | no (prep) |
| r4 | `jawa/get_defs` has no `hidden` field | HARNESS | other: instrument contract | no (prep) |
| r5 | "loaded LS payload missing after actual addition" | HARNESS [guess ~70%] | other: instrument contract | no (prep) |
| r6, r7 | Grellspine needs polluted soil; Grellbush needs fertility 0.7 | SITE | other: def or terrain fact | no |
| r8 | a mech cast member has no Food need | HARNESS | other: staging code | no |
| r9 | generated maps bring flying wildlife | SITE | random: generated wildlife | no |
| r10, r13, r14 | rect, alias and cell-tuple argument shapes | HARNESS | other: staging code | no |
| r11 | random colonist with Hauling disabled | HARNESS | random: generated cast | no |
| r12 | battery power row has no output field | HARNESS | other: instrument contract | no |
| r15 | random colonist with Plants disabled | HARNESS | random: generated cast | no |
| r16 | map-edge cells are natural granite | SITE | other: def or terrain fact | no |
| r17 | ordered Sow answers false while accepted | HARNESS | other: vanilla job semantics | no |
| r18, r19 | vanilla adjacent-sow blocker | HARNESS | other: vanilla job semantics | no |
| r20 | `set_plants` refuses an occupied cell | HARNESS | other: staging code | no |
| r21, r22 | same-tile venomvine island regeneration differs (59 / 106 cells) | reading | random: map generation | no |
| r23-r25 | a dead pawn drops its knife | HARNESS | other: vanilla job semantics | no |
| r26, r27 | a forced Wait stays the same Wait | HARNESS | other: vanilla job semantics | no |
| r28, r29 | a cast colonist is a teenager | HARNESS | random: generated cast | no |
| r30, r31 | duplicate sweetline shell; list cells | HARNESS | other: staging code | no |
| r32, r34 | `pen_pin` tick limit; float stack count | HARNESS | other: staging code | no |
| r33 | a generated animal is older than the scene's age | HARNESS | random: generated cast | no |
| r35 | the ecology seed tiles need more unused inputs | SITE | other: def or terrain fact | no |
| r36, r37 | herd not marker-bound (faction) | HARNESS | other: staging code | no |
| r38 | `jawa/thing_read` read only direct members | HARNESS | other: instrument contract | no |
| r39 | the list loads 29 arm-eaters for 18 cages | HARNESS | other: def or terrain fact | no |
| r40 | fuzz refused on Sand | SITE | other: def or terrain fact | no |
| r41, r42 | Cherry Picker cuts power armor; a guessed def name | SITE | other: def or terrain fact | no |
| r43 | negative alias offsets | HARNESS | other: staging code | no |
| r44, r45 | random colonist with Hunting disabled; worker cannot harvest | HARNESS | random: generated cast | no |
| r46 | the account's end line stopped the run | none | other: environment | process |
| 47 | live gate NOT BUILT (`build_state.md` older than 297f228386) | HARNESS | stale record | process |
| 47b | an orphan scene session of the stopped run | HARNESS | other: environment | process |
| r47c | 79.6 s tick: EnvironmentalHazards route filters (fixed 3192edab8c) | **MOD** | MOD performance | yes [guess ~60%] |
| r47d | stall preflight: a cast pawn is not healthy | HARNESS | random: generated cast | no |
| r47e | vanilla removes the sweetline Camp map with no colonist | SITE | reload or map switch | no [guess ~60%] |
| r47f | mod hazards act in `null_before_save` on all maps (venom, twitcher, lure fruit) | SITE | other: live mod in the null | yes |
| r47g | hold writes lack the session driver | HARNESS | other: staging code | no |
| r47h | a stage's reload drops the settings hold | HARNESS | reload or map switch | yes |
| r48 | each map switch drops the settings hold | HARNESS | reload or map switch | yes |
| r49 | hoard saves null dictionary keys (load errors) | **MOD** | MOD save/load | no |
| r49 | wild Ribbonwhips downed on generated side maps 18 and 33 | SITE | random: generated wildlife | yes |
| r49 | pose / census fields omitted when null | HARNESS | other: instrument contract | no |
| r49 | conduits under turbine and battery wiped at load | SITE | reload or map switch | no |
| r49 | bind timed out at 60 s (walks every map) | HARNESS | other: range size | yes |
| r49 | pins read as expired after long loads | SITE | reload or map switch | yes |
| r50 | the growth worker took off its wrap in `null_before_save` | SITE | other: live pawn AI | no |
| r50 | payload file list differs from HEAD (4 scenes) | HARNESS | own publishes moved the clone | process |
| r50 | judge identity compares "Steve1" with "a" | HARNESS | other: instrument contract | no |
| r50 | `StartRoute` gets "N.0" | HARNESS | other: instrument contract | no |
| r50 | vine idle check refuses a finished capture's Failure | HARNESS | other: staging code | no |
| r51 | a FlowWorks testq job took Steve1 and left it down | none | other: environment | process |
| r51b | deploy shipped `.pytest_cache`; payload refused 6 of 7 scenes | HARNESS | own deploy (payload identity) | process |
| r51b | later stages' reloads drop the vine hold; residents downed, Sleeper woken | SITE | reload or map switch | yes |
| r52 | a generated Hare carries an old Gunshot | HARNESS | random: generated cast | no |
| r52 | a generated frail resident downed by one contact pass | SITE | random: generated cast | no |
| r52 | "scene moved during capture" (part unnamed) | HARNESS | other: instrument contract | no |
| r52 | phase producer hashes stale since 12-12 (poisoned stop) | HARNESS | stale record | process |

### Totals [measured from the table, which is read from the outs]

- 66 roots in 60 attempts. By class: **MOD 2** (r47c performance, r49 hoard save), reading 1 (r21), none 2 (environment
  stops), HARNESS or SITE 61.
- By family: generated cast or wildlife or map **12**; state lost at a reload or map switch **8**; stale record **2**; our
  own publish or deploy moving the payload **2**; environment (account stop, orphan session, another run took the
  game) **3**; MOD **2**; other **37** (staging code against the bridge's argument shapes, vanilla job semantics, def and
  terrain facts, instrument contracts, live pawn or mod behaviour in a null, range size).

### Does the count fall?

- Stop-at-first-fault era: one root per attempt by construction, so the count cannot show a trend. The run time per
  attempt rose from 3 to 20 minutes: each attempt got further [measured]. The "other" family (scene-local code and fact
  faults) is 25 of the 33 roots of r6..r45 (40 attempts), and it still gave 7 new roots in r49..r52 [measured].
- One-pass era: roots per pass **6, 5, 2, ≥4** (r52 stopped poisoned after 2 of 7 scenes, so 4 is a floor) [measured].
  Each pass found only new roots, but the **families repeat**: generated cast in r47d and r52 after the fixed cast landed
  (c7e479e279 fixes backstory, age and traits, not hediffs or animals); reload or map switch in r47h, r48, r49 (twice) and
  r51b; payload identity or stale record in r50, r51b and r52.
- **Reading of convergence:** two one-pass rehearsals in a row that reach all 7 scenes unpoisoned, each with at most one
  root, and no root of a family already fixed once. **Reading of none:** roots per pass staying at 2 or more, with the
  same families coming back as new instances.
- Now: **UNDECIDED, leaning to none.** The count fell from 6 to 2, then rose to at least 4 on a pass that read only 2
  scenes; every one of the last four passes repeated an earlier family.

## 2. One-scene rehearsals (`--scene`)

- **`--scene` today does not save the staging time.** `scene_range.rehearse` builds every map and stages **all seven**
  scenes whatever `scene_name` is; only the read loop skips the other scenes [measured: `scene_range.py` lines 280-304
  against 330-332]. A `--scene` run costs the build, all staging, the save, the nulls and one read. On r50's numbers that
  is about 33 minutes (136 less the 103 minutes of reads) plus one read of 2 to 38 minutes, so 35 to 70 minutes
  [guess ~70%], not a few minutes.
- If a one-scene rehearsal staged and saved only its own maps (a change, see route (c)):
  - **51 of 66 roots (77%)** are scene-local: one scene's staging or read code, a def or terrain fact, a random cast pawn
    of that scene, vanilla job semantics, or prep faults that any run meets in its first minute [measured from the
    table: "no" rows].
  - **8 of 66 (12%)** need the whole range: hazards acting in a range-wide null (r47f), the hold dropped by another
    stage's reload or a map switch (r47h, r48, r51b), side-map wildlife (r49), bind and pin times that grow with 24 maps
    and a 115 MB save (r49 twice), and the performance fault on the 244-pawn map (r47c, [guess ~60%]).
  - **7 of 66 (11%)** are process faults that no rehearsal shape finds: account stop, stale gate record, orphan session,
    publishes moving the clone, `.pytest_cache` in the deploy, another run taking the game, stale producer hashes.
- Most of the scene-local roots (r6..r45) were already found in attempts of 3 to 20 minutes, because the old order
  stopped at the first fault. Their cost was the count of attempts (40), not the length of each.

## 3. Is a COMPLETE whole-range rehearsal reachable with a generated cast?

- The visit's floor is 11 clean nulls over 24 maps with one 244-pawn map. Of the four one-pass rehearsals, **none** had
  all 11 clean. r50 had **10 of 11** (only `null_before_save`, one wrap on map 2); r49 and r51b had 2 of 11; r52 stopped
  [measured: `"state"` under each null in the outs].
- Each pass brought at least one new interferer root, so the chance that the next pass has all 11 clean is low
  [guess ~70% that it is below 30%]. It is reachable only when the random sources below are removed, because each of
  them can put one downed pawn or one new thing into one of the 11 nulls.
- **Sources of randomness in the staging, and what removes each:**

| source | seen in | removed by |
|---|---|---|
| generated colonists: backstory, traits, age | r11, r15, r28, r44, r45 | the fixed cast (`scene_cast.fix`, landed c7e479e279) |
| generated colonists: hediffs (old gunshot, frail, bad back, cataracts) | r47d, r52 | heal at stage (cb7726ad2c, vine and stall casts only); a fixed cast saved once would remove it everywhere |
| generated animals: age, old wounds | r33, r52 (Hare) | a fixed animal cast, or heal at stage for every staged animal |
| wild animals that map generation spawns on primary and side maps | r9, r49 (Ribbonwhips), r47f, r47h, r48 (Fuzzrunners) | clear wildlife on every range map after its census (done for side maps in e951752d0c) |
| map generation on the same tile is not repeatable (venomvine island 8196 vs 8243 plants) | r21, r22 | a fixed seed does not remove it [guess ~60%]; a saved map does |
| pawn AI choices in a null (a worker took off its wrap) | r50 | apparel and job locks at stage (137066f183, for one worker) |
| mod hazards acting while nobody reads (venom, twitcher, lure fruit, Sleeper) | r47f, r47h, r48, r51b | the settings hold, written again after every reload and map switch |
| the game's own random events (Faction naming dialog, research letter, weather) | WreckedMachines, not yet in LeaningScrub | a named colony, letters off, the quiet profile |

- A fixed world seed would not remove most of these: the bridge's own calls and the real-time frame order use the same
  random stream [guess ~60%]. The cheapest full removal is a **cast fixture saved once**: stage the cast, heal it, lock
  its apparel, clear wild animals, save, and stage every later rehearsal from that save instead of generating again.

## 4. Three routes to the first verdict rows

### (a) Go on as now

- **Gain:** no new code or rule; every root found is real; one COMPLETE rehearsal gives the visit for all 80 checks at
  once.
- **Cost:** one cycle (pass, repair test first, publish, deploy, fresh reads) took about 2.5 h: r49 start 18:33 to r52
  end 04:45 is 4 cycles in 10.2 h [measured]. The number of cycles is unknown (section 1 shows no convergence yet).
  Steve1 stays held the whole time; FlowWorks and Pyrelands wait for a game.
- **Gives up:** nothing in rigour. It keeps the coupling: one interferer in one scene still holds all 80 checks.

### (b) One saved range for each scene; the gate is read for each scene

- **Gain:** a scene whose own nulls are clean is visited while another is repaired. Measured on the last passes: in
  r50, the only dirty null lay on map 2 (home_routes_expedition); in r51b, every dirty null lay on map 3 (vine_rooms).
  Under a gate for each scene, **6 of 7 scenes** would have passed the null floor in each of those two passes
  [measured: map ids against `owner_scene` in the r51b summary]. Smaller saves load faster than the 115 MB whole save.
- **Cost:** a change to `scene_range.rehearse`, `range_live` and `record_reading`, a boundary page, selftests and a fresh
  read; and a **fingerprint for each scene** (today one hash covers all modules, so without it every fix for one scene
  makes all seven stale and (b) gains little). Builder time [guess ~1 day]. Seven saves to keep current.
- **Gives up:** the cross-scene checks that the whole range gives today. These are harness couplings (a hold dropped
  by another stage's reload), not bars; no LeaningScrub bar reads two scenes together [guess ~70%: not checked bar by
  bar].

### (c) Mine: attribute each null to the scene that owns the map, in the one save, and make `--scene` stage one scene

- Keep the one save. Each map already carries its `owner_scene` in the record. A null interferer on a map that a scene
  owns refuses only that scene; an interferer with no map (a log error, a weather change, a game-wide error) or on map 0
  still refuses all. The fingerprint is split by scene module. `--scene` stages and saves only its own maps.
- **Gain:** the 6-of-7 gain of (b) on r50 and r51b, with no new save layout; `--scene` becomes a fast diagnostic for the
  51 scene-local roots.
- **Cost:** smaller than (b): `record_reading` (visit purpose), `input_hash`, the staging loop's filter, the page and
  its tests [guess ~half a day]. The reads still load the whole 115 MB save, so a visit still takes about 1.5 h.
- **Gives up:** the guard against an interferer that moves between maps (a caravan, a flyer); such a thing is named by
  its map at the end of the null, so it would be blamed on one scene only.

### Which route I would take, and the evidence against it

- I would take **(c), with the cast fixture of section 3**, and keep Steve1 rehearsing under (a) while it is built on
  another clone. Reason: the measured blocker is coupling (one interferer holds 80 checks) and randomness (12 roots), not
  the depth of the scene code; (c) removes the coupling at the smallest cost, and the cast fixture removes the largest
  random family.
- **Evidence against (c):** (1) 8 of 66 roots were whole-range couplings, and (c) would let a scene pass while a
  coupling fault of the same kind is live elsewhere; (2) in r49 the dirty nulls held a game-wide log error (the MOD hoard
  save), which blocks all scenes under (c) as well, so (c) gains nothing on a pass with a MOD load error; (3) the reads of
  r50 and r51b raised on process faults in 6 or 7 of 7 scenes, so in those two passes (c) would have opened the visits
  but the visit reads would have met the same payload refusals: the 6-of-7 is a null gain, not a row gain; (4) changing
  the gate is the Conductor's act, and `range-check-acceptance/boundary.md` names the global COMPLETE condition "our
  implementation rule", which allows it but does not decide it.

## 5. Does the answer hold for DirectSun and the WreckedMachines port?

**DirectSun (visit 2, `RIMMANDRAKE_DRIVE_DIRECTSUN_IN_GAME_VISIT_TWO_RUN_TWO`).** Partly. Rehearsal 9 on ArchBig (about
65 min at Superfast) read "INCOMPLETE, 0 range faults": no null fault, only unread bars and two FAIL readings. So
DirectSun is not held by coupling or randomness the way LeaningScrub is. Its roots are scene-local world and clock facts
(no land tile in the band at local day, forest shade, a herd kind the sun does not heat, crop air at -0.13 C) and one
reload fault (the camp's in-scene reload lost the quiet profile). Its driver already used `--scene` diagnostics, and one
read every bar PASS in isolation. One FAIL (the lees_high awning) did not repeat in isolation, so the sequence of the
whole range matters there. A gate for each scene ((b) or (c)) would let DirectSun's passing scenes be visited now. The
cast fixture matters little for DirectSun. Whether rehearsal 9 met FIXTURE_READY before the next fixes made it stale is
not read here.

**WreckedMachines port (`RIMMANDRAKE_PORT_WRECKEDMACHINES_SCENES_ONTO_QUIET_RANGE`).** It holds in part, and this port
shows the convergence that LeaningScrub lacks: bars read per scene rose pass by pass (smelter_comes_home 9 → 11 → 12 of
12, ancient_factory_floor 10 → 12 of 12, switches_off 2 → 4 → 6 of 6), and the last pass (ArchSmall 00:53-02:46 PST) was
INCOMPLETE only at wrecks_in_the_world [measured from the item's notes]. The roots there were cross-bay faults on its
**one shared map** (a chain installed another run's wreck; the plant took the first Kludged of a line; stage order),
random game events (the faction naming dialog at tick 258200, a research letter pausing the game), missing saves of
play, held games, and 3 MOD faults. Because all its bays share one map, route (c) does not apply as written there: it
would need attribution by bay rect, or (b)'s separate saves. A gate for each scene would let 4 of its 5 scenes be
visited now.

## What this study found and did not repair

- `--scene` stages every scene of the range, so it is not the fast one-scene diagnostic that the help text and
  `skills/live-debugging-proof-harness/SKILL.md` ("rehearse ... in a separate diagnostic save") lead a reader to expect
  (`scene_range.py` lines 280-304).
- The range fingerprint is one hash over every scene module, so a fix to one scene re-stales all seven. This works
  against CLAUDE.md §After a change, only the checks that the change touches run again.
- `skills/test-pilot-sitting/SKILL.md`, named in this study's brief, does not exist.
- Rehearsal 53 was staging at the time of reading; its fault list is not in this page.
