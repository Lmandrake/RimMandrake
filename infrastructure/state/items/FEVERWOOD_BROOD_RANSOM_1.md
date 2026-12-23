# FEVERWOOD_BROOD_RANSOM_1 — the giant's story: the tank young are the sekkulaath's own, and returning them buys a gift from the bottom

Caused by `FEVERWOOD_SCORING_SITTING_1` (turn 1). Free tier for the mechanism (`mandrake.rm.feverwood`), campaign
tier for Sporefall's display tank and the Jawa trade (`src/RimUtinni/`). Design:
`feverwood_bedazzle_review_2026-10-02.md` §3 (*The Brood Ransom*), §4 row 1, §8. Ruling: the giant carries
**the ransom of its young** (decision taken by question card 2026-10-02 11:12 PDT), card text: *"the small
tentacled things every town keeps in prison tanks are its own young, and it knows: the more of them the world
holds, the bolder the pools get. Free one into a pool and the deep sets down one great gift from the very
bottom. The hook: the Wildsteam treetop town's famous display tank holds the biggest young one ever caught, and
freeing it would buy a gift and break the town's peace; the clan can also buy young ones from prisons and
"return" them for salvage."* NOT CHOSEN: the salvage house that feeds it, the lost crawler. The Wildsteam drum
was held off the card (it spends the plot-reserved emergence). The plot-reserved full emergence stays reserved:
nothing here triggers it.

Switched off by the user on 2026-12-22 (`design/RimMandrake/biome_switch_off_2026-12-22.md`) and removed: the world's
tally of captive young and the bolder pools (spec 1 and 2), so live check A3 is void. The tank and the gift for a
returned young stay.

Live check A4 needs no new tool (read 2026-12-23). The bridge presses the tank's button: `jawa/select_things` on the
tank, `rimworld/list_selected_gizmos`, `rimworld/execute_gizmo` with the id of "Return to the deep", then
`rimworld/get_ui_layout` and `rimworld/click_ui_target` on the confirm button. HanSolo is the harness in which one
model builds one mod alone in its own copy of the mod. Its review run
`~/hansolo/runs/FeverWoodReview001-20261223T103235Z` (`scratch/payout.py`, `NOTES.md` line "F1 PROVEN LIVE") did this
twice on its build of the mod: the young reached a Fever Wood pool about 750 ticks after the first press, the letter
"A gift from the bottom" came at 2,400 ticks, and the two returns paid an archite capsule and a sealed crate.
A4 still lacks three readings: the gift's distance from the pool (6 cells), a young released at other water (no gift),
and an escaped young (no gift). In HanSolo's version 1.0.1 a built tank is empty, so a scene fills it from a
young-cask first ("Put the young in"). That version is not in `src/RimMandrake/FeverWood` yet.

## What exists (reuse, do not rebuild)

- `RM_SekkulaathTank` + `RM_CompCapturedSpecimen` (feeds, teaches, produces, escapes; occupant read from
  `occupantKindDefName`, which the campaign swaps to `RSW_Dianoga` in `RSW_SekkulaathTank_DianogaSwap.xml`).
- `RM_Sekkulaath_Juvenile` + `RM_CompEscapedCaptive` (stage 2: an escapee that reaches registered water
  "settles in").
- The porter limb's loot drop (`RM_CompTentacleLimb` l.187, `RM_TentacleLoot.RollLoot`).
- `RM_MapComponent_TentacleWatch` (ordinary emergence roll, `encounterPressure`, limb weights).

## spec

1. **The world's tally.** A `WorldComponent` `RM_WorldComponent_DeepYoung` counts the young the world holds:
   occupied tanks on every player map, `RM_SekkulaathYoungCask` items on player maps and in caravans, plus a
   per-settlement number for settlements flagged as keeping one (free tier: 0 unless a mod flags them; campaign:
   the prison towns and Sporefall). Scribed. Recomputed on a long interval, never per tick.
2. **The bolder the pools get.** `RM_MapComponent_TentacleWatch` scales its ordinary emergence chance and
   the snare/lash weights by the tally (a capped multiplier, `// INVENTED`, in Mod Settings). Readable: a
   Narrator letter when the tally crosses each threshold (*the pools have been restless since …*), and the
   pool's inspect string says how restless the deep is. Never silent.
