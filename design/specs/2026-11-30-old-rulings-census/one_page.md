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
| CARRIED | 113 |
| BARE | 336 |
| CONTRADICTED | 0 |
| REPLACED | 23 |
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

None. On 2026-12-01 (`RIMMANDRAKE_CARRY_SEVEN_CONTRADICTED_RULINGS_INTO_WORLD_DOCS`) the seven rows that were
CONTRADICTED became CARRIED. The wrong words were deleted from their homes and the rulings were written there:

- R1, R31 and R37 of [_freeze_rulings_2026-09-07.md](../../Jawa/worldbuilding/biomes/_freeze_rulings_2026-09-07.md)
  (the Scald is a perched ocean, its five rivers flow out, each river sources at the shore):
  [the world definition §4 item 2](../../Jawa/worldbuilding/ASHKARR_WORLD_DEFINITION.md), its sea table, and
  [the Scald sheet](../../Jawa/worldbuilding/biomes/the_scald.md) §0 and §2.
- R2 (rivers end where they end): the world definition §4 item 5.
- R8 (terminator vapour never condenses as rain): the world definition §4 item 1.
- The dissolve of `HorrorWastes` ([assailant_weapon_remnants.md:50](../../Jawa/worldbuilding/biomes/assailant_weapon_remnants.md#L50)):
  the world definition §6c. The 2026-08-23 band ruling it replaced is now a REPLACED row, read at revision
  `2ada7a7234`.
- The helixien placement ([vapor_emitter_review_2026-09-12.md:202](../../Jawa/worldbuilding/vapor_emitter_review_2026-09-12.md#L202)):
  [01_campaign.md §Fuel is life](../../Jawa/reconciled_lore/01_campaign.md) and the fuel list of
  [SCENARIO_SPEC.md](../../Jawa/worldbuilding/SCENARIO_SPEC.md).

## Bare rulings to read first

Each Designer packet lists the BARE rows on its mod's subject (`designer_stage.py old_rulings_section`). [readers.json](readers.json) names each subject as terms. The Designer gives each row a home in the design, or says why it no longer holds. These are the first readers:

| Reader | Rulings |
|---|---|
| FlowWorks | [The Twilight river ruling](../../Jawa/worldbuilding/biomes/the_twilight_deep_river_pass_2026-09-27.md#L391) sets default breach and asks for bank works on surface rivers. [R26, lines 547–549](../../Jawa/worldbuilding/biomes/_freeze_rulings_2026-09-07.md#L547) puts ash-churn tar production where there is water outside the Pyrelands. |
| Pyrelands | [R7, lines 177–181](../../Jawa/worldbuilding/biomes/_freeze_rulings_2026-09-07.md#L177) gives the structural and harvest limits of the burn cycle. [R5, lines 125–130](../../Jawa/worldbuilding/biomes/_freeze_rulings_2026-09-07.md#L125) makes access, rather than the count of sources, the fuel constraint. |
| Ignition | [R12, lines 266–271](../../Jawa/worldbuilding/biomes/_freeze_rulings_2026-09-07.md#L266) gives geothermal density by distance from dayside mountains. [R13, lines 294–299](../../Jawa/worldbuilding/biomes/_freeze_rulings_2026-09-07.md#L294) identifies the poison forest's venting as local chemistry. |

## Check findings

The checker is `old_rulings_census_accept.py` (named `check_rows.py` until 2026-11-30). The checker originally required two rows from the droid list but resolved both quote locations against the five-line redirect. Its selfcheck now covers the revision declared by that redirect and rejection of a false archived quote. A row whose note starts `Source <revision>. ` is read at that git revision: the droid rows, and a REPLACED ruling whose words were later deleted from its file (the selfcheck covers both).
