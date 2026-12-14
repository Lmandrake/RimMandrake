# Sheet for tonight's step-through sitting (2026-12-14)

The user sits with the Conductor and steps through one stopped mod live. This sheet covers DirectSun and
LeaningScrub. It was written read-only, from the run records, between 11:20 AM and 11:50 AM PST. Times are
Pacific. The failure map behind it is
`D:\Luke\dev\RimMandrake\design\RimMandrake\live_testing_failure_map_2026-12-14.md`.

## Recommendation: take DirectSun

**Evidence for DirectSun:**

- It converges. Over rehearsals 9 to 12, the PASS readings went 18, 23, 30, 31 of 35, and the unread bars went
  12, 7, 3, 1 [measured: the rehearsal records on Archmagi].
- It passed once. On 12-13 a full rehearsal on ArchSmall read COMPLETE, and all 18 in-game checks had PASS rows by
  6:20 PM. Today's scene fixes made 16 of those 18 rows count no more, so the 16 checks must run again.
- The two faults left are questions about game behaviour, which a player can answer by looking:
  - a shade tent turns to rubble in about 1,400 ticks with no fire;
  - an awning casts no shade in the full pass, but casts shade when its scene runs alone.
- The steps are short. One scene alone takes 7 to 26 minutes, and a full pass takes 64 to 85 minutes.
- The sitting can end with the visit and its rows.

**Evidence against DirectSun (for LeaningScrub):**

- LeaningScrub spent the most: about 36.7 million weighted tokens over 32 hours.
- The user named LeaningScrub today: "Leaning scrub seems totally messed up", and "I'm sure I could have helped".
- What LeaningScrub teaches about our harness reaches more mods.

**Why LeaningScrub is second:**

- It does not converge. The last four passes gave 0 readings each from scenes other than sweetline_economy.
- Its last two stops were harness faults that a player cannot see on the screen: "pins expired during the scene",
  and a judge packet of 280,573 characters against a guard of 120,000.
- One pass takes 65 to 153 minutes.
- Its one-scene rehearsal has never run in a game, so no step of LeaningScrub has a short measured time.

## Before the sitting: what must be ready

### DirectSun on ArchBig (Archmagi)

1. **Who holds the game.** Run `python3 src/RimMandrake/rimflow/game_lock.py query`. At the stop, the DirectSun
   driver held ArchBig. That driver was `rm-detached-bench-rimmandrake-drive-directsun-in-game-visi-1797273331`
   on item `RIMMANDRAKE_DRIVE_DIRECTSUN_IN_GAME_VISIT_TWO_RUN_TWO`.
   To claim the game, run
   `python3 src/RimMandrake/rimflow/game_lock.py claim ArchBig --for "DirectSun step-through sitting"`.
2. **Read rehearsal 13b first.** Rehearsal 13b was running when the user stopped the mods. Its output is on
   Archmagi, at
   `D:\ClaudeWork\rimmandrake\waitalive\rm-detached-bench-rimmandrake-drive-directsun-in-game-visi-1797273331\ds-rehearse13b\out`.
   If it reached its end, that record is the first look at today's fixes.
3. **The code:** origin/main at or after `3f6fc97fc4` (10:38 AM today). That commit holds today's scene fixes:
   - the band's warmest tile;
   - a cleared site square;
   - the herd kind and the herd's spot;
   - a season in which a crop grows or a tree has leaves;
   - a cloth tent and awning;
   - the camp staged again on the next tile when its tent is gone.
4. **Deploy:**
   `python3 src/RimMandrake/rimflow/maturation.py game-repair DirectSun --game ArchBig --kind visit --purpose "step-through sitting"`.
   The companion was last deployed with `--allow-tool-removal`, because two bridge tools were deleted on purpose
   on 12-13.