3. **Freeing one.** Two routes, both deliberate player acts:
   - a **"Return to the deep"** gizmo on an occupied `RM_SekkulaathTank` (empties it; the juvenile spawns
     non-hostile, flagged `released`, and walks to the nearest registered pool), or
   - an `RM_SekkulaathYoungCask` item (a live young in a sealed water cask; minifiable-like carry item) used at a
     pool edge (a `CompUseEffect`, or a job on a designated pool cell).
   When a `released` young enters a Fever Wood registered pool, the porter rises at that pool within an hour and
   sets down **one great gift**: one roll from a new `RM_DeepGiftLoot` table of old, heavy things from the very
   bottom (an ancient ship component, an archotech-tier fragment, a sealed salvage crate; **defNames measured
   from the def dump, never guessed**, all DLCs assumed present). Letter names the gift. The tally drops by one.
   An **escaped** (not released) young that reaches water still only settles in (today's stage 2): no gift.
   One gift per young; a young freed outside the Fever Wood (any other water) settles in and gives nothing.
4. **Buying young.** `RM_SekkulaathYoungCask` is a trade good: free tier, exotic traders stock it rarely;
   campaign, the Wildsteam (`Jawa_WildsteamClan`) and the prison towns sell it, and the clan's own traders buy
   it back at a price that says what the deep is worth to them. The Narrator says what the deep thinks of
   traders in its children (a line on purchase and on return; campaign wording).
5. **Sporefall's display tank (campaign).** Sporefall, the Wildsteam's treetop town (`the_fever_wood.md` §8),
   holds a unique display tank, `RUT_SporefallDisplayTank` (or a flagged `RM_SekkulaathTank` instance), with the
   **biggest young ever caught** (a larger juvenile kind or a size-scaled hediff on the juvenile). Freeing it
   (stealing the young out, or breaking the tank so it escapes into a pool, then the gift rule above with a
   doubled-roll "greatest gift") **breaks the town's peace**: a large goodwill loss with `Jawa_WildsteamClan`
   and a letter from Sporefall. How the player reaches the tank (visiting the settlement map vs a quest site) is
   FOUNDRY's build call; the settlement's map or site must carry the tank.
6. **Mod Settings:** `broodRansomEnabled`, the boldness multiplier and cap, the gift-table weights, trader
   stock chance. Every field read by the code it claims to gate. All-off = today's behaviour.

Depends on: `FEVERWOOD_DIANOGA_GIANT_MAP_1` (soft: the campaign wording calls the young dianoga). Interacts with
`FEVERWOOD_DIANOGA_TANK_TUNING_1` (tank numbers) and `FEVERWOOD_TENTACLE_SETPIECE_TUNING_1` (the emergence
roll it scales): read both before changing the roll.

## criteria

Deterministic state reads, recorded in `FEVER_WOOD_FIRST_SCRIPT_1`'s `validation.py`:
- `jawa/get_defs` (`success`/`foundCount`): `ThingDef/RM_SekkulaathYoungCask` = 1; with the campaign loaded,
  the Sporefall tank def = 1.
- Tally: on a quicktest map with 2 occupied tanks and 1 cask, `RM_WorldComponent_DeepYoung`'s count (a
  `[Tool]` read) = 3; after emptying one tank via the gizmo and the young entering a pool, it = 2.
- Gift: the young released into a Fever Wood pool → within 2,500 ticks (`step_game_ticks`), exactly one new
  thing whose def is in `RM_DeepGiftLoot` exists within 6 cells of that pool, and a letter of the gift letter
  def was received. A young released at non-Fever-Wood water (or an escaped, not released, young) → 0 such
  things.
- Boldness: with tally 0 vs tally ≥ the first threshold, the TentacleWatch's effective emergence chance (a
  `[Tool]` read of the computed value, not a sampled count) is strictly greater at the higher tally, and equal
  when `broodRansomEnabled` is off.
- Campaign: after the Sporefall young is freed, `Jawa_WildsteamClan` goodwill with the player dropped by at
  least the configured amount (faction read before/after).

## built (offline, FOUNDRY 2026-10-06, not yet live-proven)

Free tier, all in `src/RimMandrake/FeverWood/`:
- `Source/RM_BroodRansom.cs`: `RM_WorldComponent_DeepYoung` (tally: occupied tanks + casks on player home maps,
  casks in player caravans, settlements of a FactionDef carrying `RM_DeepYoungKeeperExtension`, per-settlement
  override `SetSettlementYoung`; recomputed every 15,000 ticks and on each release; threshold letters at 1/3/6/10,
  INVENTED), `RM_DeepGiftTableDef` + `RM_DeepGift.Grant(map, pool, rolls)`, `RM_StockGenerator_DeepYoung`,
  `RM_CompUseEffect_ReleaseYoung`.
