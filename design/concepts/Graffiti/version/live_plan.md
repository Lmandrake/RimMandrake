# Live plan: Graffiti 0.1.0

The smallest set of dense scenarios that decides every locked bar, written after the build and the offline tests are complete and before any live test (`CLAUDE.md` §The test is built with the item; the live tests come last). One scenario stages one place where many bars act at the same time. Write each PASS and FAIL reading before the run.

Drafted 2026-12-04 by the BENCH helper of `RIMMANDRAKE_PREPARE_GRAFFITI_FOR_REPORT_CARD_PIPELINE_ONE_BUNDLE`, before the bundle's build (`bundle_0_1_0.md`). The bundle builds the checks that this page names but the test table does not hold yet (step 3): `sc_exit_tag_held_pawn`, `sc_pressure_points_read`, `sc_breach_pick_read`, `sc_reread_clock`, `sc_fight_giver`, `sc_mood_returns_to_zero`, `sc_marks_survive_reload`, `sc_visit_orders` (live) and `sc_message_counts` (offline). Until those rows exist, `live_plan.py check Graffiti` refuses this page by naming them. That refusal is the builder's work, not a fault of the page. Each scenario's module and the C# parts each check reads are in `read_keys_plan.md`.

version: 0.1.0

Five scenarios stage what today's 32 live checks stage one by one. After the bundle the plan runs 31 live checks in 5 stagings: 2 live checks leave (`sc_breach_toggle`, `P_A9`), and 7 checks are replaced by 8 live checks and 1 offline check (table below). No scenario sends a raid: the bars about raiders (`inv_raid_marks`, `raid_mark_troubles`, `inv_raider_future_marks`, `raider_pressure`, `inv_breach_bias`) are about what raiders leave and what the mod does to raid points and the breach pick. The scenarios call the mod's own exit tagger on a held hostile pawn, the mod's own points function and the breach pick directly (`raid_pause.py show`: PAUSED). No scenario plays for weeks: `stories_not_tax` and `walk_lived_in` are decided under the Conductor's signed long-play cuts (bundle step 1).

## Scenarios

