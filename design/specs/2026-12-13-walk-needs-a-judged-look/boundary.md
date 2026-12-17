# BOUNDARY: no walk reaches the user before a fresh judge has looked at close captures of every station

Code: `src/RimMandrake/rimflow/walk_look.py` (the tiles, the judge's passes, the defects, the verdict), `src/RimMandrake/Utils/walk_stage.py`
(the tile captures in the bridge phase, the step `look`, the READY line). Tests:
`src/RimMandrake/rimflow/selftest_walk_look.py` (one `t_` test per promise, with the promise's name). Lines:
`RIMMANDRAKE_GIVE_NO_WALK_TO_HIM_BEFORE_A_JUDGE_LOOKED_CLOSE`; the three passes and the defects:
`RIMMANDRAKE_ONE_WALK_LOOK_IS_THREE_JUDGING_PASSES_READ_AS`. Card: `src/RimMandrake/rimflow/roles/conductor_cards/walk.md`.

## Why (2026-12-13, PST, Archmagi)

Gimme Some Slack 0.4.0 stood at `his_walk` from 6:20 AM. At 2:22 PM `walk_stage.py GimmeSomeSlack --game ArchBig`
printed READY. The walk card asked for `judge_beside.py look <Mod> live_game` before "ready", and that command refused
on a walk twice: first under the walk card's own `pipe off game:ArchBig` hold, then with `--despite-hold` because the
walk's stations are not a scene of `judge_look_scenes.json`. So the walk went to the user with no look. At 3:05 PM he
stopped it at the first station: "station 1 clearly has bad ends added to the cable that don't look right, should not
have been shown to me like this. ... COME ON! You can check this stuff easily. ... NO MORE. Go and take your own
screenshots on each item RIGHT NOW, ON THIS VERY WALKTHROUGH, and capture your own evidence and then judge it. This
isn't what I'm for, ok?"

The station captures of `walk_stage.py` were one picture per station, the whole station rect in one frame (up to 66 by
40 cells): a cut cord end, a plug or a switch is a few pixels there. The Conductor's own close tiles (14 by 10 cells,
57 tiles for the nine stations, `D:\ClaudeWork\rimmandrake\showings\gss_walk_conductor_look_20261213`) show each of the
four faults that the user saw.

The design: the bridge phase captures each station as tiles of at most 12 by 9 cells at 96 pixels a cell, each one shot (play_zoom), beside
its whole-station picture. The look cuts each tile into crops of 4 by 3 cells and shows each crop at 192 pixels a cell.
One cold judge reads each part of at most 40 crops plus the whole-station picture. Its answer lists every part it
checked, with a word on each, then its verdict and faults. The size of the crop decides what the judge sees (measured
below): at 96 or 128 pixels a cell the judge missed the faults that it named at 192.

Offline simulation: yes. The selftest drives the tile plan, the crops, the look's room and prompt, the verdict reader
and the READY decision with a fake judge process and real small capture pictures: no game, no model. The paid proof is one run of
`walk_look.py judge` on the 57 real tiles of 2026-12-13 (the table below).

## ACCEPTS

- **a-capture-folder.** The folder that `walk_stage.py` writes: `look_stations.json` (one entry per station: its key,
  number, name, LOOK and TEST NOW lines, and its tiles, each with its cell rect and its picture file) and the tile
  pictures under `look/`. `walk_look.py judge <folder>` reads only that folder.
- **a-station-rect.** `x, z, w, h` cells of `walk_stage.json`, as the map holds it (a station past the map edge is cut
  to the map first, as for its station capture).

## DOES NOT SURVIVE (not handled)

- **a-fault-under-an-action.** A fault that shows only after a click or a tick (a job that never starts, a switch that
  does nothing). The judge looks at a paused map; TEST NOW is the user's part of the walk.
- **a-fault-smaller-than-a-crop-shows.** A crop is shown at 192 pixels a cell, upscaled from a capture at 96; a fault
  smaller than about one capture pixel is not seen.
- **a-miss-by-all-passes.** A defect that no pass of a look names. Three passes on the same pictures of FlowWorks named
  142 defects, 50 of them by one pass only; for three samples, Chao's estimate puts about 20 more real defects that no
  pass named (an estimate, not a count: `design/RimMandrake/walk_look_judge_repeat_2026-12-13.md`). The next look's
  passes may name them.
- **a-judge-that-sees-nothing.** A judge that calls every station clean on pictures that show faults: the proof below
  is the guard, and a new real miss is a repair of the judge's brief or the tile size, with its case added to the proof.

## PROMISES (each one is owed a test of the same name)

- **a-station-is-cut-into-close-tiles.** Each station rect is cut into tiles of at most 12 by 9 cells, row by row from
  its south-west corner, that cover every cell of the rect exactly once; a rect smaller than one tile is one tile.
- **a-tile-is-one-shot.** Each tile, with its padding, is one screen shot at the capture zoom, never a picture stitched
  from shots taken apart: the bridge phase learns the zoom and the screen first (`play_zoom.calibrate`, `play_zoom.fit`)
  and plans tiles that one shot holds (`walk_look.tile_size`: at most 12 by 9 cells, a whole number of crops where one
  crop fits); a tile that one shot cannot hold is refused (`one_shot`) and stays absent, a staging fault. Evidence:
  GimmeSomeSlack look arrival 2 on Steve2 (1280 by 720 px, 2026-12-13), where 14 by 11-cell padded tiles were stitched
  from shots of 7 by 4 cells and the judge named the seams at 672 px (a brightness step down a pond, a live wire
  caught at two moments) as faults (`RIMMANDRAKE_FIX_WALK_LOOK_JUDGE_BRIEF_AND_STITCH_SEAMS`). That window gives tiles of
  8 by 3 cells: about the same number of shots as the stitched tiles took.
- **a-capture-is-cut-into-crops-shown-close.** Each tile picture is cut into crops of at most 4 by 3 cells that cover its
  cells, each shown at 192 pixels a cell; a fault names its crop, and the record names the tile file and the cells.
- **a-cut-that-runs-out-of-memory-is-cut-again.** A capture whose cut fails for want of memory (OSError ENOMEM or
  MemoryError) is cut again after a wait, up to `CUT_TRIES` tries, so its station still gets its verdict; a cut that
  never gets memory, or fails for any other cause, leaves its station COULD NOT LOOK with the cause named. Evidence:
  FlowWorks look 2 on ArchBig (2026-12-13), where one ENOMEM left station 96 unjudged
  (`RIMMANDRAKE_RETRY_WALK_LOOK_CUT_ON_ENOMEM_NOT_SKIP`).
- **the-count-is-the-count-of-files.** The `capture` step's count and every count that `walk_look.py` prints is the count
  of picture files that exist on disk, never the count of answers of the screenshot call.
- **an-absent-capture-is-a-staging-fault.** A station whose planned tile has no picture file on disk is NOT READY with
  `staging: <station>: tile <name> absent`, whatever the judge says; it is never a pass.
- **the-judge-sees-only-the-pictures-and-the-lines.** The judge starts cold (no fork; a resume only re-asks its own
  session) in a room outside the repo that holds only its part's crops and the station's whole picture; its prompt holds
  the station's name, LOOK and TEST NOW lines and picture names, and no OPEN line, test row, bar text or builder note.
  Its tools are Read only. A read outside the room, or a crop it never opened, is not a look.
- **a-crop-the-judge-skipped-is-asked-for-again.** A judge that answers before it opened every crop of its part is asked
  again in its session to read the crops it missed, named by path, and to answer again, inside the same
  `judge.malformed_limit` of asks; a crop still unopened after the last ask leaves the station NOT READY, and a later
  answer that cannot be read keeps the last readable answer's faults. Evidence: GimmeSomeSlack look arrival 2, station 8,
  ten crops never opened and never asked for (`RIMMANDRAKE_FIX_WALK_LOOK_JUDGE_BRIEF_AND_STITCH_SEAMS`).
- **ready-only-with-every-verdict-and-no-fault.** The look reads READY only when every station has a verdict and no
  verdict names a fault. A station with no verdict, an empty `checked` list, a fault with no tile, or a fault whose tile
  is not one of that part's pictures is not READY (a malformed answer is asked again once; the second unreadable answer
  stops the asking and alerts the Conductor, per `design/specs/2026-12-14-judge-malformed-alert/boundary.md`, and the
  station with no readable answer is COULD NOT LOOK).