5. **Mod list:** the small list. It has 20 mods with list md5 `b68f79cb`, per the driver's notes. Its tier is in
   `design/concepts/DirectSun/version/small_list.json`. To apply it, run
   `python3 src/RimMandrake/Utils/modset_builder.py --tier mods__mandrake_rm_biomes__mandrake_rm_solarmirrors__mandrake_rut_weathersuite__ray1203_simplecamerasetting__void_charactereditor --apply`.
   Add the advanced-zoom mod for the sitting (CLAUDE.md §Sittings with the user keep the advanced-zoom mod).
6. **Launch:** `python3 src/RimMandrake/Utils/game_instance.py launch ArchBig --wait`. The driver noted that
   `./game` reads ArchSmall's process; use `game_instance.py status ArchBig` instead.
7. **Save:** `RM_Range_DirectSun.rws` in ArchBig's Saves. A rehearsal rebuilds it when the record is stale. Today
   `range_live.py check DirectSun` reads REFUSED: "range fingerprint is stale; rebuild and rehearse".

### LeaningScrub on Steve1 (SteveDesktop, game instance `a`)

1. **Who holds the game:** run `python3 src/RimMandrake/rimflow/game_lock.py query`. At the stop, the
   LeaningScrub driver `...-1797273583` held Steve1. That driver was on item
   `RIMMANDRAKE_DRIVE_LEANINGSCRUB_IN_GAME_ACCEPTANCE_VISIT_ONE`.
2. **Mod list:** the tier in `design/concepts/LeaningScrub/version/small_list.json`, which is
   `joint__leaningscrub__mods__mandrake_rm_property__mandrake_rm_proximityhatch__vanillaexpanded_vmemese__void_charactereditor`.
   Add the advanced-zoom mod for the sitting.
3. **Save:** `RM_Range_LeaningScrub.rws` (115 MB, 24 maps, one map of 244 pawns), in Steve1's Saves.
4. **Untried tools:** the one-scene setup and the fixed-cast save both landed on 12-14 and have never run in a game
   (`D:\Luke\dev\RimMandrake\design\RimMandrake\mod_testing_lessons.md`, section "Machinery that still lets this
   happen").

## DirectSun: the steps of a pass, in order

How a pass runs:

- `range_live.py rehearse` builds the scene maps, stages every scene, checks the nulls and saves.
- Then, for each scene in order, it loads the save, checks that scene's null, reads the bars (the read includes
  the game time that the scene waits for) and restores.
- A rehearsal runs no judge.
- The judge runs beside the visit:
  `python3 src/RimMandrake/rimflow/judge_beside.py look DirectSun live_game --sha <sha> --game ArchBig --scene <scene>`.

**Commands:**

- One scene alone (a separate diagnostic save):
  `RM_HOST_GUARD_GAME=a python3 src/RimMandrake/Utils/waitalive.py run --name ds-sit-<scene> -- python3 src/RimMandrake/Utils/range_live.py rehearse DirectSun --game ArchBig --speed Superfast --scene <scene>`
- The full pass: the same command without `--scene`.
- The visit: `python3 src/RimMandrake/Utils/range_live.py visit DirectSun --game ArchBig`.

**Step times.** These are the read times in minutes, from each rehearsal record's `wall_seconds`. Staging, the
nulls and the save took 1 to 3 minutes per full pass (r9 to r12), all scenes together: the pass's total less its reads. The
record keeps no time for each scene's staging or game-time wait, so those are UNMEASURED. No DirectSun visit or
judge step has run on the range, so their times are UNMEASURED.

| scene (in pass order) | bars | COMPLETE 12-13 (ArchSmall) | r9 | r10 | r11 | r12 | one scene alone (ArchBig, 12-14) |
|---|---|---|---|---|---|---|---|
| ds_mountain_camp_and_light | 9 | 17.7 | 13.1 | 22.4 | 19.1 | 20.2 | 19 to 25 (8 runs) |
| ds_sun_cover_and_casters | 12 | 19.7 | 18.8 | 19.5 | 27.9 | 20.8 | 26 (1 run) |
| ds_forest_crowns_and_herds | 4 | 15.2 | 20.7 | 18.1 | 24.4 | 22.9 | 22 to 24 (2 runs) |
| ds_fixed_sun_and_biomes | 5 | 3.1 | 2.4 | 2.3 | 2.3 | 2.3 | not run alone |
| ds_settings_switches | 5 | 14.1 | 6.4 | 5.8 | 8.6 | 16.6 | 7 (1 run) |
| **whole pass** | 35 | about 40 (10:21 to 11:01) | 64 | 70 | 85 | 84 | |

