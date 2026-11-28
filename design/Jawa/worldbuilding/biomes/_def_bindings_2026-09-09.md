# Biome/def binding table — work-packet prep for the fauna/flora assignment pass

_Regenerated 2026-09-20 from `world/ASHKARR_WORLDMAP_tiles.csv` (21,872 tiles,
27 distinct painted biomes), parsed with Python's `csv` module; the `def` and
`tiles` columns are that parse and the `wildAnimals owner` column is a parse of
every `BiomeDef` in `src/**/Defs/**/*.xml` plus every `<xpath>` in the patch
files. The sheet and §10 columns are unchanged human knowledge from the
2026-09-09 compilation._

⚠️ **The painted CSV is ONE instrument.** A live world read is the confirming
instrument and has not been run. `GRASSLANDS_TILES_CSV_STALE_1` is open against
this very CSV on `ZBiome_Grasslands` — that is the one row it bites.

🔑 **Every painted biome has exactly one row and every row carries painted
ground**; the tile column sums to 21,872.

## 1. Def → sheet → §10 → wildAnimals owner

| def | tiles | sheet | §10 "Bestiary sorts"? | wildAnimals owner |
|---|---:|---|---|---|
| `RUT_Desert` | 2390 | `design/concepts/LongShade/rewrite_choices.md` (old Long Shade sheet; deleted 2026-11-28) | no (§10 = "Implementation", not bestiary) | own def file: `src/RimUtinni/UtinniPatches/Defs/BiomeDefs/RUT_Desert.xml`, FROZEN 2026-09-24 (`LONGSHADE_RM_MOD_BUILD_1`) — carries the world until Phase B's repaint; content lives in `src/RimMandrake/LongShade/Defs/BiomeDefs/RM_LongShade.xml` (`mandrake.rm.longshade`, "the Long Shade") now |
| `RUT_ExtremeDesert` | 3969 | `design/concepts/Stillsand/rewrite_choices.md` (old Stillsand Dune Sea sheet; deleted 2026-11-28) + `design/concepts/Stillsand/rewrite_choices.md` (old Stillsand Deep Desert sheet; deleted 2026-11-28; §6 kept verbatim in design/concepts/Stillsand/old_text_carried_2026-11-28.md) (ONE merged roster, R22) | no (neither sheet) | own def file: `src/RimUtinni/UtinniPatches/Defs/BiomeDefs/RUT_ExtremeDesert.xml` |
| `RUT_Umbra` | 2531 | `the_propane_lakes.md` (the antistellar cap the sheet names "Umbra") | no | own def file: `src/RimUtinni/UtinniPatches/Defs/BiomeDefs/RUT_Umbra.xml` |
| `RUT_TheRot` | 2204 | `design/concepts/TheRot/rewrite_choices.md` (old Rot sheet; deleted 2026-11-28; §7b kept verbatim in design/concepts/TheRot/old_text_carried_2026-11-28.md) | no | own def file: `src/RimUtinni/UtinniPatches/Defs/BiomeDefs/RUT_TheRot.xml`, FROZEN 2026-09-24 (`THEROT_RM_MOD_BUILD_1`) — carries the world until Phase B's repaint; content lives in `src/RimMandrake/TheRot/Defs/BiomeDefs/RM_TheRot_Biome.xml` (`mandrake.rm.therot`) now — CORRECTED: this row previously named both the def and the file path `RM_TheRot`, which does not exist under RimUtinni; the live file is `RUT_TheRot.xml` and the live defName is still `RUT_TheRot` |
| `RUT_Wasteland` | 1853 | `wasteland.md` | no (§10 = "Campaign hooks") | own def file: `src/RimUtinni/UtinniPatches/Defs/BiomeDefs/RUT_Wasteland.xml`, FROZEN 2026-09-24 (`WASTELAND_RM_MOD_BUILD_1`) — carries the world until Phase B's repaint; content lives in `src/RimMandrake/Wasteland/Defs/BiomeDefs/RM_Wasteland_Biome.xml` (`mandrake.rm.wasteland`) now |
| `RUT_NightsideIce` | 1506 | `nightside_ice.md` | no (§10 = "The door — occupied") | own def file: `src/RimUtinni/UtinniPatches/Defs/BiomeDefs/RUT_NightsideIce.xml`, FROZEN 2026-09-24 (`NIGHTSIDEICE_RM_MOD_BUILD_1`) — carries the world until Phase B's repaint; content lives in `src/RimMandrake/NightsideIce/Defs/BiomeDefs/RM_NightsideIce.xml` (`mandrake.rm.nightsideice`) now |
| `RUT_Abyss` | 1135 | `design/concepts/Abyss/rewrite_choices.md` (old Abyss sheet; deleted 2026-11-28) | no | own def file: `src/RimUtinni/UtinniPatches/Defs/BiomeDefs/RUT_Abyss.xml` |
| `RUT_BlueDesert` | 1029 | `design/concepts/BlueDesert/rewrite_choices.md` (old Blue Desert sheet; deleted 2026-11-28) | no | FROZEN 2026-09-25 (`BLUEDESERT_RM_MOD_BUILD_1`) at `src/RimUtinni/UtinniPatches/Defs/BiomeDefs/RUT_BlueDesert.xml` — carries the world unchanged until the terminal paint. Content (4 `wildAnimals` + 6 `wildPlants` rows) now lives in `mandrake.rm.bluedesert` (`src/RimMandrake/BlueDesert/Defs/BiomeDefs/RM_BlueDesert.xml`); `Vapaad` rides `WildAnimals_BlueDesert.xml` |
| `RUT_CrackedLands` | 970 | `design/concepts/CrackedLands/rewrite_choices.md` (old Cracked Lands sheet; deleted 2026-11-28) | **YES** — §10 "The bestiary sorts — a fauna divided by TIME, not space" | own def file: `src/RimUtinni/UtinniPatches/Defs/BiomeDefs/RUT_CrackedLands.xml` |
| `RUT_AridShrubland` | 628 | `design/concepts/LeaningScrub/rewrite_choices.md` (old Leaning Scrub sheet; deleted 2026-11-28) | no | own def file: `src/RimUtinni/UtinniPatches/Defs/BiomeDefs/RUT_AridShrubland.xml` |
| `RM_TwilightSea` | 607 | `terminator_sea.md` (surface); `the_twilight_deep.md` (bottom) — **both claim it, see flag below** | no on either | own def file: `src/RimMandrake/TerminalBiomes/Defs/BiomeDefs/RM_TwilightSea.xml` |
| `RUT_Cauldron` | 546 | `design/concepts/Cauldron/rewrite_choices.md` (old Cauldron sheet; deleted 2026-11-28) | no | own def file: `src/RimUtinni/UtinniPatches/Defs/BiomeDefs/RUT_Cauldron.xml` (renamed from `RUT_PoisonForest` 2026-09-30, `CAULDRON_FULL_RENAME_1`, question-card decision — live tiles ride to the paint-once-at-the-end repaint) |
| `RM_GreySea` | 472 | `terminator_sea.md` (surface); `the_grey_deep.md` (bottom) — **both claim it, see flag below** | no on either | own def file: `src/RimMandrake/TerminalBiomes/Defs/BiomeDefs/RM_GreySea.xml` |
| `RM_TheScald` | 312 | `the_scald.md` | no | own def file: `src/RimMandrake/TerminalBiomes/Defs/BiomeDefs/RM_TheScald.xml` |
| `RUT_RustCathedral` | 236 | `the_rust_cathedral.md` | no | own def file: `src/RimUtinni/UtinniPatches/Defs/BiomeDefs/RUT_RustCathedral.xml` |
| `RUT_Greentide` | 235 | `design/concepts/Greentide/rewrite_choices.md` (old Greentide sheet; deleted 2026-11-28) | no | own def file: `src/RimUtinni/UtinniPatches/Defs/BiomeDefs/RUT_Greentide.xml` |
| `RUT_WeepingStones` | 223 | `design/concepts/WeepingStones/rewrite_choices.md` (old Weeping Stones sheet; deleted 2026-11-28; §12 and the claim law kept verbatim in design/concepts/WeepingStones/old_text_carried_2026-11-28.md) | **YES** — §10 "The bestiary — who comes to the water" (bestiary-content, titled slightly differently than "sorts" but is the enrichment-pass §10) | own def file: `src/RimUtinni/UtinniPatches/Defs/BiomeDefs/RUT_WeepingStones.xml` |
| `ZBiome_Grasslands` | 222 | `the_pyrelands.md` | no | **donor mod only — no local override.** Our only local ops on it REMOVE duplicates (`AnimalBiomeDuplicates_Fix.xml`, `ZZZ_BiomeWildAnimalDuplicates_Generated.xml`). 🔴 `WildAnimals_Pyrelands.xml` wires the ruled roster into `RM_FE_Pyrelands` (0 painted tiles), not here — `PYRELANDS_WRONG_BIOME_DEF_1` |
| `RUT_Contagion` | 179 | `design/concepts/Contagion/rewrite_choices.md` (old Contagion sheet; deleted 2026-11-28) | no | FROZEN 2026-09-25 (`CONTAGION_RM_MOD_BUILD_1`) at `src/RimUtinni/UtinniPatches/Defs/BiomeDefs/RUT_Contagion.xml` — carries the world unchanged until the terminal paint. Content (11 `wildAnimals` + 10 `wildPlants` rows) now lives in `mandrake.rm.contagion` (`src/RimMandrake/Contagion/Defs/BiomeDefs/RM_Contagion.xml`); zero Star Wars rows exist in the roster, so no `WildAnimals_Contagion.xml` patch was needed |
| `RUT_Webwork` | 161 | `design/concepts/Webwork/rewrite_choices.md` (old Webwork sheet; deleted 2026-11-28) | no | FROZEN 2026-09-25 (`WEBWORK_RM_MOD_BUILD_1`) at `src/RimUtinni/UtinniPatches/Defs/BiomeDefs/RUT_Webwork.xml` — carries the world unchanged until the terminal paint. The sibling `RM_Webwork` (`src/RimMandrake/Webwork/Defs/BiomeDefs/RM_Webwork_Biome.xml`) does NOT inherit this twin's content yet — it ships a vanilla-only placeholder pending `WEBWORK_FLORA_ROSTER_1`/`WEBWORK_FAUNA_ROSTER_1`; the frozen twin's 4 Star Wars `wildAnimals` rows ride `WildAnimals_Webwork.xml` as a Utinni patch onto `RM_Webwork` in the meantime |
| `RUT_Slime` | 96 | `design/concepts/GelatinousSlime/rewrite_choices.md` (old Slime sheet; deleted 2026-11-28) | no | FROZEN 2026-09-25 (`GELATINOUSSLIME_RM_MOD_BUILD_1`) at `src/RimUtinni/UtinniPatches/Defs/BiomeDefs/RUT_Slime.xml` — carries the world unchanged until the terminal paint. The survivor `RM_GelatinousSlime` (`src/RimMandrake/GelatinousSlime/Defs/BiomeDefs/GelatinousSlime.xml`) does NOT inherit this twin's content — it ships its own separate, richer, donor-free flora/fauna/kit (§10 ruled no donor merge, twice over) |
| `RUT_Miasma` | 93 | `design/concepts/Miasma/rewrite_choices.md` (old Miasma sheet; deleted 2026-11-28) | no | FROZEN 2026-09-25 (`MIASMA_RM_MOD_BUILD_1`) at `src/RimUtinni/UtinniPatches/Defs/BiomeDefs/RUT_Miasma.xml` — carries the world unchanged until the terminal paint. Content (11 inline `wildAnimals` + 4 `wildPlants` rows, plus its six-mechanic kit) now lives in `mandrake.rm.miasma` (`src/RimMandrake/Miasma/Defs/BiomeDefs/RM_Miasma.xml`); the 17 genuine Star Wars `wildAnimals` rows ride `WildAnimals_Miasma.xml` as a Utinni patch instead |
| `RUT_Scarlands` | 90 | `design/concepts/Warscar/rewrite_choices.md` (old Warscar sheet; deleted 2026-11-28; §§GM kept verbatim in design/concepts/Warscar/old_text_carried_2026-11-28.md) | no | own def file: `src/RimUtinni/UtinniPatches/Defs/BiomeDefs/RUT_Scarlands.xml` |
| `RM_TheChill` | 57 | `the_propane_lakes.md` (the lake proper; `RUT_Umbra` is the cap it sits under) | no | own def file: `src/RimMandrake/TerminalBiomes/Defs/BiomeDefs/RM_TheChill.xml` — 3 `wildAnimals` + 6 `wildPlants` rows since `BLUE_DESERT_LIFE_AUTHORING_1` (done 2026-09-21; re-read 2026-09-23) |
| `RUT_TheForge` | 44 | `design/concepts/TheForge/rewrite_choices.md` (old Forge sheet; deleted 2026-11-28; §6 and §8 kept verbatim in design/concepts/TheForge/old_text_carried_2026-11-28.md) — one sheet, one massif | no | own def file: `src/RimUtinni/UtinniPatches/Defs/BiomeDefs/RUT_TheForge.xml` |
| `RUT_FeverWood` | 43 | `design/concepts/FeverWood/rewrite_choices.md` (old Fever Wood sheet; deleted 2026-11-28) | no | own def file: `src/RimUtinni/UtinniPatches/Defs/BiomeDefs/RUT_FeverWood.xml` |
| `RUT_Sump` | 41 | `design/concepts/TheSump/rewrite_choices.md` (old Sump sheet; deleted 2026-11-28) | no | FROZEN 2026-09-25 (`THESUMP_RM_MOD_BUILD_1`) at `src/RimUtinni/UtinniPatches/Defs/BiomeDefs/RUT_Sump.xml` — carries the world unchanged until the terminal paint. Content (4 `wildAnimals` + 1 `wildPlants` row, plus its S1-S6 kit) now lives in `mandrake.rm.thesump` (`src/RimMandrake/TheSump/Defs/BiomeDefs/RM_TheSump_Biome.xml`); `RSW_Hssiss` rides `WildAnimals_Sump.xml` as a Utinni patch instead |

