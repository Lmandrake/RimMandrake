# Tellurox south and north facings: art judge verdict (2026-12-02)

Judge: a fresh rm-judge (Opus) that did not make the art, against design/RimMandrake/art_judge_brief.md and skills/rimworld-sprite-facings/SKILL.md. Item TELLUROX_FACINGS_REDRAW_ALWAYS_SIDEWAYS. East is the owner-kept RM_Tellurox.png, mirrored (west draws as the kept picture). Sha256 of the judged files: east 4feef2a1207f, south 4ae3036101863f, north d5fa9179af80.

VERDICT south=PASS north=PASS

## The judge's verdict file, verbatim

# Tellurox facings: judge verdict (2026-12-02)

Judge: claude-opus-5-5, a blind judge (did not make the art). Brief: design/RimMandrake/art_judge_brief.md (clone
TELLUROX_FACINGS_REDRAW_ALWAYS_SIDEWAYS.det) and skills/rimworld-sprite-facings/SKILL.md, "WHAT NORTH AND SOUTH MEAN".
One full inspection.

## Inputs
- set/RM_Tellurox_east.png (owner-kept anchor, E3: KEEP, not under judgment), set/RM_Tellurox_south.png, set/RM_Tellurox_north.png,
  sheet_full.png, sheet_game.png. All are 512x512 RGBA.
- Def facts read from src/RimMandrake/SleepingIce/Defs/Fauna/RM_Tellurox.xml: drawSize 1.3 / 2.0 / 2.6 across the life stages, baseBodySize 2.6.
- There is no canon folder: the subject is invented, so section A does not apply.
- No vanilla-human true-scale panel was given. D1 at human scale is therefore not judged. The in-game-scale sheet (128 px/cell) was given and was judged.
- Evidence crops: /mnt/d/ClaudeWork/scratch/tellurox_facings/judge/ (sn_2x.png, game_2x.png, *_crop.png)

## Measurements (alpha > 16)
| facing | bbox x0,y0-x1,y1 | w x h | feet baseline |
|---|---|---|---|
| east | 31,256-481,493 | 451 x 238 | 493 |
| south | 166,242-346,493 | 181 x 252 | 493 |
| north | 166,242-346,493 | 181 x 252 | 493 |
- Corners are alpha 0 on all files. There is no backdrop, halo or ground shadow. Fringe partial-alpha pixels number about 1.2k per file (east has about 2.5k).
- The body alpha of south and north is 252-253, not 255 (polish, below).

## Verdicts
### south: PASS (KEEP)
- C1: this is the front. The face looks at the camera: two amber eyes, a muzzle, both ivory horns curving out from the head, and the cream plated collar ringing the neck.
  The camera is at ground level: the four legs and hooves stand on the ground line. It is not a top-down view.
- C2: the width is 181 px against a side length of 451 px (0.40), which is plausible for a bull front.
  The height is 252 px against 238 px (+6%, the dome crown); this does not read wrong on either sheet. The feet share baseline 493. The palette matches.
- B1/B1a/B3: the same painterly register as the anchor: hexagonal dark-brown plates with rust-orange seams, shaggy brown fur, cream collar plates, the same plate keylines as the kept east.
  It reads as the same individual, down to the grazing sprig that the anchor also carries.
- B2: at in-game scale it reads as a dome with a pale horn and collar crescent, clearly apart from the ground. It is not grey mud.
- D4: real alpha.

### north: PASS (KEEP)
- C1: this is the rear. It shows the shell dome from behind, a tapering scaled tail-plate ridge, a shaggy fur tail, the hindquarters and the hind legs with plated hocks.
  There are no eyes, no face and no mouth. The lowered head is hidden by the dome, which matches the grazing pose of the east anchor.
  North shows a different surface from south: back against face, not one surface rotated.
- C2: the bbox and baseline match south. The palette matches east.
- B1/B1a/B3/B2/D4: as for south. At game scale it is clearly told from south: a plain dome and tail, with no pale crescent.

## Polish (blocks nothing, files nothing)
- polish: the body alpha is 252-253 rather than 255 on south and north. RimWorld's animal cutout shader makes this invisible, but clamping alpha >= 240 to 255 would be tidier.
- polish: the south crown sits 14 px higher than the east shell top. This is within tolerance, but a 2-3% downscale would line the crowns up.
- polish: the grazing sprig in the south mouth is inherited from the anchor. It is consistent, but it fixes the beast in a permanent grazing pose from every side.

## Owed (not a judgment of the pictures)
- The def still declares `graphicClass Graphic_Single` for RM_Tellurox (lines 166/177/188). Shipping this set needs Graphic_Multi and deployed files. This is the maker's deploy step.

## Contract
```json
{"contract": {"item": "TELLUROX_FACINGS_REDRAW_ALWAYS_SIDEWAYS", "family": "art_judge_brief",
  "passed": [
    {"clause": "C1", "evidence": ["set/RM_Tellurox_south.png", "set/RM_Tellurox_north.png"]},
    {"clause": "C2", "evidence": ["sheet_full.png", "sheet_game.png"]},
    {"clause": "B1", "evidence": ["judge/sn_2x.png"]},
    {"clause": "B1a", "evidence": ["judge/sn_2x.png"]},
    {"clause": "B2", "evidence": ["judge/game_2x.png"]},
    {"clause": "B3", "evidence": ["sheet_full.png"]},
    {"clause": "D2", "evidence": ["512x512 for drawSize up to 2.6"]},
    {"clause": "D4", "evidence": ["alpha histogram; corners 0"]},
    {"clause": "E3", "evidence": ["set/RM_Tellurox_east.png kept, untouched"]}],
  "refusals": []}}
```

VERDICT south=PASS north=PASS