In each full pass, 90% to 92% of the wall time lies outside any bridge call: 3,433 of 3,811 s in r9, and 4,636 of
5,048 s in r12 (`[bridge split]` line). What fills that time is unread.

### The failures seen at each scene (rehearsals 1 to 12, 12-12 to 12-14)

| scene | failure | class | fixed? |
|---|---|---|---|
| (every scene) | pins re-armed at a reload against a scene that changes time and temperature | HARNESS | fixed 12-12, test first |
| (every scene) | the calm arm refused before the game was entered, after a reload ("TPS lifecycle has not entered this game"), twice | HARNESS | fixed 12-12 |
| (every scene) | another run's EnvironmentalHazards deploy forced a redeploy | SYSTEM | not a fault of this mod |
| (every scene) | the SteveDesktop disk-change stop at 3:09 PM on 12-12; the account-end stop at 10:22 AM on 12-14 (r13) | SYSTEM | — |
| mountain_camp_and_light | crops: the tent slot cannot be sown; devilstrand was sown onto the rice; the lamp was compared with no lit twin; "needs light level 51%" at hour 10 | SCENE | fixed 12-12 |
| mountain_camp_and_light | camp: no herd kind finds a low sun hot; the open cell lay in another caster's lee; camp rice missing | SCENE | fixed 12-12 |
| mountain_camp_and_light | the quiet profile expired after the camp's own reload (twice) | HARNESS | fixed 12-12: wait for the game to be entered |
| mountain_camp_and_light | r9: no land tile in the band (8 to 20 degrees) at local day with a yearly air of 8 C or more; ArchBig's world differs from ArchSmall's | SCENE | fixed 12-14: the band's warmest tile |
| mountain_camp_and_light | r11, r12: **camp upper_hot: the shade tent at (44, 56) on tile 65193 is gone.** Hit points went 80, 41, then gone. No fire. The air was 38 C. Building rubble lay on the cells. This happened in 3 of 5 runs | SCENE? cause not found | not fixed. Workaround landed: a cloth tent, and the camp staged again on the next tile (untested in a full pass) |
| sun_cover_and_casters | r9 sand glare: no open, unshaded square on the map | SCENE | fixed 12-14 |
| sun_cover_and_casters | r9, r10, r12: **lees_high FAIL: the awning at (40, 71) on tile 99572 casts no lee.** All 9 of its cells read shade 0.0, with the sun at 35 degrees. The build reply said "placed 4, survived 4". r11 did not repeat it, and every run of the scene alone read PASS | MOD or SCENE, not known | not fixed; awning now cloth (untested in a full pass) |
| sun_cover_and_casters | 12-12: `walk_trace` drafted an animal (creature_lee) | HARNESS | fixed 12-12 |
| forest_crowns_and_herds | r9 to r11: no dash in 5,000 ticks: the herd kind is not heated by the sun, the herd spawned in crown shade, or its clearing was too small | SCENE | fixed 12-14 |
| forest_crowns_and_herds | r9 to r11: crown disc canopy 0.0, then 0.3: read before the grid swapped (needed 2,070 ticks), then read in a leafless season | SCENE | fixed 12-14 |
| settings_switches | r9, r10: the light part of `sunPathingEnabled` could not be read; the open crop rested at -0.13 C | SCENE | fixed 12-14: read in a quarter whose air lets a crop grow |
| fixed_sun_and_biomes | none seen | — | — |

### DirectSun: the three steps where a player would most likely see the cause at a glance

1. **The camp's upper_hot tent.** Look at the cloth shade tent at (44, 56) during the first 1,400 ticks after the
   build. What takes its hit points with no fire: a roof, the mountain, a pawn, heat, or a mod?
