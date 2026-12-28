## spec

The census of 2026-12-13 (`design/specs/2026-11-26-one-call-walk-stage/stale_saves_2026-12-13.md`) found scene and site
fixtures that mods in the Maturation Pipeline load today and that name a class the source no longer holds. Each load
drops the class and logs one `SaveableFromNode` exception, which a visit must then explain as a strange thing. The
owner's ruling: no save-migration code before release; a stale save is made again on the current build.

Make each one again on the current build, on the mod list of the runs that load it, with a copy of the old file beside
it first:

- `RM_Stage_<Game>_settlement` on ArchBig, ArchSmall, Steve1 and Steve2:
  `python3 src/RimMandrake/Utils/stage_map.py make <Game> --kind settlement --save RM_Stage_<Game>_settlement`.
- `RM_Stage_ExplosiveKnockback` on ArchBig and ArchSmall (the copies on Steve2 and Steve3 are CLEAN), on Explosive
  Knockback's small list: `stage_map.py make <Game> --kind settlement --save RM_Stage_ExplosiveKnockback`.
- `RM_TestSite_river_v3` (tier `fw_gss_sitting`) and `RM_TestSite_leaningscrub_v3`:
  `python.exe src/RimMandrake/Utils/modcheck/test_site_saves.py build river|leaningscrub`, then copy the new save to every
  game's Saves. Do not do this while a LeaningScrub or FlowWorks visit loads the site.

Not here: Ignition's `RM_Stage_<Game>_dense` (`RIMMANDRAKE_REBUILD_IGNITION_S_STAGE_MAP_AND_WALK_SAVE_ON`).

## verify

`python3 src/RimMandrake/Utils/save_classes.py check <each new .rws>` reads CLEAN on each game.

## criteria

Every save in the list above reads CLEAN on every game that holds it, and the test site registry names the new sites.
