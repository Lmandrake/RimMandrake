# FlowWorks bridge and jetty grid, 2026-12-15: the six worst cells before and after

His words (S20261215T174619Z-9946, 9:46 AM PST, 2026-12-15): "Did you check the railings on all other bridges? I suspect
there will be trivial faults you can find yourself with screenshots like this. All the bridges, all looks, and the jetties
too. Just set up a reusable savegame that shows all of that easily In a grid so we can reuse It forever after to check
things."

The grid, its save `FLOWWORKS_BRIDGE_GRID` and the command that retakes every cell are in
`old-designs:design/concepts/FlowWorks/version/bridge_grid.md`. Each picture here holds one cell at half scale. BEFORE is the grid's first
build, on a fresh debug map, with the FlowWorks DLL from before the deck-shadow fix. AFTER is the standing save, with the
DLL that carries the fix. Both were taken on Steve1.

| picture | cell | fault | state |
|---|---|---|---|
| `01_r03_steel__c1_Scrapper_before_after.png` | steel bridge, Scrapper | the colonist's ground shadow hangs as a dark column on the water south of the deck | fixed: `RM_Patch_DeckHidesGroundShadow` (no ground shadow for a pawn on a deck); check `RailingLayer_runtime_wiring` |
| `02_r03_steel__c4_Futuristic_before_after.png` | steel bridge, Futuristic | the same shadow column | fixed, as above |
| `03_r10_draw_timber_up__c2_Industrial_before_after.png` | timber drawbridge raised, Industrial | a map boulder stood in the cell | fixed in the grid's build: one clear over the whole grid first |
| `04_r14_corner_heavy__c2_Industrial_before_after.png` | heavy corner, Industrial | the cell's ground was refused ("still excavated"), so parts were missing | fixed in the grid's build, as above |
| `05_r07_jetty_steel__c2_Industrial_before_after.png` | steel jetty, Industrial | the east and west railings of every north-south deck or jetty are the railing picture turned 90 degrees | open: needs side (end-on) railing art, queued in the artpipe (`RM_SuspensionRailing_Side_<Look>_v1`, four looks); code to draw it is owed when the art lands |
| `06_r02_timber__c1_Scrapper_before_after.png` | timber bridge, Scrapper | looked at, no fault decided: on a north-south deck the timber rail's shadow falls east, on an east-west deck south | the rail is geometry with its own sun shadow (`RM_DeckArt.PrintTimberRail`), not a turned picture, so it needs no art; whether the shadow side reads wrong is a look for a judge |

The dark square patches on ground and water in the BEFORE pictures are features of the first map: the fresh map of the
standing save has none. Their cause was not measured.
