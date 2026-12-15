# Scene walk: Pyrelands live checks, 2026-12-15

Made by the direct line `RIMMANDRAKE_REPAIR_SHORTEN_AND_CHECK_EVERY_LIVE_TEST_OF_2`, a detached helper on the Conductor's order. The order carries his words of 11:14 PM PST 2026-12-14: go through every test, remove the pauses and delays it does not need, walk through each failing test and diagnose it from telemetry and the state of the map, rerun the ones whose verdicts differ, and move every test to a tightly controlled saved map.

All runs were on **Steve1**, the game on SteveDesktop, instance a, on the Pyrelands tier list (`design/concepts/Pyrelands/version/small_list.json`, tier `pyrelands`, 20 mods).
- Before: one run of each check on the old save, reloaded before every check, on the build of origin/main at the start of the line.
- After: pass A, the repeat experiments (expA), and pass B. Each check reloaded its standing save first.
- A run here is one check run alone: reload its save, then `northstar_driver/cli.py run --chains <its chains>`.

## The short answers

- 42 checks were walked.
- Before: 38 read all PASS. The other 4:
  - smoke weather: the sky row is owed to a judge, by design.
  - burn_rain_ends: a harness timeout cancel.
  - embergrass_regrows: UNDECIDED.
  - fire_catches: 2 rows UNMEASURED when a capture was refused.
- After, on the newest code: every check reads PASS, with three exceptions:
  - The sky row stays the judge's by design.
  - `scorchfruit_off_burn_bears_none` went RESTART once in 8 runs: a bystander was downed by smoke. The harness read it right; 5 repeats read PASS.
  - `embergrass_regrows` reads UNDECIDED in 3 of 5 runs, its day-3 share landing between its two readings. The look decides it: two fresh judges read the captures, PASS both times.
- Faults found: 10, every one in the harness or the site; no mod fault was found.
  - HARNESS (6):
    - a lock race on a check's own load;
    - four checks loading the wrong save;
    - a corpse counted as an off-site colonist;
    - an UNDECIDED reading that never took its capture;
    - three_skies' parts run in the wrong order;
    - a refused capture ending the fire_catches burn.
  - SHARED TOOL (1): play_zoom's bands were too large for the viewport.
  - TEXT (1): two UNDECIDED looks named a judge command that always refuses.
  - SHARED HARNESS (1): modcheck recorded a bridge lock refusal as a FAIL of the mod (found when the game passed to another run at 07:38).
  - SITE (1): the 33 wild animals on the old save.
- Each was fixed test first and landed. The commits are listed at the end.
- Wall time of the checks with a reading on both sides: 8,587 s before, 7,095 s after (median run of each), about 25 minutes saved per full pass. Wall time also moves with SteveDesktop's load: sc_burn_compounds ran the same 527,500 ticks in 907 s in pass A and in 1,421 s in the late pass B, when the other games on that machine were busy.
- Two trailing waits that fed no read were removed: 10,000 and 2,500 ticks. One more candidate was not removed: `fresh_burn_bonus` (sc_burn_compounds) waits 5,000 + 60,000 + 37,500 ticks, and I did not prove that its claim needs less.
- The paused share (`rm_game_paused_frac`) reads 1.00 before and after on every check, so it cannot show a saving here. Pyrelands steps its clock while the game is paused, which makes this number blind for this mod.
- Four pictures were read by a fresh Opus judge, blind where the check is blind: the three skies, the smoke sky, regrowth at day 3 and day 7, and the rain ending a Burn. All four PASS.

## The table

Columns:
- "save after": the standing save the check loads. `v030q` is the quiet save; `v030` is the natural save.
- "verdicts after": each after run, in order (pass A, the expA repeats, pass B).
- `LOCK_LOST`: a row the bridge refused because Steve1 had passed to another run at 07:38 (see "What I did not see").

