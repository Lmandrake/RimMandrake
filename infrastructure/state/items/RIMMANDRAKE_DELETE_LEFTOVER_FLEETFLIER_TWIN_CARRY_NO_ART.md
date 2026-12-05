# RIMMANDRAKE_DELETE_LEFTOVER_FLEETFLIER_TWIN_CARRY_NO_ART

Replaces `RUT_FLEETFLIER_FIX_OLD_WINGS_STILL_ON` (filed 2026-11-02). That ticket asked to carry the owner's alien
pictures onto the twin. The Conductor's call of 1:03 AM PST 2026-11-29 (ledger note on that ticket, per
`RIMMANDRAKE_ENACT_EVIDENCE_FOR_ASK_VERSION_ASKED_EVERY_TIME`) replaced that ask: delete the leftover def, and carry
no art onto it. His kept pictures stay in the art store, unused, so no art of his is replaced.

## spec

`RUT_FleetFlier` is the copy that `THEFORGE_RM_MOD_BUILD_1` left behind when the creature moved to `RM_FleetFlier`
(`src/RimMandrake/TheForge/Defs/ThingDefs_Races/RM_FleetFlier.xml`). No biome spawns the twin, but it still loads, so
an exotic trader or a manhunter pack can bring a second fleet flier in the pre-alien look.

1. Delete `src/RimUtinni/UtinniPatches/Defs/ThingDefs_Races/RUT_FleetFlier.xml` and its texture folder
   `src/RimUtinni/UtinniPatches/Textures/Things/Pawn/Animal/RUT_FleetFlier/` (git lists it; a slim clone holds no
   media).
2. The FaunaNorm patches are GENERATED (`src/RimMandrake/Utils/fauna_normalization.py`; header of
   `src/RimUtinni/UtinniPatches/Patches/FaunaNorm_Law3_Damage.xml`). Never hand-edit them. Remove the `RUT_FleetFlier`
   row from the committed input snapshot `design/Jawa/worldbuilding/data/fauna_norm_input.csv`, then run
   `fauna_normalization.py generate` and `fauna_normalization.py check`. Do not re-take the snapshot: the `snapshot`
   verb resolves the full mod list, and full-list work is retired until integration (CLAUDE.md §Mod development runs
   on small lists). Predicted refusal: the snapshot carries a fingerprint; read how `generate` and `check` verify it
   before you edit the CSV by hand, and update the fingerprint the same way.
3. Leave the history comments in `RUT_EmperorVulture.xml` and `RM_FleetFlier.xml`. They name the twin as history and
   change no def.
4. `design/RimMandrake/flyer_regen_plan.json` has a `RUT_FleetFlier` row: remove it, or `flyer_gate.py refresh` if
   that rebuilds the plan.

UtinniPatches is not held (`src/RimMandrake/rimflow/mod_owner_hold.json`). This is a def deletion, not faction work.

## criteria

Acceptance test (the item's outcome check, red at filing 2026-12-05):
`git grep -qE 'defName>RUT_FleetFlier<|defName="RUT_FleetFlier"|^RUT_FleetFlier,' -- src design/Jawa/worldbuilding/data/fauna_norm_input.csv design/Jawa/worldbuilding/data/fauna_norm_manifest.csv; test $? -eq 1`
exits 0, and `python3 src/RimMandrake/Utils/fauna_normalization.py check` passes.

## refs
file: src/RimUtinni/UtinniPatches/Defs/ThingDefs_Races/RUT_FleetFlier.xml
file: src/RimUtinni/UtinniPatches/Patches/FaunaNorm_Law3_Damage.xml
file: src/RimUtinni/UtinniPatches/Patches/FaunaNorm_Law5_Tolerance.xml
file: design/Jawa/worldbuilding/data/fauna_norm_input.csv
file: src/RimMandrake/Utils/fauna_normalization.py
