# DirectSun live checks: the walk of 2026-12-15 (Steve2)

Line `RIMMANDRAKE_REPAIR_SHORTEN_AND_CHECK_EVERY_LIVE_TEST_OF_3`, on his order of 11:14 PM PST 2026-12-14 (repair, shorten and
check every live test; saved maps that are tightly controlled). One run held Steve2 on DirectSun's `small_list.json` from
2026-12-14 23:47 to 2026-12-15 02:40 PST. Each of the 18 stage-6 checks ran by its own entry point
(`python.exe src/RimMandrake/CreatureBehaviors/live_direct_sun_scenes.py <scene>`) on its standing saved map.

## How to read the table

- **Before** is the sitting of 2026-12-14 (`design/RimMandrake/scene_sitting_DirectSun_2026-12-14.md`, the range flow at
  Normal or Superfast play speed). **After** is this walk: the check's own entry point, on its standing map. The
  wall times are therefore not like for like: the range played its clock at game speed, and the entry point advances
  it with `jawa/safe_advance`. The like-for-like comparisons on one game and one build are in the sections below
  (sun_by_height, sun_stands_still, crown_disc_and_felling).
- **After, wall** is the median of the loaded runs (the run that makes a standing map takes longer, once).
- **Paused share** (`rm_game_paused_frac`) read 0.96 to 1.00 for every check after. That is not a finding about the
  checks: the bridge ticks the game with `jawa/safe_advance` while the game's own clock stays paused, so this metric
  cannot show waste here (lesson `infrastructure/state/lessons/20261215T101324Z-BENCH-paused-frac-reads-one-under-bridge.md`). Before:
  UNMEASURED (the sitting recorded no run windows). The bridge split (seconds of clock, load, reads) is the measure
  that works, and is in each run's log.
- **Standing save** names the saves on Steve2 (`D:\ClaudeWork\rimmandrake\instances\b\Saves`). The name is
  `DS_MAP_<scene>_<n>_<hash of the ask>_t<tile>`. A check that asks for several maps has one save per map. On any other
  game, the check's first run makes its own standing maps the same way, and every run after loads them.
- **Picture**: the verdict of the fresh judge (rm-judge, opus) on a play-zoom capture of the staged scene. **Sees
  the picture** says whether the check itself can see a fault of the picture. "No" means the check asks the mod's
  own code for a value: shade-grid rows, sun offsets, inspect strings or panel watts.

