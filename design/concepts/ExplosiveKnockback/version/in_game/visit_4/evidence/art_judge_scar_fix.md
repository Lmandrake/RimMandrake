KEEP: yes

# Art judge record: blast scar size cut behind walls (Explosive Knockback 0.3.0, in-game visit 4)

This is a blind judge's record, one full look. Judge: claude-opus-5-5. I did not make the change.
I judged against `design/RimMandrake/art_judge_brief.md` and against bar blast_show_crater_scar:
"A blast on open ground leaves an ugly scar: torn, burnt ground with a dark ragged rim, bigger for a bigger blast. The scar is still there days later. Rain and time wear it away, and a colonist can clean it."
A still can show only the first sentence of the bar. Persistence, wear and cleaning are out of reach of these pictures, so they get no verdict here.

Pictures (NEW = 20261213T113100 / 20261213T112820; OLD = 20261213T110434 / 20261213T111911, all under
`D:\RimTest\data\scratch\scene_runs\`). I built the side-by-side sheets for the look in
`D:\ClaudeWork\rimmandrake\judge_scar_fix\sheets\` (pair_*.png, he_tile_zoom.png, walls.png, room_zoom.png).

## Q1. Every new-build scar still meets the bar as a still can show it: PASS
- ied_soil_scar.png: a 10-wide crater. Torn brown soil inside, a broken dark grey rim and burnt grey rays outside. Same look as OLD.
- he_soil_scar.png: a 7-wide crater. Torn brown pit, ragged dark-and-pale rim. Same look as OLD.
- anti_soil_scar.png: a 20-wide crater. Deep torn pit with glowing embers and a ragged rim. It shows a different texture variant from OLD (this one has no orange rim glow), but it is the same kind and the same size class.
- he_rough_scar.png and fire_soil_scar.png: 7-wide scorches. Black ragged burnt splashes with spatter, the same kind and size as OLD (the variant differs).
- he_tile_scar.png: a 5-wide scorch (it was 7 in OLD), a black ragged splash on the tile. See Q3.
- he_water_scar.png and emp_soil_scar.png: no scar, in both builds. The checks say `want none` for both, so this is correct.
- Bigger for a bigger blast: V_SCAR_SIZE in checks.json gives widths he_soil 7, ied_soil 10, anti_soil 20, strictly rising, and the pictures agree. The anti picture covers 25 cells and the others cover 9, so compare the widths, not the pixels.
- All 28 checks in the NEW checks.json are PASS. The only row that differs from OLD is V_SCAR_KIND he_tile (Scorch 7 -> Scorch 5).

## Q2. Room picture (room_after.png, NEW): no scar outside the room, PASS. The scar inside reads as a blast scar, PASS
- NEW: no dark scar pixels lie west of the room's west wall. The scar is a black ragged splash that lies against the inside face of the west wall, about two cells across, with spatter and one long ray. It reads as a shell that burst against the wall.
- OLD room_after.png: the 7-wide scorch painted a black splash about two cells out onto the ground outside the west wall. That was the fault, and the NEW picture fixes it.
- checks.json NEW: V_INSIDE room PASS (drawn 3 wide, half 1.5 <= 1.5; planned 7). In OLD, the same check FAILED (drawn 7).
- control_after.png NEW: open ground, a full 7-wide scorch (V_OPEN control PASS). The control does not shrink, so the cut applies only where a wall hides ground.

## Q3. he_tile: the smaller scar beside the lone wall is ACCEPTABLE, not a flaw
- What I saw (he_tile_scar.png, he_tile_zoom.png): a 5-wide black ragged scorch centred on the blast cell. Its dark mass reaches the lone granite wall's west face and stops there. No scorch shows on the tile east of the wall.
- Why a player would not see it as wrong:
  - The mark is whole. It is not cut off along a straight line and it is not a half-splash, so nothing looks clipped.
  - A blast beside cover leaving a slightly smaller mark is believable.
  - The difference from the open-ground 7 (he_rough) shows only side by side. Across a map, scorch variants already differ more than that.
- The bar's size promise is about open ground. The ladder that proves it (he_soil, ied_soil, anti_soil) is unchanged.
- Polish (no ticket): the cut is the same on every side, so the open west side of the he_tile blast also lost one cell of reach. A cut on one side only would hold more of the scar, but nothing in the bar asks for it.

## Q4. Anything else that looks broken: nothing from this change
- Polish, pre-existing, the same in OLD: on he_tile, a faint grey wash with hard cell-square edges surrounds the blast. It is Ignition's per-cell terrain soot (TerrainGrid.SetTerrainColor, ColorDef RM_IgnitionSoot_Smudged/Charred in `src/RimMandrake/Ignition/Defs/ColorDefs/RM_Ignition_Soot.xml`). It belongs to bar blast_show_soot_on_things, not to this scar change. It reads as soot on tiles.
- Pre-existing, the same in OLD: there are rust-brown chip clusters on the far side of the wall, east of the lone wall at he_tile and west of the room's west wall. They read as wall debris. This change did not alter them.
- There is no other difference between the builds besides the random texture variants and the debris and blood placement.

Owed: nothing. No flaw was refused, so no fix and no ticket.
