# Census of older owner rulings

- Files in scope: 421 (418 tracked Markdown files under `design/Jawa/` plus the three named lists outside it).
- Files read: 421 (readable and scanned for this census).
- Rulings recorded: 521, from 75 files. The ticket's 296 is a loose search count of files, not a ruling count.
- Unreadable in scope: none. The droid ruling file is now a redirect; its pre-drain text was read from the Git revision the redirect names, `335f385a73`. The archived row line numbers refer to that revision.

The [CSV](rulings.csv) gives the source and current status of each recorded ruling. The named lists come first, followed by worldbuilding and reconciled lore, then the other Jawa files. The source may be a direct quotation or marked minutes of a decision. Where a card answer is too short for the check's quote floor, its original table context is included. Repeated attributions to the same decision are evidence for that decision. A later decision with a different disposition gets its own row. Blank date means the source did not establish the day. Blank home means no current home was established for that status.

**Wind.** R4 of 2026-09-07 was found bare on 2026-11-30. On this checkout it is **CARRIED** in [the world definition §2c](../../Jawa/worldbuilding/ASHKARR_WORLD_DEFINITION.md#L111) and [canon `planetary_wind`](../../../infrastructure/state/canon.yml#L2276), present since `ce10495a224`. This census records both observations.

## Counts

| Status | Rulings |
|---|---:|
| CARRIED | 108 |
| BARE | 341 |
| CONTRADICTED | 7 |
| REPLACED | 16 |
| SLEEPS | 49 |

| Subject | Rulings |
|---|---:|
| art | 19 |
| biome | 57 |
| creature | 98 |
| faction | 52 |
| history and lore | 22 |
| process | 44 |
| ship and campaign | 59 |
| technology | 94 |
| water | 33 |
| world physics | 43 |

## Contradicted

- [_freeze_rulings_2026-09-07.md:12](../../Jawa/worldbuilding/biomes/_freeze_rulings_2026-09-07.md#L12) (date 2026-09-07, subject water, amends world hydrology and Scald sheets, home none, home place none, CONTRADICTED). “the lore is the perched ocean.” design/Jawa/worldbuilding/ASHKARR_WORLD_DEFINITION.md:249 says eight rivers end in the Scald and none leaves. The older 2026-08-21 ruling there predates R1.
- [_freeze_rulings_2026-09-07.md:46](../../Jawa/worldbuilding/biomes/_freeze_rulings_2026-09-07.md#L46) (date 2026-09-07, subject water, amends world definition and Wasteland, home none, home place none, CONTRADICTED). “**Ruled:** strike the absolute "EVERY river dies in a sealed salt plain."” design/Jawa/worldbuilding/ASHKARR_WORLD_DEFINITION.md:283 still says every branch ends in a dead salt plain or a hypersaline pool.
- [_freeze_rulings_2026-09-07.md:190](../../Jawa/worldbuilding/biomes/_freeze_rulings_2026-09-07.md#L190) (date 2026-09-07, subject world physics, amends terminator sea, one sentence, home none, home place none, CONTRADICTED). “**Ruled:** the minimal amendment. terminator_sea.md's sentence becomes *"never condenses **as rain**"* — dew and fog are unaffected, and the Weeping Stones / arid shrubland condensate economies stand.” design/Jawa/worldbuilding/ASHKARR_WORLD_DEFINITION.md:230-233 places rain on dayside mountain flanks. The missing as-rain distinction matters to evaporated water.
- [_freeze_rulings_2026-09-07.md:682](../../Jawa/worldbuilding/biomes/_freeze_rulings_2026-09-07.md#L682) (date 2026-09-07, subject water, amends Scald elevation as a reason to reverse five rivers, home none, home place none, CONTRADICTED). “Remember: the fact the scald is low is an artifact of the limitation of Rimworld, NOT the world itself.” design/Jawa/worldbuilding/ASHKARR_WORLD_DEFINITION.md:249 says none leaves the Scald. This later ruling repeats the outflow direction.
- [_freeze_rulings_2026-09-07.md:778](../../Jawa/worldbuilding/biomes/_freeze_rulings_2026-09-07.md#L778) (date 2026-09-07, subject water, amends drawing river links across the Scald, home none, home place none, CONTRADICTED). “the first LAND tile adjacent to the Scald is each river's SOURCE** — it carries the highest riverDist, and riverDist **decreases outward** to the far mouth.” design/Jawa/worldbuilding/ASHKARR_WORLD_DEFINITION.md:249 says no river leaves the Scald, whereas R37 places the source at its shore. The allowRivers flag itself can coexist with either account.
- [assailant_weapon_remnants.md:50](../../Jawa/worldbuilding/biomes/assailant_weapon_remnants.md#L50) (date 2026-09-06, subject biome, amends Horror Wastes BiomeDef, home none, home place none, CONTRADICTED). “1. **HorrorWastes leaves.** No sheet, no BiomeDef on the frozen world: its 1,711 tiles (MEASURED; Deadstone 1,457 + spills) **morph into their neighbors as usual** — the receiving def is ruled at the PropaneLakes sitting (Deadstone's other occupants:” design/Jawa/worldbuilding/ASHKARR_WORLD_DEFINITION.md:478 still describes HorrorWastes as a biome band. The later dissolve ruling orders the tiles reassigned.
- [vapor_emitter_review_2026-09-12.md:202](../../Jawa/worldbuilding/vapor_emitter_review_2026-09-12.md#L202) (date 2026-09-12, subject world physics, amends volcanic or deep-desert helixien placement, home none, home place none, CONTRADICTED). “verbatim: "Nope. They are junker related and happen in the poison forest and rot." ("Junker related" confirmed spelling.) Helixien vents belong to” design/Jawa/reconciled_lore/01_campaign.md:95-96 still locates helixien gas on volcanic or deep-desert tiles. This owner's card puts it in Junker and wreck contexts in the Poison Forest and the Rot.

## Bare rulings to read first

| Reader | Rulings |
|---|---|
| FlowWorks | [The Twilight river ruling](../../Jawa/worldbuilding/biomes/the_twilight_deep_river_pass_2026-09-27.md#L391) sets default breach and asks for bank works on surface rivers. [R26, lines 547–549](../../Jawa/worldbuilding/biomes/_freeze_rulings_2026-09-07.md#L547) puts ash-churn tar production where there is water outside the Pyrelands. |
| Pyrelands | [R7, lines 177–181](../../Jawa/worldbuilding/biomes/_freeze_rulings_2026-09-07.md#L177) gives the structural and harvest limits of the burn cycle. [R5, lines 125–130](../../Jawa/worldbuilding/biomes/_freeze_rulings_2026-09-07.md#L125) makes access, rather than the count of sources, the fuel constraint. |
| Ignition | [R12, lines 266–271](../../Jawa/worldbuilding/biomes/_freeze_rulings_2026-09-07.md#L266) gives geothermal density by distance from dayside mountains. [R13, lines 294–299](../../Jawa/worldbuilding/biomes/_freeze_rulings_2026-09-07.md#L294) identifies the poison forest's venting as local chemistry. |

## Check findings

The checker is `old_rulings_census_accept.py` (named `check_rows.py` until 2026-11-30). The checker originally required two rows from the droid list but resolved both quote locations against the five-line redirect. Its selfcheck now covers the revision declared by that redirect and rejection of a false archived quote. No source ruling or current home was edited.
