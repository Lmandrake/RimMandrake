# Live plan: LeaningScrub 0.1.0

version: 0.1.0

This plan preserves the six existing showcases in `design/concepts/LeaningScrub/scenes.json` and adds one joined colony and loaded-payload scenario. A scenario is a shared place with overlapping observations. Its check IDs are readings of that place, not instructions to rebuild a new scene for each bar. The matrix retains all 123 locked bars. The three instrument bars have offline deciders; production use of their observers still occurs in the live scenarios.

No live result is claimed by this page. Finish the build and all offline tests first. Complete the Offline build and Blind challenge cards, land this page, and require `python3 src/RimMandrake/rimflow/report_cards.py live-gate LeaningScrub` to read OPEN before taking a game, deploying, staging or rehearsing. The gate authorizes the first complete immutable pass through `python3 src/RimMandrake/Utils/range_live.py rehearse LeaningScrub --game <free-game>`. Invoke that command once: it stages every original place, then reads all seven scenarios once in the stated order. Each test-table row retains that exact `initial_pass_command`; its ordinary `command` is the saved-original visit command. No legacy preparation callback runs as a reader. A later visit requires the current COMPLETE saved range. A measured early row reads the saved proof for that test, including every original scenario attempt, current saved identity and all whole-range nulls; unrelated owner-only unread observations leave the global range INCOMPLETE and do not supply acceptance. An actual failed null, stale build or missing original refuses every row. Record actual first-pass commands and fresh-judge records on their rows.

A packet reader is a deciding check, not a producer of observations. The legacy scene functions include destructive preparation and are not interchangeable with saved-range readers. Each station must have a real stage/read adapter and its phase collectors before the pass can run it. The saved composition is `src/RimMandrake/LeaningScrub/saved_range.py`, declared by `version/range.json`; individual family adapters keep their original stage and read boundaries. Retain legacy entries only as provenance in the table; use the exact saved-range commands and their independent captured states; never make a packet from its own verdict or replay whole legacy scene functions as read callbacks. A missing adapter is build work, not live evidence. No adapter or offline protocol result establishes live acceptance.

The user forbids testing a flyer's flight. Do not set `LSCRUB_OWNER_PRESENT=1`, launch a flyer, or execute the legacy flight arms of Crown or Bloom. The Shirrel flight reader requires original flight observations and cannot substitute capability flags or grounded movement. Its flight bars, the Crown arrival flight observation, and Bloom's eruption observation remain for the owner's act under that prohibition; retain their checks and bars without manufacturing PASS or calling them unavailable-game UNRUN. Non-flight observations in those stations still belong to this pass.

## Scenarios