**§10 tally: 2 of the 27 painted defs sit under a sheet with an enriched bestiary
§10** (`RUT_CrackedLands`/`design/concepts/CrackedLands/rewrite_choices.md` (old Cracked Lands sheet; deleted 2026-11-28), `RUT_WeepingStones`/`design/concepts/WeepingStones/rewrite_choices.md` (old Weeping Stones sheet; deleted 2026-11-28; §12 and the claim law kept verbatim in design/concepts/WeepingStones/old_text_carried_2026-11-28.md) —
the two "worked examples" `README_BIOME_GRAMMAR.md` itself names for the
enrichment pass). Every other sheet's numbered §10, where one exists at all
(`design/concepts/LongShade/rewrite_choices.md` (old Long Shade sheet; deleted 2026-11-28), `nightside_ice.md`, `wasteland.md`, `wreck_fields.md`), is a
differently-purposed section, not a bestiary.

**wildAnimals ownership, MEASURED 2026-09-20.** 26 of the 27 painted defs
declare `wildAnimals` directly in their own
`src/RimUtinni/UtinniPatches/Defs/BiomeDefs/<def>.xml`; no patch file
wholesale-replaces any of them. `ZBiome_Grasslands` is the sole donor def and
has no local override. Two of the 26 declare an EMPTY `<wildAnimals />` —
`RUT_BlueDesert` (1,029 tiles) and `RM_TheChill` (57) — so 1,086 painted
tiles currently have no cast.

