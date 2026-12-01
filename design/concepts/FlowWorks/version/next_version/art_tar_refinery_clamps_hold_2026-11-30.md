# Every clamp on the tar refinery presses two things together

Item `RIMMANDRAKE_FIX_TAR_REFINERY_REPAIRED_CLAMP_GRIPS_THREE_FACINGS`. Run from about 9:12 PM to 9:30 PM PST
2026-11-30, on the owner's words of about 9:08 PM PST 2026-11-30:

> Just please make sure the Clamps are actually applying useful pressure to clamp two things together: clamp something
> shut, clamp two objects together. That's what they're for. They are not adhered on the side of a box like an ornament.
> Do that clamp item with this understanding.

Nothing is installed: no def, no texture in `Textures/`, no C#. His look decided at about 9:36 PM PST 2026-11-30:

> Tar refinery clamps look good now, pass

The four redrawn pictures are the approved set of this grade. He names the grade Refurbished, not Repaired (his words of
about 9:22 PM PST 2026-11-30). The builder of the next FlowWorks version installs the set with the 2 x 4 footprint.

Pick image: `D:\ClaudeWork\rimmandrake\showings\flowworks_art_sheets_20261130\pick\flowworks_tar_refinery_clamps_hold_two_things.png`

- Two rows (Kludged, Repaired) and four columns (south, east, north, west), at large size. Each clamp has a yellow ring
  and its number. Under each picture there is one line for each clamp: the two things that the blind judge named
  between its jaws.
- At the bottom: the eight pictures at true scale beside a vanilla human, at 100 px a cell.
- No picture has a red frame: no check failed.

