# Painted work tools for Work Animations

Order of the user, Dec 27, 2026 (walk of 0.1.0): "The tools are too cartoonish, but the animations are great."

- `textures/RM_Work/`: the 18 pictures for the mod, 512 x 512, under the names that the mod uses. Copy them over `Textures/RM_Work/`.
- `masters/`: the 1024 x 1024 paintings. `PROMPTS.md`: the text for each.

## What stays as it was

- Each tool stands upright on its canvas with the same top, the same bottom and the same middle of the grip as the flat picture that it
  replaces. The working side is the same. So size, grip point and angle in `RM_Geometry.cs` hold.
- `fx_puff` and `fx_spark` stay: a soft blob is right for dust, for the shadow and for the glow of a spark. `fx_band` and `fx_chip` are painted.
  `fx_chip` is near white, because the mod gives it the colour of the stone.

## What the mod must know

- The mod cuts `hammer`, `pick`, `axe`, `cleaver` and `hoe` in two at `RM_Geometry.Split`; the head must lie above the cut. The painted heads end
  above 0.72, 0.64, 0.60, 0.42 and 0.60 of the length. `Split` gives the hoe 0.70, which cuts through its blade (also through the flat one):
  the hoe needs 0.60.
- A master goes on the canvas so: scale to the height of the flat picture, put the middle of the grip on the old middle, press a head that ends
  a few rows below the cut up over the cut, then lift the middle tones until the head stands out from the ground at playing zoom.
- 512 and not the usual 256: Camera+ can go to 456 pixels for one cell (read in its source, not measured in a game), a pry bar is 0.86 cells long, and the size
  setting goes to 1.6.

Shapes that changed on purpose: the hoe has a broad blade (the flat one read as a hook), the pry bar a clear split claw (a first painting read as a
saw at playing zoom), the ladle a pouring lip.
