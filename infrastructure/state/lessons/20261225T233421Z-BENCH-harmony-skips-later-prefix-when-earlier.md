Harmony skips a later prefix when an earlier prefix of another mod returned false, also a void prefix, if the later one takes any reference-type argument (a Map, a Gravship). A prefix that must run whatever other mods do needs [HarmonyPriority(Priority.First)], or work in a postfix with __runOriginal. Seen 2026-12-25: Vanilla Gravship Expanded turns off GenStep_GravshipMarker and GenStep_ReserveGravshipArea, so our clearing of great trunks never ran and the ship had no landing place.
distinct: that lesson is about bool prefixes; this one is that a VOID prefix is skipped too when it takes an object
item: RIMMANDRAKE_GRAVSHIP_LANDING_CRUSHES_ORDINARY_THINGS_ONLY
home: skills/rimworld-modding/references/project-engine-facts.md
