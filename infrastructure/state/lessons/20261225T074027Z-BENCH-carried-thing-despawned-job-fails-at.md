A JobDriver that calls this.FailOnDespawnedNullOrForbidden(ind) for the whole job ends at the pick-up: Toils_Haul.StartCarryThing takes the thing off the map into the hands, so on the next tick it reads as despawned. The job starts, the pawn drops the stack where it lay, and nothing is logged. Put the despawned check on the GotoThing toil only, or use FailOnDestroyedNullOrForbidden. Seen in Heat Gear's pour and fill jobs (RimWorld 1.7, 2026-12-24).
item: RIMMANDRAKE_FIRST_REAL_SITTINGS_WITHOUT_A_PICTURE_HEAT_GEAR
home: skills/rimworld-modding/references/project-engine-facts.md
