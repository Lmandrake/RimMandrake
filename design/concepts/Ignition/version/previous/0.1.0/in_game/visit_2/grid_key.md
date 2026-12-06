# Grid key of IGNITION_0.1.0_WALK_LABELLED (Ignition 0.1.0, visit 2)

Save `IGNITION_0.1.0_WALK_LABELLED` on ArchSmall (`D:\ClaudeWork\rimmandrake\instances\b\Saves\IGNITION_0.1.0_WALK_LABELLED.rws`),
RimWorld 1.6.4871, the Ignition small list (17 mods). Built 2026-12-04 at 5:25 PM PST by
`src/RimMandrake/Ignition/northstar/walk_turn_north.py` at commit 3e3f9a33 (mod source c3c3acdd, untainted process): the stations of the dense
scenario dn_turn_north plus the red sky of sc_red_sun on the dense stage map (200 x 200), kept at tick 603. The fire is lit
and runs east, and the crew is waiting. The wind turns north about 900 ticks after the save. The broad pall of the Red
sky station starts about 300 ticks after the save, is thick from about +1800 to +4200, and is gone after about +4200; the
map has one sky, so that pall warms the sky over every station. Open the save and press play. Each station has a sign
book (mouse-over shows what to do).

| mod | station | sign | name | cells (x, z, w, h) | bar |
|---|---|---|---|---|---|
| Ignition | 1 | W1 at (118, 31) | Whole fire | 113, 1, 40, 30 | whole_fire (the walk bar) |
| Ignition | 2 | W2 at (3, 33) | Plumes | 1, 1, 40, 32 | plumes (decided at Stage 6) |
| Ignition | 3 | W3 at (67, 27) | Ash | 65, 1, 24, 26 | ash (decided at Stage 6) |
| Ignition | 4 | W4 at (67, 75) | Red sky | 65, 55, 30, 20 | red_sun (decided at Stage 6; how red the whole sky goes is your call, Conductor act ct_000614) |

Every station is labelled "new since your last look": he has not walked Ignition before (`look_changed_labels`: no last
look). Look cells: `design/concepts/Ignition/look_cells/IGNITION_0.1.0_WALK_LABELLED.json`.

Changed since visit 1's save: the marked steel stack of Whole fire (at 148, 18) is now out of the home area, so the ash
fall buries it under a mound and a sweep gives it back (visit 1's stack stayed loose); the sky follows the pall's cover
of the whole map, so the fire's own smoke no longer turns the whole sky red; the Red sky station is new.

Look for at station 1: whether the fire's smoke reads as smoke downwind, not only as a glow over the fire (item
RIMMANDRAKE_SHOW_IGNITION_PLUME_GREY_DOWNWIND_NOT_GLOW).
