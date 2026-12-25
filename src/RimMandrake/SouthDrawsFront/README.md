# RimMandrake South Draws Front

Where two things overlap, the more southern one is drawn in front. The rule and its measurements are in
`Source/SouthDrawsFrontKernel.cs`. The tests are `selftest_south_draws_front.py` and
`selftest_south_draws_front_scenarios.py`.

## Heights that are free for another mod's own picture

A height is the y of a mesh. BuildingOnTop is y 6.2195. The Item layer is y 6.5854.

| height above BuildingOnTop | what is there |
|---|---|
| 0 to 0.30 | this mod: every plant and building, by its row. Never put a mesh here |
| 0.30 to 0.337 | vanilla's small parts of a building (its body + 0.0366), in the 12 rows at the south edge of the map only |
| 0.32 to 0.36 | free: over all plants and buildings, under items and pawns. Greentide's canopy, bark and steam are here |

A mesh below BuildingOnTop is hidden by every plant and building over it. Keep two meshes of your own at least 0.001 apart. Two
flat pictures at one height, or closer than 0.000009, show horizontal stripes where they overlap.

## The order inside one row

Two plants in one row have no "south". Each one gets a fixed height from its column, so the order stays the same after a reload
and across the borders of map sections. The columns repeat after 24 cells on maps of 200 to 300 cells, 23 on 325 and 12 on 1000.
On a map of 1000 cells, two plants wider than 12 cells in one row can still show stripes.
