# Art made for the Faces mod (living faces)

`gungan_bills/`: talking frames of the painted Gungan heads, 512 px, neutral grey, on the canvas of the shipped heads
`RimMandrakeSW/OR/Things/Pawn/Humanlike/Heads/Gungan/{Male,Female}_Normal_{south,east}`, so a frame replaces the head
picture with no move or scale. `_east_half` = bill half open, `_east_open` and `_south_open` = wide open. A north view needs no
frame. Each frame passed a picture judge on 2026-12-25. Rebuild: `python3 src/RimMandrake/Utils/art/species_parts.py bills
--round 2 --out design/RimMandrake/faces_art/gungan_bills`.

New own heads that have no face record yet: every `HeadTypeDef` in
`src/RimStarWars/StarWarsRaces/Defs/HeadTypeDefs/RSW_OwnHeads.xml`. Each has one painted pair of eyes; its race carries no gene
that draws a second pair.

The Hutt keeps its gene eyes: without the Faces mod they are drawn on the painted eyes (`RSW_PaintedEyes` on the two Hutt head
defs gives their place). The Faces record `RM_Face_Hutt` may still hide them.

Painted human heads, hair, beards and makeup: `design/RimMandrake/human_heads_first_set/`: `parts/` (Dec 23, on his sheet) and
`parts_more/` (Dec 25, 40 more parts, each passed by a judge). Not installed: his pick on the first sheet decides the style.

The races Yoda's kind, Iridonian, Kaleesh and the others with painted ears, horns or head-tails now carry `Hair_BaldOnly` where the
game's hair hid the painting. A Kaleesh always wears one of three bone masks (`RimMandrakeSW/Parts/Masks/Kaleesh_*`); its eyes show
through the holes, so a blink on the head below stays visible.