| check | save after | verdict before | verdicts after (each run) | runs after | wall s before | wall s after (median) | ticks before -> after | paused share before -> after | can it see the picture |
|---|---|---|---|---|---|---|---|---|---|
| P_ambient_ash_drift | v030q | 1 PASS | 1 PASS; 1 PASS | 2 | 16 | 20 | 3000 -> 3000/3000 | 1.00 -> 1.00 (blind: the clock is stepped while paused) | 1 capture(s) taken, not judged here: the verdict is the state reads |
| P_animal_census | v030 | 1 PASS | 1 PASS; 1 PASS | 2 | 13 | 10 | 0 -> 0/0 | 1.00 -> 1.00 (blind: the clock is stepped while paused) | 1 capture(s) taken, not judged here: the verdict is the state reads |
| P_ashfall_drifts | v030q | 1 PASS | 1 PASS; 1 PASS | 2 | 67 | 56 | 14000 -> 11500/11500 | 1.00 -> 1.00 (blind: the clock is stepped while paused) | 1 capture(s) taken, not judged here: the verdict is the state reads |
| P_ashfall_weather_accumulation | v030q | 1 PASS | 1 PASS; 1 PASS | 2 | 19 | 18 | 2600 -> 2600/2600 | 1.00 -> 1.00 (blind: the clock is stepped while paused) | 1 capture(s) taken, not judged here: the verdict is the state reads |
| P_blackrain | v030q | 3 PASS | 3 PASS; 3 PASS | 2 | 152 | 126 | 34000 -> 34000/34000 | 1.00 -> 1.00 (blind: the clock is stepped while paused) | 1 capture(s) taken, not judged here: the verdict is the state reads |
| P_furnace_room | v030q | 1 PASS | 1 PASS; 1 PASS | 2 | 58 | 33 | 12605 -> 12605/12605 | 1.00 -> 1.00 (blind: the clock is stepped while paused) | 1 capture(s) taken, not judged here: the verdict is the state reads |
| P_grass_cover | v030q | 1 PASS | 1 PASS; 1 PASS | 2 | 16 | 13 | 0 -> 0/0 | 1.00 -> 1.00 (blind: the clock is stepped while paused) | 1 capture(s) taken, not judged here: the verdict is the state reads |
| P_mapgen_log | v030q | 1 PASS | 1 PASS; 1 PASS | 2 | 13 | 12 | 0 -> 0/0 | 1.00 -> 1.00 (blind: the clock is stepped while paused) | 1 capture(s) taken, not judged here: the verdict is the state reads |
| P_scorchfruit_produces | v030q | 1 PASS | 1 PASS; 1 PASS | 2 | 27 | 25 | 5100 -> 5100/5100 | 1.00 -> 1.00 (blind: the clock is stepped while paused) | 1 capture(s) taken, not judged here: the verdict is the state reads |
| P_scorchfruit_spoils | v030q | 1 PASS | 1 PASS; 1 PASS | 2 | 524 | 399 | 270000 -> 270000/270000 | 1.00 -> 1.00 (blind: the clock is stepped while paused) | 1 capture(s) taken, not judged here: the verdict is the state reads |
| P_startup_and_def_wiring | v030q | 1 PASS | 1 PASS; 1 PASS | 2 | 11 | 11 | 0 -> 0/0 | 1.00 -> 1.00 (blind: the clock is stepped while paused) | no capture: the verdict is the state reads alone |
| firehawk_crestfeather_yield | v030q | 2 PASS | 2 PASS; 2 PASS | 2 | 10 | 10 | 0 -> 0/0 | 1.00 -> 1.00 (blind: the clock is stepped while paused) | no capture: the verdict is the state reads alone |
| firehawk_first_sighting_letter | v030q | 3 PASS | 3 PASS; 3 PASS | 2 | 29 | 40 | 1860 -> 1860/1800 | 1.00 -> 1.00 (blind: the clock is stepped while paused) | no capture: the verdict is the state reads alone |
| sc_ash_watered | v030q | 3 PASS | 3 PASS; 3 PASS | 2 | 149 | 92 | 55200 -> 45200/45200 | 1.00 -> 1.00 (blind: the clock is stepped while paused) | 1 capture(s) taken, not judged here: the verdict is the state reads |
| sc_ashwallow | v030q | 1 PASS | 1 PASS; 1 PASS | 2 | 28 | 21 | 2600 -> 2600/2600 | 1.00 -> 1.00 (blind: the clock is stepped while paused) | 1 capture(s) taken, not judged here: the verdict is the state reads |
| sc_burn_comes_from_upwind | v030q | 1 PASS | 1 PASS; 1 PASS | 2 | 47 | 32 | 12270 -> 12270/12270 | 1.00 -> 1.00 (blind: the clock is stepped while paused) | no capture: the verdict is the state reads alone |
| sc_burn_compounds | v030q | 2 PASS | 2 PASS; 2 PASS | 2 | 1098 | 1421 | 527500 -> 527500/527500 | 1.00 -> 1.00 (blind: the clock is stepped while paused) | 1 capture(s) taken, not judged here: the verdict is the state reads |
| sc_burn_line_walks | v030q | 3 PASS/1 UNMEASURED | 4 PASS; 4 PASS; 4 PASS; 4 PASS; 3 PASS/1 UNMEASURED; 4 PASS | 6 | 551 | 309 | 42683 -> 40684/41539/40794/42934/40007/41684 | 1.00 -> 1.00 (blind: the clock is stepped while paused) | yes: the rain-ends-a-Burn captures; a fresh judge: the rain ended a line of fire, not a flood, PASS |
| sc_fire_catches_and_runs | v030q | 2 PASS/2 UNMEASURED | 4 PASS; 4 PASS | 2 | 498 | 697 | 22014 -> 26008/26009 | 1.00 -> 1.00 (blind: the clock is stepped while paused) | 6 capture(s) taken, not judged here: the verdict is the state reads |
| sc_fire_dusts_ash | v030q | 2 PASS | 2 PASS; 2 PASS | 2 | 189 | 96 | 11600 -> 11600/11600 | 1.00 -> 1.00 (blind: the clock is stepped while paused) | 2 capture(s) taken, not judged here: the verdict is the state reads |
| sc_fire_sense | v030q | 5 PASS | 5 PASS; 5 PASS | 2 | 86 | 53 | 4800 -> 4800/4800 | 1.00 -> 1.00 (blind: the clock is stepped while paused) | no capture: the verdict is the state reads alone |
| sc_firehawk | v030q | 3 PASS | 3 PASS; 3 PASS | 2 | 370 | 313 | 30570 -> 30570/30570 | 1.00 -> 1.00 (blind: the clock is stepped while paused) | no capture: the verdict is the state reads alone |
| sc_firehawk_amid_blaze | v030q | 2 PASS | 2 PASS; 2 PASS | 2 | 22 | 20 | 240 -> 240/240 | 1.00 -> 1.00 (blind: the clock is stepped while paused) | no capture: the verdict is the state reads alone |
| sc_firehawk_rewards | v030q | 3 PASS | 3 PASS; 3 PASS | 2 | 29 | 25 | 1860 -> 1860/1860 | 1.00 -> 1.00 (blind: the clock is stepped while paused) | no capture: the verdict is the state reads alone |
| sc_flamefang_venom | v030q | 5 PASS | 1 PASS/4 UNMEASURED; 5 PASS; 3 PASS/2 UNMEASURED; 5 PASS; 5 PASS; 5 PASS; 5 PASS; 5 PASS | 8 | 447 | 359 | 216860 -> 217370/217280/222440/216500/156890/217040/216230/216290 | 1.00 -> 1.00 (blind: the clock is stepped while paused) | no capture: the verdict is the state reads alone |
| sc_foreign_arrivals | v030 | 3 PASS | 3 PASS; 3 PASS | 2 | 18 | 15 | 1200 -> 1200/1200 | 1.00 -> 1.00 (blind: the clock is stepped while paused) | no capture: the verdict is the state reads alone |
| sc_furnace | v030q | 1 PASS | 1 PASS; 1 PASS | 2 | 15 | 14 | 362 -> 362/362 | 1.00 -> 1.00 (blind: the clock is stepped while paused) | 1 capture(s) taken, not judged here: the verdict is the state reads |
| sc_grass_regrows | v030q | 4 PASS/1 UNMEASURED | 4 PASS/1 UNMEASURED; 5 PASS; 3 PASS/2 LOCK_LOST; 4 PASS/1 UNMEASURED | 4 | 809 | 757 | 955598 -> 961349/961349/961349 | 1.00 -> 1.00 (blind: the clock is stepped while paused) | yes: day-3 and day-7 captures (new); a fresh judge: coming back at day 3, largely back at day 7, PASS |
| sc_grass_seen_under_ash | v030q | 4 PASS | 4 UNMEASURED; 4 PASS; 4 PASS | 3 | 346 | 343 | 113248 -> 53999/118999/118999 | 1.00 -> 1.00 (blind: the clock is stepped while paused) | 4 capture(s) taken, not judged here: the verdict is the state reads |
| sc_heat_dome | v030q | 3 PASS | 3 PASS; 3 PASS | 2 | 22 | 20 | 1990 -> 1990/1990 | 1.00 -> 1.00 (blind: the clock is stepped while paused) | 4 capture(s) taken, not judged here: the verdict is the state reads |
| sc_no_rain | v030q | 3 PASS | 3 PASS; 3 PASS | 2 | 30 | 24 | 5000 -> 5000/5000 | 1.00 -> 1.00 (blind: the clock is stepped while paused) | 1 capture(s) taken, not judged here: the verdict is the state reads |
| sc_one_ash_one_smoke_harm | v030q | 1 PASS | 1 PASS; 1 PASS | 2 | 150 | 137 | 12005 -> 12005/12005 | 1.00 -> 1.00 (blind: the clock is stepped while paused) | no capture: the verdict is the state reads alone |
| sc_populations | v030 | 3 PASS | 3 PASS; 3 PASS | 2 | 150 | 128 | 60000 -> 60000/60000 | 1.00 -> 1.00 (blind: the clock is stepped while paused) | 1 capture(s) taken, not judged here: the verdict is the state reads |
| sc_reload_keeps_the_burn | v030q | 1 PASS | 1 PASS; 1 PASS | 2 | 105 | 94 | 1 -> 1/1 | 1.00 -> 1.00 (blind: the clock is stepped while paused) | 1 capture(s) taken, not judged here: the verdict is the state reads |
| sc_rite_hook_alone | v030q | 2 PASS | 2 PASS; 2 PASS | 2 | 16 | 14 | ? -> 720/720 | 1.00 -> 1.00 (blind: the clock is stepped while paused) | no capture: the verdict is the state reads alone |
| sc_roofed_grass_declines | v030q | 7 PASS | 7 PASS; 7 PASS | 2 | 534 | 463 | 257519 -> 255019/255019 | 1.00 -> 1.00 (blind: the clock is stepped while paused) | 8 capture(s) taken, not judged here: the verdict is the state reads |
| sc_ruins | v030q | 2 PASS | 2 PASS; 2 PASS | 2 | 12 | 11 | ? -> 0/0 | 1.00 -> 1.00 (blind: the clock is stepped while paused) | 1 capture(s) taken, not judged here: the verdict is the state reads |
| sc_sand_shovel | v030q | 1 PASS | 1 PASS; 1 PASS | 2 | 10 | 9 | ? -> 0/0 | 1.00 -> 1.00 (blind: the clock is stepped while paused) | no capture: the verdict is the state reads alone |
| sc_scorchfruit | v030 | 5 PASS | 5 PASS; 4 PASS/1 UNMEASURED; 5 PASS; 5 PASS; 5 PASS; 5 PASS; 5 PASS | 7 | 262 | 212 | 83205 -> 83205/78920/83205/83205/83205/83205/83205 | 1.00 -> 1.00 (blind: the clock is stepped while paused) | 2 capture(s) taken, not judged here: the verdict is the state reads |
| sc_smoke_weather_chokes | v030q | 7 PASS/1 UNMEASURED | 8 UNMEASURED; 7 PASS/1 UNMEASURED; 7 PASS/1 UNMEASURED | 3 | 222 | 134 | 14255 -> 0/14255/14255 | 1.00 -> 1.00 (blind: the clock is stepped while paused) | yes: clear/smoke/smoke-end captures; a blind fresh judge read smoke, PASS |
| sc_three_skies | v030q | 4 PASS | 3 PASS/1 FAIL; 4 PASS; 4 PASS | 3 | 1381 | 481 | 60489 -> 41241/41241/41241 | 1.00 -> 1.00 (blind: the clock is stepped while paused) | yes: 4 sky captures; a blind fresh judge named all 4 skies right, PASS |
| sc_ullai | v030q | 3 PASS | 3 PASS; 3 PASS | 2 | 34 | 27 | 5480 -> 5480/5480 | 1.00 -> 1.00 (blind: the clock is stepped while paused) | 1 capture(s) taken, not judged here: the verdict is the state reads |