- **the-verdicts-are-written-beside-the-captures.** Each look writes `walk_look.json` (each station's verdict, each fault
  with its tile, the judge's model, session and weighted tokens) and `walk_look.md` (the verdict table) into the
  capture folder, READY or not.
- **the-stager-prints-ready-only-after-the-look.** `walk_stage.py` prints READY only when the look reads READY. A look
  with faults prints `NOT READY <Mod> on <game>: look: <n> defect(s)`, with the count by `named_by` and the last look's
  defects it still names, one line per defect with its tile, and exits 1; a
  look that could not finish prints `NOT READY ... look: COULD NOT LOOK: <why>` and exits 2. The launch guard stays on
  for a walk that is not READY. `--stage-only` stages with no look and prints `STAGED`, never READY: only the
  stager's own live acceptance (`walk_stage.py accept`, which reads that no model ran) uses it.
- **a-route-withheld-for-room-is-asked-again.** The look's captures are on disk before it asks for a judge route. When
  the router withholds the route for a cause that ends by itself (`judge_beside.RouteWait`: a machine at its load line,
  no free slot: `ROOM_CAUSE`), the look asks again each `ROUTE_ASK_S` up to `ROUTE_WAIT_S` and then judges. Past the
  limit, on a RouteWait for another cause (a hold, a `./pipe` stop) or on a refusal that never ends by itself, it reads
  COULD NOT LOOK with the cause. The limit guards the game that the look's unit holds while it waits; it is 10 times
  the longest measured spell of room refusals (4189 s). Open: the look holds its game while the judges read pictures
  that are on disk already. Evidence: FlowWorks, 2026-12-14, staged 15 min on ArchSmall after a
  52 min wait for a game and read COULD NOT LOOK at once, with Archmagi 0.15 over its line. Test:
  `selftest_walk_look.py::t_a_route_withheld_for_room_is_asked_again`.
- **the-look-runs-under-the-walk-hold.** The look needs no game and no entry in `judge_look_scenes.json`; it is routed
  as an offline judge (`judge_beside.look_route`, kind `walk_look`), so `pipe off game:<g>` for the user's walk does not
  refuse it.
- **the-brief-exempts-walk-signboards.** The judge's brief exempts both the floating text signs and the walk's in-save
  wooden signboard markers (`RM_StationSign`, carrying RimWorld's red forbidden X and `'norm'` quality label), so the
  walk's own markers are never reported as stray or dropped items.
- **the-brief-exempts-base-game-pawn-draws.** The judge's brief names the base game's own pawn draws as never a fault:
  the shadow under a standing pawn, the name labels of pawns that share a cell touching, and no name label on a pawn in
  the air. The fault rules that a mod's own draws answer to stay. Evidence: ExplosiveKnockback's walk look arrival 2
  (2026-12-13) faulted all three on stations 5, 6 and 7, where a freshly spawned colonist with no mod activity cast
  the same shadow (`RIMMANDRAKE_RECORD_KNOCKBACK_WALK_LOOK_JUDGE_ERRORS_ARRIVAL_TWO`).

- **the-brief-names-base-game-walls-shadows-and-the-whole-pictures-scale.** The judge's brief names a base-game wall (a
  plain bevelled block in its material's colour, with a black outline) as ordinary RimWorld art; a soft darker band
  under an overhead wire, span or roof, that the ground shows through, as a shadow, while a line with a hard edge or a
  colour of its own stays a thing; and whole.png as too small to count, size or judge small parts by, so a fault names
  whole.png only for what no close tile shows. Evidence: GimmeSomeSlack look arrival 2 named a steel wall a placeholder
  (station 6), a span's shadow a stray ground wire (station 5) and a lamp matrix "one row of four" from whole.png
  (station 3). A re-judge of those tiles with this brief (one pass, 377,658 weighted tokens, 2026-12-14,
  `D:\ClaudeWork\scratch\wl_rejudge.log`) named none of the three and still named 9 defects there. Six other faults
  that the mod's steward called misreads (a battery cord that thins, the Modern lamp art, the pump's corner joins, the
  floor feed, a battery cord with no plug, dead tips with no spark) are faults by this brief: each says how the mod's
  own draw looks or joins, and the owner decides intent, not the judge.
- **the-brief-names-the-base-games-no-power-bolt.** The judge's brief names the base game's pulsing yellow lightning
  bolt over a building that has no power as ordinary art, often faint (a pale yellow streak or column over the
  building); whether a building should have power is judged by the LOOK line. Evidence: GimmeSomeSlack look arrival 2
  run 3 (2026-12-14, station 1, tile `t01_x28_z30.png`) named the half-pulsed bolt over the deliberately unpowered lamp
  and heater "a yellow glow column", a difference between two lamps of one kind
  (`RIMMANDRAKE_FIX_WALK_LOOK_ARRIVAL_TWO_JUDGE_MISREADS`). The six other misreads that the mod's steward claimed in
  that run (mismatched Scrapper insulators, taped-cable bands, the Modern north wall lamp, the bare cord ends at the
  pump corners, the unsparking dead half, a straight cord read as thinner: 3 to 4 px against 4 px at 1:1) are calls of
  intent or of what the owner sees, and stay the owner's at the walk.
- **the-brief-names-the-base-games-fire.** The judge's brief names the base game's fire as ordinary art: a small
  animated flame (a yellow teardrop in a soft orange glow) on each burning cell, and a taller, brighter flame column for
  a larger fire. How many fires burn and where is judged by the LOOK line, and a ring, caption or mark drawn on a fire
  is a thing, judged as one. Evidence: Pyrelands look arrival 3 (2026-12-14, station 6, tiles `t10_x60_z62.png` and
  `t15_x60_z65.png`) named unmodified vanilla Fire "flat placeholder sticker icons" in 3 of 3 passes, in two looks
  running (`RIMMANDRAKE_RECORD_PYRELANDS_WALK_LOOK_JUDGE_MISREADS`). A re-judge of stations 2 and 6 of that look with
  this brief (3 passes, 970,351 weighted tokens, 2026-12-14,
  `D:\ClaudeWork\scratch\rimmandrake\rejudge_pyrelands_misreads_20261214\walk_look.md`) named the sprites in 0 of 3
  passes. It still named the eleven fires that stand where one spark should, their uneven sizes, and the ring and
  caption on one fire, each in 3 of 3 passes. A mod-specific art exception goes on its station's LOOK line, never in
  this brief: the same re-judge, with Pyrelands station 2's LOOK line naming the user's ullai-only outline pick of
  2026-11-23, named "no outline, unlike the ullai" in 0 of 3 passes, against 2 of 3 before.
- **the-brief-names-base-game-wall-sun-shadows.** The judge's brief names base-game walls' angled, hard-edged
  translucent sun shadows (with stepped corners where walls meet or break) as ordinary RimWorld rendering, never a
  fault. Evidence: Pyrelands look arrival 3 (2026-12-14, station 5, tile `t05_x24_z61.png`) flagged unmodified vanilla
  granite Wall sun shadows as "hard-edged grey boxes on the ash" (`RIMMANDRAKE_FIX_PYRELANDS_WALK_LOOK_FAULTS_BEFORE_RUN_THREE`).
- **the-brief-names-eastward-dusk-wall-shadows.** The delivered judge prompt names unmodified vanilla
  `SectionLayer_SunShadows` wall shadows cast eastward at afternoon/dusk and westward at dawn across ground, ash or
  smoke as base-game shadows, never a smoke/soot overrun defect. A straight brightness boundary alone does not show
  that smoke ends; a station overlay that actually stops in a straight line stays a fault. Evidence: Ignition
  Station 6 Blast, `RIMMANDRAKE_CALIBRATE_WALK_LOOK_JUDGE_DUSK_SHADOW_RUN_FIVE`: the two close tiles and overview
  match the shed wall projection to x=18.79, z=66..71 and the south room projection to x=23.79; the ticket records
  uniform Soil and smoke/ash ending west of the brightness boundary. The offline test checks the delivered prompt,
  including the retained cutoff rule; judge accuracy on pictures still needs the next real look.
- **the-brief-names-base-game-roofed-room-darkness.** The judge's brief names base-game unlit roofed-room indoor
  darkness (an unlit interior darkened uniformly to the walls with a straight edge along the walls) as ordinary RimWorld
  indoor lighting, never a fault, while keeping hard-edged overlays over open ground a fault. Evidence: Pyrelands look
  arrival 4 (2026-12-14, stations 4 and 5) faulted vanilla `RoofConstructed` lighting edges (`RIMMANDRAKE_FIX_PYRELANDS_WALK_LOOK_FAULTS_BEFORE_RUN_FOUR`).
- **the-brief-names-base-game-upright-draws-and-low-sun.** The judge's brief names five base-game draws as never a
  fault: a pawn's long slanting shadow under a low sun; a colonist drawn with no legs, so a railing across the bottom of
  the body covers the legs; height drawn toward the top of the picture, so an upright post, tower, frame or lifted gate
  rises past the north edge of what it stands on (its foot is judged, not its top); the battery's yellow charge bar; a
  young plant's tiny sprout. The fault rules that a mod's own draws answer to stay. Evidence: FlowWorks look arrival 4
  run two (2026-12-14) faulted all five on stations 26, 28, 63, 78, 89 and 92; a 3-pass re-judge of those captures with
  the new brief and station lines named none of them again (`RIMMANDRAKE_RECORD_FLOWWORKS_WALK_LOOK_JUDGE_ERRORS_RUN_TWO`).

- **the-brief-names-base-game-pebbles-and-shirt-hems.** The delivered prompt identifies small rounded beige terrain
  pebbles (including on pit floors, under pipes, or partly under grass, where blades cover the stone's middle and
  leave only a faint dark rounded rim) and the vanilla Male body's orange V at the shirt hem as ordinary RimWorld art.
  Stray mod paint and placeholder textures still answer to the fault rules. Evidence: FlowWorks arrival 4 run four,
  recorded on `RIMMANDRAKE_RECORD_FLOWWORKS_WALK_LOOK_JUDGE_ERRORS_RUN_FOUR`: stations 60, 86, 88 and 97 faulted
  vanilla pebbles, and station 2 faulted the shirt hem also visible at station 86. Ignition arrival 1 run six
  (`RIMMANDRAKE_CALIBRATE_WALK_LOOK_JUDGE_PEBBLES_UNDER_GRASS`): station 5 faulted a "faint stray dark ring outline"
  at (75,68), where the save holds only `Plant_TallGrass` on vanilla `Soil` and the crop shows a scatter pebble's rim
  through the tuft.
- **the-brief-names-pebbles-under-smoke-or-haze.** The delivered prompt identifies vanilla terrain scatter pebbles
  under smoke or haze as naturally softer and washed out because translucent smoke draws over the ground: ordinary
  RimWorld art, never ghost marks. The fault rule for haze, smoke, ash or soot that stops in a straight line stays.
  Evidence: Ignition arrival 1 run seven, station 6 Blast, cells (13,72): the save holds vanilla `Soil` scatter
  beneath lingering blast smoke, but pass 1 called three softened pebbles ghost marks
  (`RIMMANDRAKE_CALIBRATE_WALK_LOOK_JUDGE_PEBBLES_UNDER_SMOKE`).
  Enforced by: `src/RimMandrake/rimflow/selftest_walk_look.py::t_the_brief_names_pebbles_under_smoke_or_haze`.
- **the-brief-names-large-pebbles-in-clear-air-and-water-contrast.** The delivered prompt identifies vanilla terrain
  scatter pebbles drawn up to one cell wide, with soft, blurred, half see-through edges on bare soil in clear air or
  under a pawn's shadow, as ordinary RimWorld art, never stray smudges. The prompt also names simultaneous contrast:
  soil beside cool grey-teal shallow water looks warmer or lighter, so the judge never reports a colour shift between
  overlapping tiles for that. A visible seam or a jump in brightness or colour inside one picture or across the
  overview stays a fault. Evidence: Ignition arrival 1 run eleven (2026-12-16,
  `RIMMANDRAKE_CALIBRATE_WALK_LOOK_JUDGE_PEBBLES_AND_WATER`): station 7 faulted a vanilla `DebrisStoneA` cluster
  beside Maria at (181,13) and station 10 a `DebrisStoneB` at (17,116) on clear `Soil` (the save holds no filth, fleck,
  ash or smoke there); station 4 faulted a framing colour shift where overlapping tiles measure a mean absolute pixel
  difference of 0.08 to 0.62 out of 255.
  Enforced by: `src/RimMandrake/rimflow/selftest_walk_look.py::t_the_brief_names_large_pebbles_in_clear_air_and_water_contrast`.
- **the-brief-names-rising-embers-and-the-soil-grain-line.** The delivered prompt names tiny pale-yellow ember sparks
  of a live fire: in the paused game a spark hangs in the air, often over the cell north of its flame and over a ground
  mark there, and one or two such dots near a burning cell are flying embers, never a stray dot on the mark. A dot on a
  mark with no fire near it stays judged as part of the mark. The prompt also names vanilla `Soil.png`: it repeats
  every 16 cells and carries faint straight upright grain lines. A line whose grain change runs on through bare soil
  beyond an ash, smoke or soot patch is the soil's own grain, never a mod seam. A patch that stops or turns faint on
  that line stays a fault. Evidence: Ignition arrival 1 run twelve (2026-12-16,
  `RIMMANDRAKE_CALIBRATE_WALK_LOOK_JUDGE_EMBERS_AND_SOIL_SEAM`). Station 9 faulted a dot on the lightning
  `RM_FireStartMark` at (125,105) in 3 of 3 passes. The save's `emberFlights` hold two live rising embers (serials 238
  and 239, launched at tick 5090 from `Fire56061` at (125,104)) at frozen tick 5107, and the mark's one shared texture
  holds no dot. Station 1 faulted a grain change at x≈151.8 that runs on through bare soil at z14 and z16, where
  Ignition draws no ash. Measured on the vanilla 1.7 `Soil.png` (1024 by 1024 pixels): in 12 of 14 three-cell row bands,
  the strongest upright grain step within 8 pixels of x=500 ranks 39th to 167th of 1016 columns; in the other 2 bands it
  ranks 438th and 490th. The texture holds stronger grain lines elsewhere too. The prompt therefore names grain lines in general, not one column.
  Enforced by: `src/RimMandrake/rimflow/selftest_walk_look.py::t_the_brief_names_rising_embers_and_the_soil_grain_line`.
