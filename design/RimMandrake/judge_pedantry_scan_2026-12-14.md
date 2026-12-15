# Judge pedantry scan, 2026-12-14

Each run appends its own section; none replaces another's.

## Bar words that may mislead a judge

Source: the direct line RIMMANDRAKE_RENAME_THE_PYRELANDS_BAR_TO_GRASS_CARPETS_AND, 2026-12-14. Trigger: the user's ruling of
2026-12-14 on Pyrelands' `grass_carpets_and_regreens` (the word "regreen" led a judge to read a colour; the bar is now
`grass_carpets_and_regrows`). Method: for each locked bar id of DirectSun, LeaningScrub, ExplosiveKnockback, FlowWorks,
GimmeSomeSlack and Ignition, the bar's `experience`/`red`/`what`/`text` in `tree.json` or `record.json` inventory was searched
for colour, shade and look words, then each hit was read in its sentence. This scan changed no bar. It did not read each
bar's check to the bottom, so each line is a candidate: the bar's own owner or the Conductor decides whether the check needs
the word. Not listed: a colour that IS the player's experience (weather names such as "gray pall", "black rain"; "green" meaning
a passing test in `LeaningScrub` `colony_walk`; "pale" meaning placeholder art in `quench`).

| mod | bar | the words | why they may mislead |
|---|---|---|---|
| FlowWorks | `water_based_liquids_dampen_ground` | "damp, darker ground" | the bar is that a liquid dampens or does not dampen ground (the inspect text says so); "darker" invites a judge to grade a shade |
| FlowWorks | `pour_spreads_inspect_tells` | "tar slow and dark beside water quick and clear" | the bar is spread over time with an inspect tell; "dark" and "clear" are art |
| FlowWorks | `canal_fire_burns_back` | "leave a spent dark channel" | the bar is the fire running back to the source; the channel's shade is art |
| FlowWorks | `swale_soaks_and_enriches` | "mulch over dark loam" | describes the floor's make; the check is soaking and enriching |
| FlowWorks | `pit_depth_reads_beside_pawn` | "one thin black line of even width" | the bar is that depth reads beside a pawn; a judge may fail a dark-grey line |
| FlowWorks | `tank_side_shows_fill_and_liquid` | "the liquid's colour on its side" | the bar is that fill and liquid show and change; which colour is art |
| FlowWorks | `hose_reads_as_hose` | "tinted with what it carries" | the bar is plump with flow, flat without; a tint is art |
| ExplosiveKnockback | `blast_show_fire_and_flash` | "a white flash", "bright fiery burst" | the bar is that a harmful blast shows a burst; white and bright are art |
| ExplosiveKnockback | `blast_show_crater_scar` | "a dark ragged rim" | the bar is a scar on the ground; the rim's shade is art |
| Ignition | `blast_show_smoke` | "dark at the root ... thinning to grey" | the bar is smoke that rolls up, thins and leans with the wind |
| Ignition | `blast_show_soot_on_things` | "turn charred black, strongest at the centre" | the bar is soot where the blast was; "black" invites a shade grade |
| Ignition | `blast_show_soot_on_pawns` | "visibly blackened with soot" | the bar is that a pawn near a blast carries soot |
| Ignition | `black` | "cooled black ground" | the bar is a retreat onto cooled, burned-out ground; "black" names the ground by its colour |
| Ignition | `red_sun` (name and text) | "warm toward red" | the bar is that sky and water light shift with smoke thickness; the name and "red" invite a judge to grade a hue |
| DirectSun | `mountain_band_drawn`, `inv_mountain_shade`, `inv_drawn_crown_shadow` | "a soft dark band", "a soft dark disc" | the bar is a shadow drawn where colonists feel shade; "dark" invites a shade grade |
| GimmeSomeSlack | `switch_light_reads_state` | "glows green when closed and red when open" | probably the state signal itself (keep if the check reads the colour); else the bar is that the light shows closed against open |
| GimmeSomeSlack | `four_styles` | "Modern multi-coloured extension cords" | the bar is four looks told apart |

LeaningScrub: no bar found that states a look its check does not need.
