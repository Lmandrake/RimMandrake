# FlowWorks 0.1.0: the vision

Written only from the root paragraph he approved (`record.json` root, OWNER:1793794915205594887), `sheet.md`, his cards of 2026-11-05 and, for line 9, his card of 2026-11-14. No sentence is inferred. Convergent and Divergent are measured against this text.

1. FlowWorks lets you dig canals, pits, moats and trenches into the ground, and the liquids already on the map (water, tar, fuel, slime) flow into what you dug and settle at one level.
2. Every liquid comes from a real supply: the pond you draw from visibly drops and refills slowly, and a body at the map edge is endless.
3. Its main job is deadly earthworks: moats, covered pit traps, sluices and drawbridges that you fill, drain and set alight at the moment you choose.
4. It is judged first on one raid: raiders swim a deep moat under a raised drawbridge and tire, a sluice drains it, the drained hole holds them as prisoners, and chemfuel pumped in from above is lit by a colonist tossing a flame from the rim. (0.1.0 is judged on that sequence with ordered and placed pawns; that raiders do it by their own will is 0.2.0's proof, by his word 2026-11-23, OWNER:1795504867390195471; `next_version/README.md`.)
5. A pit reads as a hole with deep walls; ladders, climbing gear and jumps are the only ways in and out, and raiders make a ladder to fetch comrades who fell in. (The raiders' ladder is built; its proof is 0.2.0, same word.)
6. (Moved: canal-side wetting left 0.1.0 for 0.2.0 by his card 2026-11-14, OWNER:1794721673433243094; `next_version/README.md`.)
7. Pipes, pumps, tanks and hoses are one network moving the same real litres from the same supply.
8. Every feature has superb Mod Settings; there is no worldgen and no multiplayer support.
9. A pit dug on a geyser and filled over the vent is a hot tub, and a pawn coated in oil, tar, blood or another staining liquid carries it as a condition and washes it off in normal water (his card 2026-11-14, "Bars for all four now", OWNER:1794693278631337978; bars `inv_geyser_tub`, `inv_liquid_coating`).

## 0.2.0 (MINOR, opened and locked 2026-11-30 on his scope answer OWNER:1796105717630665211)

His words, about 10:14 PM PST 2026-11-30, after the Conductor proposed to cut `next_version/scope_proposal_0.2.0.md` in two: *"Yes ship in 0.2.0 (fountain). We're really going to address raids? I guess so... that's the last bar in case we need to push it farther, ok? I still feel we need better testing technology for raids, but perhaps we're ready after all this pipeline and BRIDGE work. Leave the tossed flame in Flowworks for now until Ignotion has it, so we can pass bars ok today. Ok. This agreement looks good. Lock it in for FlowWorks, but we don't start it until GSS next increment is done."* And about 10:16 PM PST: *"Flowworks doesn't go until after all the current pipeline work is complete as well..."*

The version is locked and does not start: the mod stays switched off (act ct_000395) until the next increment of Gimme Some Slack is done and the current pipeline work is complete. Nothing of 0.2.0 needs Ignition, and 0.2.0 moves nothing to Ignition.

Every line of 0.1.0 above stands. 0.2.0 adds, in the order of work:

10. The liquid network reaches into the earthworks: a pipe follows a pit's walls and floor and stays connected through later cuts; a buried pipe shows in the pipe view and in a deeper cut; an intake draws a deep pool through a pump; a bigger pump feeds more ends and lifts deeper (bars `pipe_follows_pit_floor_and_wall`, `buried_pipe_shows_and_exposes`, `pool_intake_feeds_pump`, `bigger_pump_serves_more`).
11. Several liquids share one network: each tank has a set liquid, each outlet a picker, a built central monitor opens one panel, and each tank shows its real fill (`set_liquid_per_tank_and_outlet`, `monitor_opens_network_panel`, `tank_side_shows_fill_and_liquid`).
12. The fountain, a showpiece in calm air: it runs, caps its jet at the maximum head, catches its fall, returns a ditch's liquid through an intake and pump, shows each liquid by its motion and freezes (`fountain_runs_and_returns`, `fountain_liquid_reads_by_motion`). Every liquid runs unlit. Its wind and its flames wait for Ignition.
13. Wet ground is one thin film: a canal's film waters crops and reads damp before it floods, a pour spreads visibly and inspection tells its source, a swale is a soaking floor, and heavy rain (black rain too) fills open moats and tanks (`canal_film_crops_drink`, `pour_spreads_inspect_tells`, `swale_soaks_and_enriches`, `rain_fills_open_moat_and_tank`). These carry the intent of 0.1.0's moved wetting bars (`next_version/wetting_from_0.1.0.json`): under his ruling "ALL game wetness should now migrate to a thin film", the film is standing water only where it is deep enough to flood.
14. Dig, fill and repair are found in one place with a true preview (`dig_fill_repair_in_one_place`).
15. The repairs of his fifth walk: pit depth and frames, the wet sluice face, the still sign over a hidden body, drawbridge shores and looks, the steel railing over a pawn, the deployed hose reel (`pit_depth_reads_beside_pawn`, `water_reaches_shut_sluice_face`, `hidden_body_shows_still_sign`, `drawbridge_clean_shores_and_looks`, `steel_bridge_pawn_planted`, `deployed_reel_hides_feed`).
16. The four works stand on their approved footprints, and the restored grade is named Refurbished (`works_on_approved_footprints`).
17. Plain on/off Mod Settings for every major feature, each mechanic acting by its conditions, and the name "FlowWorks: Earth & Water" (`feature_switches_plain_by_conditions`, `mod_named_earth_and_water`).
18. **Last:** raiders choose their own way through the earthworks (`raiders_find_their_own_way`). No other bar reads it, and it is last in the order of work, so it can move to a later version alone. Before its scene may run, the raid pause must be lifted for it (`python3 src/RimMandrake/rimflow/raid_pause.py show`).

**The tossed flame stays as it ships.** `inv_toss_flame` and `toss_flame_from_rim` are 0.1.0 bars and stay in FlowWorks, unchanged, until Ignition has the toss.

**Waits for Ignition (a later FlowWorks version):** the fountain's wind and its burning liquids; fuel spills from a hose or outlet that can be lit; the tossed flame moving out to Ignition, with its art and proof; fire drawn under a bridge deck (the draw contract); the smoke and gas draft.

**Later by his word or the page:** the ground-matching pit cover, gas in pipes, ship loading orders, the sculpture range, building in standing water in general, still lakes as dug basins, pit-floor soils, the dig rig and droid digging, the melee shove, tide marks and waves, siege raids, world river colours, joined gravel heaps, drowned electronics.

**Work that adds no bar** and **the polish lines taken** are listed in `VERSION.json` (`work_no_bar`) and placed line by line in `next_version/scope_proposal_0.2.0.md` (§Polish disposition, with the opening's changes in the block at its top) and on `polish.md`.
