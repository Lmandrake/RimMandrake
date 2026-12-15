# FlowWorks railings after the fix for stations 59 and 61 (live sitting of 2026-12-15)

The fix: `8d099fc2a2` (railing pieces placed by `RM_RailingLayerMath.Piece`), plus the fresh reader's repair `360a6b50e0`
(each look's own band foot, for Futuristic). The DLL is the one of `6dacbccbf7`.

The captures are from ArchSmall on FlowWorks' small list (`flowworks_list`, 22 mods). The save
`FLOWWORKS_OWNER_REVIEW_VISIT13_SMALL_20261125_0957` was loaded and stayed paused at tick 9360. The shots are 96 px a cell
(`play_zoom.shoot`). In the save, the jetties are in the Scrapper look only. Sheets 01 and 04 put the two jetties at
(180,152) and (212,148) in each look through the mod's own Choose-style path (`RM_SuspensionProofs.ProofBridgeLook`),
then set them back to Scrapper. The save file was not written.

| file | what it shows |
|---|---|
| `01_station59_jetty_tips_four_looks.png` | An east-west jetty tip (left) and a north-south jetty tip (right) in each of the four looks. The end rail spans only between the side rails, and the side rails stop at the end rail. No bar runs past a corner. |
| `02_station61_ew_steel_bridges_four_looks.png` | The east-west steel bridges. Top row: Scrapper and Industrial. Middle row: Modern and Futuristic. Bottom row: Scrapper and heavy Scrapper. On each bridge, the south railing stands upright on the deck's south strip and its posts rise north. |
| `03_station61_scrapper_south_rail_close.png` | The Scrapper bridge, closer: the north rail is on the north edge, and the south rail stands just inside the south edge with the deck's lip in front of it. |
| `04_north_south_jetty_tips.png` | The four north-south jetty tips (two run north, two run south), each with an upright end rail between the side rails. |
| `05_north_south_bridges_and_jetties.png` | Every north-south span in the save. The bridges keep their side rails as before. |
| `06_offline_jetty_tip_old_left_new_right.png` | The offline render of the geometry, with the real railing picture. Left: the old draw (his "extending off at the corners"). Right: the new draw. |

Looked at by: the fixing run only. A fresh judge's look (`judge_beside.py look FlowWorks live_game`) refused because
FlowWorks is switched off by pipe.
