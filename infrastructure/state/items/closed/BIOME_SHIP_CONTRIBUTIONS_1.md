# BIOME_SHIP_CONTRIBUTIONS_1 — what each biome uniquely gives the ship

Owner, 2026-09-24, typed in chat during the Sump sitting, verbatim:

> "Another every biome pass: let's ask the question 'how can this biome uniquely
> add something to the ship?' Like the slippery bitumen surface might be used. Or
> the burning statues. What can they take and improve their ships environment
> with?"

The campaign is about the ship (his ruling the same sitting, on the asphalt/road
question: *"this one is about the ship"*). So every biome owes an answer: something
a player can take from it and build INTO the gravship — a floor, a light, a larder,
a machine — that no other biome provides.

## the pattern

Third of the every-biome passes, same shape as `BIOME_NUISANCE_NORMALIZATION_1`
and `INDIGENOUS_TECH_REVISIT_1`: **each biome sitting from now on records its
ship contribution in the running list below; the normalization/consistency sweep
runs at the end of the last biome detailing.** No sweeping cross-biome edits
before then.

## running list

Normalized 2026-11-11 (CLAUDE_STEVEDESKTOP_OFFLINE2, Whittle). One row per biome composed into Baroque Biomes
(`src/RimMandrake/Biomes.compose.json`). The `defs` column is the claim: every def named there is checked by
`python3 src/RimMandrake/Utils/ship_contributions.py` (exit 0 = every biome covered, every named def exists and can
stand on a gravship deck the way the engine decides it, and each row's gift is the biome's own). "built" = from the
architect menu on the deck; "installed" = a minifiable thing the player acquires and installs aboard. Rows marked
*delegated* were chosen by an agent under `delegation_policy.md` §2 (owner, 2026-10-22: agents decide nearly
everything), not ruled by him; the five new builds of this pass are marked *new*. A fresh design judge (opus) read every
row against the alternatives each biome ships (`whittle/biome_ship_contributions_1/evidence/design_judge.json`); its three
changes are applied (Greentide's sealed floor dropped, the hexplate rebalanced, Terminal Biomes led by the sun-sphere).
Distinctness pass (Whittle judge, 2026-11-11): three biomes gave a cabin heater, so the Abyss row keeps only its great
bone and the Rot row only its drive core; the furnace-hide bank is the one heater. The two water machines stay, told
apart in their rows (powered and buildable vs unpowered and unique).

A second design judge (`evidence/design_judge_r2.json`) accepted the water and no-lamp-light clusters as distinct in
play (vaporator: powered, buildable, many; condenser: free, one per world; solar still: water from meat or brine in
sun; the cold hold: a powerless cold store), weighed every row for worth, and set the fixes applied here: fossil case
Beauty 40, heat bank 10 heat/s, hexplate sterile (Cleanliness 0.6), the sekkulaath tank made net-positive, the Wastes
row re-pitched on what the bay does, and a new Long Shade gift.

**Art.** Every gift on the list wears its own picture. The first four new gifts and the spunstone hull atlas were
painted first; on 2026-11-12 (`RIMMANDRAKE_PAINT_SHIP_GIFTS_OWN_ART`) the 13 listed gifts that had stand-ins (8 borrowing
another thing's texture, 5 declared placeholders) and the new long-shade mast were painted, together with the lure awning
(on the stand-in list when the batch began, no longer Long Shade's gift since the mast replaced it): 20 PNGs, a fresh
art judge KEEP over two rounds (`whittle/biome_ship_contributions_1/evidence/art2/`), installed through the art ledger.

**Why agents picked rows on a design item.** The 2026-11-03 note routed this item's design to the Designer. The
Conductor, who carries the owner's authority (`CONDUCTOR_AUTHORITY_DECIDE_NO_ASKING_MOM`, owner 2026-10-30), put it in
a Whittle offline lane on 2026-11-11 (owner order ~19:10 PST: *"start other Whittle agents to work on offline items
wherever they're needed"*), and agents decide design under `delegation_policy.md` §2 (owner 2026-10-22: *"Nearly
everything including art."*). Every agent pick is marked *delegated*, logged `--why "delegated: design"`, judged by a
fresh design judge, and carded to the owner for review (`whittle/biome_ship_contributions_1/evidence/owner_card.md`).

| biome | ship contribution | defs | source |
|---|---|---|---|
| The Abyss | **the summ great bone**: set aboard, a summ egg hatched on the ship imprints on the crew, so the ship can raise the Abyss's flyers | `RM_SummGreatBone` | Abyss mod (its own text: "set one aboard your gravship"); *delegated* |
| Blue Desert | EXEMPT by the owner, 2026-11-10 ("no rack needed") and the switch-off of the cold rack on 2026-12-22: the biome gives the ship a room and a habit, not a part. Loose blue ice (`RM_BlueIce`) lying in a closed hold keeps it cold with no power | | `design/concepts/BlueDesert/design.md`, "What is the Blue Desert's deck part now?" |
| The Cauldron | **the hull liner rig**: one rig glazes the whole ship's skin against acid, from ground vexxith plate | `RM_HullLinerRig` | Cauldron mod; *delegated* |
| The Contagion | **the ship-mounted cloud repulsor**: the Helix field device as a gravship hardpoint, bought or won, installed on substructure | `RM_CloudRepulsorShip` | `the_contagion.md` (devices ruled); Helix trader/quest owner by card 2026-10-15 |
| The Cracked Lands | **the fossil case**: a whole fossil skeleton from the skeleton seams, cased for the bulkhead (beauty 40, the most beautiful single thing a small ship carries short of a sculpture) | `RM_FossilCase` | *new*, *delegated*, from the cast doc's bulkhead fossil |
| Fever Wood | **the sekkulaath tank**: the swamp's captive producer carried as ship stock | `RM_SekkulaathTank` | FeverWood mod; *delegated* |
| Gelatinous Slime | **the archive vat**: grows a dead colonist back from the slime's last reading of them, anywhere the ship goes | `RM_ArchiveVat` | `GELATINOUSSLIME_ARCHIVE_RESURRECTION_1`; *delegated* |
| Greentide | **the dry-air blower**: cools a cabin without dumping heat into any room, and holds back the wet at its threshold | `RM_DryAirBlower` | Greentide mod; *delegated* |
| Lantern Deeps | **lanternstone aboard**: floor and wall that glow forever and need no lamp | `RM_LanternstoneFloorConstructed` `RM_BuiltLanternstoneWall` | LanternDeeps mod; *delegated* |
| Leaning Scrub | **the wind vaporator**: a powered, buildable fog-catch that combs a thin, reliable margin of water out of the passing wind, any number of them | `RM_WindVaporator` | LeaningScrub mod; *delegated* |
| Long Shade | **the long-shade mast**: a tall black-chitin vane whose lee runs the length of an open deck under a low sun (up to 16 cells), shade a roof cannot give without closing the deck | `RM_LongShadeMast` | *new*, *delegated* (design judge r2: the lure awning only shaded its footprint) |
| The Miasma | **the rotting bed**: a bed of delta loam and silt on the deck that turns a body to clean bones and a skull that names whose it was | `RM_RottingBed` | Miasma mod; *delegated* 2026-12-22, when the user switched the decay cell off (`design/RimMandrake/biome_switch_off_2026-12-22.md`) |
| Pyrelands | **the furnace-hide heat bank**: furnace-beast hide gives back banked sun, a heater with no fuel and no power | `RM_FurnaceHideBank` | *new*, *delegated* |
| The Rust Cathedral | **pattern hull**: hull seeded with live pattern metal; airtight, it does not burn, and it heals (120 HP a day) only inside an emitter's field, so not today: no emitter is built | `RM_PatternHull` | *new*, *delegated* |
| The Sleeping Ice | **tellurox hexplate**: a deck floor of the tellurox's permanent shell plates | `RM_TelluroxHexplate` | *new*, *delegated* |
| Stillsand | **the solar still**: the lens-glass still, fuel-free on an open deck (the sun lance, the second part of the kit, is out of the build menu since Stillsand 0.1.0: `RM_Stillsand_Scope_010.xml`) | `RM_SolarStill` | `STILLSAND_GLASS_LENS_CHAIN_1` §11 (the lens chain is the owner's typed ruling; choosing these two as the ship gift is an agent pick); *delegated* |
| Terminal Biomes | **the living lamps and their constellation cages**: noothelm and hoolimbre lamps cut from the Twilight Sea, hung on tether chain in a cage on the deck | `RM_NoothelmLampClipped` `RM_HoolimbreLampClipped` `RM_ConstellationCageSphere` `RM_ConstellationCageCube` | TerminalBiomes mod; *delegated* 2026-12-22, when the user switched the sun-sphere and the cryoponics vat off (`design/RimMandrake/biome_switch_off_2026-12-22.md`) |
| The Forge | **spunstone hull and floatstone door**: airtight floatstone ship parts | `RM_SpunstoneHull` `RM_FloatstoneDoor` | owner by card 2026-10-03 (`FORGE_SPUNSTONE_SOURCES_1`) |
| The Rot | **the swallowed drive core**: an older ship's drive coil cut out of a hwelgrue, installed as a grav-engine facility, multiplies the ship's total range | `RM_SwallowedDriveCore` | TheRot mod; *delegated* |
| The Sump | **glasswalk** flooring, **gaslight lamps** and the **tar vault** larder | `RM_Glasswalk` `RM_GaslightLamp` `RM_TarVault` | owner 2026-09-24 (his own examples); `SUMP_WALKWAYS_1`, `SUMP_GASLIGHT_1`, `SUMP_TAR_VAULT_1` |
| Warscar | **the aerosol screen** (a clean-air dome over the ship in any polluted biome) | `RM_AerosolScreen` | `WARSCAR_AEROSOL_SCREEN_1` (owner turn 4, 2026-09-30) |
| The Wastes | **the waste cask bay**: the only way a gravship may carry the planet's waste at all (launch is refused with a cask aboard outside a powered, sealed, cool bay), which makes the ship the instrument of the waste run, your disposal dilemma; a tamed sloghog or sootgrazer beside it turns casks into bezoars or soot bricks in flight | `RM_WasteCaskBay` | `wastes.md` (the waste run by gravship, owner 2026-10-12); the bay as the ship gift *delegated* |
| Webwork | **the traction lance**: a crewed tether emplacement that reels a target or a downed colonist in | `RM_TractionLance` | Webwork mod; *delegated* |
| Weeping Stones | **the ancient condenser plant**: the oldest gorrask's machine, one per world, cut from its shell; it weeps water with no power or fuel wherever it is installed (unlike the Leaning Scrub vaporator: unpowered, unique, a trophy) | `RM_AncientCondenserPlant` | WeepingStones mod (its own text: "install it on a ship"); *delegated* |

## spec

Per biome at its sitting: name the contribution(s), make the relevant defs
ship-placeable (gravship-buildable floors/furniture where the mechanics allow),
and record the row here. At the end: sweep for gaps, balance the set so every
biome's gift is distinct and worth landing for, and card the matrix to the owner.

## verify

Every shipped biome mod has at least one ship-buildable contribution or an
owner-ruled exemption; the list here matches what the mods actually ship.

## criteria

Landing in a biome changes your ship, not just your stores — the gravship becomes
a scrapbook of everywhere it has been.
