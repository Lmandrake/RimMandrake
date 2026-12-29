# Measure Cauldron site pool chemistry and preserve it through transfer

Filed as stage-3 construction work from rm-role-designercodex-1794827705. Parent RIMMANDRAKE_ADMIT_CAULDRON_DESIGNER_ON_CODEX_RANKED_SECOND remains the design task. No build, live execution, deploy or restart is performed by this filing.

## Spec

Dangerous site pools retain their actual chemistry through normal liquid use. Read the registered site and intended campaign location. Record selected terrain, liquid, fluid, contact effects and ordinary fill/pump output. Reconcile any vanilla-toxic versus owned-suite binding gaps found.

Approved requirements: pool_chemistry. Read old-designs:design/concepts/Cauldron/tree.json and the complete named contracts in old-designs:design/concepts/Cauldron/scenes.json. Source basis: OWNER:1793251119194850898, src/RimMandrake/FlowWorks/Defs/LiquidTypes/LiquidDefs/RM_LiquidDefRegistry.xml, src/RimMandrake/FlowWorks/Source/LiquidTypes/RM_LiquidBottleUtility.cs, src/RimMandrake/FlowWorks/Source/RM_FluidIdentity.cs, src/RimMandrake/FlowWorks/Patches/LiquidTypes/RM_LiquidProperties_CompatIndex.xml, src/RimMandrake/Cauldron/Defs/ThingDefs_Races/RM_CauldronFauna.xml.

## Verify

One real site pool and a vexxiss-converted pool followed through transfer and a FlowWorks still (the Filter-Works was switched off by the user on 2026-12-22) using actual input identity. Keep authored pool delivery distinct from the scratch-site fixture.

Scene entry points owed or consumed:

- pool_identity: src/RimMandrake/Cauldron/validation.py::scene_pool_identity
- water_works: src/RimMandrake/Cauldron/validation.py::scene_water_works

## Criteria

- The named scene starts, actions, expected observations and controls in scenes.json are executed against the identified running candidate. Required reads that cannot answer return UNMEASURED with a named cause; they never pass from source declarations or historical receipts.
- Dangerous site pools retain their actual chemistry through normal liquid use.
- Before any persistent mutation record scene-begin and the exact saved-state/settings recovery; successful and interrupted restoration compare the entry manifest, then scene-end, or use an explicit scene-hold for review.
- Changes receive their smallest meaningful offline can-fail checks before runtime acceptance. Do not run a long soak or unattended aerial-motion hunt.

## Interdependencies

FlowWorks owns transfer/process mechanics and liquid identity; EnvironmentalHazards owns shared contact/paralysis; CreatureBehaviors owns tether/track services; ExplosiveKnockback owns displacement. Preserve optional VEF and Utinni guards. Canonical composed Biomes packaging must be fingerprinted. Historical chain passes are scoped and stale, and source work cannot certify the current loaded candidate.

Measure the actual registered/painted location first. An absent local mapgen function cannot establish missing campaign pools. File only defects established by that read; do not replace the site with hand-painted scratch chemistry and claim delivery.