- **the-brief-names-the-thin-body-side-lean-and-a-wash-over-coarser-grain.** The delivered prompt names the base
  game's Thin body seen from the side (facing east or west): vanilla `ShirtBasic_Thin_east.png`, mirrored for west,
  draws a slanted body whose bottom swings back under the head, so a standing Thin-body colonist that seems to lean is
  ordinary RimWorld art. A pawn drawn tilted whole, a pawn drawn lying when it should stand, or a body drawn apart from
  its head stays judged. The prompt also names a faint see-through ash, smoke or haze wash that looks fainter over the
  coarser side of the soil's grain line by contrast alone: where the bare soil just outside the patch turns from
  smoother to coarser grain on the same line and the wash still shows, the look is the soil's grain. A patch that stops
  on the line, with bare ground on one side, stays a fault. Evidence: Ignition arrival 1 run thirteen (2026-12-16,
  `RIMMANDRAKE_CALIBRATE_WALK_LOOK_JUDGE_THIN_BODY_SOIL`), pass 3 of 3 only. Station 8 faulted Greg (`Human44874`,
  (181,52), facing west, `Thin`, `curJob=Wait`, unmoved since tick 1146 at frozen tick 1357) as leaning; Ignition patches
  no pawn drawing. Station 1 faulted the ash along z15 as turning faint at x≈151.8: the saved `ashDepth` thins
  smoothly (0.0617 at x151, 0.0366 at x152), the ash-over-soil luminance lift stays +9.4 to +10.4 across x151.6..152.6,
  and the bare soil's per-column grain spread at z14 and z16 jumps from 5.00 to 6.84 on that same line.
  Enforced by: `src/RimMandrake/rimflow/selftest_walk_look.py::t_the_brief_names_the_thin_body_side_lean_and_a_wash_over_coarser_grain`.
