# Ignition 0.1.0 early look: grid key

Save `EarlyLook_Ignition_0.1.0` on ArchSmall (`D:\ClaudeWork\rimmandrake\instances\b\Saves\EarlyLook_Ignition_0.1.0.rws`),
kept by the dense scenario `dn_turn_north` of live pass 1 at game tick 3100 after staging (2026-12-03, build `19063078`).
The map is the dense stage map (200 x 200, bare granite). The wind blew toward +x (east), then turned toward +z (north) at
+1500. Cells are map cells (x, z). Open the save, then press play: the fires, plumes and ash are moving.

Read this save with care. Live pass 1 found that in this scenario the whole fire never spread (`sc_whole_fire` reads no
lit cell) and the ash buried nothing (`sc_ash`). The look shows the painted smoke, the plumes and the ash drift as built at
`19063078`, not a passed version.

| station | cells | what to look at |
|---|---|---|
| Plumes (`sc_plumes`) | x 1..40, z 1..32 | A campfire plume and grass and tar banks: the smoke is painted pale for grass and black for tar, and it turned north with the wind. Rooms beside the plume: open, shut, grated deck. |
| Ash (`sc_ash`) | x 65..88, z 1..26 | Ash drift on the open lane and none under the roofed lane. A seedling, a bush and grass under the ash. Sand caches of Moving Dunes beside the ash. |
| Whole fire (`sc_whole_fire`) | x 113..152, z 1..30 | A grass bank lit at (118, 12), a break at x 131..133, a crew (A, B) at (137, 16) and (137, 13), and refuge rooms at x 141..143. Pass 1 read no spread here. |

Not in this save: the heat shimmer court (`dn_calm_air`, `sc_shimmer`) and the red sky over water (`dn_red_sun`). Each runs
in its own scenario of the live plan (`live_plan.md`).
