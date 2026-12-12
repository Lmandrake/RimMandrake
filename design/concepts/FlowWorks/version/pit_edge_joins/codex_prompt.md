# Graphics review: the joins of a top-down stepped pit (FlowWorks, RimWorld mod)

You are reviewing the look of a top-down 2D game (RimWorld) where the ground can be dug into pits and steps. Six screenshots
are attached; they come from one test pit. Please give a graphics review: say what a correct top-down picture of these steps
and corners looks like, and give a RULE for each kind of join that holds for EVERY corner kind, on all four sides, at any
pair of heights.

## The drawing convention (what the game draws today, and keeps)

- Camera from above, north is up. The world is a grid of square cells. Every cell has a floor depth below the ground, in
  notches of 0.5 m (0 = undug ground). Floors are drawn IN PLACE (relative terrain): a floor is not shifted by its depth;
  it is only darkened with depth.
- Between two 4-neighbour cells of different depth stands a vertical wall. The DEEPER cell draws it, inside its own square:
  - the deeper cell's NORTH neighbour is higher: the wall faces south, toward the camera, and is drawn as a band hanging
    down from the cell's north edge, height `T` (cells);
  - the WEST or EAST neighbour is higher: the wall is drawn as a narrow strip (a "bevel") inside the deeper cell along that
    edge, width `L` (west) or `R` (east);
  - the SOUTH neighbour is higher: that wall faces north, away from the camera. It is NOT drawn; only a thin black line
    marks the edge.
  - where a north band meets a side strip in the same cell, the band's lower corner is mitred at 45 degrees into the strip
    (vanilla's bevel corners).
- Wall size is a function of the DROP only (a locked rule of the mod: "Equal drops show equal walls, inside a pit or
  outside it"): band height `T = Hd(drop)`, strip width `W = Wd(drop)`, with drop in notches and
  `Hd(x) = 0.72 (1 - e^(-0.21 x))`, `Wd(x) = 0.34 (1 - e^(-0.21 x))` (cells). So a 2 m drop (4 notches) shows a 0.41 band and
  a 0.19 strip; 4 m (8 notches): 0.59 and 0.28; 5 m (10 notches): 0.63 and 0.30.
- A convex corner of a HIGHER block inside a deeper area, seen from the cell diagonally south-east or south-west of it (the
  corner the camera sees): the deeper cell draws a "corner piece": the block's side strip continued down beside the block's
  south band, its foot mitred at 45 degrees.
- OUTLINE: one thin black line along every edge between two different depths, drawn inside the deeper cell (a locked rule:
  "A pit's edge is one thin black line of even width"). Where no line of a cell reaches a corner (only the diagonal neighbour
  is higher), the cell draws a small black square in that corner to close the line.
- HIGHLIGHT: a pale band (the "lip"), about 0.07 cells wide, drawn inside the HIGHER floor along each edge where the
  neighbour is deeper: it tells the player which side is high.

The draw code that makes these decisions is attached (`RM_PitReliefMath.PlanStep`, `RM_PitLookMath.NormalizeNestedWalls`,
and the draw calls `OutlineStep`, `LipBands`, `CornerLines` from the walls layer). Read it: the faults may be in it.

## The heights of each picture (read from the map builder, `walk_map.py big_half()`; 1 notch = 0.5 m)

The test pit (one half shown): base floor 4 m below the ground; a long run of steps along the north edge (0.5 m to 4 m);
floors of 1, 2, 3 and 6 m side by side; an island with a 1 m top in a 6 m moat; a 2 x 2 pillar of undug ground; an inner pit
8 m deep; a peninsula of ground from the west rim; a 1 m ridge one cell wide between two 6 m parts; an L-shaped 2 m shelf
against the west rim; a diagonal edge between 2 m and 6 m; a notch one cell wide cut three cells into the south rim.

1. `1_st1_plateau_corners.png`: the ISLAND. A 3 x 3 plateau whose floor is 1 m below ground (2 notches), a colonist on it,
   in a moat whose floor is 6 m below ground (12 notches) on all four sides (drop 5 m). The user: "The plateau as you can see
   has strange corners and imagery."
2. `2_st1_cliffs_reach_pit_top_not_own_height.png`: the L-SHAPED SHELF. The shelf floor is 2 m deep (4 notches); it is an
   L: a column 3 cells wide and 7 tall against the pit's WEST rim (ground, 0 m, the bright soil on the left), and a bar 3
   cells tall along the bottom of it, 7 cells wide. Everything else in the picture inside the black rim is the 4 m base floor
   (8 notches): the inside of the L, two rows south of the shelf down to the south rim (ground, bottom), one row north of
   the shelf. At the top of the picture the bright soil is a peninsula of undug ground (0 m). At the top right edge, a 6 m
   floor begins. The user: "Here you can see the cliffs should hit the side walls of the pit at the height they represent,
   NOT the top of the whole pit (farther down)."
3. `3_st1_south_edge_black_lines_do_not_meet.png`: the NOTCH. The dark area at the top is the 4 m base floor; the dark
   channel going down is the notch, one cell wide, 4 m deep, cut into the south rim; the bright soil on both sides is
   undug ground (0 m). The user: "At the southern edge of the pit, the black highlights don't come together smoothly."
4. `4_st1_north_edge_goes_full_height_south_correct.png`: the L-shelf's west column again (2 m), the west rim (0 m) on the
   left, the 4 m inside of the L on the right, the 4 m row north of the shelf at the top, and the shelf's 2 m bar below on
   the right. The bottom edge of the picture is the shelf's south edge with the 4 m floor below it. The user: "Look at the
   north vs. south side. The south goes up only correctly to the right height, while the north edge goes all the way up."
5. `5_st1_corner_overextends.png`: the PILLAR of undug ground (0 m, bright) standing in the 4 m floor (drop 4 m): its
   south-east corner. The outlined region at the lower left is another raised floor whose depth I could not read with
   certainty from the picture (it lies south-west of the pillar; nearby floors are 4 m and a 1 m ridge). The user: "Many,
   many strange corners, black outlines sometimes come together and sometimes overextend."
6. `6_st1_highlight_joins_notch_and_overlap.png`: the RIDGE: one cell wide, floor 1 m (2 notches), between two 6 m
   floors (12 notches) west and east; its north end meets the 4 m floor (8 notches), and so does its south end. The user:
   "Even the white highlights that show the "high" side often don't come together smoothly. They are sometimes overlapping
   each other and add whiteness. Sometimes they don't come together all the way leaving an empty notch."

The user's whole remark: "SO MANY joining problems to work out."

## What I ask

1. For each picture, what is wrong, by what you see (name the place in the picture).
2. What a correct top-down picture of a stepped pit looks like under this convention: for each join, how the band, the
   strips, the corner piece, the black outline and the pale highlight should meet.
3. A rule for each join that holds for every kind, stated so a programmer can implement it and a test can check it:
   convex corner and concave (inside) corner of a higher area; a T where a step meets a wall; a step beside the pit rim (a
   riser meeting the pit's side wall); a plateau one cell wide; two steps of unequal height meeting; each on all four
   sides. For each join, three rules: the FACE (band/strip/corner piece: where it starts and stops, which height it shows),
   the OUTLINE (ends meet with no gap and no spur, one width), the HIGHLIGHT (meet with no overlap and no notch).
4. The corner piece: should a higher block's convex corner (seen from the south-east or south-west cell) be drawn as a
   VERTICAL corner edge (a north-south line hanging from the corner, the side strip continuing beside the block's south band,
   as vanilla draws a wall's side bevel) or as a DIAGONAL corner edge (the band and the strip meeting along a line from the
   corner to the band's far foot)? Which reads better as height, and what must its width and height equal so it meets the
   strip above it and the band beside it?
5. A riser (a wall between two dug floors, e.g. 2 m above 4 m) meeting the pit's outer side wall (ground to 4 m): where
   must the riser's top end touch the side strip, and where its foot? Where must the side strip narrow or widen, and how,
   along the north edge of a higher shelf versus along its south edge?
6. Anything in the attached code that decides one size two ways.

Keep every rule inside the two locked rules: wall size by the drop only; one thin black line of even width.