| scenario | runs | bars | PASS reads | FAIL reads |
|---|---|---|---|---|
| weather_plain | sc_wind_plain, sc_gale_drawing, sc_wind_audio, sc_gale_exposure, sc_raid_weight, sc_scent, sc_vaporator | weather_calendar, wind_sound, lean_heading, plant_lean, gale_dust, gale_exposure, gale_raid_weight, upwind_scent, wind_vaporator, wind_plain, gale_drawing, wind_audio, raid_weight, scent | The same plain retains its heading across the calendar; Gale has the specified lean, motion, audio and exposure while off and Clear controls remove only their own effects. Wind power, scent direction and vaporator readings match the observed weather. Raid weighting reads the real eligibility factor without starting a raid. | Any direction or calendar mismatch; missing motion or sound; an off control leaks effects; exposure or power contradicts weather; scent ignores heading; an eligibility read is replaced by a raid or an assumed factor. |
| home_routes_expedition | sc_working_wind, sc_island_land, sc_creep, sc_home_routes, sc_ordered_travel, sc_walking, ix_route_growth | gale_turbines, vine_islands, vine_creep, vine_growth_exemption, walking, dependable_home_routes, ordered_crossing_policy, working_wind, island_land, creep, home_routes, ordered_travel | Ordinary useful work reaches the selected resource by the clear detour or waits/refuses before unsafe reservation. A named outward-and-return expedition or selected-stack haul crosses only for its selected pawn and job chain. Completion and cancellation revoke permission; saved identities resume correctly. Growth, islands and walking preserve their physical gates and ordinary work remains useful. | Automatic work enters armed hazards or repeatedly reserves an impossible unsafe route; a generic forced job obtains crossing permission; permission leaks to another pawn, map or later job; return or cancellation fails; growth bypasses an exemption; observed useful wind-powered work never occurs. |
| vine_rooms | sc_vine_contact, sc_dripping, sc_twitcher, sc_hollow, sc_crown, sc_rearing, sc_hoard, sc_quench, sc_sworn, sc_shedding, sc_strangler, sc_weeper, sc_lure | vine_hazard, dripping_harvest, twitcher, hollow_passage, crown_mob, rearing, hoard, quench, sworn, shedding, strangler, weeper, lure, vine_contact, dripping, hollow, crown | Attributed movement and contact produce each distinct vine response at the specified growth and body-size boundary; disabled and spared controls remain unharmed. Shared scratch settings govern damage and lethal protection before damage. Harvest, curing, lure, poses and saved clocks follow their own intervals. Crown residents plus in-transit actors remain within cap without replacing busy jobs. | Direct helper output substitutes for a movement result; a form behaves like another form; an immature, disabled or spared control triggers; lethal protection follows lethal damage; harvest or curing duplicates value; clocks or saved poses reset; crown attribution or cap is broken. A missing prohibited flight observation remains undecided. |
| runway_ecology | sc_stall_wait, sc_concealment, sc_lee_reveal, sc_stall_predation, sc_bloom, sc_arm_regrowth, sc_arm_food, sc_thornhold_quill, sc_thornhold_den, sc_surrik, sc_shokka, sc_fuzzviper, sc_ribbon_route, sc_pillowmoss, sc_tanglefuzz, sc_cruststar, sc_shirrel_flight, sc_rollbug, ix_conceal_hunt, ix_ecology_places, sc_sleeper | stall_freeze, ripple, windbreak_lee, stall_hunter, runway_bloom, vissler_arm_food, thornhold_quills, thornhold_den_stand, surrik_crustswim, ribbonwhip_wind_concealment, shirrel_glide, shirrel_flight_art, rollbug_carrion, shokka_ambush, fuzzviper_ambush, ribbonwhip_canopy_route, pillowmoss_wet_spot, tanglefuzz_den_ecology, cruststar_grazing_ecology, vissler_finite_arm_regrowth, stall_wait, concealment, lee_reveal, stall_predation, bloom, arm_regrowth, arm_food, thornhold_quill, thornhold_den, surrik, shokka, fuzzviper, ribbon_route, pillowmoss, tanglefuzz, cruststar, shirrel_flight, rollbug, sleeper, smother_craft, smother_claim | The same exposed, lee, canopy, litter, wet and den regions produce their distinct concealment, reveal and predation outcomes; Stall stops the wind-dependent activity and recovery resumes it. Animals retain valid busy and mental-state jobs. Arms are finite and regrow only after the shipped interval; grazing, carrion and ambush outcomes are attributed to real interactions. Required original temporal captures agree with state reads. | Cover works globally, a bare control conceals, Stall is ignored, a canopy-only route leaves canopy, a valid job is stolen, arms duplicate or regrow early, or ecological effects lack their real actors and timing. Missing original captures or prohibited flight evidence cannot pass. |
| sweetline_economy | sc_tree_landmark, sc_tree_shed, sc_tree_scratch, sc_tree_healing, sc_tree_bank, sc_felt_comfort, sc_tree_traces | sweetline_landmark, sweetline_canopy, sweetline_shed, sweetline_scratching, sweetline_felt_bank, felt_comfort, sweetline_visits, sweetline_scratching_healing, tree_landmark, tree_shed, tree_scratch, tree_healing, tree_bank, tree_traces | One tree and nearby workshop expose landmark, canopy, shedding, scratching, healing, persistent bank and visits together. Actual jobs acquire and consume products; felt gives its specified comfort, Smother claims cure once, and Dead Cane gives its measured premium in mixed fuel. The production observer reconciles independent object snapshots with complete claim, coat, bank, arm and fuel events, including save/reload. | A field or fabricated event substitutes for a real transaction; healing affects an ineligible part; a bank, claim or arm pays twice or loses identity; felts or fuel give no measured benefit; overflow, missing channels, unexplained balance change or changed saved identity occurs. |
| fire_accountability | sc_fire_bias, sc_stamping, sc_maker, sc_pyre_beliefs, sc_pyre_ritual, ix_fire_accountability | downwind_fire, fire_stamping, calling_pyre, fire_maker_witness_trail, fire_bias, stamping, maker | Controlled fire respects heading and the native stamper responds through its actual behavior. A report-capable observer identifies a maker only by direct unobstructed sight or a fresh continuous physical trail; an innocent, hidden maker, gap, stale trace and lost contact do not become knowledge. Ownership and fire use the same typed evidence without cross-attribution. Switches and reload preserve the promised behavior; beliefs and ritual have their stated effects. | An unseen actor position grants knowledge; a gap, stale trail, wrong event type, sleeping or off-map observer identifies a maker; known contact survives its loss rule; native stamping or wind bias is absent; ownership and fire disagree on the same observed act; reload invents or drops valid evidence. |
| loaded_colony | sc_native_cast, sc_ruins, sc_camps, sc_settings, sc_cuts, sc_colony_walk, sc_removed_save_preservation, sc_acoustic_payload, sc_proximity_hatch, floor_runtime, floor_persistence, floor_payload, floor_visual, floor_recovery, sc_smother_claim, sc_cane_fuel, ix_materials, sc_economy_production_observer | biome_cast, gale_turbines, sweetline_felt_bank, ruin_injections, scavenger_camps, save_aliases, acoustic_payload, proximity_hatch, settings, dependable_home_routes, ordered_crossing_policy, bark_wardens_removed, farmer_camps_removed, native_cast, cuts, colony_walk, smother_craft, dead_cane_fuel, premium_dead_cane, smother_claim, cane_fuel | The joined colony walk completes useful ordinary supply and deliberate trips in both action orders, with real labor, time, damage and counts recorded. Save/reload preserves current-schema identities, poses, clocks, banks and mixed-fuel credit once. Loaded native cast, map-generation payloads, settings, cuts, compatibility, acoustic and hatch manifests match their locked readings. Timing distributions measure production work; visible forms, overhang selection and acknowledgements remain readable. | One order of play breaks supply, expedition or saved identity; value pays twice; settings leak unrelated effects; removed content returns; required payloads or native cast are absent; a helper loop replaces production timing; a still picture substitutes for motion; recovery or the actual joined walk is unmeasured. |

