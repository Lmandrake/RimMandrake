# Ignition live checks: the walk of 2026-12-15 (ArchSmall, then ArchBig)

Line `RIMMANDRAKE_NIGHT_ORDER_OF_2026_12_14_LAUNCH_THE_IGNITION`, on his order of 11:14 PM PST 2026-12-14 (repair, shorten and
check every live test; saved maps that are tightly controlled). One run held ArchSmall (game instance b, on Archmagi) on
Ignition's `small_list.json` from 2026-12-14 night to 07:55 AM PST 2026-12-15, and ArchBig (instance a, on Archmagi, same
mod list) from 08:08 AM to 02:05 PM PST. Each of the 27 stage-6 checks ran by its own entry point,
`range_live.py visit Ignition --game <game> --scene <scenario>`. That entry point loads the standing saved
range `RM_Range_Ignition`, builds the scenario's bay, and reads every check of that scenario. The 27 checks sit in 13
scenarios (`dn_*` and `sc_settings`).

## How to read the table

- **Before** is the sitting of 2026-12-14 on Steve1 (`design/RimMandrake/scene_sitting_Ignition_2026-12-14.md`): one run
  per scenario. **After** is this walk: on ArchSmall the rehearse `after6` and its visits, then on ArchBig the final
  rehearse on the landed code and the visits that load its standing save.
- **Runs after** counts the runs on the code of this walk that read the check: rehearses and visits on the standing save
  (`after6` and the final rehearse) and the runs of the speed comparison. A run of a scenario reads every check in it.
- **Wall** is the scenario's own `wall_seconds` (staging, clock and reads, without the save load), so the checks of one
  scenario share it. Before: the one run of 2026-12-14. After: the median of the loaded visits, or of the speed
  comparison where the scenario was not visited. A visit adds 45 to 55 s for the load.
- **Paused share** is `rm_game_paused_frac` from the game's telemetry, averaged over the scenario's visit windows (30 s
  steps). A high share is not waste by itself: the dense runner pauses the game while it reads, and the bridge can tick
  a paused game (lesson `infrastructure/state/lessons/20261215T101324Z-BENCH-paused-frac-reads-one-under-bridge.md`).
  Before: UNMEASURED (the sitting of 2026-12-14 recorded no run windows); rehearse5's whole run read 0.475.
- **Standing save**: every check loads the one range save `RM_Range_Ignition.rws`. The save of record is ArchBig's
  (`C:\Users\Mandrake\AppData\LocalLow\Ludeon Studios\RimWorld by Ludeon Studios\Saves\RM_Range_Ignition.rws` on
  Archmagi, sha 208983e3e8a1, recorded in `design/concepts/Ignition/version/range_saves.json`; its copy for other games is
  `D:\ClaudeWork\rimmandrake\range_saves\Ignition\RM_Range_Ignition.rws` on Archmagi). The visits of `after6` loaded
  ArchSmall's earlier save of the same name, sha f5a3b8be407b; ArchBig's record replaced its record, which is kept in
  `D:\ClaudeWork\rimmandrake\testpilot_IGNITION_NIGHT_ORDER\records_archsmall_after6\range_saves.json` on SteveDesktop. It holds two maps: the home map and the 464 × 464 stage. Each
  scenario's bay stands on the stage. The campfires, fixtures and casts are placed at the visit, so the save holds the
  ground and the walls, not the actors. The save is quiet: storyteller off, no visitors, no weather events.
- **Picture**: the verdict of a fresh judge (rm-judge, opus) on the scene's own captures. The captures come from the
  artboard capture (`s.shot`, 64 px a cell, off-screen), not from a screenshot at play zoom (embers, below).
  **Sees the picture** says whether the check itself can see a fault of the picture. "No" means the check reads the
  mod's state: gas grids, hediffs, jobs, positions, flights.

