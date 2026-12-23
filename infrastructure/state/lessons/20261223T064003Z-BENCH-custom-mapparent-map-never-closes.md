MapParent.ShouldRemoveMapNow returns false in RimWorld 1.7 (read in the source), so a custom settlement WorldObject whose class does not override it keeps its map and all its people running for ever after the player leaves. WorldObject_Inhabited has this gap. Override it with the test that vanilla Site uses (no pawn blocks map removal).
item: RIMMANDRAKE_RIMMANDRAKE_BIG_BURN_CONCEPT_INHABITED_READY_FOR
home: skills/rimworld-modding/references/project-engine-facts.md