## Matrix

| bar | decided by |
|---|---|
| biome_cast | loaded_colony |
| weather_calendar | weather_plain |
| wind_sound | weather_plain |
| lean_heading | weather_plain |
| plant_lean | weather_plain |
| gale_dust | weather_plain |
| stall_freeze | runway_ecology |
| gale_exposure | weather_plain |
| gale_turbines | home_routes_expedition, loaded_colony |
| gale_raid_weight | weather_plain |
| upwind_scent | weather_plain |
| downwind_fire | fire_accountability |
| ripple | runway_ecology |
| windbreak_lee | runway_ecology |
| stall_hunter | runway_ecology |
| vine_islands | home_routes_expedition |
| vine_creep | home_routes_expedition |
| vine_growth_exemption | home_routes_expedition |
| vine_hazard | vine_rooms |
| dripping_harvest | vine_rooms |
| twitcher | vine_rooms |
| hollow_passage | vine_rooms |
| crown_mob | vine_rooms |
| rearing | vine_rooms |
| walking | home_routes_expedition |
| hoard | vine_rooms |
| quench | vine_rooms |
| sworn | vine_rooms |
| shedding | vine_rooms |
| strangler | vine_rooms |
| weeper | vine_rooms |
| sleeper | runway_ecology |
| lure | vine_rooms |
| smother_craft | loaded_colony, runway_ecology |
| dead_cane_fuel | loaded_colony |
| sweetline_landmark | sweetline_economy |
| sweetline_canopy | sweetline_economy |
| sweetline_shed | sweetline_economy |
| sweetline_scratching | sweetline_economy |
| sweetline_felt_bank | sweetline_economy, loaded_colony |
| felt_comfort | sweetline_economy |
| sweetline_visits | sweetline_economy |
| runway_bloom | runway_ecology |
| vissler_arm_food | runway_ecology |
| thornhold_quills | runway_ecology |
| thornhold_den_stand | runway_ecology |
| surrik_crustswim | runway_ecology |
| ribbonwhip_wind_concealment | runway_ecology |
| shirrel_glide | runway_ecology |
| shirrel_flight_art | runway_ecology |
| rollbug_carrion | runway_ecology |
| ruin_injections | loaded_colony |
| wind_vaporator | weather_plain |
| scavenger_camps | loaded_colony |
| fire_stamping | fire_accountability |
| calling_pyre | fire_accountability |
| save_aliases | loaded_colony |
| acoustic_payload | loaded_colony |
| proximity_hatch | loaded_colony |
| settings | loaded_colony |
| dependable_home_routes | home_routes_expedition, loaded_colony |
| ordered_crossing_policy | home_routes_expedition, loaded_colony |
| fire_maker_witness_trail | fire_accountability |
| premium_dead_cane | loaded_colony |
| shokka_ambush | runway_ecology |
| fuzzviper_ambush | runway_ecology |
| ribbonwhip_canopy_route | runway_ecology |
| pillowmoss_wet_spot | runway_ecology |
| tanglefuzz_den_ecology | runway_ecology |
| cruststar_grazing_ecology | runway_ecology |
| vissler_finite_arm_regrowth | runway_ecology |
| bark_wardens_removed | loaded_colony |
| farmer_camps_removed | loaded_colony |
| sweetline_scratching_healing | sweetline_economy |
| route_observer | offline:sc_route_observer |
| witness_observer | offline:sc_witness_observer |
| economy_observer | offline:sc_economy_observer |
| wind_plain | weather_plain |
| gale_drawing | weather_plain |
| wind_audio | weather_plain |
| working_wind | home_routes_expedition |
| raid_weight | weather_plain |
| scent | weather_plain |
| fire_bias | fire_accountability |
| stall_wait | runway_ecology |
| concealment | runway_ecology |
| lee_reveal | runway_ecology |
| stall_predation | runway_ecology |
| island_land | home_routes_expedition |
| creep | home_routes_expedition |
| home_routes | home_routes_expedition |
| ordered_travel | home_routes_expedition |
| vine_contact | vine_rooms |
| dripping | vine_rooms |
| hollow | vine_rooms |
| crown | vine_rooms |
| smother_claim | loaded_colony, runway_ecology |
| cane_fuel | loaded_colony |
| tree_landmark | sweetline_economy |
| tree_shed | sweetline_economy |
| tree_scratch | sweetline_economy |
| tree_healing | sweetline_economy |
| tree_bank | sweetline_economy |
| tree_traces | sweetline_economy |
| native_cast | loaded_colony |
| bloom | runway_ecology |
| arm_regrowth | runway_ecology |
| arm_food | runway_ecology |
| thornhold_quill | runway_ecology |
| thornhold_den | runway_ecology |
| surrik | runway_ecology |
| shokka | runway_ecology |
| fuzzviper | runway_ecology |
| ribbon_route | runway_ecology |
| pillowmoss | runway_ecology |
| tanglefuzz | runway_ecology |
| cruststar | runway_ecology |
| shirrel_flight | runway_ecology |
| rollbug | runway_ecology |
| stamping | fire_accountability |
| maker | fire_accountability |
| cuts | loaded_colony |
| colony_walk | loaded_colony |

