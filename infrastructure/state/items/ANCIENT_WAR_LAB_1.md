# ANCIENT_WAR_LAB_1 — the war lab beneath the propane lake, over the Impact Site

Owner rulings 2026-09-06 (`the_propane_lakes.md` §3 "The machine" and §8).

## spec
- **What it is**: the Rakatan-era war lab where the Assailants were first contained and
  studied — built AFTER the weapon was deployed and active, never part of the
  terramanufacture plan; directly over the **Impact Site** where the first infection
  occurred. Mutual learning, mutual destruction: every study taught the weapon.
- **Where**: on the Chill's sea floor under Umbra (`LIQUID_BIOMES_MAP_1` places
  the lake; this item places the lab within it). Reached by the ruled submerged
  adventure (the ship lowered into fuel) — great care against ignition from spacecraft
  interaction or anything extremely hot.
- **The dungeon**: shielding intact; lab fauna (the Slurrypede as prisoner-feeder);
  mechanoid/ancient guardians; the study records (what they learned, what it learned).
  Scene-composition skill applies; KCSG or the dungeon items' method.
- ⭐ **The ending**: plentiful ways to permanently change the map — ignition (thruster,
  dropped reactor core per wasteland §10 option 4, deliberate charge) turns the lake into
  **a massive fresh crater and a ripped-open lab, shielding intact**. This is a permanent
  map change on a frozen world: needs its own engine design (map/world mutation, save
  implications, the propane-lake tiles → crater tiles).
- ⭐ **RECONCILED (owner ruling, 2026-09-07)**: confirmed — this lab IS the wasteland
  §10 "sealed research station holding active Assailants". Owner, verbatim: *"The War
  Lab refers to the antipodal site beneath the propane lake on the night side, that's
  where the live assailants being studied trapped in the frozen wastes will happen."*
  The Assailants here are **live but contained/trapped specimens under study** — this
  reads as compatible with `the_propane_lakes.md` hard ban #8 ("study subject, never
  resident weapon-fauna"): live and dangerous if released, but never ambient roaming
  wildlife on the biome map. `wastes.md` §10 point 4 is updated to point here by
  name instead of re-describing a second station.
- ⭐ **2026-10-10 story sitting (owner)**: this lab IS the Assailant's one impact
  site and the flesh complex — the Rakata *"built the
  war lab over it, and eventually excavated a huge site around the impact crater"*
  (card 5; full quote canon.yml `assailant_reveal_arc.site_src`). Inside wait the
  original Assailants, fully armed, frozen mid-combat with the Rakatan experiments
  (cards 1–2). Ruled 2026-10-12: the Cradle strike and the player's dive are
  either/or, and the hook for going in is an ancient Rakatan hyperdrive that fits
  the Utinni; the breakout always starts, the specimen choice sets how bad
  (`dungeons_arc_spec.md` §2.1, §2.6). Since 2026-12-26 Archon's bomb is what ends the lab from outside, completely, and to take the drive lets the enemy out into the world, also when the bomb falls afterwards (`design/truestore/the_road_to_the_war_lab.md`). The specimen choices, the breakout and what a
  recovery leaves are designed (delegated, `dungeons_arc_spec.md` §2.10) and owed as a
  build (`WARLAB_BREAKOUT_BUILD_SEALS_HOLD_THE_LINE`). Owed: the Imperial garrison
  after an early blast (`WARLAB_GARRISON_BUILD_TWELVE_MEN_ON_GLASS`). This item owns the whole site since
  `ASSAILANT_WARLAB_BUILD_MERGE` folded the flesh dungeon in (`## folded build` below). Rulings recorded in
  `old-designs:design/Jawa/worldbuilding/biomes/the_propane_lakes.md` §8 (2026-10-10 amendment).
- ⛔ **NOT the same as** `SCALD_DARK_TOWER_1` (which is the Spire, owner 2026-10-10) (filed 2026-09-07, same sitting): the
  owner's "nearby lab concept" from earlier drafts was reborn as a **separate** dungeon
  — the dark tower at the Scald, the Rakatan's ground-based high command with control
  systems for the Rust Cathedral, holding *ocular warped* Assailants that pressed their
  way in from outside. Similar theme, different site, different item — do not merge.