| scenario | runs | bars | PASS reads | FAIL reads |
|---|---|---|---|---|
| dn_spree_corridor | sc_spree_wall, sc_spree_variety, sc_wall_closeup, sc_own_fun, sc_player_orders | inv_mark_on_wall, sits_on_wall, mark_appears, inv_spree, marks_various, inv_joy_and_idle_tag, own_fun, inv_player_orders, player_orders | One lit map: a 1x20 corridor, six wall lanes, a far-side cell and an edge-on cell. Each broken colonist's lane holds marks with that colonist as maker, and the corridor holds at least 3 kinds; the unbroken control lane holds none. Every painted mark reads wallSide 0 and draws on the front face over the crease. The edge-on cell and the south-only cell hold no Filth_Mark after their orders end, and the pool returns none for them. The unlabelled judge names several kinds in the lanes and calls each recolour calibration set recolours of one. The joy job raises joy and gives RM_Graffiti_LeftMyMark; the idle colonist tags a wall. Three paint orders give painted 3, matched 3, pending 0. | Any of these: a lane of a broken painter without marks, or a mark in the control lane. A mark with wallSide 2 or a mark drawn on the floor without the flag. A Filth_Mark on the edge-on or south-only cell. Fewer than 3 kinds, or the judge calls the lanes recolours, or calls a calibration set varied. No joy rise or no maker thought. Any pending order, or a mark that does not match its order. |
| dn_gallery_and_devout | sc_gallery, sc_beauty_pair, sc_art_skill, sc_sigil, sc_scrub_protection, sc_wall_loss | inv_mark_art_set, punk_register, no_english, not_dirt, reads_at_play_zoom, ugliness_visible, inv_beauty_and_craft, art_skill, inv_ideo_sigils, ideo_sigil, inv_scrub_protection, scrub_protection, inv_wall_loss, paint_dies_with_wall | One lit wall run of every shipped def and variant, the scrawl and tally pair, a skill-2 room and a skill-16 room, an ideo colonist's sigil and a protected and an unprotected mark beside a cleaner. The judge reads each 64 px cell as a deliberate punk mark, flags the planted signage texture, calls the vanilla filth dirt and picks the scrawl as uglier. The skill-2 room's beauty falls, the skill-16 room's beauty rises, and each viewer holds the thought of that sign. The sigil reads ideo True, frame halo_0, tinted in the ideo's colour; the meme glyph is in the pool with the meme and absent without it. Unforced own and devotional marks are kept and the control is cleaned; a designated protected mark is scrubbed by WorkGiver_ScrubGraffitiDesignated. Both marks are gone on the tick their wall is deconstructed. | Any of these: a cell read as signage, English or dirt; a planted texture passed; the tally picked as uglier. A room's beauty moves the wrong way, or the thought's sign is wrong. The sigil has no frame, the wrong tint, or the meme glyph shows without its meme. A protected mark is cleaned unforced, a control mark is kept, or a designated mark stays. A mark outlives its wall by one tick or more. |
| dn_social_wall | sc_mockery, sc_tribute_memorial, sc_answer_wall, sc_temperament, sc_fight_giver, sc_reread_clock, sc_mood_returns_to_zero | inv_viewer_mood, rereads_daily, inv_social_layer, mockery, tribute_memorial, answer_wall, inv_temperament, temperament, fights_reasons, stories_not_tax | One colony of named colonists with set relations. The mockery's subject holds the hurt thought and a lower opinion of the painter; a rival is amused and a neutral viewer is not. The memorial eases its painter's grief; the tribute's subject is warm and a viewer at opinion -20 of the subject scoffs. The scrub, deface, reply and confront answers each complete with a reason. The psychopath holds no mark thought, the sensitive colonist a larger one, and the clean freak the extra debuff. In the unrestricted run a confrontation is subject against painter with the mark as reason; a drafted pawn and an area-restricted pawn stay. A mark's thought refreshes at most once a day, and opinion changes once. After the marks are scrubbed, each mark mood reads 0 by the cut's horizon. | Any of these: the subject not hurt, or a neutral viewer amused. A tribute viewer at -20 with no reaction. An answer job that does not complete or completes without a reason. A temperament with the wrong size. A confrontation by a drafted or restricted pawn, or one not against the painter. A second refresh in one day. A mark mood that is not 0 at the horizon. |
| dn_after_the_raid | sc_exit_tag_held_pawn, sc_hostile_thought, sc_going_over, sc_raid_retaken, sc_weathered_raid_mark, sc_pressure_points_read, sc_visitors, sc_visit_orders | inv_raid_marks, raid_mark_troubles, going_over, inv_raider_future_marks, raider_pressure, inv_weathering, weathering_bounds_marks, inv_visitors, visitors, walk_lived_in | No raid. A held hostile pawn of faction A takes the mod's leaving toil and tags built exterior walls in A's mark, never natural rock. The colonists hold the EnemyClaim thought with makerHostile True. A's tag laid over a colony mark leaves one mark at the cell, the first gone. The EnemyClaim stage falls as marks are scrubbed by WorkGiver_ScrubGraffitiDesignated and ends at the last one. The unroofed tag fades sooner than its roofed twin of the same tick. AdjustedRaidPoints for A exceeds B's with A's marks up (larger mode), the Sooner return is no earlier than the switch plus the delay after a mid-claim mode flip, and A matches B with both marks scrubbed. A visit costs at most one goodwill change within the cap, and visitors follow the orders on the visit. | Any of these: a tag on natural rock or a tag on the way in. No EnemyClaim thought. Two marks at the going-over cell. The stage does not fall, or the thought outlives the last mark. The roofed twin fades first. A's points do not exceed B's, or stay above B's with both scrubbed. The Sooner return falls before the switch plus the delay. A visit costs more than one change or passes the cap. |
| dn_reload_settings | sc_settings, H1_IDEO_RELOAD, sc_marks_survive_reload, sc_breach_pick_read | inv_settings, stands_alone_settings, inv_standalone, inv_breach_bias, walk_lived_in | One saved colony with marks of each kind. With ideoligions off a mark is still painted. Each switch stops only its own behaviour; the raid-exit switch is read through the held pawn's leaving toil, not a raid. After a save and reload each mark's def, variant, wall side, craft and subject are equal. With the maker's ideoligion removed, the save reloads with no red error and every mark present. FindBuildingToBreach picks the warning-glyph wall with the bias on and the plain pick with it off. | Any of these: no mark with ideoligions off. A switch that stops another switch's behaviour. A field that differs after reload. A red error, or a lost mark, on the reload without the ideoligion. The same breach pick with the bias on and off. |

