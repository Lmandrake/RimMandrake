# young animal art keeping the adult's form

- **Name:** young animal art keeping the adult's form
- **Kind:** tool
- **Gets:** young animals (and the colour variants that no colour map could make) that read as their own look while keeping the anatomy of the adult's kept pictures across every view
- **Added:** 2026-12-08
- **From ticket:** EXTRA_LOOKS_WIRE_AS_THEY_TRICKLE_IN
- **Code:** partial: the colour-only method exists (src/RimMandrake/Utils/art/xart_recolour.py, measured 2026-12-08 by running it); no method changes a body's proportions
- **Last offered:** never
- **His answer:** none yet

## What is known

The owner, 2026-10-08 (typed, quoted in `design/RimMandrake/extra_art_commission/README.md`): gender art, *"I'm happy
with every herd animal"*; *"After that we should commission this answer for each biome once it's done. Same for
juveniles."* By question card the same day (18:44): *to break up a herd of identical-looking animals, a COLOUR VARIANT
comes first (not a female look).*

The commission (`design/RimMandrake/extra_art_commission/commission.csv`, 2026-11-03) owed 70 young looks and 131 colour
variants. The rule for a young look: canon says the young look different (mott, uvak, woolamander, clodhopper,
neebray), or a pack / easily-tamed animal of body size 0.4 or more, young for 15 days or more.

## What happened (item EXTRA_LOOKS_WIRE_AS_THEY_TRICKLE_IN, its notes)

- Three drawn rounds (2026-11-27 to 2026-12-02) were refused by the art judge at about 85, 80 and 70 percent. Most
  refusals named the anatomy or the coat changing between the east, south and north views, or the young not reading as
  the same species. The Conductor's note of 2026-11-27: no fourth drawn round by the same method.
- Colour variants: a program method (`xart_recolour.py`) paints the adult's own kept east, south and north with one
  colouring, so the anatomy is the adult's by construction. It takes the colouring from the drawn variant east (a colour
  map where the two line up; a palette by lightness rank where they do not), or makes a darker or paler morph when the
  drawn variant differs from the adult by pattern only. With the judge rule that a fault the kept adult also shows is
  polish (the Conductor's decision of 2026-12-05), 25 of 38 passed on 2026-12-08, after 34 of 56 on 2026-12-05.
- Not made: 13 colour variants whose defining colour feature a whole-body colour change loses (a glow, verdigris and
  brass, bone-white, soot-black, a translucent skin) or whose outline the recolour breaks; and every young look.
  `design/RimMandrake/extra_art_commission/deferred.json` lists each with its reason. Until a method exists, the young
  stages draw the adult's kept art at their own smaller drawSize (vanilla), and those herds keep the base look.

## The idea

A method that keeps the adult's kept pictures as the base and changes only what the look needs:

- **Young:** a proportion change made from the adult's own views (a larger head, shorter legs, small or budding horns),
  applied the same way to every view, so the views cannot drift apart. A part map of the adult (head, legs, horns) per
  view would let a program scale each part. Without a part map, a drawn east can be the target and the south and north
  are warped to match it.
- **Colour features:** a variant colouring that keeps a named feature (a glow, a metal sheen, a pale stripe) by
  recolouring each region of the adult separately, from a region map, instead of one whole-body colour map.
- **Clodhopper young** (canon: smaller, more uniformly brown-olive, no vivid red head) needs only the region-wise
  colour change. `deferred.json`'s `recolour` route can already make a young look by program once the colouring is
  right.

## Offers
