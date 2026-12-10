# RIMMANDRAKE_FIX_FACTION_KINDS_CONFIG_ERRORS_ON_ONE_SEVEN

## spec
Seen by the live check run of work bundle WB-game-world-map-20261210-054208 (ArchSmall, RimWorld 1.7.5028, tier
`pyrelands`, 20 mods, Player.log of 2026-12-09 21:51 PST). Seven `ERROR [Verse] Config error in` lines name faction
content:

    RUT_Jawa_Homestead_Grunt: Cheapest weapon with one of my weaponTags costs 135.4 but weaponMoney min is 130, so could end up weaponless.
    RUT_Jawa_Homestead_Heavy: Cheapest weapon with one of my weaponTags costs 480 but weaponMoney min is 300, so could end up weaponless.
    RUT_Jawa_Homestead_Specialist: Cheapest weapon with one of my weaponTags costs 530 but weaponMoney min is 450, so could end up weaponless.
    RUT_Jawa_Junkers_Specialist: Cheapest weapon with one of my weaponTags costs 480 but weaponMoney min is 200, so could end up weaponless.
    CannibalPirate: has a required meme which is not allowed: Cannibal
    PirateYttakin: has a required meme which is not allowed: AnimalPersonhood
    BasicMechtech: requires no techprints but has heldByFactionCategoryTags.

The four RUT_ pawn kinds are ours (`src/RimUtinni/UtinniPatches/Defs/PawnKindDefs/JawaFactionRoster.xml`,
`Patches/HomesteadDefenseLeague.xml`): raise each `weaponMoney` minimum to at least its cheapest tagged weapon, or
widen its `weaponTags`. The three vanilla defs (CannibalPirate, PirateYttakin, BasicMechtech) are first to be
attributed: a load of Core and the five expansions alone shows whether 1.7 raises them itself, or whether one of our
patches does (`Patches/BlackstarCompany.xml` and `Patches/FactionSlate/OnlyOurFactions.xml` patch these factions).
Faction work waits on the owner's word (CLAUDE.md, No faction work starts until the user says so).

## criteria
- C1 L1: a load of tier `pyrelands` writes no `Config error in RUT_` line to Player.log.
- C2 L1: each of CannibalPirate, PirateYttakin and BasicMechtech is either attributed to vanilla 1.7 by a Core-and-DLC
  load that shows the same line, or its line is gone on tier `pyrelands`.

## verify
Record with `rimflow verify RIMMANDRAKE_FIX_FACTION_KINDS_CONFIG_ERRORS_ON_ONE_SEVEN --criterion <C1|C2> --result
pass|fail --evidence <Player.log copy>`.

## refs
file: src/RimUtinni/UtinniPatches/Defs/PawnKindDefs/JawaFactionRoster.xml
file: src/RimUtinni/UtinniPatches/Patches/HomesteadDefenseLeague.xml
file: src/RimUtinni/UtinniPatches/Patches/BlackstarCompany.xml
tier: pyrelands