🔑 **How each row's def was established.** The row's SHEET was looked up in
`README_BIOME_GRAMMAR.md`'s progress table, which states the owner-given biome
NAME for that sheet; that name was matched against the live def's `<label>`
(`design/concepts/TheRot/rewrite_choices.md` (old Rot sheet; deleted 2026-11-28; §7b kept verbatim in design/concepts/TheRot/old_text_carried_2026-11-28.md) → "the Rot" → `RM_TheRot`; `design/concepts/CrackedLands/rewrite_choices.md` (old Cracked Lands sheet; deleted 2026-11-28) → "the Cracked
Lands" → `RUT_CrackedLands`; `design/concepts/BlueDesert/rewrite_choices.md` (old Blue Desert sheet; deleted 2026-11-28) → "Blue Desert" →
`RUT_BlueDesert`). Tile-count identity corroborated but never decided. Per-row
working: `Transient/biome_bindings_regen_20260920.md`.

## 2. Flags

- **RM_TwilightSea and RM_GreySea are each claimed by two sheets.** `terminator_sea.md`
  defines the surface/open-water ecology for both seas; `the_twilight_deep.md` and
  `the_grey_deep.md` each define that same def's SEA-BOTTOM ecology (design done,
  🔵 implementation deferred to the diving mods per `README_BIOME_GRAMMAR.md`'s own
  progress table). This reads as intentional layering (surface sheet + bottom sheet
  per sea), not a collision — but it means the def's `wildAnimals` roster is not
  fully specified by any ONE sheet; the assignment pass needs both per sea.
