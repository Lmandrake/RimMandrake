# Where the Utinni can land: every biome and ground of the campaign planet

Measured 2026-12-31 on the campaign planet's save with `census_landing.py` (its first lines say how to run it): maps of
325 by 325 cells as they generate, the ship's real hull (3,275 deck cells, a ring of 92 by 86), every position and all four turns.
A share is the part of all positions and turns that the mod's judge accepts; two shares are two maps of the same kind.
"Rule before": a trunk refuses from 6 cells wide, all mountain rock refuses. "Rule now": a trunk refuses from 12 cells
wide, and rock up to 5 cells thick with no thick roof is crushed. The last column is one map of each kind, asked with
`--arrive`: where a ship that arrives is put. "A hollow" is ground opened in the rock with a ragged edge, on a map that has
no place. Of the open seas only The Chill stands in the table.

| biome | ground | maps | lands, rule before | lands, rule now | what stops it now | a ship that arrives |
|---|---|---|---|---|---|---|
| Abyss | flat | 2 | none / none | under 0.1% / under 0.1% | great trunk 100%, mountain rock 60% | untouched ground |
| Abyss | small hills | 2 | none / none | under 0.1% / under 0.1% | great trunk 100%, mountain rock 98% | untouched ground |
| Abyss | large hills | 2 | none / none | under 0.1% / none | great trunk 100%, mountain rock 98% | a hollow, 1 rocks |
| Abyss | mountainous | 2 | none / none | 0.3% / under 0.1% | great trunk 87%, mountain rock 86% | untouched ground |
| BlueDesert | flat | 2 | 6.9% / 0.9% | 36.4% / 16.5% | mountain rock 73%, unbreakable thing 4% | untouched ground |
| BlueDesert | small hills | 2 | under 0.1% / 1.3% | 4.7% / 13.0% | mountain rock 91%, unbreakable thing 5% | untouched ground |
| BlueDesert | large hills | 2 | 0.9% / none | 4.8% / none | mountain rock 97%, mountain roof 30%, unbreakable thing 5% | a hollow, 387 rocks |
| BlueDesert | mountainous | 2 | none / none | none / none | mountain rock 100%, unbreakable thing 10% | a hollow, 526 rocks |
| Cauldron | flat | 2 | 23.6% / 16.3% | 50.9% / 43.6% | mountain rock 53% | untouched ground |
| Cauldron | small hills | 2 | 0.2% / 0.2% | 0.7% / 2.9% | mountain rock 98% | untouched ground |
| Cauldron | large hills | 2 | 0.3% / 0.6% | 1.4% / 2.4% | mountain rock 98%, deep water 8% | untouched ground |
| Cauldron | mountainous | 2 | none / none | none / none | mountain rock 100% | a hollow, 3617 rocks |
| Contagion | mountainous | 2 | none / none | none / none | mountain rock 100%, deep water 3% | a hollow, 955 rocks |
| Contagion | impassable | 2 | none / none | none / none | mountain rock 100% | a hollow, 805 rocks |
| FeverWood | flat | 2 | none / none | 4.1% / 0.9% | great trunk 94%, mountain rock 51% | untouched ground |
| FeverWood | small hills | 2 | none / none | 1.2% / 1.1% | mountain rock 92%, great trunk 92% | untouched ground |
| FeverWood | mountainous | 2 | none / none | none / none | mountain rock 100%, great trunk 73% | a hollow, 263 rocks |
| FloodedCanyon | flat | 2 | 12.3% / 9.2% | 32.2% / 26.7% | mountain rock 71% | untouched ground |
| FloodedCanyon | small hills | 2 | 0.6% / under 0.1% | 4.1% / 0.8% | mountain rock 98%, mountain roof 13% | untouched ground |
| FloodedCanyon | large hills | 2 | under 0.1% / 0.2% | 3.5% / 3.0% | mountain rock 97%, mountain roof 37% | untouched ground |
| FloodedCanyon | mountainous | 2 | none / none | none / none | mountain rock 100%, mountain roof 6% | a hollow, 1286 rocks |
| GelatinousSlime | flat | 2 | 11.5% / 3.0% | 19.8% / 12.9% | mountain rock 84% | untouched ground |
| GelatinousSlime | small hills | 2 | 1.1% / 2.7% | 6.9% / 6.7% | mountain rock 93% | untouched ground |
| GelatinousSlime | large hills | 2 | under 0.1% / under 0.1% | 0.7% / 0.4% | mountain rock 99%, mountain roof 14% | untouched ground |
| Greentide | flat | 2 | none / none | 16.2% / 22.7% | mountain rock 54%, great trunk 45% | untouched ground |
| Greentide | small hills | 2 | none / none | 2.9% / 11.6% | mountain rock 89%, great trunk 32%, mountain roof 16% | untouched ground |
| Greentide | large hills | 2 | none / none | 0.6% / none | mountain rock 100%, great trunk 39%, mountain roof 10% | a hollow, 477 rocks |
| LeaningScrub | flat | 2 | 38.2% / 11.1% | 51.7% / 26.8% | mountain rock 61%, mountain roof 18%, great trunk 1% | untouched ground |
| LeaningScrub | small hills | 2 | 1.2% / 2.8% | 6.5% / 14.0% | mountain rock 90%, great trunk 2% | untouched ground |
| LeaningScrub | large hills | 2 | under 0.1% / under 0.1% | 0.4% / 0.7% | mountain rock 99%, deep water 5% | untouched ground |
| LeaningScrub | mountainous | 2 | none / none | under 0.1% / none | mountain rock 100% | a hollow, 2856 rocks |
| LongShade | flat | 2 | 19.0% / 12.6% | 40.1% / 23.6% | mountain rock 68% | untouched ground |
| LongShade | small hills | 2 | 18.2% / 2.2% | 23.7% / 10.3% | mountain rock 83%, mountain roof 2% | untouched ground |
| LongShade | large hills | 2 | under 0.1% / under 0.1% | 0.5% / 2.2% | mountain rock 99% | untouched ground |
| LongShade | mountainous | 2 | none / none | none / none | mountain rock 100%, mountain roof 3% | a hollow, 495 rocks |
| Miasma | flat | 2 | 33.0% / 19.1% | 35.5% / 32.0% | mountain rock 66% | untouched ground |
| Miasma | small hills | 2 | none / none | 30.1% / 4.9% | mountain rock 81%, deep water 16% | untouched ground |
| Miasma | large hills | 2 | none / none | under 0.1% / 0.1% | mountain rock 100%, mountain roof 18% | untouched ground |
| Pyrelands | flat | 2 | 16.8% / 7.7% | 25.2% / 22.0% | mountain rock 76% | untouched ground |
| Pyrelands | small hills | 2 | under 0.1% / 1.1% | 0.6% / 10.7% | mountain rock 94% | untouched ground |
| Pyrelands | large hills | 2 | none / none | 0.5% / none | mountain rock 100% | a hollow, 406 rocks |
| RustCathedral | flat | 2 | under 0.1% / 10.8% | 0.4% / 26.4% | mountain rock 87% | untouched ground |
| SleepingIce | flat | 2 | 15.8% / 26.9% | 27.4% / 37.1% | mountain rock 68% | untouched ground |
| SleepingIce | small hills | 2 | 4.4% / 1.5% | 7.4% / 3.8% | mountain rock 94%, unbreakable thing 11% | untouched ground |
| SleepingIce | large hills | 2 | none / none | none / 0.3% | mountain rock 100%, unbreakable thing 2% | untouched ground |
| SleepingIce | mountainous | 2 | none / none | under 0.1% / none | mountain rock 100%, unbreakable thing 5%, deep water 1% | a hollow, 606 rocks |
| Stillsand | flat | 2 | 66.1% / 67.5% | 71.2% / 79.0% | mountain rock 25%, mountain roof 13% | untouched ground |
| Stillsand | small hills | 2 | 58.7% / 51.4% | 73.2% / 66.3% | mountain rock 30%, mountain roof 15% | untouched ground |
| Stillsand | large hills | 2 | 57.1% / 59.4% | 68.7% / 68.4% | mountain rock 31%, mountain roof 16% | untouched ground |
| Stillsand | mountainous | 2 | 60.8% / 69.0% | 73.1% / 71.7% | mountain rock 28%, mountain roof 14% | untouched ground |
| TheChill | flat | 2 | none / none | none / none | deep water 100% | a hollow, 0 rocks |
| TheForge | mountainous | 2 | none / none | none / none | lava 100%, mountain rock 100%, mountain roof 31% | a hollow, 3286 rocks |
| TheRot | flat | 2 | none / none | 36.0% / 22.4% | mountain rock 71% | untouched ground |
| TheRot | small hills | 2 | none / none | 13.4% / 8.5% | mountain rock 89% | untouched ground |
| TheRot | large hills | 2 | none / none | under 0.1% / 0.5% | mountain rock 100% | untouched ground |
| TheRot | mountainous | 2 | none / none | none / none | mountain rock 100%, unbreakable thing 3% | a hollow, 411 rocks |
| TheSump | flat | 2 | 15.4% / 34.4% | 26.9% / 43.5% | mountain rock 63%, deep water 1% | untouched ground |
| TheSump | small hills | 2 | under 0.1% / 4.1% | 2.5% / 7.0% | mountain rock 94%, deep water 4% | untouched ground |
| TheSump | large hills | 1 | none | none | mountain rock 100%, deep water 3% | not asked |
| Warscar | flat | 2 | 33.0% / 39.6% | 50.5% / 46.1% | mountain rock 50%, someone inside 5% | untouched ground |
| Warscar | small hills | 2 | 10.1% / 10.5% | 12.8% / 13.8% | mountain rock 86%, mountain roof 46%, someone inside 4% | untouched ground |
| Warscar | large hills | 2 | 0.6% / 0.6% | 0.7% / 0.7% | mountain rock 99%, mountain roof 38%, someone inside 5% | untouched ground |
| Wastes | flat | 2 | 10.3% / 10.3% | 21.4% / 21.4% | mountain rock 79%, mountain roof 31% | untouched ground |
| Wastes | small hills | 2 | 1.1% / 1.1% | 4.5% / 4.5% | mountain rock 96% | untouched ground |
| Wastes | large hills | 2 | none / none | 0.1% / 0.1% | mountain rock 100% | untouched ground |
| Wastes | mountainous | 2 | 4.6% / 4.6% | 5.0% / 5.0% | mountain rock 95%, mountain roof 84% | untouched ground |
| Webwork | flat | 2 | 28.6% / none | 39.7% / 66.8% | mountain rock 47% | untouched ground |
| Webwork | small hills | 2 | none / none | 16.5% / 3.3% | mountain rock 90% | untouched ground |
| Webwork | large hills | 2 | none / none | 0.2% / 0.8% | mountain rock 99% | untouched ground |
| Webwork | mountainous | 2 | none / none | none / 0.1% | mountain rock 100% | untouched ground |
| WeepingStones | flat | 2 | 4.7% / 4.1% | 13.3% / 17.1% | mountain rock 85% | untouched ground |
| WeepingStones | small hills | 2 | 0.2% / 5.4% | 1.5% / 6.9% | mountain rock 96% | untouched ground |
| WeepingStones | large hills | 2 | none / none | 0.2% / none | mountain rock 100%, mountain roof 5% | a hollow, 598 rocks |
| WeepingStones | mountainous | 2 | none / under 0.1% | none / under 0.1% | mountain rock 100%, mountain roof 15% | untouched ground |
| RUT_Umbra | flat | 2 | 18.0% / 30.2% | 32.9% / 38.5% | mountain rock 60%, unbreakable thing 10% | untouched ground |
| RUT_Umbra | small hills | 2 | 2.8% / 2.4% | 4.6% / 4.7% | mountain rock 95%, unbreakable thing 7% | untouched ground |
| RUT_Umbra | large hills | 2 | none / none | none / under 0.1% | mountain rock 100%, mountain roof 35%, unbreakable thing 9% | untouched ground |
| RUT_Umbra | mountainous | 2 | none / none | none / none | mountain rock 100%, unbreakable thing 6% | a hollow, 323 rocks |

155 maps: 74 had no place under the rule before, 34 have none now, all but the open water of The Chill for mountain rock, mountain
roof, great trunks or lava. Of the 77 maps that were asked for an arrival, 77 gave a place that the judge accepts: 59 on
ground as it grew, 18 in a hollow.

The four sea floors (Twilight Sea, Grey Sea, The Scald, The Chill; one map each of 325 by 325 cells on a test planet, `--layer
RM_SeabedLayer`) have nothing on them that stops the ship: every position and turn inside the map's edge lands.

The lone island of tile 8890 (Cauldron, large hills) was measured again after its cleared landing square was taken out: about 3,000
positions on each turn let the ship down.
