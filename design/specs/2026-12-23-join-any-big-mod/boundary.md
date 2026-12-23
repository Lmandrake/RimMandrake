# BOUNDARY: the list of the big mods, and the tool that joins any of them, Design Version 0.1.0

Code: `src/RimMandrake/Utils/big_mods.py` (all of it), `src/RimMandrake/Utils/biomes_compose.py` (the parts named below), `src/RimMandrake/Utils/deploy_custom_mods.py` (`--compose GROUP`).
Tests: `src/RimMandrake/Utils/selftest_big_mods.py`. Data: `src/big_mods.json`, and `src/RimMandrake/Biomes.compose.json` for the parts of Baroque Biomes.
Written 2026-12-23 by the direct line `RIMMANDRAKE_JOIN_ANY_BIG_MOD_GROUP_AFTER_ITS_PARTS_PASS`. The plan it serves: `design/MOD_CONSOLIDATION_PLAN.md`.

A **group** is one big mod. A **part** is one mod folder of a group. A part is **ready** when Mandrake passed its walk and `src/` holds the walked build or a later one. To **join** a group is to build one mod folder from its ready parts. The biomes rules that were there before (path collisions, folded ids, patch windows) stay in `design/RimMandrake/biome_mod_unification_spec.md`.

## PROMISES

- **every-shipped-folder-has-one-home.** `big_mods.py check` names each mod folder of the three tier folders that no list holds, each that two lists hold, and each listed folder that is gone. A part that is not built yet is marked `planned`.
- **a-part-has-the-tier-of-its-big-mod.** The folder, the package id and the def names of a part carry the tier of its group. Another tier is a fault with its count, unless the part gives its reason in `tier_exception`; a reason with nothing behind it is a fault too.
- **a-passed-walk-agrees-with-his-verdicts.** A walk written in the list is a fault when the newest verdict on that run in `mod_roadmap.json` is not a pass.
- **the-biomes-join-list-agrees.** Each folder that `Biomes.compose.json` joins is a part of the biomes group, or is named there with the reason why it still ships from another group.
- **the-list-order-follows-the-load-order.** A part that stands before a part it must load after is a fault. The order of the list is the load order inside the joined mod.
- **any-group-joins.** `--compose <group>` builds the group's one folder with one `About.xml` and one `LoadFolders.xml`. Star Wars and campaign folders can be parts. Outside the biomes each part lies below `Parts/`, with its own program file and settings screen.
- **only-a-passed-part-joins.** A part that is not ready stays out, and the tool says why by name. A group with no ready part is refused.
- **the-biomes-join-as-before.** Baroque Biomes joins every entry of its own list, walked or not, below `Biomes/`.
- **a-part-keeps-its-own-load-folders.** The folders that a part's own `LoadFolders.xml` loads on 1.7 are in the joined list, in order, with their conditions. A condition on a part of the same group is answered at the join. What cannot be carried is refused by name.
- **a-def-that-exists-twice-is-refused.** Two parts that load one def of one type, or one `Name` of an abstract def, refuse the join; both parts are named.
- **a-settings-class-that-exists-twice-is-refused.** The game names a settings file after the folder and the class, so two parts with one class name would share one file.
- **the-joined-mod-states-one-seven.** `About.xml` and `LoadFolders.xml` state 1.6 and 1.7.
- **guards-in-other-mods-follow-a-joined-group.** When a group is marked `joined`, or in the run that joins it, each `MayRequire` and `FindMod` in our deployed mods that names a joined part names the big mod. Before that nothing changes.

## DOES NOT SURVIVE

- **A part's old settings.** The settings file has the folder name in it, so a player's choices for a part start again at the defaults when the part joins.
- **A part's old id in a save.** The mod list of an old save names a mod that is gone.

## LIMITS

- No joined mod has been loaded on RimWorld 1.7. The load rules were read in the 1.7 source (`ModContentPack.InitLoadFolders`).
- The settings check reads C# source. A part that ships a program file with no source is not seen by it (Lantern Deeps has one).
- The tools that read `Biomes.compose.json` themselves (the linters, the mod list builder and others) know the joined biomes only. Before a second group is marked `joined`, teach them to ask `biomes_compose.folded_ids`.