2. **The awning's lee in the full pass.** Look at the awning at (40, 71) when the cover scene reads, after the camp
   scene ran before it. Is it built, roofed and standing? Does it throw shade on screen?
3. **The tile the camp picks.** Before the camp stages, look at the world map tile that `tile_in_band` chose. Does
   a player see daylight, a crop season and a hot band there? Each game's world differs, and r9 failed on
   ArchBig's world where ArchSmall's passed.

### DirectSun: the order to walk, shortest and most telling first

1. Read rehearsal 13b's out file: no game time.
2. Run `python3 src/RimMandrake/Utils/range_live.py check DirectSun`: 22 s. It reads stale today.
3. Run the camp scene alone (`--scene ds_mountain_camp_and_light`): 19 to 25 minutes. Watch the tent (glance 1).
4. Run the cover scene alone (`--scene ds_sun_cover_and_casters`): about 26 minutes. Watch the awning, and
   compare it with step 6.
5. If steps 3 and 4 explain the faults: fix test first, land, and run the fresh read.
6. Run the full pass: 64 to 85 minutes. Watch the awning when the cover scene reads (glance 2).
7. If the pass reads COMPLETE: run the visit for the 16 checks whose rows went stale, then the judge beside it.
   Their time is UNMEASURED, because no DirectSun visit has run on the range.

## LeaningScrub: the steps of a pass, in order

**Commands:**

- The full pass:
  `RM_HOST_GUARD_GAME=a python3 src/RimMandrake/Utils/waitalive.py run --name ls-sit -- python3 src/RimMandrake/Utils/range_live.py rehearse LeaningScrub --game Steve1`
- One scene alone: add `--scene <scene>`. Its time is UNMEASURED.
  - The study of 12-14 found that `--scene` staged all seven scenes. The lessons page says a one-scene setup
    landed on 12-14 but has never run in a game.
- The visit: `python3 src/RimMandrake/Utils/range_live.py visit LeaningScrub --game Steve1`.
- The judge: `python3 src/RimMandrake/rimflow/judge_beside.py look LeaningScrub live_game --sha <sha> --game Steve1 --scene <scene>`.

**Step times.** These are the read times in minutes, from `wall_seconds` in the rehearsal records on SteveDesktop
(`D:\RimTest\data\waitalive\rm-detached-bench-rimmandrake-drive-leaningscrub-in-game-a-1797186343\r<N>\out`).
"Staging and the rest" is the pass's total less its reads: the build of 24 maps, the staging of all 7 scenes, the
save and the first nulls. In r52 to r54 the pass stopped poisoned after the scenes shown.

| scene (in pass order) | bars | r49 | r50 | r51b | r52 | r53 | r54 |
|---|---|---|---|---|---|---|---|
| (staging and the rest) | | 30 | 33 | 33 | 30 | 25 | 29 |
| weather_plain | 14 | 1.0 | 2.2 | 2.3 | 12.4 | 43.3 | 71.7 |
| home_routes_expedition | 12 | 2.8 | 6.0 | 7.3 | 34.8 | stopped | stopped |
| vine_rooms | 17 | 4.5 | 5.6 | 5.9 | stopped | | |
| sweetline_economy | 14 | 10.6 | 19.5 | 26.8 | | | |
| fire_accountability | 7 | 2.9 | 4.0 | 4.0 | | | |
| loaded_colony | 21 | 2.2 | 38.4 | 33.4 | | | |
| runway_ecology | 41 | 10.5 | 27.3 | 40.5 | | | |
| **whole pass** | 126 | 65 | 136 | 153 | 77 | 68 | 101 |
| readings with a value | | 0 | 14 | 14 | 0 | 0 | 0 |

- r55 started at 8:38 AM and was killed by the account-end stop at about 10:22 AM. No record.
- The judge step: in r54 the weather_plain read stopped at the judge's look packet, which was too large. No
  LeaningScrub judge step has finished, so its time is UNMEASURED.

### LeaningScrub: the failures seen at each scene (one-pass rehearsals r49 to r54)