- **fall_line.md, `design/concepts/LanternDeeps/rewrite_choices.md` (old Lantern Deeps sheet; deleted 2026-11-28), wreck_fields.md, assailant_weapon_remnants.md**
  are deliberately unbound to any painted def (injection layers / dissolved-and-
  reabsorbed / not-a-biome rulings) — not gaps, per the task's own framing.
- No sheet was found naming zero def or two sheets colliding on one def other than
  the twilight/grey-sea case above.

## 3. The five standing questions

**1. Offline def dump — plants.** `src/RimMandrake/Utils/refresh.py`'s `D_DUMP`
resolves (via `game_paths.newest_capture()`) to
`/mnt/c/Users/Mandrake/AppData/LocalLow/Ludeon Studios/RimWorld by Ludeon
Studios/DefDump/captures/<latest-id>/` (currently `2026-09-09T01-54-07Z`,
CONFIRMED to exist on disk). There is **no `PlantDef.json`** — RimWorld plants are
`ThingDef` rows (`thingClass`/`category=Plant`) living inside `defs/ThingDef.json`,
which is **385 MB** (CONFIRMED via `du -h`, not opened whole per the
measuring-large-artifacts rule). `manifest.json.defCounts.ThingDef = 25,812`
(CONFIRMED) — that is ALL ThingDefs, not plants specifically; a plant-only count
needs a real instrument (`measure`), which is **not installed/on PATH in this
environment** (`which measure` → not found) — **UNMEASURED**. A `defs.sqlite`
derived index sits beside the dump (`DefDump/defs.sqlite`, tables
`defs`/`def_flags`/`def_tags`) but I did not validate its plant-filter query
against a known answer, so any count from it would be UNCERTAIN, not CONFIRMED —
not used here. **The actual usable plant candidate pool already exists**, separate
from the dump: `design/Jawa/mods/plant_pool.csv`, **670 lines = 669 plant rows**
(CONFIRMED via `wc -l`), columns include defName/label/mod/growDays/temp
tolerances/sowTags/texPath; it is the `POOL` constant read by
`design/Jawa/mods/biome_flora.py`. This is the pool the assignment pass should use.

