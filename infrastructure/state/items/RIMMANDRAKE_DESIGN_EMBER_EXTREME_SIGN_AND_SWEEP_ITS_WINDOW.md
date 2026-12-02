# RIMMANDRAKE_DESIGN_EMBER_EXTREME_SIGN_AND_SWEEP_ITS_WINDOW

## What the card said

<!-- answered 2026-12-02T05:33:55Z; recorded by `file` (OWNER); written by rimflow, never by hand -->

**Question:** The Ignition engine proof ran offline in a simulator, with no game. It compared two fire rules and three smoke rules. FIRE: 'vanilla fire' is vanilla's rule with wind weighting where it spreads; it crept at 0.04 cells a second in every wind. 'Moving edge' sends heat along the burning front: 0.19 cells a second in calm, 1.1 in strong wind, 6 in very hard wind, and the front swings when the wind turns. SMOKE: 'plumes' are drifting puffs outdoors with three height layers in a roofed room; harmful smoke reaches 15 cells downwind, and outdoor smoke can cross a wall. 'Coarse air' keeps smoke in blocks of 5 by 5 cells; harm reaches 1 cell. 'Fine field' keeps smoke for each cell and goes round walls, at one height only. (Hard to read? Type STE, Binding or Both for a rewrite.) Which engine does Ignition build on?
**Picked:** Moving edge + plumes (Recommended)
**Its description:** Why: the only tested pair where fire runs with the wind and smoke is a hazard you route around. Buys a readable front, a 15-cell harmful plume and barns that fill from the roof down. Costs the most of the five (estimate 0.04 to 0.37 ms a tick at twenty fires). Recommended: it makes both fire and smoke matter.
**Other options:** Moving edge + coarse air · Vanilla fire + plumes · Moving edge + fine field

**Question:** Long embers are sparks that the wind carries far ahead of the fire, over a firebreak. The proof tested a defence against the moving edge fire: a wet strip, a back-burn (a fire you light just upwind of the strip, so the main fire meets burned ground) and six water crews. With long embers OFF, at least one defence held in all 101 wind and dryness cases where the fire runs. With long embers ON, a defence held in none of those 101. A wet strip alone, with no back-burn, failed in 92 of the 101. What do long embers do in the first version of Ignition?
**Picked:** Only in a visible extreme
**Its description:** Why: keep the terror, but only when the player can see it coming, such as very dry ground with very hard wind and a clear sign. Buys rare nights when no line holds and you must flee. Costs a design of the sign and its conditions, and one more offline sweep.
**Other options:** No long embers yet (Recommended) · Short embers a wide break stops · Long embers always