Command: `python3 src/RimMandrake/Utils/range_live.py visit Graffiti --game <free-game> --scene <scenario>` (the scenario's bay of the quiet range, `design/concepts/Graffiti/version/range.json`, staged and read by `src/RimMandrake/Graffiti/range_scenes.py`; its docstring names the runs whose start is placed in the read, on the green room, and why).

## Matrix

| bar | decided by |
|---|---|
| inv_mark_on_wall | dn_spree_corridor |
| inv_mark_art_set | dn_gallery_and_devout |
| inv_beauty_and_craft | dn_gallery_and_devout |
| inv_ideo_sigils | dn_gallery_and_devout |
| inv_spree | dn_spree_corridor |
| inv_joy_and_idle_tag | dn_spree_corridor |
| inv_player_orders | dn_spree_corridor |
| inv_viewer_mood | dn_social_wall |
| inv_social_layer | dn_social_wall |
| inv_visitors | dn_after_the_raid |
| inv_raid_marks | dn_after_the_raid |
| inv_breach_bias | dn_reload_settings |
| inv_scrub_protection | dn_gallery_and_devout |
| inv_temperament | dn_social_wall |
| inv_wall_loss | dn_gallery_and_devout |
| inv_settings | dn_reload_settings |
| inv_standalone | dn_reload_settings |
| inv_raider_future_marks | dn_after_the_raid |
| inv_weathering | dn_after_the_raid |
| mark_appears | dn_spree_corridor |
| reads_at_play_zoom | dn_gallery_and_devout |
| sits_on_wall | dn_spree_corridor |
| marks_various | dn_spree_corridor |
| ideo_sigil | dn_gallery_and_devout |
| punk_register | dn_gallery_and_devout |
| no_english | dn_gallery_and_devout |
| not_dirt | dn_gallery_and_devout |
| ugliness_visible | dn_gallery_and_devout, offline:T_UGLINESS_OFFLINE |
| art_skill | dn_gallery_and_devout |
| own_fun | dn_spree_corridor |
| rereads_daily | dn_social_wall |
| mockery | dn_social_wall |
| tribute_memorial | dn_social_wall |
| answer_wall | dn_social_wall |
| scrub_protection | dn_gallery_and_devout |
| player_orders | dn_spree_corridor |
| raid_mark_troubles | dn_after_the_raid |
| going_over | dn_after_the_raid |
| raider_pressure | dn_after_the_raid |
| visitors | dn_after_the_raid |
| fights_reasons | dn_social_wall |
| temperament | dn_social_wall |
| stands_alone_settings | dn_reload_settings |
| stories_not_tax | dn_social_wall, offline:sc_message_counts |
| paint_dies_with_wall | dn_gallery_and_devout |
| weathering_bounds_marks | dn_after_the_raid, offline:T_WEATHER_OFFLINE |
| walk_lived_in | dn_after_the_raid, dn_reload_settings |

## Checks that this plan does not run

| check | what to do | why |
|---|---|---|
| `sc_breach_toggle` | remove | It reads a setting written and read back; `sc_breach_pick_read` decides `inv_breach_bias` by behaviour. |
| `P_A9` | remove (fold) | The far-side reading is now in `sc_wall_closeup`'s control (the south-only cell). |
| `T_SHIP_CHECK` | remove | It decides no bar, and three of its clauses are stale (`polish.md`). |
| `sc_raid_exit` | replace by `sc_exit_tag_held_pawn` | It sends four raiders under an assault lord; the pause stops it. |
| `sc_raider_pressure` | replace by `sc_pressure_points_read` | It sends a raid of each of two factions. |
| `sc_breach_bias_raid` | replace by `sc_breach_pick_read` | It sends a raid to read the breach pick. |
| `sc_rereads` | replace by `sc_reread_clock` | Bundle step 3. |
| `sc_fights` | replace by `sc_fight_giver` | Bundle step 3, with the allowed-area fix of step 5. |
| `sc_lived_in_soak` | replace by `sc_mood_returns_to_zero` and offline `sc_message_counts` | Weeks of play; the Conductor's cut of `stories_not_tax`. |
| `sc_walk` | replace by `sc_marks_survive_reload` and `sc_visit_orders` | Weeks of play and a raid; the Conductor's cut of `walk_lived_in`. |

`LOOK_STAGE8` stays: it is his walk, not a live check of Stage 6. Each removal gets a `record:` line on `polish.md` when the builder takes it off the test table (bundle step 2).