**2. `creature_register_rows.json`.** Path:
`design/Jawa/worldbuilding/review/creature_register_rows.json`. Structure is
`{"meta": {...14 keys}, "rows": [...]}`. **`len(rows) == 1165`** (CONFIRMED by
`json.load` + `len()`) — matches `_assignment_prep.md`'s stated "1,165 rows,
595-mod dump 2026-09-05, calibration PASSED" claim exactly.

**3. `biome_flora.py` FAMILIES.** Yes — it is a **two-level** dict (MEASURED
2026-09-20 via `ast.literal_eval` of the module's AST): **5** top-level
narrative-category keys, holding **20** distinct BiomeDef defName keys, all of
them painted `RUT_*`/`ZBiome_Grasslands` defs: `RUT_AridShrubland,
RUT_Contagion, RUT_CrackedLands, RUT_Desert, RUT_ExtremeDesert, RUT_FeverWood,
RUT_Abyss, RUT_Greentide, RUT_Miasma, RUT_Cauldron, RUT_Scarlands,
RUT_Slime, RUT_Sump, RUT_TheForge, RM_TheRot, RUT_Umbra, RUT_Wasteland,
RUT_Webwork, RUT_WeepingStones, ZBiome_Grasslands`. The other **7** painted
defs are in the module's own `PLANTLESS` set on purpose — `RUT_NightsideIce,
RUT_BlueDesert, RUT_RustCathedral, RM_TwilightSea, RM_GreySea, RM_TheScald,
RM_TheChill`. 20 + 7 = 27: **there is no flora gap.** ⚠️ FOUNDRY was
mid-edit on this file when it was measured, so re-measure before acting on the
weights; the key SET is what matters here. (`PLANTLESS` also now carries
`RM_NightsideIce` — `NIGHTSIDEICE_RM_MOD_BUILD_1`'s new standalone mod's own
defName, 0 tiles, not one of the 27 painted defs — so the 7/20/27 counts above
are unaffected.)

**4. De-dup union machinery (`BIOME_DUPLICATES_STILL_LIVE_1`).** Generated file:
`src/RimUtinni/UtinniPatches/Patches/AnimalBiomeDuplicates_Generated.xml`
(header: "GENERATED - do not hand-edit. Regenerate with `biome_animal_conflicts.py`,
flag `xml`"). Generator script: **`src/RimMandrake/Utils/biome_animal_conflicts.py`**
(CONFIRMED, `grep -rl` hit). It fixes the double-registration bug where an animal
listed by both a biome's `wildAnimals` and its own `race.wildBiomes` throws in
`BiomeDef.CommonalityOfAnimal()`'s dictionary Add — always removing the ANIMAL
side. Companion hand-written file (still correct, not superseded):
`AnimalBiomeDuplicates_Fix.xml` in the same directory.

**5. `EARTH_FAUNA_EXCLUDED.txt`.** Path: `design/Jawa/fauna/EARTH_FAUNA_EXCLUDED.txt`.
**129 total lines / 85 non-blank/non-comment content lines** (CONFIRMED via `wc -l`
and a `^[A-Za-z]` count). ⚠️ Its own header is a live caveat, not just data: "KNOWN
GAP … RETEXTURES OF BANNED ANIMALS ARE NOT BANNED" — the list is Core/Odyssey
defNames only; reskinned Earth animals under mod-prefixed defNames (its own cited
examples: `GRimTortoise`, `GRimCobra`) pass straight through it. Relevant to this
packet: any def-bindings-driven cast pass should NOT treat this file as a complete
denylist (matches the `defname-denylists-miss-retextures` lesson already on file).
