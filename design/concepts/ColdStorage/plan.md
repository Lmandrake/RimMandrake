# ColdStorage 0.1.0: plan

Written at Designer stage 3 (run rm-role-designer-1796925312, 2026-12-10) against the root in `root.md` and the bars in
`tree.json`. Nearly everything is built (`record.json` inventory: every entry `impl: present`); the plan is about
moving, switching off, and proving, not about new mechanics.

Early look: 0.1.0 (the hot storeroom of showcase side_by_side_pantry with the cooling units, the stasis lockers, the jar shelf and the carbon press in their first real art, and their inspect lines)

## structure

- One RimStarWars-tier package: `mandrake.rsw.coldstorage`, folder `src/RimStarWars/ColdStorage`, namespace
  `RimMandrake.StarWars.ColdStorage`, `RSW_` defNames, display name "RimStarWars: Cold Storage" (`d_tier_rimstarwars`).
- It holds the engine (climate comp, stasis, sealed and encased comps, the method vocabulary, the kernel), the cooling
  ladder (`RSW_CoolingUnits.xml`, moved from Cuisine), the carbon-freezing press (`RSW_CarbonFreezing.xml`, moved from
  Cuisine), the stasis lockers, the resin line and the next-version extras, switched off.
- Neighbours declare against it by `MayRequire` and never carry its parts: Cuisine (Rakatan casket, preserved dishes,
  ration-sealer reskin), TheSump (tar vat), StructureInjectionsRUT (vault loot).

## reuse

- Rot is vanilla's: the climate comp sets the temperature a cell reports (`Patch_Thing_AmbientTemperature`), stasis
  scales rot ticks. Breakdown is vanilla's breakdown comp, read as frost-up.
- Restore grades are the Wrecked Machines ladder. Loot is the Odyssey and Ideology room loot, patched.
- Multi-stack storage is LWM's Deep Storage when loaded; hoppers are vanilla's paste dispenser hopper search.

## order

1. The instruments first: the scene entry points on the scene library, with the live proof's C# probe
   (`Source/RM_ColdStorageProof.cs`) taken out of the shipped DLL. Item `RIMMANDRAKE_BUILD_COLDSTORAGE_SCENES_ON_THE_LIBRARY`.
   The bars' `sees` name bridge state reads (rot progress, cell temperature, inspect strings, room ids, encased contents,
   def owner package); the scene library reaches each through `s.read`.
2. The tier move and the rename. Item `RIMMANDRAKE_MOVE_COLDSTORAGE_INTO_STAR_WARS_TIER`. Cheapest now, before the frozen
   world savegame bakes defNames.
3. The switch-off of the next-version extras, with the frost-aging switch they lack and the decoupling of Cuisine's
   preserved dishes from frost aging. Item `RIMMANDRAKE_SWITCH_COLDSTORAGE_EXTRAS_OFF_UNTIL_NEXT`.
4. The offline tests green (`selftest_coldstorage.py`, 214 passed 0 failed on 2026-12-10, plus the checks in
   `tree.json`).
5. The live plan from `scenes.json`, then the live pass on the small list.

## risks

- The rename touches every save that holds a Cold Storage def. No save is kept (`d_rimfridge_dropped`), so the risk is
  only to his live list: the build changes `ModsConfig.xml` and the modlist manifests in the same landing.
- Frost aging is used by Cuisine's preserved dishes (`src/RimStarWars/Cuisine/Defs/RSW_PreservedDishes.xml` names
  `CompColdAging`). Switching frost aging off by default must not leave those dishes broken: the switch-off item owns the
  decoupling.
- A treeless map has no resin tap. Seals then reach a colony only through TheSump's tar vat. Salt-crust is the
  next version's answer if his walk finds seals missing in play (`d_extras_to_next_version`).
- Art is stand-in today. `art_owed_check.py cooling` and `coldstorage` read NOT MET; the art lane runs on its own
  schedule, and the floor's `art` line is owed at GREEN.

## offline simulation

- Yes. The form is the shipped kernel against a fake clock: `Source/Kernel/ColdStorageKernel.cs` run by
  `Source/SelfTest/Program.cs` (through `selftest_coldstorage.py`).
- It covers the climate state machine (powered, unpowered, fuelled, broken; drift toward setpoint and toward ambient at
  the insulation rate), stasis strength per grade with flicker down-time, seal day counting with pause, aging and
  failure outcomes, and the encasing hold. Inputs varied: room temperature from about -30 C to 50 C, each detent, each
  grade, each setting's on/off and multiplier ends, day counts across the aging threshold.
- It leaves out vanilla's rot itself, jobs, bills, rooms, the paste hopper search, Deep Storage, gravship moves and the
  load. The live scenes read those.
- The live reading that checks the kernel: `hot_pantry` reads each stack's rot beside the floor stack, and the kernel's
  "one day at 25 C" table (floor 60000 rot ticks, chill unit 2375, stasis 0, sealed 0, selftest output 2026-12-10) must
  agree with the live ratio within the scene's tolerance.
- A season-long timing model (how a colony's stores look after a season of aging, frost-ups and flickers) would read the
  same kernel; it is not owed for 0.1.0 because the whole bar sets aging ahead by a clock advance and every meeting is
  argued, none unknown.
