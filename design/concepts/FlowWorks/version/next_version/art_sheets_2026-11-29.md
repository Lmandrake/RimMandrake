# FlowWorks art pick sheets of 2026-11-29: served, one picture each

Item `RIMMANDRAKE_SERVE_FLOWWORKS_ART_SHEETS_ONE_PICTURE_EACH_FOR_THE_LOOK`. Written 2026-11-29 8:54 PM PST. The art was
drawn and judged by the run on `RIMMANDRAKE_DRAW_FLOWWORKS_NEXT_ART_SHEETS_HE_ORDERED_NOW`. This run judged no art. It
checked the form of each sheet as a reader who did not make it, repaired the form through the sheet builder, and served
each sheet.

- Each sheet is served from the Conductor's clone (`/home/mandrake/rm/bench/Transient/biome_ffar/`) by
  `serve_gated.py`, in its own systemd user unit `rm-sheet-<name with dashes>-20261129`. Its output is
  `<sheet>.serve.log` beside the sheet. Each URL answered 200 from WSL and from Windows PowerShell.
- The servers outlive this run. A server that stops gives a NEW URL when it starts again: read the newest URL in the
  sheet's `.serve.log`.
- Each picture is the served page in headless Chromium at 1600 px wide, with every row rendered, trimmed of the empty
  space under the last row. The Conductor looks at the pictures before the owner gets a URL
  (`RIMMANDRAKE_READ_FLOWWORKS_ART_SHEETS_BEFORE_HE_SEES_THEM`).
- Every sheet passes `scaled_review_gate` (stamp), `sheet_freshness` (FRESH), `prereview.py check` and
  `game_art.py deliver`. No `*.decisions.json` changed: each one is byte-identical to the file before this run.
- On each sheet, the question's options name the new pictures by the mark in their file names (`_A`, `_B`, ...). The
  lettered picture columns above them are the slot's own pictures, a different thing, and each sheet says so.

## The sheets

The rope bridge menu icon comes first: that art is art he kept, and only his pick replaces it.

| sheet | what one pick decides | new options | URL | picture | state |
|---|---|---|---|---|---|
| rope bridge menu icon | the rope bridge's build-menu icon: keep the icon he kept (2026-10-25), or use the one new icon | 1 (beside his kept icon; a second was refused by the judge) | http://localhost:34143/?t=LwnJGhF6Iltc8GM3blNCXw | `D:\ClaudeWork\rimmandrake\showings\flowworks_art_sheets_20261129\flowworks_rope_bridge_icon.png` | SERVED |
| steel bridge, four looks | per look, the steel bridge's railing and cables: a new picture or what ships | 6 over 4 rows (Scrapper 2, Industrial 2, Modern 0, Futuristic 2) | http://localhost:42381/?t=hjOjG0V_cAq7cqOf-CJnoQ | `D:\ClaudeWork\rimmandrake\showings\flowworks_art_sheets_20261129\flowworks_steel_bridge_four_looks.png` | SERVED |
| heavy bridge, four looks | per look, the heavy bridge's cable (railings kept): the new picture, what ships, or a redraw with towers | 2 over 4 rows (Scrapper 1, Industrial 1, Modern 0, Futuristic 0) | http://localhost:45625/?t=H7V-1bnmhcQ4r2OAbFV2Vg | `D:\ClaudeWork\rimmandrake\showings\flowworks_art_sheets_20261129\flowworks_heavy_bridge_four_looks.png` | SERVED |
| drawbridge: clean shores and four looks | the timber drawbridge with or without its pad, leaves and grey footing; and the steel drawbridge's four looks, accepted together | 2 rows: 1 clean-shores picture; 1 set of four looks | http://localhost:36303/?t=QYNebQhtrkd_Z4qCDZfA0A | `D:\ClaudeWork\rimmandrake\showings\flowworks_art_sheets_20261129\flowworks_drawbridge_shores_looks.png` | SERVED |
| concealed pit lid: the edge tell | how the edge of a concealed pit shows on the ground | 4 | http://localhost:40839/?t=rs5IAb11Djv-IVl0Z5gBDQ | `D:\ClaudeWork\rimmandrake\showings\flowworks_art_sheets_20261129\flowworks_concealed_pit_tell.png` | SERVED |
| tossed flame | two picks: the burning object a colonist tosses, and the trail behind it | 5 over 2 rows (objects 3, trails 2) | http://localhost:39049/?t=nCYUJIRI8PADbiOyPlqgJA | `D:\ClaudeWork\rimmandrake\showings\flowworks_art_sheets_20261129\flowworks_tossed_flame.png` | SERVED |
| four placeholder arts | per art: the gravel item, the geyser bubble, the Modern reel's laid hose, the four-looks menu icons | 7 over 4 rows (gravel 2, bubble 1, hose 2, icons 2) | http://localhost:35063/?t=kEL8YkRbrfuP-HMhvyi-dQ | `D:\ClaudeWork\rimmandrake\showings\flowworks_art_sheets_20261129\flowworks_placeholder_arts.png` | SERVED |
| tank fill gauge | per tank look, the fill gauge on the tank's side: an inset window, a sight-glass tube, or no gauge | 8 over 4 rows (2 per look) | http://localhost:37525/?t=giNWiJnU6wu5pGi2wB2rJg | `D:\ClaudeWork\rimmandrake\showings\flowworks_art_sheets_20261129\flowworks_tank_fill_gauge.png` | SERVED |
| fountain design | which fountain design is drawn next (its dry picture and water frames follow the pick) | 3 | http://localhost:39891/?t=HlpWcrkEUy3DNL3AKifgXQ | `D:\ClaudeWork\rimmandrake\showings\flowworks_art_sheets_20261129\flowworks_fountain_design.png` | SERVED |
| four works in every facing | per work (desalination plant, detox works, pumping station, tar refinery), accept the set of new facings or name a facing to redraw | 4 sets | http://localhost:43575/?t=iEQvj6s6pfIr439vqZthug | `D:\ClaudeWork\rimmandrake\showings\flowworks_art_sheets_20261129\flowworks_gravship_turned_works.png` | SERVED |
| sign over a body under tar | the sign that shows a dead body under tar | 2 (a third was refused by the judge) | http://localhost:39209/?t=BYBBexiZ-zAVDtafdX58mg | `D:\ClaudeWork\rimmandrake\showings\flowworks_art_sheets_20261129\flowworks_corpse_under_tar_sign.png` | SERVED |
| swale as a soaking floor | the floor texture of the swale | 3 | http://localhost:45103/?t=YvGrt7aj3qfHHlX6WwmYEg | `D:\ClaudeWork\rimmandrake\showings\flowworks_art_sheets_20261129\flowworks_swale_floor.png` | SERVED |
| drawbridge gate menu icon | the gate's build-menu icon (today vanilla's door): a new icon or keep the door | 2 | http://localhost:33809/?t=SxA9AIFy44-nsOS0aXGahg | `D:\ClaudeWork\rimmandrake\showings\flowworks_art_sheets_20261129\flowworks_gate_menu_icon.png` | SERVED |