## Shared scene design

`weather_plain` uses one open plain beside an instrumented wind-work site. Read the calendar, heading, plants, dust, audio, exposure, scent and vaporator under their specified weather and off controls. The raid-weight check reads the shipped incident eligibility factor only; it starts no raid. Reuse the same fixed camera region for temporal readings, with the captures required by each scene contract.

`home_routes_expedition` keeps a useful resource, clear detour, armed island edge, ordinary hauler and explicitly selected expedition on one work site. Observe normal work first and expedition first in separate saved branches. Vary route obstruction before selection and after planning; include an unsafe destination, mature and immature growth, disabled hazards, physical size controls, cancellation, completion and reload. The route collector reads native job and cell states independently of permission exports. The selected-stack expedition must bring its actual pickup home; reaching an arbitrary cell alone does not decide useful hauling.

`vine_rooms` puts the distinct forms beside the same route without merging their controls. Observe growth, armed state, victim identity, damage, harvest, cure progress and saved pose through actual ticks and contacts. Shared global scratch controls apply before damage. Keep Crown's grounded resident, busy-job and cap observations, but do not execute its flight arm. The no-flight rule leaves that observation for the owner.

Stage `runway_ecology` last, with its original Stall auxiliary map and sealed grounded hunter variant created after all other original casts. The main saved range contains no flyer. `runway_ecology` joins exposed ground, tree canopy, windbreak lee, fuzz edge, wet spot, crust and den. The same population supplies busy-job and mental-state controls while wind, Stall and recovery vary. Observe natural encounters and finite-arm consequences in original temporal streams. Keep Bloom's grounded scatter, sway, shed and emergence observations. Preserve the owner flight requirements without launching Eruptors or Shirrels. Use the committed `version/judge_look_scenes.json` contracts for the captured edge checks. Obtain fresh judges when the standing live rules require them.