total wall of the checks with both readings: before 8587 s, after 7095 s (median run)

## The checks that failed, went UNMEASURED or changed

### The two standing saves (every check)
- Before: every check loaded `NS_Pyrelands_site_1_417df172fdb5_v030`. That save loads at 13.2h with 33 wild animals, 11 of them predators (Sytheclaw ×5, fire-hawk, flamefang and others). The wild animals roam through every scene. Only 3 chains shielded against the wild animals, and that shield only lets a chain go on after an animal harms a colonist; the shield does not remove the animals.
- Now: 38 checks load the quiet save `NS_Pyrelands_site_1_417df172fdb5_v030q`. I made it from the natural save by removing the 33 factionless animals, holding fire sources off, running the clock to 10.3h and saving. The quiet save loads at 10.9h with 0 wild animals, and its scan reads 0 interferers.
- 4 checks read the biome's own fauna or plants and keep the natural save: `sc_populations`, `sc_scorchfruit` (its plant census), `P_animal_census`, `sc_foreign_arrivals`.
- Both saves are adopted in `design/concepts/Pyrelands/version/range_saves.json`, and `live_plan.md` §Standing saves names them.
- Two ways a check now reaches its own save:
  - The route (`scene_sitting_run.py`) picks the scene's tag from range_saves bays (`pre_for`).
  - The four modules that load their own site (smoke weather, fire catches, grass under ash, roofed grass) load the scene's standing save (`validation._load_registered_site(t, SCENE)`).