- **flowworks-station-lines-identify-intentional-draws.** The delivered FlowWorks station LOOK lines locate the dug
  ridge separately from the undug pillar at station 1. Station 88 distinguishes the grey central monitor at (148,71)
  from the brass sprinkler at (150,71) on continuous pipe. Station 62 describes the near cable in front of a pawn.
  Station 78 names the suppressed pit-pawn and wireframe bridge shadows. Station 90 names the flat opaque tar.
  Stations 88 and 91–94 name repair clamps. Station 94 names taped salvage cord; station 91 names the dug-step lip.
  The shared brief exempts
  only a feature explicitly described as intentional in LOOK: placeholders, broken joins, wrong layering and the pipe
  path remain judged. Evidence: the same ticket's verified-error note and the corresponding staging, drawing and
  pinned selftest sources. Each instruction exempts one feature, never a whole mod or station. Offline tests
  decide delivery of the instructions through `plan` and `prompt`; they do not measure model accuracy on pictures.
- **the-brief-names-a-grey-shirt-hem-slit-on-every-body.** The delivered prompt names the small grey jagged slit at
  the shirt hem of a Female or Thin body as ordinary RimWorld art, beside the Male body's orange V. Evidence: FlowWorks
  arrival 4 run five, recorded on `RIMMANDRAKE_RECORD_FLOWWORKS_WALK_LOOK_JUDGE_ERRORS_RUN_FIVE`: station 8 faulted
  the slit as a grey tuft.