- Naming per the tier grammar (`RUT_`/`RSW_`).
- ⭐ **SCOPED (research, 2026-09-07)**: the world-tile mutation is real and achievable
  — `Tile.PrimaryBiome` has a public setter, `Tile.ExposeData()` Scribes biome/
  elevation/etc. as plain values with no special-casing blocking a runtime write
  from surviving save/load (confirmed via decompiled `Source/RimWorld/Planet/Tile.cs`).
  Vanilla itself never rewrites a tile's biome mid-campaign (the only runtime
  per-tile-mutation precedent is `pollution`, a plain float via
  `WorldPollutionUtility.PolluteWorldAtTile`) — no config flip exists for this.
  This project's own `jawa/world_tile_set` + `jawa/world_commit` bridge tools
  (`src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchWorldTools.cs`)
  already prove the correct call sequence (`PrimaryBiome` write, then regenerate
  `WorldDrawLayer_Terrain/_Hills/_Landmarks/_Roads/_Rivers`, `FastTileFinder`,
  `WorldPathGrid`, `WorldReachability` caches) — but that tool is driven externally
  over the bridge RPC and **cannot fire itself from an in-game trigger**. Building
  this needs new companion-mod C# (a `QuestPart`/`CompDestroyed`/`GameComponent`
  hook on the ignition event) calling that SAME sequence in-process — new
  authoring work, not a config task, but low-risk since the sequence is already
  validated. Recommend splitting scope: local-map spectacle (fire, terrain swap,
  roof breach) for the 95% of player-visible payoff using routine, well-precedented
  map-damage machinery; the real world-tile mutation only for the permanent
  worldmap scar itself, likely a small tile count (propane lake's exact footprint —
  `LIQUID_BIOMES_MAP_1` closed 2026-09-06/07 without painting it, but it WAS
  owner-ruled and painted the next day, commit `a5020486e` 2026-09-08: 57 tiles,
  Umbra 29 / Ammonia Flats 28, live/frozen CSV confirms it — see `## criteria` and
  `WAR_LAB_CRATER_HOOK_1` for the full account. Do not fake the worldmap side only
  — that leaves a permanent discrepancy between what the map shows and what a save
  holds.

## build spec (FOUNDRY, 2026-09-08 — consolidated, follows the `dungeons_arc_spec.md`
pattern already used for `VAULT_DUNGEON_BUILD_1`)

**Technical route — confirmed, same pipeline as the vault/Assailant dungeons**: KCSG
via `jawa/kcsg_place` (`src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchKcsgTools.cs`),
authored as `KCSG.StructureLayoutDef`/`KCSG.SymbolDef` XML, `RUT_` tier. No new
placement C# needed for the dungeon itself — only the ignition→crater world-tile
mutation needs new code, split out below.

**Layout — three bands**, matching `wastes.md` §10's reconciliation (live,
contained specimens; never resident weapon-fauna):
1. **Approach (shielding intact)** — ancient Rakatan hull/shielding material, powered,
   dark but not breached; the submerged entry point.
2. **Lab interior** — `AA_Slurrypede` (confirmed live in the biome cast, prisoner-feeder
   bio-mechanoid) working its pens; lab guardians (mechanoid/ancient — reuse the vault
   type-① Forsaken Arsenal garrison roster, e.g. `Mech_Lancer`/`Mech_Centurion` per
   `RUT_Symbol_MechLancer`/`RUT_Symbol_MechCenturion` in
   `src/RimUtinni/VaultDungeons/Defs/SymbolDefs_Vaults.xml`; confirm final roster
   against `MECHANOID_BIOME_PRESENCE_REVIEW_1` at hand-finish rather than inventing a
   new one).