Faults r1 to r48 are root by root in
`D:\Luke\dev\RimMandrake\design\RimMandrake\leaningscrub_rehearsal_study_2026-12-14.md`. "Fixed" follows that
study and the driver's notes.

| scene | failure (rehearsal) | class | fixed? |
|---|---|---|---|
| (restore, every scene) | wild Ribbonwhips downed on side maps 18 and 33 (r49) | SCENE | fixed: wildlife cleared on side maps (`e951752d0c`) |
| (restore, every scene) | hoard save wrote null dictionary keys, a load error on every load (r49) | MOD | fixed |
| (null before save) | the growth worker took off its wrap on map 2 (r50) | SCENE | fixed: apparel lock (`137066f183`) |
| (restore, every scene) | **a vine-room resident on map 3 is downed** (r51b: two residents; r52: a frail generated resident; r53: one resident, cause not named) | SCENE | partly: heal at stage (`cb7726ad2c`). r53 shows the fault again |
| weather_plain | the native original pose fields were incomplete (r49) | HARNESS | fixed |
| weather_plain, fire, colony, runway, home | "the deployed payload has a different file list" (r50: our publishes moved the clone; r51b: the deploy shipped `.pytest_cache`) | HARNESS | fixed |
| weather_plain | "original scene moved during capture" (r52) | HARNESS | not known |
| weather_plain | **"range environment pins expired during the scene"**: the read took 43 minutes (r53) | SCENE | not fixed at the stop |
| weather_plain | the judge's look packet was 280,573 characters, over the 120,000 guard; the read took 72 minutes (r54) | HARNESS | not fixed at the stop |
| home_routes_expedition | no wind turbine for its alias at the read; the conduits under the turbine and battery were wiped at the load (r49) | HARNESS and SCENE | fixed |
| home_routes_expedition | the capture start was refused for its argument shape (r50) | HARNESS | fixed |
| home_routes_expedition | stale phase-producer hashes, so the pass stopped poisoned (r52) | HARNESS | fixed after r52 |
| vine_rooms | the bind timed out at 60 s, because it walks every map (r49) | HARNESS | fixed |
| vine_rooms | the native vine event stream was incomplete: the contact identity of `RM_SleeperVenomvine` was absent (r50, r51b) | HARNESS | not known |
| sweetline_economy | the pins read as expired after long loads (r49) | SCENE | fixed |
| sweetline_economy | all 14 readings came back UNMEASURED, though the scene raised no fault (r50, r51b) | not classed | not known |
| loaded_colony | no wind turbine for its alias at the read (r49) | HARNESS | fixed |
| runway_ecology | the pins expired (r49) | SCENE | fixed |
| runway_ecology | a generated Hare carried an old Gunshot, so the stage refused (r52) | HARNESS (random cast) | partly: the fixed-cast save has not run in a game |

### LeaningScrub: the three steps where a player would most likely see the cause at a glance

1. **The vine-room resident on map 3 at the restore.** Open the downed pawn's health tab. The record names no
   hediff. The question is whether venom, a twitcher or the Sleeper downed the pawn, and on which tick.
2. **The weather_plain read that grew from 1 to 2 minutes (r49 to r51b) to 43 and 72 minutes (r53, r54).** Watch
   the screen during the read. Is the game running, paused, on another map, or behind a dialog?
3. **The sweetline_economy read whose 14 readings all came back UNMEASURED (r50, r51b, 20 to 27 minutes).** Look at
   the sweetline tree and its visitors. Does the scene show what its bars ask for?

### LeaningScrub: the order to walk, shortest and most telling first

1. Run `python3 src/RimMandrake/Utils/range_live.py check LeaningScrub`: about 22 s.
2. Run vine_rooms alone with `--scene vine_rooms`. Its time is UNMEASURED; the full pass gives a bound of 30 to
   40 minutes. Look at the residents on map 3 after staging (glance 1).
3. Run weather_plain alone. Watch the read (glance 2).
4. Run sweetline_economy alone. Look at the tree (glance 3).
5. Run a full pass only after steps 2 to 4 explain their faults: 65 to 153 minutes.
