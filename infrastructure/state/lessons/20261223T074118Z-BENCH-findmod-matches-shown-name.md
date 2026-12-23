PatchOperationFindMod matches the mod's shown name (ModLister.HasActiveModWithName), so renaming a mod turns every patch guarded by the old name off with no error. Moving Dunes is now shown as Windswept, and the Wastes' RM_Wastes_MovingDunesBinding.xml still asks for 'Moving Dunes'. Guard on a def of the other mod with PatchOperationConditional, or grep src for the old name when a mod is renamed.
item: NONE
home: skills/rimworld-modding/references/project-engine-facts.md