3. **Core** — the containment cells holding live, trapped Assailant specimens (never
   roaming; hard ban #8 in `the_propane_lakes.md` §6) plus the study records
   (terminal/archive prop — exact defName HELD, confirm at hand-finish; the payoff is
   informational/reveal-beat, not loot-ladder).

**Content palette still open** (do not invent — confirm at build time, same discipline
as the Assailant dungeon's held items): exact shielding wall/terrain defNames, the
study-records prop, and the frozen/live-Assailant containment prop. `AA_Slurrypede`'s
`PawnKindDef` name is assumed identical to its ThingDef (`AA_Slurrypede`) per Alpha
Animals convention — confirm before the real `SymbolDef` is written.

**Illustrative skeleton** — proves the grid format against this dungeon's specific
palette (not shippable, no wall/props defNames committed yet):
```xml
<Defs>
  <KCSG.StructureLayoutDef>
    <defName>RUT_WarLab_ApproachBand_Skeleton</defName>
    <spawnConduits>false</spawnConduits>
    <layouts>
      <li>
        <li>Wall,Wall,Wall,Wall,Wall,Wall,Wall,Wall</li>
        <li>Wall,.,.,.,.,.,.,Wall</li>
        <li>Wall,.,RUT_Symbol_MechLancer,.,.,.,.,Wall</li>
        <li>Wall,.,.,.,.,.,.,Wall</li>
        <li>Wall,.,.,.,.,AA_Slurrypede,.,Wall</li>
        <li>Wall,.,.,.,.,.,.,Wall</li>
        <li>Wall,Wall,Wall,Wall,Wall,Wall,Wall,Wall</li>
      </li>
    </layouts>
  </KCSG.StructureLayoutDef>
</Defs>
```
`Wall` is a vanilla placeholder standing in for the still-unconfirmed shielding
material; `AA_Slurrypede` used as a bare-thing placeholder pending the same
`KCSG.SymbolDef`+`pawnKindDef` indirection the vaults use for live pawns (§3.9 of
`dungeons_arc_spec.md` — never a bare ThingDef for a pawn in the real build).

**Ending split (per the existing SCOPED note above)**: the ignition→crater world-tile
mutation is filed as its own item, `WAR_LAB_CRATER_HOOK_1` — new companion C# (a
`QuestPart`/`CompDestroyed`/`GameComponent` hook calling the same `PrimaryBiome`-write
+ cache-regenerate sequence `jawa/world_tile_set`/`jawa/world_commit` already prove —
`src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchWorldTools.cs`) — no
longer blocked: the propane lake's tile footprint IS frozen (57 tiles, Umbra 29 /
Ammonia Flats 28, painted `a5020486e` 2026-09-08, live/frozen CSV confirms it).
`LIQUID_BIOMES_MAP_1` closed 2026-09-06/07 without painting it, but the paint
landed the next day and `WAR_LAB_CRATER_HOOK_1` records the unblock (`rimflow
unblock`, 2026-09-11) — see that item for the full account.

## criteria
- [x] Three-band layout authored as `KCSG.StructureLayoutDef`(s) with real (not
  placeholder) shielding/prop defNames, proven on a quicktest by LOOKING
  (`take_screenshot`) per the vault quicktest-proven bar (`dungeons_arc_spec.md` §3.7).
  **DONE 2026-09-13**: `jawa/kcsg_place` (layoutType=structure, rect 95,95,61,61) on
  a fresh `warlab` 12-mod quicktest, screenshot
  `Transient/ancient_war_lab/warlab_quicktest_proof_2026-09-13.png` (gone from disk; last copy in git at 88188e2b20) — three
  concentric bands read clearly (approach ring / lab-interior ring / core room),
  doors between bands visible.
- [x] `AA_Slurrypede` present as lab fauna via a `KCSG.SymbolDef`+`pawnKindDef`
  (never a bare ThingDef for a live pawn). **CONFIRMED live**: 2×`AA_Slurrypede`
  spawned inside the lab-interior band, faction null, `intelligence: Animal`
  (`jawa/list_pawns`).