- **flowworks-run-five-judge-errors-reach-their-stations.** The delivered FlowWorks LOOK lines carry the run-five
  calibrations: station 1 tells the judge that water of one depth is one colour and to compare it away from warm
  soil (the judge read identical water, measured mean RGB [24.1, 39.2, 66.5] against [23.3, 38.6, 66.1], as two
  shades); stations 93 and 94 name the base game's battery, and station 93 the copper end caps on unused pump ports;
  station 95 names each grade's distinct silhouette and reads its ports as logical hookups; station 96
  names true front and back views of an asymmetric machine. Evidence: the same ticket's verified-error note. Offline
  tests decide delivery only, as above.

### One look is three judging passes, read as one list of defects

Why (the Conductor's decision of 2026-12-14, from the measurement of 2026-12-13,
`design/RimMandrake/walk_look_judge_repeat_2026-12-13.md`): three passes on the same pictures of FlowWorks named 142
distinct defects; 54 were named by all three passes, 38 by two and 50 by one. Each pass names about 95. 10 of 10
one-pass defects drawn at random are in the pictures: the judge misses, it does not invent. A look of one pass is a
sample of about three in five of the defects, so the next look names defects that the last look missed, and the fault
count moves as much between two passes on the same pictures as across a fix run (FlowWorks read 119 then 103;
GimmeSomeSlack 49 then 61). Three stations read CLEAN in one pass while the other two passes named a real defect there.

