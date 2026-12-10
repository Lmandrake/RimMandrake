# RIMMANDRAKE_MOVE_COLDSTORAGE_INTO_STAR_WARS_TIER

Cold Storage 0.1.0 build work, written at Designer stage 3 (run rm-role-designer-1796925312, 2026-12-10). The decision
is `design/concepts/ColdStorage/record.json` `d_tier_rimstarwars` (stage 2): his card of 2026-12-10
(OWNER:1796923983310841817) moved the powered units into Cold Storage and gave the naming call to the Designer.

## What changes

- The mod moves from `src/RimMandrake/ColdStorage` (`mandrake.rm.coldstorage`) to `src/RimStarWars/ColdStorage`
  (`mandrake.rsw.coldstorage`), namespace `RimMandrake.StarWars.ColdStorage`, display name "RimStarWars: Cold Storage".
- `src/RimStarWars/Cuisine/Defs/RSW_CoolingUnits.xml` and `RSW_CarbonFreezing.xml` move into its `Defs/`.
- The `RM_` defNames of the mod are renamed `RSW_` (67 measured on 2026-12-10).
- Every `MayRequire="mandrake.rm.coldstorage"` in Cuisine, TheSump and StructureInjectionsRUT, their About.xml, the
  modlist manifests and his `ModsConfig.xml` name the new packageId (82 references measured on 2026-12-10).
- `design/concepts/ColdStorage/code_home.json` then names the one folder only.
- Now is the cheap time: no save is kept (`d_rimfridge_dropped`), and the world savegame that bakes defNames is not
  frozen yet.

## Acceptance test

Offline, deterministic (fails before the work, 2026-12-10):

    test -f src/RimStarWars/ColdStorage/About/About.xml && grep -q '<packageId>mandrake.rsw.coldstorage</packageId>' src/RimStarWars/ColdStorage/About/About.xml && ! test -d src/RimMandrake/ColdStorage && ! grep -rqI 'mandrake.rm.coldstorage' src infrastructure/state/modlists && ! grep -rqE '<defName>RM_' src/RimStarWars/ColdStorage/Defs && test -f src/RimStarWars/ColdStorage/Defs/RSW_CoolingUnits.xml && test -f src/RimStarWars/ColdStorage/Defs/RSW_CarbonFreezing.xml

Live: the scene `package_loads` in `design/concepts/ColdStorage/scenes.json`.