| check | verdict before | verdict after | runs after | wall before | wall after | paused after | standing saves | picture (judge) | sees the picture |
|---|---|---|---|---|---|---|---|---|---|
| sc_sun_by_height | PASS 1, UNMEASURED 5 (FAIL 1 in 9 earlier) | PASS | 10 (all PASS) | 220 s | 44 s | 0.96 | `_1_e9293f_t57570`, `_2_334e20_t104606`, `_3_1d07c0_t64360` | PASS | no |
| sc_sun_stands_still | PASS | PASS | 7 | 131 s | 10 s | 1.00 | `_1_5c3f15_t101479` | no look (no cast) | no; its claim about the glow is not read (below) |
| sc_cover_at_two_heights | PASS | PASS | 8 | 247 s | 46 s | 0.97 | `_1_4e5645_t100207`, `_2_334e20_t106935` | PASS | no |
| sc_lee_of_solids | PASS | PASS | 11 | 63 s | 23 s | 0.99 | `_1_5c3f15_t110530`, `_2_334e20_t98066` | REFUSED (drawn shadows, below) | no |
| sc_creature_lee_moves | PASS | PASS | 11 (1 UNMEASURED, fixed) | 161 s | 31 s | 1.00 | `_1_5c3f15_t101479` | PASS | no |
| sc_crown_disc_and_felling | FAIL (canopy 0.3) | PASS (or COULD NOT LOOK if the tree is leafless) | 22 | 44 s | 12 s | 0.96 | `_1_97ecc0_t110530` | CANNOT SEE (taken after the felling) | no |
| sc_mountain_bulk_and_height | PASS | PASS | 4 | 350 s | 33 s | 1.00 | `_1_19c064_t110530`, `_2_d17879_t56140` | REFUSED (drawn shadows) | no |
| sc_mountain_band_drawn | PASS | PASS | 4 | 461 s | 37 s | 1.00 | `_1_19c064_t101479`, `_2_5323cc_t110117`, `_3_463efe_t98066` | PASS | partly: it reads the band layer the mod draws, not the pixels |
| sc_crops_in_shade | PASS | PASS | 4 | 550 s | 42 s | 1.00 | `_1_9baa49_t37946`, `_2_25fd98_t25341` | REFUSED (drawn shadows) | no |
| sc_panels_in_shade | PASS | PASS | 14 (4 UNMEASURED: 3 from the insects, 1 from the calm check that refused HELD; fixed) | 218 s | 14 s | 1.00 | `_1_19c064_t101479` | PASS | no |
| sc_readouts_name_cause | PASS | PASS | 6 | 192 s | 13 s | 1.00 | `_1_19c064_t101479` | CANNOT SEE (overlay and readout text not in a map still) | yes for the text it reads (inspect strings); no for the drawn overlay |
| sc_animals_dash | PASS | PASS | 5 | 1124 s | 52 s | 0.98 | `_1_4e5645_t100207`, `_2_addcec_t100207`, `_3_4e5645_t100207`, `_4_226d26_t106606` | CANNOT SEE (movement) | no |
| sc_colonist_shade_path | PASS | PASS | 4 | 541 s | 50 s | 0.99 | `_1_4e5645_t100207` | CANNOT SEE (a walk) | no |
| sc_sand_glare | PASS | PASS | 11 | 127 s | 28 s | 1.00 | `_1_38c576_t41947`, `_2_995aa2_t41947` | REFUSED (drawn shadows) | no |
| sc_air_heat_not_cooled | PASS | PASS (now reads the colonist in shade) | 18 (1 FAIL while undrafted, fixed) | 17 s | 12 s | 1.00 | `_1_d05936_t110530` | REFUSED (shade half unread: fixed) | no |
| sc_settings_each_off | PASS 12 at Normal (2,612 s); UNMEASURED 10 at Superfast | PASS 12 | 3 | 2612 s | 166 s | 0.99 | `_1_ecaa96_t101464` | no look (its first claim is the settings rows) | no |
| sc_whole_mountain_camp | PASS | PASS | 4 | 1637 s | 122 s | 0.98 | `_1_9baa49_t37946` and four more (`_2` to `_5`) | PASS | no |
| sc_band_takes_heat_and_light | PASS | PASS | 5 | 269 s | 17 s | 1.00 | `_1_19c064_t18737` | PASS | no |

All 18 checks read PASS on three runs or more on one build: the run that made each standing map, then two loaded
runs of it. The wall time of all 18 together is 8,964 s before and 752 s after.

## What was wrong, check by check

### Every check: no standing map, no quiet

Each run generated a fresh random map, so a verdict was partly the map's luck. Each check now loads its standing map:
`map_at` in `live_direct_sun_scenes.py` builds the map on the first run, holds the sky clear, runs its preparation,
makes it quiet and saves it. Every later run loads that save and generates nothing. The range flow (`KEEP_TILES`) is
unchanged. `DIRECTSUN_FRESH_MAPS=1` gives the old fresh map for a comparison.

The first standing saves were not quiet. On every loaded run, a loaded panels map lost its three solar panels to an
Infestation under the staged massif's thick roof: `jawa/site_census` read Megaspider and Spelopede under
`LordJob_DefendAndExpandHive`. A save carries the storyteller's random state, so the same threat fires again after each
load. An entry-point run had no calm at all; only the range had one. The fix, class SITE and HARNESS:
- every entry-point run holds `jawa/quiet_site` calm and releases it at the end;
- before a standing map is saved, every map is cleared in place, and `jawa/site_census` must read no hostile;
- the calm is held again after each load.

A first version of the quiet dropped the quicktest home map instead of clearing it. A save without a colonist then ends
its game about 400 ticks after the load (vanilla GameEnder): creature_lee_moves read UNMEASURED once in three, on "Game
Over". The maps are now cleared in place and none is dropped.

### sc_sun_by_height: FAIL 1 in 9, and UNMEASURED

The map's own heat reached the control colonist in a 6,000-tick wait. The Cold Snap that the cold map needs is now part
of the standing map (its 12,500-tick lerp runs once, when the map is made). The Heatstroke wait advances in 250-tick
steps until the open colonist passes 0.01, with a cap of 3,000 ticks. Like for like on Steve2: the old flow took 133 s
and 43,780 ticks (PASS, open Heatstroke 0.188); loaded runs take 41 to 68 s and 13,340 ticks. All 10 runs read PASS,
with open Heatstroke 0.014 and roofed 0.000.

### sc_crown_disc_and_felling: FAIL on canopy 0.3