| check | scenario | verdict before | verdict after | runs after | wall before | wall after | paused after | standing save | picture (judge) | sees the picture |
|---|---|---|---|---|---|---|---|---|---|---|
| cover | dn_calm_air | PASS | PASS | 5 | 969 s | 1015 s | 0.68 | `RM_Range_Ignition` (ArchBig 208983e3) | PASS, PARTLY (a still cannot show the shot reports) | no |
| breathing | dn_calm_air | PASS | PASS | 5 | 969 s | 1015 s | 0.68 | `RM_Range_Ignition` (ArchBig 208983e3) | PASS, PARTLY (warnings and doses do not show) | no |
| shelter | dn_calm_air | UNMEASURED (staged_dirtier INVALID) | PASS | 5 | 969 s | 1015 s | 0.68 | `RM_Range_Ignition` (ArchBig 208983e3) | PASS after the repair (second judge); the first judge refused | no |
| shimmer | dn_calm_air | PASS | PASS | 5 | 969 s | 1015 s | 0.68 | `RM_Range_Ignition` (ArchBig 208983e3) | PASS, PARTLY (a still cannot show ripple) | no |
| hot_wall | dn_steady_works | PASS | PASS | 8 | 665 s | 604 s | 0.24 | `RM_Range_Ignition` (ArchBig 208983e3) | PASS, YES | no |
| fan | dn_steady_works | FAIL (toward_exhaust_blind) | PASS (the repaired row; the old row read FAIL in all 5 runs of after6 on ArchSmall: the rehearse and four visits) | 3 live with the repaired row, and 5 earlier runs read again by it | 665 s | 604 s | 0.24 | `RM_Range_Ignition` (ArchBig 208983e3) | PASS, YES | no |
| fire_orders | dn_steady_works | PASS | PASS | 8 | 665 s | 604 s | 0.24 | `RM_Range_Ignition` (ArchBig 208983e3) | PASS, PARTLY (the field shows at too small a scale) | no |
| blast | dn_steady_works | PASS | PASS | 8 | 665 s | 604 s | 0.24 | `RM_Range_Ignition` (ArchBig 208983e3) | PASS, YES | no |
| blast_show_smoke | dn_steady_works | PASS | PASS | 8 | 665 s | 604 s | 0.24 | `RM_Range_Ignition` (ArchBig 208983e3) | PASS, YES | no |
| blast_show_soot_on_things | dn_steady_works | PASS | PASS | 8 | 665 s | 604 s | 0.24 | `RM_Range_Ignition` (ArchBig 208983e3) | PASS, YES | no; it reads the terrain colour the mod paints, not the pixels |
| blast_show_soot_on_pawns | dn_steady_works | PASS | PASS | 8 | 665 s | 604 s | 0.24 | `RM_Range_Ignition` (ArchBig 208983e3) | PASS, YES | no; it reads the hediff, not the pixels |
| black | dn_steady_front | stopped at 4 s (UNKNOWN_THING) | PASS | 5 | 4 s (stopped) | 268 s | 0.38 | `RM_Range_Ignition` (ArchBig 208983e3) | PASS on the second look (offline worker evidence); the first judge refused | no |
| fire_weather | dn_fire_weather | PASS | PASS | 16 | 189 s | 173 s at Normal; 68 s at Ultrafast from now on (AGREE, 5 + 5) | 0.45 (the comparison's window, four scenarios at both speeds) | `RM_Range_Ignition` (ArchBig 208983e3) | PASS, PARTLY (loft and inflow do not show in a still) | no |
| plumes | dn_turn_north | PASS | PASS | 5 | 503 s | 502 s | 0.61 | `RM_Range_Ignition` (ArchBig 208983e3) | PASS, PARTLY (deck and interior smoke do not show) | no |
| ash | dn_turn_north | PASS | PASS | 5 | 503 s | 502 s | 0.61 | `RM_Range_Ignition` (ArchBig 208983e3) | PASS, YES | no |
| whole_fire | dn_turn_north | PASS | PASS | 5 | 503 s | 502 s | 0.61 | `RM_Range_Ignition` (ArchBig 208983e3) | PASS, YES | no |
| incoming_fire_from_upwind | dn_turn_north | PASS | PASS | 5 | 503 s | 502 s | 0.61 | `RM_Range_Ignition` (ArchBig 208983e3) | PASS, PARTLY (no flame shown) | no |
| turning_wind | dn_turning_wind | PASS | PASS | 16 | 145 s | 143 s at Normal; 34 s at Ultrafast from now on (AGREE, 5 + 5) | 0.45 (the comparison's window, four scenarios at both speeds) | `RM_Range_Ignition` (ArchBig 208983e3) | PASS, PARTLY (the fountain spray does not show) | no |
| fire_edge | dn_fire_edge | stopped at 4 s (UNKNOWN_THING) | PASS | 5 | 4 s (stopped) | 219 s | 0.27 | `RM_Range_Ignition` (ArchBig 208983e3) | PASS, PARTLY (one frame after the turn) | no |
| embers | dn_embers | PASS | PASS | 8 | 422 s | 359 s | 0.64 | `RM_Range_Ignition` (ArchBig 208983e3) | NO twice on the off-screen capture (a dark block, no campfire: the capture's fault); on the play-zoom pictures the campfire shows, and the third judge says NO, GROUNDS BAR "Visible sparks rise and settle near a calm hearth" (below) | no |
| red_sun | dn_red_sun | PASS | PASS | 16 | 166 s | 164 s at Normal; 29 s at Ultrafast from now on (AGREE, 5 + 5) | 0.45 (the comparison's window, four scenarios at both speeds) | `RM_Range_Ignition` (ArchBig 208983e3) | PASS, PARTLY (the red cast is weak in one frame) | partly: it reads the sky colour the mod sets |
| foam_path_through_fire | dn_fire_rules | PASS | PASS 5 of 6 (FAIL 1: the after6 rehearse on ArchSmall) | 6 | 172 s | 154 s at Normal (107 s at Ultrafast in 2 + 2 runs: not yet proven) | 0.51 (the comparison's window) | `RM_Range_Ignition` (ArchBig 208983e3) | PASS, YES (rehearse5's pictures) | no |
| fire_sense | dn_fire_rules | PASS (FAIL in rehearse4, fixed) | PASS | 6 | 172 s | 154 s at Normal (107 s at Ultrafast in 2 + 2 runs: not yet proven) | 0.51 (the comparison's window) | `RM_Range_Ignition` (ArchBig 208983e3) | PASS, PARTLY | no |
| fire_start_mark | dn_fire_rules | PASS | PASS | 6 | 172 s | 154 s at Normal (107 s at Ultrafast in 2 + 2 runs: not yet proven) | 0.51 (the comparison's window) | `RM_Range_Ignition` (ArchBig 208983e3) | PASS on S2, the burned-out picture (second judge); refused on S1 alone | partly: selftest_fire_start_mark_visible.py checks the draw layer offline |
| ash_storm | dn_ash_storm | PASS | PASS | 16 | 152 s | 149 s at Normal; 52 s at Ultrafast from now on (AGREE, 5 + 5) | 0.45 (the comparison's window, four scenarios at both speeds) | `RM_Range_Ignition` (ArchBig 208983e3) | PASS, YES | no |
| each_effect_once | dn_each_effect_once | PASS | PASS | 8 | 14 s | 11 s | 0.86 | `RM_Range_Ignition` (ArchBig 208983e3) | PASS, YES | no |
| settings | sc_settings | PASS | PASS | 11 | 62 s | 64 s at Normal (23 s at Ultrafast in 2 + 2 runs on ArchBig: not yet proven) | 0.51 (the comparison's window) | `RM_Range_Ignition` (ArchBig 208983e3) | PASS, YES | no |

All 27 checks read PASS in the final rehearse on ArchBig on the landed code (the 13 scenario walls sum to 3810 s; the
rehearse ran 4081 s from start to written record), and in every
visit that loaded its standing save. Each scenario was loaded from a standing save at least twice across the two games, and
every load gave the same verdicts. One check failed once: the foam check of `dn_fire_rules` read FAIL in one of its six runs
on this code, a rehearse on ArchSmall (below). Two checks were wrong and are repaired (`fan`, `shelter`), one watch was too
short (`fire_sense`), and three stops of the night were of my own making, not the mod's (below). On the eleven scenarios that ran whole on both days, the scenario walls went from 3459 s to 3338 s at Normal speed,
and to 2892 s with the four scenarios that now play at Ultrafast. One judge NO stands: the calm hearth shows no
spark (`embers`). The ember look was ported to C# after this walk's build, and that port's line owes its own look.

## What was wrong, check by check

### shelter (dn_calm_air): UNMEASURED before; the judge refused rehearse5's PASS; repaired

- **What the record said.** The sitting of 2026-12-14 on Steve1 read UNMEASURED: the staged row `staged_dirtier` read
  INVALID [0.137, 0.217]. The tar rooms F, G and H (the "dirtier hearth") read cleaner than the campfire room C.
- **Cause: a mod tuning change voided the scene's premise.** Commit e18047bb2f raised `CampfireSmokePerStep` from 0.62 to
  0.95 so a lone campfire's plume reads at dawn. One tar fixture emits 0.6, so the tar rooms were no longer the dirtier
  hearth.
- **Fix 1 (scene, earlier tonight).** Each tar room burns four tar fixtures (`TAR_SOURCES = 4`): 4 × 0.6 ≥ 2 × 0.95.
  `selftest_shelter_dirtier_hearth.py` re-derives the count from Air.cs and the fixture def; red on the base code, green
  after. The fresh reader added the read `E.bank_applied`, so a bank that never registered cannot pass (c1924e43b6).
- **Rehearse4 and rehearse5 read PASS.** The fresh judge refused it all the same:
  GROUNDS: BAR "A denser plume at that doorway prevents the same clearing or enters". Room E (campfire, door onto the
  bank) read 0.276 at head height against C (the same campfire, door onto clean air) at 0.218. Both cleared to about 6% of
  the shut room D (4.37), and the two rooms look alike in the picture.
- **Map state at the fault.** The outside cells read: E 0.861, C 0.477, I 0.376, J 0.365. C's own campfire vents 0.477,
  more than a lone bank (I, J). So the "denser bank" in front of E was no denser than the exhaust of the clean-air control.
  The row passed on E > C, a margin that no player sees.
- **Fix 2 (scene, test first).** E's doorway gets four banks (`E_DENSE`: 4 × 0.6 = 2.4, past twice the campfire's
  0.95). I and J keep the one shared bank of the closed foil. `dense_door_no_clear` now asks E ≥ 2 × C, the scene's own
  "half" (`door_clears_ordinary`) turned around. The test: the reading of 2026-12-15 (0.276 against 0.218) reads FAIL, red
  on the base code (2aececa82b); the fresh reader added the 1.5 × case (3049e46f69).

### black (dn_steady_front) and fire_edge (dn_fire_edge): stopped before, PASS after

- **What the record said.** On 2026-12-14 both runs stopped after about 4 s with UNKNOWN_THING: a scene asked for a plant
  that was gone.
- **Cause: the site.** The keeper `SITTING_Ignition_3` had `Plant_Grass64063` at (39,0,97), on the cell of
  `SteamGeyser49171`. A steam geyser is `destroyable=false`, so the empty stage (`stage_map`, `jawa/clear_area`) kept it,
  and the plant staged on that cell was lost on reload.
- **Fix, Ignition.** Each bay despawns undestroyable things before its first station
  (`range_scenes.clear_undestroyables` → `RM_CompAirFixture.DespawnUndestroyablesForStage`).
- **Fix, every mod.** `stage_map.empty_map` despawns them through a new companion helper,
  `JawaBench.BridgeTools.JawaBenchStageUndestroyables.DespawnUndestroyables` (438f4b0669): a fault of shared staging, so
  every mod's range had it. A game whose companion predates the helper keeps the old stage, and the stage log says so.
  Proven live on ArchSmall: map 0 of `RM_Range_Ignition_EMPTY` held 6 geysers; the helper despawned 7 undestroyable things (it counts every
  undestroyable thing, not only geysers), and the recount read 0 geysers.
  The Ignition adapter's own clear stays until every game runs the new companion; then it is a second decider, to remove.
- **The judge on black: NO, answered without a change.** GROUNDS: BAR "The game can choose nearby cooled spent ground for
  a fleeing worker" / "the retreat actually reaches breathable air". The live scene reads animals only, by design: the
  worker clause is decided offline (Conductor repair of 2026-12-04, written in the scene's docstring: live passes 2, 3 and 4
  read the worker staging INVALID, the plume at a held worker's cell too thin to make it cough). The offline case
  `black/smoke_retreat_never_ends_on_unsafe_black` runs the shipped retreat choice over one case per arm and read PASS
  (10 of 10) at 2026-12-14 19:15Z. My judge packet held the live scene only; the second look got the offline record.

### fan (dn_steady_works): FAIL before; the check was wrong

- **Readings.** `toward_exhaust_blind` read [0.051, 0.122] on Steve1 (2026-12-14) and [0.0549, 0.1216] on ArchSmall
  (rehearse4): stable, not random. The row compared the powered corridor's far cell with the unpowered one's at +600.
- **Theory, written before the experiment.** The powered fan had already blown the BlindSmoke out by +600, so its far
  cell was draining.
- **Map state at the fault** (rehearse4, BlindSmoke): powered far 0.055, outside 0.255; unpowered far 0.122, outside 0.
  ToxGas moves more slowly and passed: powered far 0.161 against unpowered 0.043.
- **Judgement: the instrument, not the mod.** The bar says "each moves toward and through the open exhaust under powered
  airflow", and that is met. The far-cell proxy read a race that the faster gas had already won.
- **Fix (check, test first).** `toward_exhaust_<k>` compares the far cell plus past the outlet (8ccc0f3883): the live
  readings give 0.310 against 0.122, PASS; a fan that moves nothing still FAILs. The judge: PASS, picture YES.
- **A second wrong row: `native_decay_<k>`.** After that fix, the rehearse after6 and its four visits on ArchSmall all failed `native_decay_blind`, and
  two of them also `native_decay_tox`. The row asked that each sealed corridor hold less gas at +1800 than at +60.
- **Map state at the fault.** The sealed BlindSmoke corridor (powered) summed 1.33 at +60, 2.53 at +600 and 1.70 at +1800
  in the rehearse; 0.47, about 2.5 and 1.26 in the four visits; 3.83, 2.47 and less in rehearse5, which passed. The gas
  decays from +600 to +1800 in every run.
- **Theory FD1, written before the experiment.** The puff reaches the gas grid over several ticks, so the +60 sum is a
  race that varies by run (3.83 down to 0.47), and "less than at +60" reads that race, not the decay.
- **Fix (check, test first).** Decay is read from the larger of the +60 and +600 sums (f38ed8789c). A gas that never
  decays still fails. The test plants the rehearse's own sums: red on the base code, green after. Old and new check on the
  same five live runs (the rehearse and four visits): the old check read FAIL 5 of 5, the new one PASS 5 of 5.

### fire_sense (dn_fire_rules): PASS before, FAIL in rehearse4; the watch was too short

- **Reading.** `ate_before_fire_duty` read [false, 0.080, 0.076]: the hungry colonist's food did not rise.
- **Map state at the fault.** The last job read was `Ingest` and the home fire burned: the colonist chose to eat with the
  fire alight, and food had not risen when the 600-tick watch closed.
- **Theory T3, written before the experiment.** A meal's nutrition lands only when the eating ends (vanilla
  `baseIngestTicks` 500). A colonist who starts eating after about tick 100 is read as "no meal" at +600. The 2026-12-14
  PASS started earlier.
- **Fix (check, test first).** The hungry watch runs to 1500 ticks and ends when the meal ends; the controls still read at
  +600; a passing run plays no tick past the later of the meal's end and +600 (77eea30093). Rehearse5 read PASS. The judge:
  PASS.

### each_effect_once (dn_each_effect_once): 1 UNMEASURED in 10; the bomb could kill its colonist

- **Reading.** In the speed comparison of 03:54, Ultrafast run 1 read UNMEASURED: every hediff read of the colonist said
  "gone (dead)". The other nine runs read PASS with the colonist alive (6 hediffs).
- **Cause.** The dev fixture `RM_IgnitionFixture_VanillaBomb` dealt damage 12. A vanilla brain has 10 hit points
  (`Data/Core/Defs/Bodies/BodyParts_General.xml`); heart 15, neck and head 25. So one hit that reaches the brain kills, and
  the scene's own docstring said the damage was chosen "so the colonist lives to be read". The cause of the one death was
  not read at the fault [guess ~80%: a brain hit, the only vital part one hit of 12 can destroy].
- **Fix (fixture, test first).** Damage 6. Ignition's soot follows the blast's reach, never its damage, so every reading
  stays. The test reads the fixture def: red on the base code (12 not < 10), green after (8a1cfe3d96). Deployed to
  ArchSmall (instance b) and relaunched.

### embers (dn_embers): the judge refused the picture, twice

- **The judge: NO.** GROUNDS: BAR "They remain visible as breeze builds and stronger fires in hard wind send longer
  glowing arcs". The gale-hearth picture shows no flame and no spark, though the same capture tool draws flames and
  sparks elsewhere (`fire_start_mark` S1, the shelter campfires).
- **Map state.** Both hearth pictures (calm and gale) show a dark square of about three by three cells and no campfire on
  the hearth cell (8,56), while the hearth rows read flights launched there (45 → 397 through the ramp). The standing save
  holds no campfire: the bay places it at the visit, so the save cannot say.
- **Change 1 (scene, test first).** A staged read `staged_hearth`: the campfire's cell beside each hearth picture. A gone
  campfire reads UNMEASURED (a destroyed thing reads "gone"), a moved one INVALID (8a545ea281). The rehearse and two visits
  read it PASS at (8,56): the campfire stands, and the picture does not show it.
- **The second judge: NO again**, GROUNDS PLAYER: "an opaque dark rock-textured block about three cells wide" hides the
  campfire in both pictures. The same dark blocks show in the shut room, the burning patches and the black field: the
  places of dense smoke.
- **Theory E-ART, written before the experiment.** The off-screen capture (`jawa/artboard_capture`) draws Ignition's dense
  smoke as opaque blocks, or does not draw the campfire (vanilla `Campfire` is `drawerType RealtimeOnly`), where a player
  at play zoom sees the campfire through translucent smoke. If the play-zoom picture shows the same block, it is a fault of
  the mod's smoke drawing, which a player sees.
- **Change 2 (scene, test first).** Each hearth picture gets a twin from the game's on-screen frame at play zoom
  (`screen=True`; c4fc9dab2c). The library's on-screen picture had never run from WSL, and it failed twice: first on
  the crop's folder (`os.makedirs('')` for a Windows path, fixed in the scene library at 5827c10275), then on reading the
  game's raw screenshot mid-write (`OSError [Errno 61] No data available`, fixed at cfb21a1d7a). Each fix has its test, red
  on the base. The raw play-zoom screenshots of 11:48 and 11:52 had landed whole, so I cropped them by hand.
- **Result: theory E-ART holds.** At play zoom the campfire stands on its cell under translucent grey smoke in calm air,
  and in the gale glowing streaks fly downwind from it. The off-screen capture of the same instant draws a dark block about
  three cells wide and no campfire. The judge's PLAYER refusal was the instrument's fault, not the mod's.
- **The third judge (fresh, play-zoom pictures): NO**, GROUNDS: BAR "Visible sparks rise and settle near a calm hearth". The
  calm still shows no spark in the air, while the readings count 69 flights launched in that window. This build is the one
  before 3439844951 (11:32 today), which ports the Ember look he approved at 11:00 AM to C#. That commit changes what a calm
  ember is (his ruling of 9:42 AM: in still air embers rise and wink out, and light nothing). Its line owes its own live
  captures and judge; the finding is handed to it with the pictures (below).
- **The off-screen capture's fault is filed** (fix not known after two attempts, below): `RIMMANDRAKE_FIX_ARTBOARD_CAPTURE_HIDES_CAMPFIRE_UNDER_A_BLOCK`. Until it is
  fixed, a judge of smoke or of a campfire gets the play-zoom pictures (`screen=True`).

### The off-screen capture's block: two theories tested, both refuted

The experiment staged one calm campfire on an empty stage, ran it 1800 ticks, and took every kind of picture of one rect at
one tick (evidence `D:\ClaudeWork\rimmandrake\evidence_artboard_campfire_2026-12-15`).

- **Theory A, draw order.** If the order of the queued draws put the smoke over the campfire as an opaque layer, the raw
  order (`base`) or the queue order (`sorted`) would differ from the capture's own order (`framesort`). Result: all four
  variants and the capture show the same opaque block. Refuted.
- **Theory D, stale property arena.** The engine's texture renderer reads each draw's colour and alpha from the active
  property arena, and the frame's snapshot swaps that arena out. If the capture ran after the snapshot, the smoke would lose
  its alpha. A companion built to render against the snapshot's arena found no snapshot at capture time, and the block did
  not change. Refuted; that code was taken out again and never landed.
- **Next theory, untested:** the smoke's texture is not bound in the texture renderer, so its quads draw black at full
  alpha. The ticket names where the decompiled engine sources and the staging scripts are.

### foam_path_through_fire (dn_fire_rules): FAIL once in six runs; the cause is not yet seen

- **The reading.** In the `after6` rehearse on ArchSmall, `reached_and_returned` read FAIL: at the second picture S2 the
  carrier stood at (6,8), not back at its start (3,8). The other five runs on this walk's code read PASS at (3,8): the
  final rehearse on ArchBig and the four runs of the speed comparison.
- **Theory F1, not yet tested.** Another job interrupted the carrier's walk back. Five runs did not repeat the fault, so
  the run could not test the theory.
- **Change (scene, test first).** When the walk ends short, the check now also reads the carrier's job at S2 (173aac24d5).
  A FAIL then names the job that stopped the walk. The verdict of a run that reaches (3,8) does not change.

### fire_start_mark (dn_fire_rules): the judge refused a picture I left out

- **The judge: NO.** GROUNDS: BAR "Three selectable marks appear at the start cells": no mark shows in the S1 picture.
- **Cause: my judge packet.** S1 is taken while the fires still burn. The marks are drawn at the Zone layer above the ash,
  and the scene takes its burned-out picture S2 last for exactly this (`selftest_fire_start_mark_visible.py`). The packet
  held S1 only. The second look got S2.

### Every restore read SITE in rehearse4 (all 13 scenarios)

- **Symptom.** Rehearse4 ran all 13 scenarios (4,343 s) and recorded 15 SITE faults, all in the `restore` phase. Every
  load logged "Tried to register the same load ID twice: null, pathRelToParent=/sourcePrecept,
  parent=RM_Grenade_StenchSmoke12282", so the standing save was not recorded (INCOMPLETE).
- **Cause.** Greentide's `RM_Grenade_StenchSmoke` listed vanilla BaseWeapon's three comps (Forbiddable, CompEquippable,
  Styleable) again, so each scribed `verbTracker` and `sourcePrecept` twice. A player loading any save with that grenade
  sees the same red errors. One such grenade lay on map 0 of the range save (the home map that `stage_map` keeps for the
  colonists, not the 464 × 464 stage).
- **Fix.** The def drops the three repeated comps; `src/RimMandrake/Greentide/selftest_greentide_grenade_comps.py` checks
  every mod's weapon defs (2,410 Defs files), red on the base code, green after (d2f2a3e095). The grenade was destroyed
  from the EMPTY stage's home map and the stage re-saved (reload: 0 error lines). Rehearse5 rebuilt the standing save
  (`--rebuild load_failed`).
- **A deploy trap on the way.** `deploy_custom_mods.py` without `--instance` deploys to game a (ArchBig). ArchSmall
  (instance b) kept the old def until the deploy named `--instance b`. ArchBig's Mods received the fixed def and
  GimmeSomeSlack from origin/main (harmless). Lesson filed.

### Three stops of my own making

- **A mid-run sync.** At 04:14 I synced the shelter and embers scene fixes into the clone that the running driver read.
  Every bay's fingerprint changed (a shared scene file is in every bay's import walk), so the nine queued visits refused in
  3 s each ("scene fingerprint is stale; rehearse again") and the speed comparison read no claim after `dn_each_effect_once`.
  Lesson filed.
- **The game changed hands.** I held ArchSmall through a holder process started as `sleep 8h`. It ended near 07:55, the
  lock went free, and another run (`RIMMANDRAKE_GIMME_SOME_SLACK_WALK_FAULTS_OF_2026_12_14`) claimed ArchSmall at 07:59. The
  speed comparison refused every run after its fifth (UNRUN in about 5 s each). I did not take ArchSmall back. The last
  rehearse and its loads ran on ArchBig, which was free: its list swapped to Ignition's small list (with Explosive
  Knockback, as on ArchSmall), the current companion and FlowWorks deployed, and at the end the list was put back, with the companion of origin/main, and the game left up. Lesson filed.
- **The live gate.** The bomb fixture is a Defs change, so `build_state.md` had to be read again before any rehearse
  ("mod-built NOT BUILT"). A read note, no row changed (1982890dbe).

### Waste removed

- **One adapter module served all 13 bays.** Each bay's fingerprint read all 36 scene files, so an edit of any one scene
  restaged every bay. Each bay now has its own module (`scenes/bay_<scenario>.py`), and the fresh reader made the member
  lookup lazy (c1924e43b6). An edit now restages one bay, not 13 (32 to 58 s a stage). The mid-run sync above shows the
  limit: a shared file (`surface_ext_heat.py`, `common.py`) still reaches every bay.
- **The Ignition scenes hold no fixed wait and no long clock advance.** `live_wait_lint.py list` (the check that
  `./publish` runs since bf5460f8f6) finds 0 cases in `src/RimMandrake/Ignition/scenes/`: no fixed sleep and no advance over
  2,500 ticks. Their clock is the dense runner's, woken by notify. Two 1 s polls in `northstar/walk_dense_stage.py` wait for
  the main menu while a map unloads; they stay (a poll interval, not a wait).
- **One watch grew, and ends early.** fire_sense's hungry watch runs to 1,500 ticks, not 600, but ends when the meal ends
  (above). The longer limit costs nothing on a passing run, and it cured a FAIL that was the watch's own.
- **Scene clock speed.** `scene_speed.py compare` runs a short scenario at Normal and at Ultrafast, alternating; a
  scenario whose every run agrees plays at Ultrafast from then on. Ultrafast agreed with Normal in every run of the six short scenarios. Four
  have the five runs of each speed that `scene_speed.py` needs (ArchBig, 11:56 to 13:37), and their visits now play at
  Ultrafast: `dn_red_sun` 164 s to 29 s, `dn_turning_wind` 143 s to 34 s, `dn_fire_weather` 173 s to 68 s, `dn_ash_storm` 149 s
  to 52 s (median scene wall; 10 of 10 runs read the same verdict at both speeds). A rehearse saves about 7.4 minutes (446 s).
  `sc_settings` (64 s to 23 s, 2 + 2 runs) and `dn_fire_rules` (154 s to 107 s, 2 + 2) agreed but are not yet proven; the long
  scenarios (`dn_calm_air` about 1,000 s, `dn_steady_works` 600 s, `dn_turn_north` 500 s, `dn_embers` 360 s) were not compared:
  ten runs of `dn_calm_air` alone take about three hours of a game. Those comparisons are the next saving.
- **The shared runner's time** is not edited here: the brief keeps `range_live.py`, `scene.py`, `scene_world.py` and
  `sitting_step.py` out of this line, and `RIMMANDRAKE_DEEP_CHECK_OF_LIVE_TEST_CODE_FOR_WASTED_TIME` (closed at bf5460f8f6)
  checked them. Rehearse5's split: 4,327.6 s wall, of which 3,657 s were outside the bridge's own work; `jawa/run_until`
  10,797 calls (132 s), `rimbridge/get_bridge_status` 8,849 (148 s), `jawa/session` 7,387 (115 s), `jawa/static_call`
  6,493 (59 s), `jawa/read_paths` 4,914 (75 s). The scenes' own walls barely moved (table): their time is the game clock
  their claims need, played at Normal speed unless a comparison proves a faster one.

## Changed code

Each change has its test, seen red on the base code and green after; the shas are on origin/main.

- `src/RimMandrake/Ignition/scenes/sc_shelter.py`: room E's doorway gets four smoke banks; `dense_door_no_clear` asks E at
  least twice C (2aececa82b; the reader's 1.5 × case 3049e46f69).
- `src/RimMandrake/Ignition/scenes/sc_fan.py`: `toward_exhaust_<k>` compares the far cell plus past the outlet (8ccc0f3883);
  `native_decay_<k>` reads decay from the larger of the +60 and +600 sums (f38ed8789c).
- `src/RimMandrake/Ignition/scenes/sc_fire_sense.py`: the hungry watch runs to 1,500 ticks and ends when the meal ends
  (77eea30093).
- `src/RimMandrake/Ignition/scenes/sc_embers.py`: the campfire's cell read beside each hearth picture (8a545ea281), and a
  play-zoom twin of each hearth picture (c4fc9dab2c).
- `src/RimMandrake/Ignition/scenes/sc_foam_path_through_fire.py`: when the carrier's walk ends short of its goal, the scene
  reads the carrier's job, so the next FAIL names what interrupted it (173aac24d5).
- `src/RimMandrake/Ignition/make_fixture_defs.py` and `Defs/Fixtures/RM_IgnitionFixtures.xml`: the dev fixture
  `RM_IgnitionFixture_VanillaBomb` deals 6, not 12 (8a1cfe3d96).
- `src/RimMandrake/Greentide/Defs/ThingDefs/RM_StenchGrenade_Items.xml`: no repeated comps (d2f2a3e095).
- `src/RimMandrake/Utils/stage_map.py` and the companion `JawaBenchStageUndestroyables`: the empty stage despawns
  undestroyable things such as steam geysers (438f4b0669).
- `src/RimMandrake/Utils/stage_check.py`: a name bound once and then mutated is not read as a constant (29f7d2a88b).
- `src/RimMandrake/Utils/save_scan.py`: `offstage_condition` (97c62fa214).
- `src/RimMandrake/Utils/scene_names.py`: `s.shot(screen=True)` from WSL saves its crop at the local spelling (5827c10275)
  and reads the raw screenshot until it reads whole (cfb21a1d7a).
- `src/RimMandrake/Ignition/scenes/range_scenes.py` and `scenes/bay_<scenario>.py`: one module per bay, each clearing undestroyables before staging (0d1c33318e; the reader made the member lookup lazy, c1924e43b6).
- `old-designs:design/concepts/Ignition/version/build_state.md`: a read note for the fixture change (1982890dbe).

Fresh reads: the first two reads repaired and flagged what they found (c1924e43b6, 3049e46f69). The read of 8a1cfe3d96 found
nothing to repair. For f38ed8789c, 173aac24d5, c4fc9dab2c, 5827c10275 and cfb21a1d7a, `fresh_reader.py read --fix`
answered "No paths need a fresh read": each file is FLAGGED, so it is not read again. The Greentide selftest's read is owed;
Greentide is piped off, and this line's order covers Ignition only.