Cost: each pass is a whole look, about 3 million weighted tokens and 15 minutes (measured on that page); three passes
run side by side cost about three times the spend and about the time of one pass, plus one small reader per station
that groups the faults. The number of passes is the setting `walk_look.passes` of the control store (`./pipe settings
walk_look.passes`): fewer passes bring back the loop above, more passes cost spend.

Offline simulation: yes. The three stored judge outputs of the measurement
(`design/RimMandrake/walk_look_judge_repeat_2026-12-13.data/faults.json`) are the fixture: the union, the grouping, the
READY rule and the count readers are tested with no game and no judge call.

- **a-look-is-three-passes-and-records-the-union.** One look judges its captures in `walk_look.passes` independent
  passes: the same brief, crops and model; each part of each pass is a cold judge process in its own room. The passes
  run side by side as far as the machine's free memory allows (`pool_workers`). The record holds each pass
  (`pass_records`, `pass_states`) and the union of their faults, each fault with its pass.
- **the-record-lists-defects-with-named-by.** The record lists defects, not raw faults: each defect has its station,
  tile, cells, the thing, its kind, the words of each of its faults, `named_by` (1 to the number of passes) and
  `passes`. Faults are grouped by what they point at (station, cell, thing), not by words: by station and crop cell
  alone where that decides (the station's faults come from one source, or lie in one cell with at most one fault per
  source); elsewhere one small cold reader per station groups that station's faults. A reader that cannot answer leaves
  its station grouped by cell, named in `grouping`; the grouping never changes the state. On the fixture (FlowWorks,
  34 stations), grouping by cell alone gives 112 defects (38, 31 and 43 named by 3, 2 and 1 passes; pairwise agreement
  with the hand grouping `defects.txt`: precision 0.38, recall 0.68), because one crop often holds two defects and one
  defect spans crops. With the reader (one run, 2026-12-14, Opus, 31 stations read and 3 decided by cell; 523,370
  weighted tokens, 38 s): 153 defects, 59, 37 and 57 named by 3, 2 and 1 passes, against the hand grouping's 142 and
  54, 38 and 50; pairwise precision 0.90, recall 0.945
  (`design/RimMandrake/walk_look_judge_repeat_2026-12-13.data/group_measure.py --reader`, its groups in
  `group_measure.json`). The reader splits a little finer than the hand grouping (the hand grouping made each pit
  station's wall-and-corner mismatch one defect) and puts 28 faults in two defects (the hand grouping 9); a first
  brief, without "one fix mends" and the one-pass-twice sentence, gave 175 defects (precision 0.95, recall 0.90).
- **ready-needs-every-pass-clean-at-every-station.** The look reads READY only when every pass reads READY: every pass
  has a CLEAN verdict at every station, opened every crop, and found every capture. One clean pass decides nothing.
  `maturation.walk_look_read` refuses a record whose `pass_states` are not all READY.
- **the-fix-list-is-the-whole-union-three-pass-defects-first.** The record's `lines` (the builder's fix list) hold the
  staging faults first, then every defect of the union, ordered by `named_by` (most passes first), then by kind, then
  by station; then one KIND line per kind naming its stations, to be checked at their sibling stations (kinds are
  steadier than places). The fault steward's brief says that a defect named by one pass is real and is fixed like the
  others.