- [x] Before the wake, the only guardians are the mechanoid/ancient last watch, and no
  flesh pawn exists (hard ban #8, `the_propane_lakes.md` §6; who stands where and when:
  `dungeons_arc_spec.md` §2.3) — no Assailant fauna roams; live specimens exist
  only as sealed containment props/props-with-pawn, never a spawned hostile faction,
  until the breakout his 2026-10-10 card 3 ruling puts on this map (`dungeons_arc_spec.md` §2.10).
  **CONFIRMED live**: 2×`Mech_Lancer` + 2×`Mech_Centurion`, faction "Kiliri
  Mechhive", `hostile: true`, `isMechanoid: true`; zero Assailant-kind pawns in the
  spawn (`jawa/list_pawns` census of the full placed structure).
- [ ] Reachable only via the submerged route (ship lowered into fuel) — no ordinary
  overland entrance. **STILL OPEN**: `RUT_WarLabSite` (`gravShipsCanLandOn=false`)
  is authored but was never sited on an actual world tile this pass — proving this
  needs the real world-tile siting (propane lake, Umbra, over the Impact Site) plus
  whatever mechanism actually gates a caravan from walking in overland, which does
  not exist as a built mechanism yet. `LIQUID_BIOMES_MAP_1`'s footprint IS frozen
  now, so this is unblocked to attempt, just not attempted this pass.
- [ ] Ignition/crater ending is NOT built here — tracked separately in
  `WAR_LAB_CRATER_HOOK_1`. No longer blocked on `LIQUID_BIOMES_MAP_1` (closed
  2026-09-07); that item's own C# is wired and deployed (08b909d33) but its live
  ignition/save-load/world_commit quicktest is still owed — not attempted this
  pass (needs a world tile that actually carries `RUT_PropaneLake`, which a fresh
  quicktest world does not; the campaign's own frozen world does).

## folded build (from `ASSAILANT_DUNGEON_BUILD_1`, `ASSAILANT_WARLAB_BUILD_MERGE` 2026-11-01)

The flesh dungeon is this lab, so its unbuilt work lives here. Gate order and who stands where:
`dungeons_arc_spec.md` §2.3, nowhere else. Bands, palette and text: §2.4, §2.5, §2.8.

- [ ] **Socket.** A `RUT_VaultHeart`-pattern refuelable taking one `AIPersonaCore`, at the inner
  wall of the approach band, wired as a QuestNode + map signal (§2.7). Seating it sets a one-way
  wake state and starts the 15-day clock of §2.10.
- [ ] **Sealed inner wall.** The layout's doors into the interior stay shut until the wake.
  `gen_war_lab_layout.py` today spawns the interior guardians live with no seal.
- [ ] **Flesh guardians.** The 70-row palette (`blanket: keep-for-dungeon`, §2.5, not a menu to
  re-curate) as stasis dressing before the wake and live hostiles after it, this site map only.
  `DeadColumnMod`, `Trispike` and `Metalhorror` appear nowhere else in the campaign;
  `AA_BlackDefiler` present on its turret assignment.
- [ ] **Pale Geonosian turret reskin.** New art, visually distinct from Hive turrets on sight.
- [ ] **Quicktest end to end by state reads:** dormant on arrival, no guardian met before the
  socket, seating the core flips it, the reveal beat fires.
- [ ] **Register guard:** no ambient tyranny content pre-reveal; the Assailant is never named,
  never sympathetic.
- [ ] **Reveal-beat letters** (§2.8 draft) fire on entering and looting the core.
- [ ] **Site committed to the real world** at the one painting.

⛔ Do not weld this site to the Abyss (`03_deep_history.md`: *"two alien facts are richer than one
explained one"*).

## Watch out
🔶 Same discipline as the sibling dungeons in `dungeons_arc_spec.md`: this stays
`doing`, not closed, until the real (non-placeholder) content palette is confirmed and
the site can be committed to the world (the propane-lake footprint is already
frozen — see `## criteria` above — so this no longer waits on that). Do not close
on a solo placeholder-content pass.

## verify
Lab placed and reachable via the submerged route in a test map; ignition triggers
produce the crater state; the crater persists across save/load; screenshots for the
owner.
