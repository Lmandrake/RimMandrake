# Walk stations in topic and walking order

Code: `src/RimMandrake/Utils/walk_order.py`, `src/RimMandrake/Utils/walk_stage.py`,
`src/RimMandrake/GimmeSomeSlack/review/walk_save.py`,
`src/RimMandrake/GimmeSomeSlack/review/stations_040.py`.
Tests: `src/RimMandrake/Utils/selftest_walk_order.py`.

## PROMISES

- **topics_form_a_line.** Topic groups stand west to east. Within a group the walk goes south to north.
  Numbers increase along that route; a station keeps its source identity separately from its walking number.
- **only_deciding_bays_remain.** A bay needs a named bar or an open issue. The Slack 0.4.0 walk removes historical
  galleries with no current question, keeps its new bays and the identified open visual questions, and groups shared
  questions in one bay. Every retained label states a question and shows open issues.
- **signpost_survives_save.** The start label lists each topic and its inclusive station range. The walk builder
  places the signpost with station labels and saves both in the existing label sidecar.
- **slack_stages_the_planned_cells.** Slack's walk builder uses the same planned rectangles as its capture key and
  labels. Rebuilding makes only retained bays; the 0.4.0 floor, water and job scripts use those rectangles too.
- **legacy_configs_keep_their_coordinates.** Existing configurations without the topic layout keep their positions
  and explicit subset numbers. Layout input is copied; malformed or off-map layouts fail before staging.
- **walk_clear_unroofs_first_and_chunks_destroy.** Slack's walk builder clears roofs across the whole map before
  destroying buildings and unfogs the map before calming hostiles. It splits the map-wide plant/item/filth/building
  destroy pass into bounded strips (at most 10,000 cells per bridge call). The strips tile the full 250x250 map
  without gaps or overlaps and raise on any strip refusal.

## Offline simulation: yes

Layout, selection, numbering and labels are functions of station records. A bridge double records staging calls
to decide coordinate agreement. The actual saved game and readability at play zoom need a live walk rebuild.

## Evidence and operation

The previous Slack walk config held 51 historical stations. Its three 0.4.0 bays in `review/stations_040.py` stood
at unrelated positions. The replacement walk uses topic columns in a line, with a northward route inside each
column and a west-to-east route between columns. The topic columns fit inside the existing 250-cell map.
`walk_stage.py GimmeSomeSlack --game ArchSmall --rebuild` builds the new save and captures its stations.
No setting disables the layout for Slack. Other mods opt in by declaring `layout` in their walk config.