All files: `src/RimMandrake/FlowWorks/art_source/NextArt_2026-11-30/tar_refinery_facings/`
(`D:\Luke\dev\RimMandrake\src\RimMandrake\FlowWorks\art_source\NextArt_2026-11-30\tar_refinery_facings\`).

## What the clamps hold now

| picture | clamp | the two things that it presses together (the blind judge's words) |
|---|---|---|
| Repaired south | 1, the C-clamp | the grey lid plate on top of the box + the blue box's body / rim under the lid |
| Repaired south | 2, band brackets on the base pipe | the long grey pipe + the base rail it rests on |
| Repaired south | 3, band collar | the copper downpipe + the tank's top nozzle |
| Repaired east | 1, the C-clamp (seen from its back) | the dark grey cover plate + the housing below it |
| Repaired east | 2, ring-pipe brackets | the ring pipe + the vertical support post |
| Repaired north | 1, the C-clamp | the grey lid slab on top of the blue box + the blue box's wall under the lid |
| Repaired west | 1, ring-pipe brackets | the yellow/grey ring pipe + the tank's top rim/flange |
| Repaired west | (no C-clamp) | the housing's edge that the C-clamp holds faces away from this side |
| Kludged south | 1, 2, 3, hose bands | the hose's elbow + the drum's outlet stub; the hose + a metal pipe section; the hose end + the right tank's top collar |
| Kludged east | 1, band coupling | the grey elbow pipe + the pipe stub into the drum lid |
| Kludged north | 1, 2, 3, hose bands | the hose + the stub on the tank top; the hose + the drum's inlet stub; the hose + the metal elbow pipe |
| Kludged west | 1, 2, hose bands | the hose + the drum's outlet stub; the hose + the white tank's top nozzle |

- Kludged was not redrawn. Each of its clamps is a hose band that holds a hose on its stub. Its ratchet straps and
  cloth ties are ties, not clamps.
- Repaired was redrawn in all four facings, the south view that he passed included. The blue housing's lid is now a
  separate slab of bare grey steel with a seam above a blue rim flange. ONE short C-clamp squeezes lid and rim together
  at the housing's edge on the feed tank's side. South and north see that edge in profile. East looks straight at that
  side, so it sees the clamp from its back. West cannot see that edge, so it shows no clamp; its lid is grey too.
- The passed south is not overwritten: the redraw is `pictures/TarRefinery_Repaired_<view>_lid.png` for all four
  facings. The old pictures stay where they were.

## The clamp check changed with his words

The question before asked whether a clamp "grips" an edge. That question passed the clamp that he refused. The new
question (`CLAMP_QUESTION` and `clamp_holds` in `../tar_refinery_refine/refine.py`) makes the judge name the two separate
things between the jaws, say whether both pads touch the work and whether the screw is tight. A clamp for which it
cannot name two things is an "ornament" and fails.

- The scoring of the answer: `python3 refine.py selftest-clamp` passes (2 holds, 8 refused). With a planted fault (an
  old "grips" answer, or a verdict alone counted as a pass), the selftest goes red.
- **FAIL on a picture of the old kind** (round n1, `judge/blind_Repaired_south_rn1.json`): the C-clamp of the passed
  Repaired south reads `thing_1 "cannot"`, `thing_2 "cannot"`, verdict "ornament". The old east and north read
  "ornament" too: in east, "only the one plate's edge lies between the jaws, no second part".
- **PASS on a picture that meets his words** (round n2, `judge/blind_RepairedLid_south_rn2.json`): the C-clamp reads
  "the gray lid plate on top of the box" and "the blue box's body / rim under the lid", both pads touch, the screw is
  tight, verdict "holds".

## The verdicts: one of each check for each redrawn picture

| picture | changed clamp check (round n2) | turning check (round n2) |
|---|---|---|
| Repaired south (lid) | PASS: 3 clamps, each holds | PASS: SENSIBLE, one machine YES, no flaw |
| Repaired east (lid) | PASS: 2 clamps, each holds | PASS (the same check) |
| Repaired north (lid) | PASS: 1 clamp, holds | PASS (the same check) |
| Repaired west (lid) | PASS: 1 bracket set, holds; no C-clamp | PASS (the same check) |

- Each redrawn picture is still named Repaired, and "could pass for Pristine" is no.
- The full inspection of the pictures that were not redrawn (round n1): Kludged south, east, north and west, and the
  round-3 Repaired west, read "holds" on every clamp.
- The judge is Opus through the art evaluation pipeline's own call (`refine.py` `one` and `turning`). It drew nothing.
  Records: `judge/blind_<key>_rn1.json`, `judge/blind_RepairedLid_<view>_rn2.json`, `judge/turning_Repaired_rn2.json`.
- **Only the clamp and the lid changed** [measured, `accepted.json` key `Repaired_lid`]. At 128 px, blurred, the
  share of pixels changed by more than 40 is 0.0041 (south), 0.0161 (east), 0.0022 (north) and 0.0024 (west). Every
  changed pixel lies in a box round the housing: south x 288 to 432, y 664 to 816 of the 1024 canvas. The same
  measure reads 0.023 on a part planted 60 px off (the round before), so it sees a moved part.

## How it was drawn

- One Codex `$imagegen` edit for each facing, with two draws of each prompt. The prompts are `LID_VIEW` and
  `lid_prompt` in `facings.py` (`facings.py lid <view>@<tag>[@<south tag>]`, then `lidaccept`).
- South first, from the passed south. South A was taken by the maker's look: its grey lid reads as its own slab. East,
  north and west then took south A as image 2, and the pictures of the round before (`Repaired_<view>.png`) as image 1.
  East B, north B and west B were taken: their lids are the clearest grey slab, and their housings keep their shape.
- **Codex calls: 8. Judge calls: 13 Opus calls** (8 blind checks in the full inspection, 4 blind checks and 1 turning
  check of the redraw). No repair round was needed.
- The raw drawings stay out of the repo, in
  `D:\ClaudeWork\rimmandrake\art\tar_refinery_facings_raw_2026-11-30\` (`Repaired_lid_*`). Every prompt is committed
  in `raw/Repaired_lid_*.prompt.txt`.

## Polish

- `polish:` Repaired east: under the grey lid, little of the housing's faded blue shows (turning check).
- `polish:` Repaired west: the chimney is galvanised from base to cap; south and north show a copper-brown lower half
  (turning check, as in the rounds before).
- `polish:` Repaired, all facings: the galvanised column cap is about as wide as the column, not wider (turning check).
- `polish:` Repaired south and east: the judge named the technology "industrial", where round 2 read "spacer"; the
  level still reads Repaired.
