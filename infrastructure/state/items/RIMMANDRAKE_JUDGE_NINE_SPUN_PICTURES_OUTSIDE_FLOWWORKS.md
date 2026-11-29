## spec
Nine rotatable non-square buildings outside FlowWorks draw one picture (Graphic_Single), so an east/west placement or a
turned gravship spins that picture flat: RM_AttarStill, RM_DeepfirePress, RM_HospiceCradle, RM_LensBench, RM_SummGreatBone,
RM_WringingStill, RUT_AncientWargamingTable, RUT_RuinedHospitalBed, kotor_PlasmaFurnace (mods Miasma, LuminousPigment,
Stillsand, Scarlands, Abyss, AssailantSalvage and others; `grep -rl defName> src/RimMandrake --include=*.xml`).
For each def, first ask a judge whether the picture is a plan view (spinning is then right: move it to `row_ok` in
`src/RimMandrake/Utils/gravship_rotation_owed.json` with the judge's reason, as RM_SluiceBox was on 2026-11-28) or side-on
(draw _south/_east/_north and switch to Graphic_Multi).

This item takes over the non-FlowWorks part of GRAVSHIP_SPUN_ART_REDRAW_LYING_SIDEWAYS, which the FlowWorks ticket sweep of
2026-11-22 merged into the FlowWorks umbrella RIMMANDRAKE_FINISH_FLOWWORKS_RIVERS_PLACERS_EIGHT_OLD_TICKETS although only
RM_SluiceBox is FlowWorks.

## verify
Acceptance test: `python3 src/RimMandrake/Utils/gravship_rotation_audit.py --check` passes with none of the nine in the
PICTURE_SPIN group of gravship_rotation_owed.json (each in row_ok with a judge's reason, or on Graphic_Multi art).

## criteria
- Each of the nine defs is in row_ok with a judge's reason, or draws per-facing art on Graphic_Multi.
- `gravship_rotation_audit.py --check` exits 0 and the PICTURE_SPIN group lists none of them.

## refs
file: src/RimMandrake/Utils/gravship_rotation_owed.json
item: RIMMANDRAKE_FINISH_FLOWWORKS_RIVERS_PLACERS_EIGHT_OLD_TICKETS