`sweetline_economy` places the original trees, coat users, healing cohorts and bank visitors together; `loaded_colony` supplies actual material work and mixed-fuel consumption on its shared forty-worker station. Start the real production observer before any transaction. Collect raw events and independent before/after object snapshots for every claim, coat, bank, arm and fuel channel; include interrupted/resumed work and save/reload. `sc_economy_production_observer` is an additional reconciliation reading of the loaded colony production activity. The reconciliation does not replace the specific craft, fuel, healing or comfort deciders.

`fire_accountability` is a separated fire-safe area with the native stamper, two distinguishable makers, an innocent and report-capable witnesses. Use controlled fires and actual taking events without a raid. Collect direct sight, blocked sight, fresh continuous trail, broken trail, stale trace, loss, map change and reload from native perception and independently read engine states. The shared witness collector must not receive a hidden actor's position as a search destination. Keep fire and ownership event types distinct. Carry fire-bias in this same station; Calling Pyre remains characterization under `OWNER:1794835478275153823`, with no deferred-scope marker counted as acceptance.

`loaded_colony` joins the route, wind-powered task and material economy stations into ordinary play. Run both recorded action orders with actual jobs; save and reload the same current-schema objects, not fresh replacements. Read production runtime distributions while useful work runs. Read loaded casts, exclusions, map-generation payloads, settings, acoustic/proximity payloads, recovery and visual controls without another reset for each bar. The existing six showcase saves remain the owner-facing views; this joined scenario establishes that they coexist in useful play.

These seven scenarios have different necessary shared environments: the weather plain, useful crossing route, distinct vine rooms, connected ecology regions, tree/material transactions, isolated fire accountability, and a saved ordinary colony. Each owns bars no other scenario decides. The colony station deliberately overlaps route, wind power and material bars to expose their interaction. Do not multiply these into one scenario per check ID.

## Commands and records

The table below preserves each deciding live check's exact test-table command. A `bridge:` entry is the existing bridge-suite recipe, not a shell command. A script that reads a packet runs only after its named original evidence has been collected; use that script's documented evidence argument or environment variable. No command here authorizes a legacy restage or a prohibited flight.

After the gate opens, choose an actually free named game, deploy the small list once through the prescribed repair command, and prepare its range. The exact range commands are `python3 src/RimMandrake/Utils/range_live.py rehearse LeaningScrub --game <named-game>` followed by `python3 src/RimMandrake/Utils/range_live.py check LeaningScrub`. The pass uses `python3 src/RimMandrake/Utils/range_live.py visit LeaningScrub --game <named-game> --scene <scenario>` for each staged scenario. Substitute only a queried game and a scenario name from this page; a complete matching range is required.

Read each check's worst value, its locked limit and the number of cases or observations. Preserve original captures, production logs and independent state reads. Class every non-pass as mod, check or scene error; an incomplete measurement is not PASS. Change no mod inside the pass. Record each result through the prescribed `maturation.py live-row` command with its actual build identity and fresh-judge record, then release the game when the pass and its judge work stop. Repair offline as one batch and revisit only scenarios whose inputs changed. Use UNRUN with its exact command only when no queried game can take the authorized pass, recording each holder; an unopened gate or an owner-only act is a different condition.

