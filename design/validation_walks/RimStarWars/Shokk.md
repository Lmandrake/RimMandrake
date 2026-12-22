# RimStarWars: Shokk — validation walk
subject: src/RimStarWars/Shokk  (packageId `mandrake.rsw.shokk`)
deps: `mandrake.rm.biomes` (RM_Ollathrix lives in the composed biome mod)
list: no named modset_builder tier yet; the smallest tier is BRIDGE + `mandrake.rm.biomes` + `mandrake.rsw.shokk` + the five DLCs
status-hint: SHOKK_FIRST_SCRIPT_1 — data-only mod after SHOKK_SKIN_SHRINK_1: one skin patch; no C#, no Mod Settings class; first script drafted, never run live

Sources: `src/RimStarWars/Shokk/About/About.xml` description, `Patches/RSW_Shokk_OllathrixSkin.xml`, `src/RimMandrake/Webwork/Defs/ThingDefs_Races/RM_Ollathrix.xml`.

## must be true
Agent-owned, not hashed. Chains and components are in `src/RimStarWars/Shokk/validation.py`.
- The `RM_Ollathrix` race and kind the skin patch re-labels are present. [About.xml] → defs_resolve.ollathrix_kind_resolves
- The def-probe instrument can say "not found". [method] → defs_resolve.control_probe_can_say_absent
- With this mod loaded, `RM_Ollathrix` (race and kind) reads as the canon wyyyschokk: label, plural and description, one def and never a second race. [`RSW_Shokk_OllathrixSkin.xml`; OLLATHRIX_OWNER_SPECIES_1] → skin_patch.race_label_is_wyyyschokk, skin_patch.kind_label_and_plural_are_wyyyschokk, skin_patch.description_names_the_canon_species
- The label reader can read a different label (an unpatched vanilla def does not read "wyyyschokk"). [method] → skin_patch.probe_can_read_a_different_label_control
- All three life stages carry the swanimals Wyyyschokk texture instead of the RM_Ollathrix art. [`RSW_Shokk_OllathrixSkin.xml`] → skin_patch.life_stage_art_swapped (reports UNMEASURED while `get_defs` returns `lifeStages` as bare type names)
- The skin patch never touches mechanics. [`RSW_Shokk_OllathrixSkin.xml` header] → UNCOVERED: a negative over every field of the race; the patch's xpaths are the whole proof and the static check reads all of them against the Webwork source
- The mod ships no Mod Settings screen, and that is by design: it has no mechanics to toggle. [About.xml; folder has no Source/] → settings.no_settings_class_by_design

## the walk
1. [D] defs_resolve: one batched `get_defs` of the race and kind, a control name
2. [D] skin_patch: read label/labelPlural/description off `RM_Ollathrix` ThingDef and PawnKindDef; control read on `Wolf_Timber`

## north star
state: DRAFT
validated-hash:

No owner north-star bars are drafted for this mod yet.

## anti-guessing notes
RULED OUT: "the skin patch renames the race's plural": a ThingDef has no `labelPlural` field, so only the PawnKindDef carries the plural; the static check goes red for any operation that matches nothing and has no `nomatch`.
RULED OUT: "the Shokk mod still ships mechanics" — SHOKK_SKIN_SHRINK_1 moved the loom-bound hediff, loom spit, sun-scald and emergent spawn into `mandrake.rm.webwork`; this mod holds one patch, and the static check goes red if a `Source/` folder reappears without a settings chain.
