# The tar refinery's Repaired C-clamp grips in the east, north and west facings

His words of about 9:08 PM PST 2026-11-30 replaced the work order of this run before it ended: a clamp presses two things together, never an ornament on the side of a box. The verdicts below answer the old question ("does it grip an edge?"), which passed the clamp that he refused. The pictures of this page are only the sources of the lid redraw: `art_tar_refinery_clamps_hold_2026-11-30.md`.

Item `RIMMANDRAKE_FIX_TAR_REFINERY_REPAIRED_CLAMP_GRIPS_THREE_FACINGS`. Run from about 8:56 PM to 9:10 PM PST
2026-11-30, on the owner's word of about 8:40 PM PST 2026-11-30 ("You may redraw any art that is required at this
time, for any working mod."). It follows `art_tar_refinery_facings_2026-11-30.md`, where the blind judge read the
Repaired C-clamp as "half" in east and west and "flat" in north. Nothing is installed: no def, no texture in
`Textures/`, no C#.

Pick image: `D:\ClaudeWork\rimmandrake\showings\flowworks_art_sheets_20261130\pick\flowworks_tar_refinery_all_facings_clamp_fix.png`

- The same grid as `flowworks_tar_refinery_all_facings.png` (which stays): four levels in four facings, the six NEW
  pictures with the blind judge's words under them, and the true-scale strip beside a vanilla human.
- Repaired east, north and west are the pictures of this run. No picture is framed red.

All files: `src/RimMandrake/FlowWorks/art_source/NextArt_2026-11-30/tar_refinery_facings/`
(`D:\Luke\dev\RimMandrake\src\RimMandrake\FlowWorks\art_source\NextArt_2026-11-30\tar_refinery_facings\`). `facings.py`
holds the two prompts of this run (`CLAMP_SHEET_FIX`, `NORTH_CLAMP_FIX`), the draws (`draw clampfix@A_D@<tag>`,
`draw northfix@<tag>`) and `northaccept`.

## Verdict

| facing | blind clamp check | turning check |
|---|---|---|
| Repaired east | PASS: one C-clamp, "grips" (round 3) | PASS: SENSIBLE, one machine YES, no flaw (round 3) |
| Repaired north | FAIL in round 3 ("flat"), then PASS after one repair: one C-clamp, "grips" (round 4) | PASS (round 3); the repair moved no part (below) |
| Repaired west | PASS: no C-clamp; four pipe collars, each "grips" (round 3) | PASS (round 3) |

- Each picture is named Repaired and "could pass for Pristine" no, in every check. No flaw (question 4) in any.
- Records: `judge/blind_Repaired_<view>_r3.json`, `judge/blind_Repaired_north_r4.json`, `judge/turning_Repaired_r3.json`.
- The judge is Opus through the art evaluation pipeline's own call (`refine.py` `one` and `turning`). It drew nothing.

## How it was drawn

- **Round 3, one focused edit of sheet D** (the round-2 Repaired sheet), with the passed south as image 2. The prompt
  `CLAMP_SHEET_FIX` applies the lesson of `CLAMP_FIX` in `refine.py`: the clamp hangs on an edge of the silhouette, its
  frame in free air. East: on the housing's right edge, clear of the orange end cap. North: on the housing's right edge,
  in the gap before the black tank, seen in profile. West: the clamp is removed, and the lid is bolted down, because the
  housing's feed-tank edge faces away.
- Two draws (E, F) of the same prompt. F was taken by the maker's look: E reshaped the east housing into two blocks.
  `cut` put F's east, north and west on the canvas (silhouette overlap with the Pristine: 0.808, 0.854, 0.891
  [measured, `accepted.json`]).
- **The north repair.** The judge of round 3 read the north clamp as "flat": its T-handle crossed the yellow vessel, so
  the screw looked like a pipe from that vessel, and no second part showed between the jaws. One edit of the north
  picture alone (`NORTH_CLAMP_FIX`): the lid a thick separate slab with a shadow line, its lip squeezed between the jaws,
  a short screw and a small T-handle. Two draws (G, H); G was taken by the maker's look, then checked once.
- **The repair moved no part.** At 128 px, blurred, no pixel outside the clamp's box changed by more than 40
  (`share_changed_over_40_at_128px_outside_clamp_box` 0.0 [measured, `accepted.json`]). The same measure reads 0.023 on
  a planted fault (a part moved 60 px), so it sees a moved part. At full size about a quarter of the pixels differ,
  because Codex re-renders every texture. So the turning verdict of round 3 stands for north.

## Polish

- `polish:` Repaired east: the judge named its technology "industrial"; round 2 read "spacer". The level still reads
  Repaired, and the judge's other words name the wrong-coloured blue plate and the C-clamp.
- `polish:` Repaired east: the clamp sits on the housing's right edge (toward the machine's front), where south has it on
  the feed-tank edge (turning check, round 3).
- `polish:` Repaired north: the clamp is small, and its lower jaw is hard to make out at the game's size (blind check,
  round 4).
- `polish:` Repaired west: the chimney is galvanised from base to cap, and taller than in the other facings; the yellow
  lower ladder shows no rungs (turning check, round 3).

## What it cost

- **Codex `$imagegen` calls: 4** (round 3: E, F; north repair: G, H).
- **Judge calls: 5 Opus calls** (3 blind checks and 1 turning check in round 3; 1 blind check of the north repair).
- **Raw outputs** are kept out of the repo, in agent storage at
  `D:\ClaudeWork\rimmandrake\art\tar_refinery_facings_raw_2026-11-30\`: sheets E and F, north G and H, the round-3
  north picture (`Repaired_north_F.png`), and the round-2 pictures and `accepted.json` that this run replaced
  (`round2_pictures\`). Every prompt is committed in `raw/*.prompt.txt`.