- **no-reader-reads-progress-from-two-counts.** The look reads the last landed look record of its mod
  (`last_look`: `design/concepts/<Mod>/version/walk_brief/walk_look_arrival_<N>.json`, the highest N) and groups that
  look's defects with this look's faults as one more source. The record's `carried` says how many of the last look's
  defects this look still names. The landed record's subject line, the stager's NOT READY line, the steward's why and
  `walk_look.py`'s own print state the defects by `named_by` and that carried count, never a fault count to compare
  with another look's. A record with no `named_by` is a one-pass look: its faults read as one defect each.
- **a-pass-that-could-not-look-is-never-clean.** A station that a pass could not judge (its captures could not be cut,
  the judge process failed, or its answer could not be read) is recorded in `could_not_look` with the station, the
  pass and why, and as a line `look: COULD NOT LOOK at <station> ... in pass <k> of <n>`. It is never a clean pass:
  the look is NOT READY when any pass names a defect, else COULD NOT LOOK. A cut that fails fails it in every pass.

## The proof on the real tiles of 2026-12-13

Run: `python3 src/RimMandrake/rimflow/walk_look.py judge <folder>` on the 57 tiles of
`D:\ClaudeWork\rimmandrake\showings\gss_walk_conductor_look_20261213` (14 by 10 cells at 96 pixels a cell, so cut into
681 crops) with the nine stations' LOOK and TEST NOW lines of `design/concepts/GimmeSomeSlack/version/walk_stage.json`,
and no hint of the faults. The four faults that the user saw must each be named: the cut cord end at station 1, the
switch, the lamp plug, and the shock floor of station 7. All runs used Opus; the spend is in weighted tokens.

