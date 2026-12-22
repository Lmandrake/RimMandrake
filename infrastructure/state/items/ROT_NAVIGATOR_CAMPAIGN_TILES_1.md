## spec
Split from `ROT_NAVIGATOR_LOG_SITES_1` (the free-tier log, sites and landing ping shipped there). Campaign half only:
The navigator log and its salvage sites were switched off by the user on 2026-12-22
(`design/RimMandrake/biome_switch_off_2026-12-22.md`), so only the carrier's tile is left:
1. **BENCH names the tile**: the Ash'karr Rot tile whose hwelgrue carries the drive core.
2. One `UtinniPatches` patch then sets `RM_SwallowedCoreExtension.campaignTile` on `ThingDef RM_Hwelgrue`.

## criteria
- On the campaign save, `RM_SwallowedCoreProof.ProofClaim` names a carrier only on the authored tile.