The FAIL on ArchBig was a leafless tree. Canopy 0.3 equals `RM_SunHeatMath.LeaflessFactor` 0.3 times opacity 1. It did not
come back: PASS on 7 of 7 standing runs and 5 of 5 fresh maps. The check now reads the tree's leaf state
(`jawa/thing_read`: LeaflessNow, madeLeaflessTick). A leafless tree reads COULD NOT LOOK with its cause, not FAIL, because a
leafless crown is no reading of the disc.

### sc_sun_stands_still: 60,000 played ticks for four reads

The check read the sun's elevation at four points of one day by playing the whole day. It now jumps the clock
(`jawa/time_set_ticks`, a declared jump) and plays one grid rebuild at each point. Like for like on Steve2: old form
PASS twice in 122 and 128 s; jump form PASS twice in 21 and 22 s, with identical E 34.99853 at the same ticks (hours
9.8, 17.8, 1.8, 9.8).

The check's own claim also says "the glow reads the same at every hour", and the check reads only the elevation. On
the small list the night still falls: the cover map at E 74.5 read sky glow 0.00 at hour 2. DirectSun lights the sky by
the sun's height only while Alien Worlds' tidally locked planet type is active (`RM_TidalSunGlowPatch`), and the small
list has no Alien Worlds. So every DirectSun live check runs on a world whose sun angle is fixed and whose sky still has
day and night. The live glow read is owed by `STILLSAND_SUN_LIVE_VERIFY_1` (this evidence is a note on it).

### sc_air_heat_not_cooled: the claim's shade half was never read

The fresh judge refused it on the check's own words: "shade lowers the sun's part only, so the colonist in shade still
feels the hot air". The check read only an open cell. `air_heat_row` now stages a shade tent with an unclothed, drafted
adult colonist under it, and that colonist's felt temperature must fall by the air heat's offset when the heat goes
off. The first live runs read 2 PASS and 1 FAIL: undrafted, the colonist walked into the sun (+11.9 C). Drafted, it read 5 of
5 PASS with identical readings on the standing map: 40.36 C to 25.44 C, offset 15.

### sc_panels_in_shade and sc_creature_lee_moves: UNMEASURED on loaded runs

The causes were the Infestation replay and the Game Over (above). Both fixed; then 3 of 3 PASS each.

### sc_settings_each_off: UNMEASURED in 2 of 3 runs

It took 2,612 s at Normal and read UNMEASURED at Superfast from the local-day window. On its standing map it read
PASS 12 in 157, 166 and 173 s.

## What the pictures showed that the checks cannot

The fresh judge read 16 captures (`D:\ClaudeWork\rimmandrake\testpilot_RIMMANDRAKE_REPAIR_SHORTEN_AND_CHECK_EVERY_LIVE_TEST_OF_3\judge_packet\VERDICTS.md`):
7 PASS, 5 REFUSED, 4 CANNOT SEE.

- **Two suns.** The game draws every small solid's own shadow (walls, blocks, chunks, masts, trees) to the south-east or
  south, by its own clock. DirectSun's shade lies down the fixed sun, and the mod draws none for small solids. A colonist
  "in the lee" stands in drawn sunlight, and a cell drawn in shadow reads open. This is behind the refusals of
  lee_of_solids, crops_in_shade, mountain_bulk_and_height and sand_glare. It is his design pick "drawn shadows follow
  the fixed sun", which is next-version scope. Nothing was changed for it. No check can see it: each reads the shade grid.
- **Mountain bands, tree canopy, tents and roofs** are drawn where the checks read them.
- **Night at a high sun.** The cover and animals_dash frames are dark at E 74.5. The sky glow follows the clock on the
  small list (above).

## Changed code

- `src/RimMandrake/CreatureBehaviors/live_direct_sun_scenes.py`:
  - standing maps, quiet and calm;
  - the TICKS and QUIET lines;
  - one save listing per run (`list_saves` cost 56 calls and 5 to 8 s a run on Steve2);
  - `DIRECTSUN_LOOK=<folder>`, a play-zoom capture after each scene's first claim, with the rows the test read beside it.
- `src/RimMandrake/CreatureBehaviors/live_direct_sun_angle.py`:
  - the sky settle waits only for the rest of a weather lerp;
  - the still sun jumps the clock;
  - the air heat reads its colonist in shade;
  - the blind sleeps are marked or removed.
- `src/RimMandrake/CreatureBehaviors/live_tree_crowns.py`: the crown check reads the tree's leaf state.
- `src/RimMandrake/CreatureBehaviors/selftest_live_direct_sun_scenes.py`: one case per change, each seen red with
  its fault planted.