- `RM_CompCapturedSpecimen`: `occupied` flag, "Return to the deep" gizmo, restlessness line in the inspect string.
- `RM_CompEscapedCaptive`: a `released` young walks to the nearest water (Fever Wood pool first); at a
  `RUT_FeverWoodMirrorPool` registered cell it schedules the gift, anywhere else it settles in with no gift.
- `RM_MapComponent_TentacleWatch`: ambient MTB divided by the boldness multiplier, snare/lash weights scaled,
  `EffectiveEmergenceChancePerCheck` (the read the boldness criterion wants), pending gifts (600-2,200 ticks).
- Defs: `RM_SekkulaathYoungCask`, `RM_DeepGiftLoot` (ShipChunk, AncientSealedCrate, Gravcore, ArchiteCapsule,
  AIPersonaCore, each measured in the def dump), `RM_DeepGiftLetter`; a patch adds the stock generator to
  `Orbital_Exotic` and `Caravan_Outlander_Exotic`.
- Mod Settings: `broodRansomEnabled`, `broodBoldnessPerYoung`, `broodBoldnessCap`, `broodCaskTraderStockChance`,
  per-gift weight sliders. `validation.py` chain `brood_ransom` covers the toggle via the cask's inspect line.

Not built: §4's campaign half and all of §5 (Sporefall's tank, Wildsteam/prison-town trade and buy-back price,
Narrator lines, goodwill break: `src/RimUtinni/`); the JawaBench `[Tool]` reads of the tally and the effective
chance; a pool inspect string (pools are terrain with no inspect pane, so the line sits on the tank and the cask);
no porter limb is spawned for the gift (the gift appears with a letter); an emptied tank cannot be restocked.

## built (campaign half, offline, FOUNDRY helper 2026-10-07, not yet live-proven)

Mechanism in the free tier (`src/RimMandrake/FeverWood/Source/`), data in
`src/RimUtinni/UtinniPatches/Patches/RUT_BroodRansom_Campaign.xml` (all conditional on `RM_SekkulaathTank`):
- `RUT_SporefallDisplayTank` (not buildable or claimable; holds what `RM_SekkulaathTank` holds, so the dianoga
  under the Star Wars swap) placed by `RM_GenStep_DisplayTank` on `Base_Faction` maps of `RUT_Jawa_WildsteamClan`
  named Sporefall. Owned by the town, it neither feeds, produces nor escapes on neglect. "Free the young" gizmo
  (a colonist beside the tank), a breach, or killing the tank frees the young: released, `giftRolls` 2 (the doubled
  greatest gift, carried through the save on the young and on the pending gift), goodwill -50 (Mod Settings
  `broodDisplayTankGoodwillLoss`, INVENTED), the town's letter, and the world remembers it so a later visit does
  not rebuild the tank.
- Tally: the Wildsteam FactionDef carries `RM_DeepYoungKeeperExtension` with `onlySettlementNames` [Sporefall]
  (one young until freed).
- Trade: `RM_StockGenerator_DeepYoung` with `onlyFactions` [Wildsteam], `stockChance` 0.6, `price` Expensive, on
  `Base_Outlander_Standard` + `Caravan_Outlander_BulkGoods` (what Wildsteam inherits).
- Lines: `RM_CompProperties_DeepYoungLines` on the cask (bought, sold, returned; Messages, campaign wording).
- L0: `validate_patch` clean against the 613-mod list (`ModsConfig.PRESWAP.20261007_015412.xml`);
  `selftest_feverwood_broodcampaign.py` (18 behaviour reads + 8 planted breaks); `run_selftests` 221/222
  (utinnipatches_dump only, env).

Not built, and why: **"the prison towns"** (no faction or settlement is named as one anywhere; the keeper extension
takes any FactionDef or town names once ruled); the **size** of the biggest young (the tank holds an ordinary
juvenile); a raised **buy-back price** (vanilla `PriceType` prices only the player's purchases; selling to a
trader needs a sell-price hook); the JawaBench `[Tool]` reads; restocking an emptied player tank.

