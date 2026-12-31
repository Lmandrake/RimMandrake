# The clothes: how a garment of the game gets repainted

The job: repaint every worn garment and headgear of the base game and the five expansions in the manner of the painted
bodies and heads, and offer to take the thick black line off the garments of other mods by a program inside the game.

| step | command | result |
|---|---|---|
| list | `census.py` | `garments.json`: every worn look, its bodies, facings and masks, read from the Defs and pictures |
| words | `looks.py` | what each look is, in words for the painter; its colours, light and folds |
| order | `orders.py file <look>... --v v2` | one sheet per look goes to the art queue; `orders.py state` reads the queue |
| fit | `fit.py <look>... --v v2` | the sheet cut, fitted to each body, with its colour mask |
| look | `dress.py out.png man/Male:shirt=150,120,90` | painted people that wear the fitted clothes, without a game |
| into the mod | `fit.py --install` | the fitted pictures and masks go to `PaintedClothes/Textures/RM_PaintedClothes` |
| in the game | `live_looks.py` | each look on five people of five bodies in a running game, near and at play zoom |
| our own garments | `own_looks.py`, `own_cuts.py`; `orders.py file own`, `fit.py own`, `fit.py --install-own` | garments that no picture of the game stands behind (the mod RimStarWars: Garments): words, outlines, ground pictures |
| the Rakatan | `rakatan.py file`, `fit`, `worn`, `install` | headgear, dress and hair for the one head that is a cone: plans to its measure, sheets, fitted pictures (`../../../RimStarWars/Garments/DESIGN_RAKATAN.md`) |
| pictures that sit badly | `refit.py <out>`, `refit.py --install` | worn pictures of the Armoury and one body picture set right by program from the painting that is there; a second run finds nothing to do |
| hats on heads | `hats.py`, installed by `refit.py --install hats` | every open hat of the Armoury in the sets of pictures for the kinds of heads: strap under the chin, no strap, high brow |
| hair under hats | `hair_under_hats.py`, `selftest_hair_under_hats.py` | runs the game's own program (`PaintedClothes/Source/RM_HairPress.cs`) on every hairstyle and every hat: a sheet to look at, and the test |
| nothing missing | `selftest_every_garment_picture.py` | asks for the picture of each garment, body and side of all our mods as the game does; red when one would be a red cross |
| other mods | `unline.py` | the Python twin of the program in the mod that takes the black line off |

What the first set taught:

- Paint the garment for the Male body and fit the other four by program. A garment of stiff plates, a slanting hem or a
  drape over one shoulder does not stretch well to the Fat and Hulk bodies: order that body on its own with
  `orders.py file <look>@Fat`. `fit.py` then takes the body's own sheet.
- A garment that the game draws as a scrap (the flak vest was a bib on two straps) gets an outline of our own: `own_cut` in
  `looks.py`, the shape in `orders.py vest`.
- `people/bodies_faces` holds the torsos of the woman, the thin and the Hulk of the mod Faces. When that mod changes them, copy the new ones
  here and run `fit.py all`: it writes the second set, `OnPaintedBodies`.
- A strip of skin a few pixels wide at the outside of a body reads as a tear. `fit.py rim` runs the cloth on over it.
- `looks.py` holds the version of each sheet that is in use (`VERSION`).
- Empty cuffs in the picture read as cut-off arms, and a coat with no sleeves reads as a sack. The order asks for sleeves
  that are only hinted at the shoulder (`v2`).
- Fringes come back as small hands. The order says "never like fingers".
- Never write "neutral", "pure" or "only greyscale" in an order: the art queue then strips every colour.
- The game takes a missing mask of one facing from another facing. Write masks for all facings of a garment or for none.
- A garment with parts above or beside the body (a collar, an aerial, a chimney, a shield) goes from body to body by the measure of the body
  (`own_cuts.between`), never by the width of its own row: the thin row of an aerial would be drawn as wide as the shoulders.
  A belt with holsters and a shield keep their size (`stiff`).
- In the side view the head covers the upper third of the trunk. A shoulder piece in the side plan is large and its middle lies at about a third of the
  height, or a player sees only a band round the neck.
- A Hulk has a high neck. A garment with pieces on the shoulders gets its row in `own_cuts.SHOULDERS`, or the pieces stand beside his head.
- The painted Hulk (`OnPaintedBodies/*_Hulk_*`) wears the clothes of the average man by the measure of his own body (`fit.py hulk`), not those of the game's Hulk: those stand
  up beside his neck, and a shift of them by `DOWN` makes cones of hoods and armour.
- What the chin of other men hides shows on the painted Hulk: the far rim of a collar stands behind his neck (`show_neck`; `throat` in `looks.py` for a collar whose inside is
  neither empty nor dark), and a low neckline goes up to his neck in the side view (`raise_neckline`). A hood (`hood` in `looks.py`) stays with the head.
- A collar does not become wider with the shoulders (`hulk`, `NECK`), or it stands round his neck like a hoop. After the fit by the measure of the body small strips of his
  skin stay bare: `to_the_hem`, `cover_shoulders`, `cover_sides`, `reach_front` and `close_nape` close them;
  `straps`, `band`, `longer`, `ring`, `lining`, `back_collar` and `vest` in `looks.py` name the garments that need one step more. `selftest_clothes_regressions.py` measures all of it.
- The check of the art queue refuses a worn sheet that is 3 % wider than its guide. That rule is for buildings: `orders.py state` brings the
  picture all the same, and it is used.
- The game never draws trousers, so there is no picture of trousers to repaint.
- A helmet that shuts the whole head in is a `shell` in `own_looks.py`: its size and its collar, one picture for every head, because the mod hides the head under it.
- An open armhole in a side view is a black hole into an empty man, because no arm is ever drawn. `refit.py armholes` closes the cloth over it. The armholes of a vest worn over a shirt stay open.
- Start a hat at the chin. A strap that ends under the chin of a man (y 358 of 512) crosses the mouth of a head that is moved, lifted or has a snout, so such a head gets the
  helmet without its strap. Never lift a strapped hat: the shell goes up and the strap with it, over the mouth.
- A cloak hangs from the shoulders: its outline is the hanging hull of the body (`refit.hanging`), not the body's own waist, or it reads as two rags at the sides. It closes at the throat. From the side its front goes out over the chest in a bow and comes in again to the hem (`refit.rounded`); a straight upright edge reads as a picture cut off.
- Judge a garment on people of every body, from three sides, in the game: a cloak without a fat picture is a red cross, and only a fat person shows it.
  `src/RimStarWars/Armoury/selftest_worn_pictures.py` measures what was found so.
