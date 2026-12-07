# Graffiti 0.1.0 walk brief

written_by: program

## What to open

Open save `GRAFFITI_0.1.0_WALK_REBUILT_20261206_104002`.

Grid key (x, z, width, height)

| mod | station | name | cells (x, z, w, h) |
|---|---|---|---|
| Graffiti | 1 | Colony and spree corridor | 103, 110, 44, 30 |
| Graffiti | 2 | Social wall | 107, 126, 22, 10 |
| Graffiti | 3 | Outside wall | 127, 110, 16, 5 |
| Graffiti | 4 | Gallery | 111, 12, 28, 22 |
| Graffiti | 5 | Faces room | 10, 12, 20, 16 |
| Graffiti | 6 | Same hand pair | 6, 214, 43, 5 |
| Graffiti | 7 | Craft ladder | 6, 224, 29, 5 |
| Graffiti | 8 | Beauty ladder | 6, 234, 34, 5 |
| Graffiti | 9 | Ugliest hands beside dirt | 10, 40, 32, 7 |

## What changed since his last look

No changes listed in the version record.

## Known, not fixed: you need not report these

- Checks without a current passing row: `sc_gallery`, `sc_beauty_pair`, `sc_scrub_protection`, `sc_sigil`, `sc_wall_loss`.

## What I noticed first

Use the grid key to find the stations in order.

## Bars and deciding checks

- `inv_mark_on_wall` — sc_wall_closeup
- `inv_mark_art_set` — sc_gallery, sc_spree_variety
- `inv_beauty_and_craft` — sc_beauty_pair, sc_art_skill
- `inv_ideo_sigils` — sc_sigil, T_SIGIL_COVERAGE
- `inv_spree` — sc_spree_wall
- `inv_joy_and_idle_tag` — sc_own_fun
- `inv_player_orders` — sc_player_orders
- `inv_viewer_mood` — sc_reread_clock, sc_hostile_thought
- `inv_social_layer` — sc_mockery, sc_answer_wall, sc_tribute_memorial, sc_fight_giver
- `inv_visitors` — sc_visitors
- `inv_raid_marks` — sc_exit_tag_held_pawn, sc_going_over, sc_raid_retaken, T_RAID_TAG_BUILT_WALL_ONLY
- `inv_breach_bias` — sc_breach_pick_read
- `inv_scrub_protection` — sc_scrub_protection
- `inv_temperament` — sc_temperament
- `inv_wall_loss` — sc_wall_loss
- `inv_settings` — sc_settings, T_SETTINGS_SCREENS
- `inv_standalone` — sc_settings, H1_IDEO_RELOAD
- `inv_raider_future_marks` — sc_pressure_points_read
- `inv_weathering` — sc_weathered_raid_mark, T_WEATHER_OFFLINE
- `mark_appears` — sc_spree_wall
- `reads_at_play_zoom` — sc_gallery
- `sits_on_wall` — sc_wall_closeup
- `marks_various` — sc_spree_variety
- `ideo_sigil` — sc_sigil
- `punk_register` — sc_gallery
- `no_english` — sc_gallery
- `not_dirt` — sc_gallery
- `ugliness_visible` — sc_beauty_pair, T_UGLINESS_OFFLINE
- `art_skill` — sc_art_skill
- `own_fun` — sc_own_fun
- `rereads_daily` — sc_reread_clock
- `mockery` — sc_mockery
- `tribute_memorial` — sc_tribute_memorial
- `answer_wall` — sc_answer_wall
- `scrub_protection` — sc_scrub_protection
- `player_orders` — sc_player_orders
- `raid_mark_troubles` — sc_exit_tag_held_pawn, sc_hostile_thought, sc_raid_retaken, sc_weathered_raid_mark, T_RAID_TAG_BUILT_WALL_ONLY
- `going_over` — sc_going_over
- `raider_pressure` — sc_pressure_points_read
- `visitors` — sc_visitors
- `fights_reasons` — sc_fight_giver
- `temperament` — sc_temperament
- `stands_alone_settings` — sc_settings, sc_breach_pick_read
- `stories_not_tax` — sc_mood_returns_to_zero, sc_message_counts
- `paint_dies_with_wall` — sc_wall_loss
- `weathering_bounds_marks` — T_WEATHER_OFFLINE, sc_weathered_raid_mark
- `walk_lived_in` — sc_marks_survive_reload, sc_visit_orders