| check | exact command |
|---|---|
| sc_wind_plain | `bridge: src/RimMandrake/LeaningScrub/validation.py scene_wind_plain` |
| sc_gale_drawing | `bridge: src/RimMandrake/LeaningScrub/validation.py scene_gale_drawing` |
| sc_wind_audio | `python3 src/RimMandrake/LeaningScrub/validation_wind_witness.py scene_wind_audio` |
| sc_gale_exposure | `bridge: src/RimMandrake/LeaningScrub/validation.py scene_gale_exposure` |
| sc_raid_weight | `bridge: src/RimMandrake/LeaningScrub/validation.py scene_raid_weight` |
| sc_scent | `bridge: src/RimMandrake/LeaningScrub/validation.py scene_scent` |
| sc_vaporator | `bridge: src/RimMandrake/LeaningScrub/validation_wind_witness.py scene_vaporator` |
| sc_working_wind | `bridge: src/RimMandrake/LeaningScrub/validation.py scene_working_wind` |
| sc_island_land | `bridge: src/RimMandrake/LeaningScrub/validation.py scene_island_land` |
| sc_creep | `bridge: src/RimMandrake/LeaningScrub/validation.py scene_creep` |
| sc_home_routes | `bridge: src/RimMandrake/LeaningScrub/validation.py scene_home_routes` |
| sc_ordered_travel | `bridge: src/RimMandrake/LeaningScrub/validation.py scene_ordered_travel` |
| sc_walking | `python3 src/RimMandrake/LeaningScrub/validation_vines.py scene_walking` |
| ix_route_growth | `bridge: src/RimMandrake/LeaningScrub/validation.py scene_ix_route_growth` |
| sc_vine_contact | `python3 src/RimMandrake/LeaningScrub/validation_vines.py scene_vine_contact` |
| sc_dripping | `bridge: src/RimMandrake/LeaningScrub/validation.py scene_dripping` |
| sc_twitcher | `python3 src/RimMandrake/LeaningScrub/validation_thorns.py scene_twitcher` |
| sc_hollow | `bridge: src/RimMandrake/LeaningScrub/validation.py scene_hollow` |
| sc_crown | `bridge: src/RimMandrake/LeaningScrub/validation.py scene_crown` |
| sc_rearing | `bridge: src/RimMandrake/LeaningScrub/validation.py scene_rearing` |
| sc_hoard | `bridge: src/RimMandrake/LeaningScrub/validation.py scene_hoard` |
| sc_quench | `bridge: src/RimMandrake/LeaningScrub/validation.py scene_quench` |
| sc_sworn | `python3 src/RimMandrake/LeaningScrub/validation_six.py scene_sworn` |
| sc_shedding | `python3 src/RimMandrake/LeaningScrub/validation_edges.py scene_shedding` |
| sc_strangler | `python3 src/RimMandrake/LeaningScrub/validation_ecology.py scene_strangler` |
| sc_weeper | `python3 src/RimMandrake/LeaningScrub/validation_vines.py scene_weeper` |
| sc_sleeper | `bridge: src/RimMandrake/LeaningScrub/validation.py scene_sleeper` |
| sc_lure | `bridge: src/RimMandrake/LeaningScrub/validation.py scene_lure` |
| sc_stall_wait | `bridge: src/RimMandrake/LeaningScrub/validation.py scene_stall_wait` |
| sc_concealment | `bridge: src/RimMandrake/LeaningScrub/validation.py scene_concealment` |
| sc_lee_reveal | `bridge: src/RimMandrake/LeaningScrub/validation.py scene_lee_reveal` |
| sc_stall_predation | `bridge: src/RimMandrake/LeaningScrub/validation.py scene_stall_predation` |
| sc_bloom | `bridge: src/RimMandrake/LeaningScrub/validation.py scene_bloom` |
| sc_arm_regrowth | `bridge: src/RimMandrake/LeaningScrub/validation.py scene_arm_regrowth` |
| sc_arm_food | `bridge: src/RimMandrake/LeaningScrub/validation.py scene_arm_food` |
| sc_thornhold_quill | `python3 src/RimMandrake/LeaningScrub/validation_thorns.py scene_thornhold_quill` |
| sc_thornhold_den | `python3 src/RimMandrake/LeaningScrub/validation_thorns.py scene_thornhold_den` |
| sc_surrik | `python3 src/RimMandrake/LeaningScrub/validation_ecology.py scene_surrik` |
| sc_shokka | `python3 src/RimMandrake/LeaningScrub/validation_edges.py scene_shokka` |
| sc_fuzzviper | `bridge: src/RimMandrake/LeaningScrub/validation.py scene_fuzzviper` |
| sc_ribbon_route | `bridge: src/RimMandrake/LeaningScrub/validation.py scene_ribbon_route` |
| sc_pillowmoss | `bridge: src/RimMandrake/LeaningScrub/validation.py scene_pillowmoss` |
| sc_tanglefuzz | `python3 src/RimMandrake/LeaningScrub/validation_six.py scene_tanglefuzz` |
| sc_cruststar | `bridge: src/RimMandrake/LeaningScrub/validation.py scene_cruststar` |
| sc_shirrel_flight | `python3 src/RimMandrake/LeaningScrub/validation_edges.py scene_shirrel_flight` |
| sc_rollbug | `bridge: src/RimMandrake/LeaningScrub/validation.py scene_rollbug` |
| ix_conceal_hunt | `bridge: src/RimMandrake/LeaningScrub/validation.py scene_ix_conceal_hunt` |
| ix_ecology_places | `bridge: src/RimMandrake/LeaningScrub/validation.py scene_ix_ecology_places` |
| sc_tree_landmark | `python3 src/RimMandrake/LeaningScrub/validation_ecology.py scene_tree_landmark` |
| sc_tree_shed | `python3 src/RimMandrake/LeaningScrub/validation_six.py scene_tree_shed` |
| sc_tree_scratch | `python3 src/RimMandrake/LeaningScrub/validation_six.py scene_tree_scratch` |
| sc_tree_healing | `python3 src/RimMandrake/LeaningScrub/validation_six.py scene_tree_healing` |
| sc_tree_bank | `python3 src/RimMandrake/LeaningScrub/validation_ecology.py scene_tree_bank` |
| sc_felt_comfort | `bridge: src/RimMandrake/LeaningScrub/validation.py scene_felt_comfort` |
| sc_tree_traces | `python3 src/RimMandrake/LeaningScrub/validation_six.py scene_tree_traces` |
| sc_smother_claim | `bridge: src/RimMandrake/LeaningScrub/validation.py scene_smother_claim` |
| sc_cane_fuel | `bridge: src/RimMandrake/LeaningScrub/validation.py scene_cane_fuel` |
| ix_materials | `bridge: src/RimMandrake/LeaningScrub/validation.py scene_ix_materials` |
| sc_economy_production_observer | `python3 src/RimMandrake/LeaningScrub/validation_economy_capture.py` |
| sc_fire_bias | `bridge: src/RimMandrake/LeaningScrub/validation.py scene_fire_bias` |
| sc_stamping | `bridge: src/RimMandrake/LeaningScrub/validation.py scene_stamping` |
| sc_maker | `bridge: src/RimMandrake/LeaningScrub/validation.py scene_maker` |
| sc_pyre_beliefs | `bridge: src/RimMandrake/LeaningScrub/validation.py scene_pyre_beliefs` |
| sc_pyre_ritual | `bridge: src/RimMandrake/LeaningScrub/validation.py scene_pyre_ritual` |
| ix_fire_accountability | `bridge: src/RimMandrake/LeaningScrub/validation.py scene_ix_fire_accountability` |
| sc_native_cast | `bridge: src/RimMandrake/LeaningScrub/validation.py scene_native_cast` |
| sc_ruins | `bridge: src/RimMandrake/LeaningScrub/validation.py scene_ruins` |
| sc_camps | `bridge: src/RimMandrake/LeaningScrub/validation.py scene_camps` |
| sc_settings | `bridge: src/RimMandrake/LeaningScrub/validation.py scene_settings` |
| sc_cuts | `bridge: src/RimMandrake/LeaningScrub/validation.py scene_cuts` |
| sc_colony_walk | `bridge: src/RimMandrake/LeaningScrub/validation.py scene_colony_walk` |
| sc_removed_save_preservation | `bridge: src/RimMandrake/LeaningScrub/validation.py scene_removed_save_preservation` |
| sc_acoustic_payload | `bridge: src/RimMandrake/LeaningScrub/validation.py scene_acoustic_payload` |
| sc_proximity_hatch | `bridge: src/RimMandrake/LeaningScrub/validation.py scene_proximity_hatch` |
| floor_runtime | `bridge: src/RimMandrake/LeaningScrub/validation.py scene_floor_runtime` |
| floor_persistence | `bridge: src/RimMandrake/LeaningScrub/validation.py scene_floor_persistence` |
| floor_payload | `bridge: src/RimMandrake/LeaningScrub/validation.py scene_floor_payload` |
| floor_visual | `bridge: src/RimMandrake/LeaningScrub/validation.py scene_floor_visual` |
| floor_recovery | `bridge: src/RimMandrake/LeaningScrub/validation.py scene_floor_recovery` |
