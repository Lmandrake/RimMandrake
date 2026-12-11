# The tar smoke look and the straight tone bands of the visit 1 walk captures (2026-12-11)

Item: RIMMANDRAKE_JUDGE_IGNITION_TAR_SMOKE_BLOBS_AND_STRAIGHT_TONE_BANDS. Read by the batch-fix run of
RIMMANDRAKE_FIX_IGNITION_OPEN_SET_BEFORE_VISIT_ONE. The captures are the walk stage of 10:09 PST
(`walk_stage_Ignition_20261211_100933` on Archmagi, `D:\ClaudeWork\rimmandrake\showings\`), the walk save at tick 603.

## The fresh judge (Opus, given only the four images, the station text, the bar and his words of 2026-12-05)

- **Tar (Plumes, cells x 20..31, z 3..10): FLAW.** The shapes read as a tar or oil spill, or as holes in the map, not as
  smoke in the air. Their edges fall from luminance about 50 to 11 in 2 to 3 px. The fill is flat opaque black
  (about 11, spread about 1.6), with no billows, rim or ground showing through. The shapes are scattered islands with
  tiny specks, and nothing joins them to the source at (21, 6). The colour meets "extremely black", but the shape does
  not read as air. It is the same reading as the "dark stains or mould" of the 2026-12-05 judge. The judge's smallest
  change keeps the core opaque black, fades the outer 0.3 to 0.5 cell, joins the puffs into one mass from the source,
  and adds some tone inside.
- **Straight bands (Whole fire, Plumes): FINE.** These are ordinary RimWorld wall sun shadows at a low sun. Each room's
  shadow is the room's square swept west and a little south. The vertical edge is the west wall shifted by that vector;
  both rooms of a station stand at one x, so their shadows end on one line.
- **Red sky: FINE.** It shows no straight bands or seams; the column means are flat (62 to 66).
- **Also seen, polish:** the campfire at Plumes (6, 6) shows no plume yet, and the weather banks show only as a faint
  haze at tick 603.

## Why the tar look goes to his look, not to a fix in this run

- The hard edges are the built design, not an accident. His words of 2026-12-05 were "I preferred column C, except that
  tar smoke really should be extremely black at all times". On the same day he also rejected thin tar painted as a pale
  veil of black that reads as grey. The answer built then was a cutout dissolve in which every texel shown is tar black.
  `tar_mask/every_shown_texel_is_tar_black` and `game_rules/smoke_paint_tar_is_extremely_black_at_every_density_and_hour`
  pin that answer.
- A soft edge is by its nature partly transparent black over the ground, which is the grey he rejected.
  `offline_tar_current_vs_soft_edges.png` shows the plume offline (top: today's paint; middle and bottom: soft lobe
  edges of about 0.3 and 0.6 cell; made by `tarproto.py` and `softproto.py`, ports of RM_SmokePaint's tar noise, cut and
  corner rule). Soft edges alone keep the island look: the islands come from "thin tar shows fewer, smaller black lobes".
  A fix is a redesign of a look that he ruled on.
- `plumes_tar_crop_20261211.png` is the capture crop.
- His early look of 0.2.0 (W2 Plumes, `../../early_look_grid_key.md`) already asks him this question, on the staged
  save.
