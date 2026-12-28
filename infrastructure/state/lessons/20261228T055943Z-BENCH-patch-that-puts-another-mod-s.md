A patch that puts another mod's def into Core data that is drawn by chance (BackstoryDef or TraitDef possessions, a trader's stock) and checks only for Core breaks a new game by luck: on a list without that other mod StartingPawnUtility.GeneratePossessions throws a NullReferenceException only when a first colonist draws that backstory, so the first start fails and the next one passes. Wrap each such line in a PatchOperationFindMod for the def's own mod, and never read one good start as proof.
item: NONE
home: skills/rimworld-modding/SKILL.md