Not served: none.

## Faults of form found and repaired in this run

- **The sheets could not be shown from the Conductor's clone.** The thumbnails and true-scale panels (`img/`, untracked)
  existed only in the drawing run's clone, and that clone was returned to the pool. Every sheet failed gate requirements
  2 and 15. Each sheet was rebuilt in place, sheet-only, from its committed census (`<name>.subjects.json`). The
  snapshots changed only their `built` stamp, so every letter still names the same picture.
- **Question buttons for pictures that do not exist.** The rope icon sheet offered B and C, the corpse sign sheet C, the
  heavy bridge sheet B, C and D, and the steel bridge sheet C and D. Each sheet's options now list only the letters that
  a row draws.
- **One letter named two pictures.** "use option A" meant the new picture `..._A.png`, while column A on the same row
  was another picture (an old render, a tar variant). Each option now says "use the _A picture", and each sheet says
  what the marks are.
- **The question was buried under a list of 137 to 192 unrelated buildings** on the steel bridge, heavy bridge, tank and
  placeholder rows. The builder took every building in the same look folder (`Futuristic`, ...) as "already approved art
  for this species". This was fixed in `art_sheet.py` (`b6bec77bea`, corrected at `3e6ebb7fde`). The tests are
  red on the parent and green on the fix, and the page is `design/specs/2026-11-29-art-sheet-sibling-keeps/boundary.md`.
  These rows now list 0 such entries, and those four sheets are a quarter to two thirds of their former height.

## Nits left (form, not repaired)

- A question button shows on a row that has no picture with that mark: steel Modern (_A, _B), heavy Modern and heavy
  Futuristic (_A), the geyser bubble (_B), the trail row of the tossed flame (_C). Each row's text says what it offers.
  The builder has one option list per sheet, not per row.
- On the rope icon row and the two drawbridge rows, the question sits under a long "already approved" list: 46 and 90
  entries, about 2000 px and 5000 px below the pictures. Neither row is in a look folder.
- Old renders stand as lettered columns on some rows, and a "needs you" badge points at them, not at the question: the
  gravel item (3 renders of 2026-10-19), the gate (12 slots and 5 unassigned renders), the hose reel, the tanks, the
  liquid pump under the fountain.
- On the tossed-flame sheet the trail row comes before the object row, and the vanilla Fire and Spark stand-in slots
  show "needs you".
- Rows keyed to a look (`RM_SuspensionDeck_Heavy_Futuristic` and the like) show a lowercased title and "in-game
  description: UNMEASURED", because a look is a style, not a ThingDef.

## Doubts about pictures (not judged here)

- Corpse sign `_B` ("a dull ash-dusted stain") reads, at the sheet's size, as a pale body-shaped figure.

## State left behind

- `/home/mandrake/rm/bench` holds the rebuilt sheets, snapshots, census files and `art_sheet.py` as working-tree
  changes whose bytes equal origin/main. Its next `./sync` levels them. The `img/` files and `.serve.log` files there
  are untracked.
- An older server, `rm-sheet-flowworks-look-options-20261122-designs` (the 2026-11-22 look-options sheet), runs from a
  helper clone directory that no longer exists.
