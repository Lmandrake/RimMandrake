# One hose: the reels, the sleeves and the picture sheets draw the hose that lies on the ground

Order of Mandrake, 2026-12-27: the hose on the reel and the hose on the ground are the same hose, and the hose has one width along its length.
Made against FlowWorks 0.4.2. All widths are read from `Source/Hose/HoseMath.cs`; a constant that is gone stops the tool by name.

## What to install

`pieces/` has the layout of `Textures/RimMandrake/FlowWorks/Hose/`: 28 pictures, each on the canvas and in the place of the one it replaces.

- `Reel_PumpHookup*` and `Reel_Deployed*`, side, north and south, in the four looks (24). Only the drum between the flanges changed. The frame, the
  pipe mouth, the outline and the 256 px canvas are the shipped ones, so `ReelIntakeGeometry.cs` still holds.
- `Binding` in the four looks (4): a metal ferrule in place of the wrap. See below.

`scrapper_empty_hose/` is a proposal, not a part of the set above. See the last section.

## What was wrong

| look | wound hose of 0.4.2 | laid hose | fault |
|---|---|---|---|
| Scrapper | pale canvas, thin round turns | dark brown stitched cloth | material, colour, seams and width |
| Industrial | smooth black tube, no ribs | black, ribbed | ribs and width |
| Modern | tan rope weave, no seam | tan canvas with a dark seam | weave, seam and width |
| Futuristic | white tube, one cyan line; the south picture winds it across the drum | white cloth, creases, one cyan line | creases, direction and width |

A wound turn was 0.06 to 0.07 cell wide (0.08 to 0.10 on the nearly empty drum). The laid hose is 0.18 cell empty and 0.23 full.
Now a turn is the laid hose at 0.18 cell, 21 px of the reel picture. In the north and south pictures the turn has the same width on the screen, because the
game draws a hose on the ground with one width in each direction.

## The ends

- The game draws `Coupling_Bare`, `Nozzle_Bare`, `EndCap_Bare`, `Binding` and `Mouth`. No hose of those fittings shows: the wrap covers it.
- `Coupling_Brass` is drawn nowhere. `Nozzle` and `EndCap` (the old ones with a stub of hose) are only button icons (`CompHoseReel.cs`, `IconLay` and `IconEnd`).
  They stay as they are.
- The step in width that the game did show was the wrap. `Binding` is 1.3 times the hose's width, and in the Industrial, Modern and Futuristic looks it had
  hose cloth painted at that width. The ferrule has no cloth, and a collar on the hose side.
- The ferrule fills the right 55 of the 82 px (0.40 of 0.60 cell). The strand on a reel's outlet starts 0.30 cell behind the brass, so its cut end
  stays covered. Keep `WrapLength` at 0.6.
- `HoseStyles.AgedClothWrap` tints the Scrapper `Binding` brown as old cloth. It is now brass; the tint still works and can go.

## Full and empty

One picture of a reel cannot match a full hose of 0.23 cell and an empty one of 0.18. The turns on the drum are the empty hose, by the order of this job.

## `scrapper_empty_hose/`: a proposal

In the Scrapper look the two laid strands are two materials: `Strand_Plump` has iron bands, twine and ribs; `Strand_Flat` has patches and a stitched seam. So
the hose changes its material when liquid comes, and a full hose does not match its reel. The folder holds the full hose drawn empty (the same bands
and twine, slack) as `Strand_Flat.png`, and the six Scrapper reels wound with it. Install all seven together, or none. A fresh judge read the empty hose
and its reel as the same hose; beside the full hose the judge still read two hoses (redder, smoother, and wider by 0.05 cell).

## Not in the pictures, seen on the way

Shipped faults of the Modern reel's frame, left as they are: `Reel_PumpHookup_south` has a ragged red remnant on the top of its base plate, and the far disc
of all four Modern north and south pictures turns from red to grey at its lower sides.

## Make them again

`wound.py` reads the reels of the mod folder that `FW_MOD` names. Give it a FlowWorks that still has the old reels (0.4.2).

```
FW_MOD=<mod> python3 wound.py pieces
FW_MOD=<mod> python3 wound.py scrapper_empty_hose --strand
FW_MOD=<mod> WOUND_STRAND=scrapper_empty_hose python3 wound.py scrapper_empty_hose --look Scrapper
FW_MOD=<mod> python3 look.py look.png          [--full]  [--one LOOK today|new [--faces]]
python3 selftest_hose_art.py
```

The turns are the shipped `Strand_Flat` itself, bent round the drum and shaded, not a new painting: a new painting is a second hose. Codex drew the ferrules
(`raw/<Look>_sleeve.png`) and the empty Scrapper hose (`raw/Scrapper_strand_flat.png`).
