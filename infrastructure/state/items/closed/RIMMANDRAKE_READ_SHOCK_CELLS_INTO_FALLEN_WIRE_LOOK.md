# RIMMANDRAKE_READ_SHOCK_CELLS_INTO_FALLEN_WIRE_LOOK

Filed by the GimmeSomeSlack 0.4.0 in-game visit 2 (item RIMMANDRAKE_DRIVE_GIMMESOMESLACK_IN_GAME_VISIT_TWO_RUN_SIX), 2026-12-12.

## spec

The fresh judge of `sc_fallen_wire_curve_look` (bar `fallen_wire_curves_onto_ground`) said COULD NOT LOOK
(`design/concepts/GimmeSomeSlack/version/judge_looks/verdicts.jsonl`, look id ending 57d6d5). The bar's last clause
says that the cells where the wire can shock a pawn are the cells where the wire is drawn. The judge's packet had only
the reads `map` and `fallen_wires` (a `jawa/list_things` of the capture rect), so it held no shock cells and no drawn
wire points.

The data lives here:

- the shock cells: `RM_MapComponent_Aerial.shockCells` (a private `Dictionary<int, IntVec3>`, 38 entries on the visit-2 staging);
- the drawn points: `comp.Lays()` and `ShockCellAudit()` (methods, not fields).

No read-only route reaches the data today:

- `jawa/map_comp_read` cuts each collection at 12 entries;
- `jawa/read_paths` calls no method;
- the mod's probe (`census`, `fallenpts`) posts through a Mod Settings write channel, which a judge contract must not call;
- `judge_beside.py` `_read_state` knows only `map`, `list_things` and `thing_reads` (`jawa/thing_read`).

The fix: give `judge_beside` contracts a read-only read of a map component's whole collection (a generic companion
tool, or a limit parameter on `jawa/map_comp_read`) and of the drawn fallen points. Then name both reads in
`design/concepts/GimmeSomeSlack/version/judge_look_scenes.json` for `sc_fallen_wire_curve_look`.

## verify

Stage the scene with `python.exe -u src/RimMandrake/GimmeSomeSlack/validation_aerial.py --fallen-curve` on the
gimmesomeslack tier. Then run `python3 src/RimMandrake/rimflow/judge_beside.py look GimmeSomeSlack live_game --sha <published> --scene sc_fallen_wire_curve_look --game <game>`.

## criteria

- Red now: the look returns COULD NOT LOOK on clause `fallen_wire_curves_onto_ground`, because the shock-cell and fallen-point reads are missing.
- Green on the fix: the look returns PASS or REFUSE for that clause, with the shock cells and the drawn points in its packet.
- The program row `FW_shock_cells_under_drawn_wire` (38 = 38 PASS on build 91f8498370) is unchanged.