- Why no check builds on a blank plot: every check stages on a fixed pad of the standing save. None needs a blank map.

### Paused share (every check)
- `rm_game_paused_frac` reads 1.00 before and after on every check: n=10 and n=72 per check, 0.99 over all of pass A (n=601). Pyrelands steps its ticks while the game is paused, so this number is blind here.
- The time split comes from the driver's `[bridge split]` line instead: load, ticks, reads, other, outside calls.
- Lesson filed: a paused share is blind when the clock is stepped.

### sc_three_skies (three_skies_from_noon, cinderfall_*, blackrain_wash)
- Before: PASS 4 in 1,381 s, of which 1,112 s were ticks (60,489 ticks). Almost all of that was `from_noon`'s wait to 10.5h, from wherever the chain stood, up to 24 game hours.
- Pass A, quiet save: 566 s, but `three_skies_from_noon` FAILED. The ash-fall capture read 14.70h, outside its 10h–14h window. The quiet save loads at 10.9h, and the lightning and cinderfall parts ran first, so the noon captures came about 2h late, plus a 1.8h settle. Class: HARNESS (the order of the chain's own parts).
- Fix (`7df90fc687`): the noon captures run first, and `skies_noon` is saved only while each capture still lands before 11.5h (`SKY_SAVE_HI`). `selftest_pyrelands_no_trailing_wait` has an ORDER check that went red before the fix and green after.
- After: PASS 4 in 398 s (expA), with every capture at 12.70h.
- Picture: a fresh Opus judge, shown the four sky captures shuffled and unlabelled, named all four right (ordinary rain, ash fall, black rain, cinderfall). Verdict: told apart at a glance, PASS. A still picture cannot show the drifts, the lightning, rain falling or fires going out; the check's state reads carry those.

### sc_fire_catches (fire_catches_and_runs)
- Before: 2 PASS + 2 UNMEASURED. At hour 8 the bridge refused the corner capture band (73×77 cells at root size 30: "does not fit in the viewport"). That error ended the burn, so no verdict came.
- Live probe on Steve1: the same rect is refused at root 30 both at the map corner (0,0) and mid-map (60,60), and taken at root 40, 45, 50, 60 and 70 in both places. The corner theory is refuted; `play_zoom.fit()` overestimates what one screen holds.
- Fixes:
  - `c6b4d6c905`: a refused capture is kept as a shot with no path and its error, and the burn reads on. Test first: `selftest_pyrelands_fire_catches` case `shot_fail_at`.
  - `c8d7806f8c`: `play_zoom.shoot` splits a refused band smaller and shoots again, at most 3 times (`FIT_RETRIES=3`, `FIT_SHRINK=0.7`). Test first: `selftest_graffiti_play_zoom` case `s8_refused_band_is_split`.
- After: PASS 4. The check takes longer than before (697 s against 498 s) because it now runs its whole day, where the old run stopped at hour 8.

### sc_smoke_weather_chokes and sc_grass_seen_under_ash
- Pass A: both UNMEASURED. Each module loads a fresh site itself, and the bridge concurrency guard refused that load. The route's own reload (another process) had ended less than 10 s before, inside `WINDOW_S=10`. The before-run of these two checks (the `before` column) passed only because its reload happened to end more than 10 s earlier. Class: HARNESS.
- Same run: these modules (and fire_catches and roofed_grass) loaded the NATURAL save even when the route had reloaded the quiet one.
- Fix (`dafd16bb9a`): `_load_registered_site(t, scene)` loads the scene's own standing save, and the route exports one driver lineage so the module's load is the same driver's. Test first: `selftest_pyrelands_standing_saves`.
- After: smoke 7 PASS + sky owed to a judge, 144 s (213 s before); grass under ash PASS 4, 343 s.
- Picture: the same fresh judge, shown the clear, full-smoke and smoke-end captures shuffled, named them clear, smoke, smoke. `smoke_sky_reads_as_smoke` stays UNMEASURED in the run by design (its verdict is the judge's word); the judge's word is "smoke".

### sc_flamefang_venom
- Before (natural save): PASS 5.
- Pass A (quiet save): `flamefang_bite_injects_venom` and the next 3 rows went UNMEASURED "RESTART: 1 colonist(s) live OFF the site map". The test colonist Trev had died of the flamefang's bite 90 ticks in (governor stop: death).
- Theories written before the repeats:
  - T1 MOD: a bite can kill a fresh colonist outright.
  - T2 SITE: the quiet save differs (spawn, pad, hour).
  - T3 HARNESS: the dead colonist is counted as off-site.
- Repeats on one build: quiet save PASS 5 in 4 of 4 runs, then PASS 5 again in pass B; natural save PASS 5 once, and once 3 PASS + 2 UNMEASURED. In that run the biter lay downed for 56 of 67 polls and never bit, on the save with 33 wild animals.
- Result:
  - T3 confirmed. `jawa/colonists_every_map` lists dead pawns whose corpses lie on a map; the current-map roster does not. So a corpse on the site map read as an off-site colonist. Fix `866ee5f597`: `northstar_site._colonists` returns the living only. Test first: `selftest_pyrelands_site` case `corpse_on_site` read 3, reads 2.
  - T1 stands as a rare chance: 1 death in 9 runs (before, pass A, 6 repeats, pass B). The bite (power 10) killed outright once. The body part it hit was not recorded.
  - T2 refuted: the quiet save passed 5 of 5 after the death.
  - The downed biter is SITE, on the natural save.

### sc_burn_line_walks (burn_rain_ends_a_burn)
- Before (natural save): `burn_rain_ends_a_burn` UNMEASURED: a `safe_advance` timeout cancel. 551 s.
- Pass A (quiet save): PASS 4 in 266 s.
- Theories written before the repeats:
  - S1 SITE: the natural save's wild cast slows the ticks.
  - H1 HARNESS: a random stall.
- Repeats: natural PASS ×2 (386 s, 309 s); quiet PASS ×1 (300 s) and once `burn_rain_ends_a_burn` UNDECIDED (638 s). The burned share at the end was 0.344, between "works" 0.035 and "fails" 0.5.
- The rain came at the same hour in every run (3.53h–3.67h after the light), and the fire was out 1.0h–1.5h after it. What varied was how far the fire spread before the rain: an added share of 0.026, 0.095, 0.085, 0.049 and 0.309.
- So S1 is refuted (the quiet save too), and H1 is not this symptom. The cause is the Burn's own spread before its rain, a chance of the fire. Class: MOD randomness inside the bar, not a fault.
- Picture: a fresh judge on burn_rain_lit, drawn and out: rings of fire with a scorched trail, ended by the rain before they took the map, "not a flood". PASS.
- Fix of the look text (`36d683ad3e`): the look named `judge_beside.py look --scene burn_rain_ends`, which refuses for Pyrelands (it has no judge contract). The look text now names a fresh `rm-judge` run that the live pass starts on the chain's own captures.

### sc_grass_regrows (embergrass_regrows)
- Before and pass A: UNDECIDED both times (day-3 share 0.516 and 0.551, 36% and 39% of the way), and no capture was ever taken. The capture sat after the line that raises the verdict.
- Fix (`4ddf77f7ff`): the day-3 and day-7 captures are taken before the verdict, and `furnace_room` likewise. Test first: `selftest_pyrelands_undecided_sees` (red before, green after; with a planted case).
- expA: PASS 5 (day-3 0.488, day-7 0.828).
- Picture: a fresh judge on day 3 and day 7: "grass coming back" at day 3 (about 60% covered, with a bare centre); "largely grown back" at day 7 (about 85%). PASS.

### sc_ash_watered and P_ashfall_drifts
- Trailing waits that no read used were removed (`c6b4d6c905`): 10,000 ticks in `_ten_ash_fertility_watered` and 2,500 in `ashfall_drifts`. Test first: `selftest_pyrelands_no_trailing_wait`, whose KEEP list holds the two waits a claim needs (`rite_hook_alone`, `_ten_walk_season`).
- ash_watered: 149 s → 81 s (55,200 ticks → 45,200).
- ashfall_drifts: 66.8 s → 50.6 s (14,000 ticks → 11,500).

### sc_scorchfruit (scorchfruit_off_burn_bears_none), pass B
- Before (natural save) and pass A: PASS 5.
- Pass B (natural save): `scorchfruit_off_burn_bears_none` went UNMEASURED "RESTART". A support colonist, Human68787, was downed during the row (RM_EyeSting 1.00, RM_SmokeInhalation 0.88; no hostiles).
- In this row a second burn is lit at PAD_FIRE_BORN (190,60). `_hold_site_colonists` drafts every colonist in place, about 45 cells away, for the 11,600 ticks of the burn. A drafted colonist cannot walk out of the smoke.
- Theories written before the repeats:
  - SITE theory: the burn's smoke drifts onto the camp, with the wind.
  - HARNESS theory: the drafted bystanders are held inside the smoke's reach.
  - MOD theory: smoke harm downs a healthy colonist within one row.
- Repeats on one build, natural save, Steve1 back on the Pyrelands tier: PASS 5 in 5 of 5 runs, no bystander downed.
- Result: the smoke downed a drafted bystander once in 8 runs (before, pass A, pass B, 5 repeats). The event did not come back, so the SITE, HARNESS and MOD theories cannot be told apart. The harness read it right: RESTART, damage to the test, never a verdict against the mod. Class: SITE or HARNESS, a rare chance. The bystander smoke is a polish line in `design/concepts/Pyrelands/version/polish.md`: shelter the bystanders for that row, as burn_line_walks does in R6_SHELTER.

### sc_roofed_grass_declines, P_furnace_room, P_scorchfruit_spoils, sc_burn_compounds
- These four checks are faster on the quiet save, with the same verdicts:
  - roofed: 534 s → 463 s.
  - furnace_room: 58 s → 33 s.
  - scorchfruit_spoils: 524 s → 399 s.
  - burn_compounds: 1,098 s → 907 s.
- furnace_room now takes its capture before an UNDECIDED verdict raises (`4ddf77f7ff`).
- sc_burn_compounds: PASS 2 in both after runs (907 s; 1,421 s in the late pass B on a slower tick rate).

### The cost of destroying plants (harness speed)
- `jawa/destroy_batch` costs about 4.3 ms per destroyed thing (live, quiet save):
  - 421 plants took 1.8 s net of a 0.8 s no-op call.
  - 531 things of every category took 2.4 s.
- Over the baseline batches it took about 206 s of 8,557 s (2.4%).
- The theory that the staging tool's read-back of each destroyed thing costs the time is refuted: that read-back reply has a fixed size.
- The Harmony patches on the destroy path, read live:
  - `Verse.Thing.Destroy` is patched by jawabench.eventrecorder, jawabench.health.prof, rm.leaningscrub.economy-capture, rm.stillsand.zuurrikfeeding and rm.warscar.chotrix.
  - `RimWorld.Plant.DeSpawn` is patched by rm.creaturebehaviors.treecrowns.
- Each patch body was then read:
  - The event recorder records items only, so a plant returns at once.
  - The economy capture returns null when no capture is active.
  - The zuurrik hook reads filth only.
  - The tree-crown hook sets a recompute flag.
  None does per-destroy work a burned plant would pay in play. What is left is the bridge tool's own per-thing path, which costs test speed only, under 3% of check wall time. The destroy cost fails test 1, and its filing was closed as not worth the touch (`rimflow file --not-worth-it`).
- The live switch-off probe (`probe4.sh`) did not run: it was copied without its execute bit (rc 126), and Steve1 went to another run at once after this line released its claim on Steve1's bridge lock at 10:35 PST.

## What I did not see

- **Steve1 passed to another run at 07:38**, 8h17m after this line claimed it, while `sc_grass_regrows` was finishing. Its last two rows were refused (`DriverHeldError`, shown as LOCK_LOST above), and so was its settings restore. Five Pyrelands switches were left False in the running game's memory (furnaceThermalEnabled, burrowOnFireEnabled, fireClockEnabled, fireHawkSpreadEnabled, burnLineEnabled). The settings file on disk (Dec 10) is untouched, so a restart restores them. How this line's claim on Steve1's bridge lock passed to the other run is unseen: `game_lock.py` keeps no history of claims that I can read from here.
- After a wait of about 1h45m in the queue, the rest of the walk ran on Steve1 (09:27–10:35 PST). A one-time guard first switched the game back from a GimmeSomeSlack list (24 mods) to the Pyrelands tier (20 mods) and relaunched it, which reloaded the five switches from the settings file on disk (written Dec 10). Then came the 5 scorchfruit repeats and the pass-B runs of sc_three_skies, sc_burn_compounds and sc_grass_regrows. Steve1 was released at 10:35.
- Which body part the flamefang bite hit when it killed the test colonist: the evidence does not record it.
- The fresh reader run (`fresh_reader.py read --fix`) over the changed code is owed. Pyrelands is `pipe off`, and the fresh reader takes an order to pass that stop only from the Conductor window or the owner. A launched run's order must travel with its launch (`detached_helper.py launch --ordered-fix`), and this line's launch carried none.
- A live look through `judge_beside.py` was not possible: Pyrelands commits no `version/judge_look_scenes.json`. The four looks went to a fresh judge on the chains' own captures instead (polish line in `design/concepts/Pyrelands/version/polish.md`).

## Commits (all on origin/main)
- `c6b4d6c905`: two trailing waits dropped; the burn keeps reading after a refused capture; the cinderfall order.
- `c78de05476`: the two standing saves adopted; the route reloads each scene's own save.
- `a819a415a1`: three lessons (the paused share is blind on stepped clocks; WSLENV for the concurrent-bridge pass; REFUSING reads as empty).
- `dafd16bb9a`: a check that loads its own map loads its standing save; the route is one driver lineage.
- `4ddf77f7ff`: an UNDECIDED reading's captures are taken before it raises.
- `7df90fc687`: three_skies' noon captures run first.
- `c8d7806f8c`: play_zoom splits a refused band and shoots again.
- `866ee5f597`: a corpse on the site map is not an off-site colonist.
- `0f2d7d0ac2`: the live plan names the standing saves.
- `36d683ad3e`: the burn looks name the judge that can look.
- `72a682baf8`: modcheck reads a bridge call refused before it was sent (DriverHeldError and its four siblings) as UNMEASURED, never FAIL. Shared code, outside this mod's test files; done because a lock refusal recorded as a mod FAIL misleads every mod's verdicts.
- `da51fcc86a`: two lessons (a run's claim on a game's bridge lock can pass to another run mid-walk; a nested ssh heredoc runs on this machine).
