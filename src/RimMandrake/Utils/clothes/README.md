# The clothes: how a garment of the game gets repainted

The job: repaint every worn garment and headgear of the base game and the five expansions in the manner of the painted
bodies and heads, and take the thick black line off all other garments by a program inside the game.

| step | command | result |
|---|---|---|
| list | `census.py` | `garments.json`: every worn look, its bodies, facings and masks, read from the Defs and pictures |
| words | `looks.py` | what each look is, in words for the painter; its colours, light and folds |
| order | `orders.py file <look>... --v v2` | one sheet per look goes to the art queue; `orders.py state` reads the queue |
| fit | `fit.py <look>... --v v2` | the sheet cut, fitted to each body, with its colour mask |
| look | `dress.py out.png man/Male:shirt=150,120,90` | painted people that wear the fitted clothes, without a game |
| other mods | `unline.py` | the Python twin of the program in the mod that takes the black line off |

What the first set taught:

- Paint the garment for the Male body and fit the other four by program. The one exception is a garment of separate stiff
  plates seen from the side (the flak vest) on the Fat and Hulk bodies: paint these two.
- Empty cuffs in the picture read as cut-off arms, and a coat with no sleeves reads as a sack. The order asks for sleeves
  that are only hinted at the shoulder (`v2`).
- Fringes come back as small hands. The order says "never like fingers".
- Never write "neutral", "pure" or "only greyscale" in an order: the art queue then strips every colour.
- The game takes a missing mask of one facing from another facing. Write masks for all facings of a garment or for none.
- The game never draws trousers, so there is no picture of trousers to repaint.