| run | picture shown | brief | cut end | switch | lamp plug | shock floor | weighted tokens |
|---|---|---|---|---|---|---|---|
| one judge, 57 tiles | 14 x 10 cells, 96 px a cell | first | no | no | no | yes | 395,219 |
| a judge per station | 7 x 5, 96 | first | no | no | no | yes | 809,517 |
| station 1 | 4 x 3, 192 | first | no | no | no | - | 74,619 |
| station 1 | 4 x 3, 192 | + say what you see | no | no | seen, passed | - | 73,780 |
| station 1 | 4 x 3, 192 | + report what you notice | yes | no | yes | - | 74,882 |
| all 9 | 7 x 5, 96 | same | yes | no | no | yes | 820,224 |
| station 1 | 7 x 5, 128 | same | yes | no | no | - | 41,392 |
| station 1 | 4 x 3, 192 | same | yes | no | yes | - | 79,036 |
| all 9 | 4 x 3, 192 | same | yes | seen, passed | yes | yes | 3,484,896 |
| station 1 | 4 x 3, 192 | + name every join at a device | yes | yes | yes | - | 83,996 |
| all 9 | 4 x 3, 192 | same | yes | seen, passed | yes | yes | 3,376,593 |
| station 1, twice | 4 x 3, 192 | + a named difference is wrong | yes, no | yes, yes | yes, yes | - | 85,508; 86,638 |
| **all 9 (final)** | 4 x 3, 192 | same (the shipped brief) | **yes** | **yes** | **yes** | **yes** | 3,416,055 |

The final run named 4, 11, 15, 4, 4, 5, 6, 11 and 5 faults on stations 1 to 9, and printed NOT READY. Two repairs made
the misses go: the crop shown at 192 pixels a cell (a cut end of a few pixels at 96 was "the same width as its cord"),
and a brief that has the judge describe each part physically and then report what it noticed, not what it could
explain. In the last repair, the judge's own checked line had already said "the cord from the wall goes straight into
its left side, one cord goes into a grey fitting on top ... -> ok"; the brief now makes a difference that the judge's
words name a fault. Cost of a Gimme Some Slack look (nine stations, 681 crops): about 3.4 million weighted tokens and 12
minutes. A capture at 12 by 9 cells, as `walk_stage.py` takes on a window that holds one in one shot, gives the same
crops with less overlap.

## What let Gimme Some Slack stand at his_walk (promise 3 of the brief, read 2026-12-13)

The pre_human exit (`maturation.py` clause `walk_stage`) reads only that `version/walk_stage.json` parses as
`walk_stage.py` needs it (`maturation.walk_stage_why`). No clause reads the stations' OPEN lines or any picture. Seven
of the nine stations carried OPEN lines, five of which state a visible fault the builder knew of. A clause that refuses
on any OPEN line is wrong: OPEN also carries the user's picks and questions (FlowWorks has 17, UtilityCreatures 12, read
2026-12-13). With this page, a walk with a fault that a look can see is NOT READY at staging, whatever its stage.

The Conductor's decision of 2026-12-13 moved the look into the Walk brief card: its page is
`design/specs/2026-12-13-walk-brief-card-needs-the-look/boundary.md`.
