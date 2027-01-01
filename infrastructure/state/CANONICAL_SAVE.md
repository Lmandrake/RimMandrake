# The canonical savegames

**The canonical start, what tools load by default:
`ASHKARR_KILN_2026-12-31.rws`**, the value of `planet.start_savegame` in
`infrastructure/state/canon.yml` (since 2026-11-26: R3 with its biome layer re-stamped, `BIG_REPAINT_FINISH_ONCE_AND_FOR_ALL`;
R3 itself was the start by owner card 2026-10-25, last section below). This doc's frozen
block is the owner's 09-12 record, a different file, which is no longer `planet.start_savegame`.

## What the companion guards (a program reads this)

`src/RimMandrake/Utils/canonical_saves.py` makes the companion's list from this document. The list is every line of the
block below, and every complete `.rws` file name that this document writes. A line that ends with `*` is the start of a name.
When a new save becomes canonical, add its name here and run `python3 src/RimMandrake/Utils/canonical_saves.py write`.
`./publish` refuses when the list and this document differ. To work on a canonical save, load a copy under another name.
Do not write the `.rws` name of a test save in this document. Rules: `design/specs/2026-11-23-canonical-save-guard/boundary.md`.

```guard
ASHKARR_KILN_2026-12-31
ASHKARR_KILN_SMALL_2026-12-31
ASHKARR_NAMES_2026-12-31
ASHKARR_NAMES_SMALL_2026-12-31
ASHKARR_DEV_START_2026-10-21_REPAINT
ASHKARR_DEV_START_2026-10-20_PARITY_QUIET_R3
CANONICAL_*
```

## The frozen record

```
frozen:        true
frozenOn:      2026-09-12
frozenBy:      owner
```

**File**: `CANONICAL_ASHKARR_START_2026-09-12.rws`, in the live Saves folder —
`C:\Users\Mandrake\AppData\LocalLow\Ludeon Studios\RimWorld by Ludeon Studios\Saves\CANONICAL_ASHKARR_START_2026-09-12.rws`.
Not tracked in git (a savegame is a binary/XML blob, not source — this doc is
the provenance record CLAUDE.md's Transient rule asks for). It is
`planet.frozen_record_savegame` in `infrastructure/state/canon.yml`, which carries
its full provenance.

**frozenMeaning**: the frozen world with the player start on it (The Utinni at
tile 17007 with the Five Founders). Owner, 2026-09-12 10:20: *"record this save
game as the new canonical frozen start savegame"*. **Do not
`rimworld/save_game {"saveName": "CANONICAL_ASHKARR_START_2026-09-12"}` over
this file** without the owner's say-so — that silently discards this checkpoint,
the same way any other frozen artifact's generator would.

**The name stays `CANONICAL_ASHKARR_START_2026-09-12` even on a later resave or
in-place edit** — it is the established identity, not a "date last written"
stamp (the live file's mtime is later than its name). Every edit so far backed
up the live file first (`.rws.bak-pre-<change>-<date>`, in the Saves folder),
confirmed the backup's size, then wrote, then stat'd BOTH files — the live
file's mtime and a size delta, never the tool's self-reported `sizeBytes`
(`rimbridge` skill: `saveName` has been measured to silently overwrite the
wrong slot before).

**To unfreeze**: the owner says to update the canonical checkpoint again.
Then: back up the current file the same way, re-save under this same name,
verify by stat, and update `frozenOn` above (or drop this file's frozen
status entirely if the owner says the doctrine itself is retired).

## Backup chain

The backups sit beside it as `CANONICAL_ASHKARR_START_2026-09-12.rws.bak-*`;
list the Saves folder for the current set rather than trusting a copy here.

## The earlier save

`CANONICAL_ASHKARR_2026-09-09.rws` (the world before the player start existed
on it, last resaved after the 2026-09-10 gravship thruster-bay repair) was
superseded as canon by the start save on 2026-09-12. It is kept, with one `.bak`,
in `Saves/_cleanup_archive_2026-09-14/` (measured 2026-10-15), never loaded as canon.

## Which save is current — the repaint, 2026-11-26

**Current world save: `Saves\ASHKARR_KILN_2026-12-31.rws`** (13,165,293 bytes, sha256 `1616ba354fbbf7ee…`; repo copy in `world/`; small-list twin `ASHKARR_KILN_SMALL_2026-12-31.rws`): the save before it with the Kiln and its sign. `infrastructure/state/canon.yml` names it, and each new debug colony of a walk gets this planet from there (`design/specs/2026-12-31-planet-in-every-walk/boundary.md`).

**The save before it: `Saves\ASHKARR_NAMES_2026-12-31.rws`** (13,165,519 bytes, sha256 `8720a64e7558ea0b…`, written 2026-12-31 12:54 PST; repo copy in `world/`; small-list twin `ASHKARR_NAMES_SMALL_2026-12-31.rws`). His word, 2026-12-31: "Please modify the map directly, right now, save it, and push."

**The save before those: `Saves\ASHKARR_DEV_START_2026-10-21_REPAINT.rws`** (13,496,280 bytes, sha256 `b0c4267321fc42c3…`,
written 2026-12-05 22:45 PST on ArchBig; repo copy `world/ASHKARR_DEV_START_2026-10-21_REPAINT.rws`, byte-identical).
On 2026-12-05 the one empty `<li Class="VREArchon.GameComponent_TranscendentPawns">` game component (9 lines, 331 bytes;
empty `innerList` and `listOfPawnsThatDied`) was stripped offline, on the Conductor's decision on
`RIMMANDRAKE_REPAIR_THREE_CONTENT_REDS_WITHOUT_WRECKED_MACHINES`. Nothing else changed: the new file is the old file less
those bytes. `selftest_vre_xeno_mods_retired.py` reads PASS on ArchBig's Saves (red before). One load of a copy under a test
name on ArchBig's 17-mod RimWorld 1.7 list reached Playing with 0 lines that name VREArchon; the unstripped backup, loaded
the same way, logged `Could not find class VREArchon.GameComponent_TranscendentPawns`. Logs:
`D:\ClaudeWork\scratch\strip_vrearchon_load_2026-12-05\Player.load3.log` and `Player.control.log`. The file before it,
13,496,611 bytes, sha256 `bf6040b7382a52f4…`, written 2026-11-26 22:25 PST, is `…REPAINT.rws.bak-pre-drop-VREArchon-component-2026-12-05`
beside it and in `D:\ClaudeWork\backups\saves_pre_drop_vrearchon_2026-12-05\`. That one is R3 (sha256 `0a4f2eee6338ad34…`, unchanged, still guarded) with its biome layer re-stamped by
`src/RimMandrake/Utils/remake/repaint_stamp.py --apply` from `world/repaint_2026-10-21/tiles_biome.csv`: the 1,853 tiles of
`RM_Wasteland` now read `RM_Wastes` and the 1,506 tiles of `RM_NightsideIce` read `RM_SleepingIce` (in R3 those 3,359 tiles
held two hashes that no current def has). The Scald's 312 tiles took the ruled temperature
(`world/repaint_2026-10-21/scald_temperature.csv`, owner card 2026-10-22). The game loaded a byte copy of R3 under another name
on R3's own 325-mod list (7 ids not installed, so the save lists 318). Every bar of the stamp held: dry import with no
unknown biome, 21,872 tiles applied and validated with 0 mismatches, mutators audit 0 offenders, 71 labels.
Offline: `repaint_biomes.py verify-save --canon` PASS on both copies; census 0 unresolved, 0 not ours; `banned_factions.py
check-save` PASS; things 6,604 and pawns 22, the same as R3. One load of it on ArchBig (log
`D:\ClaudeWork\rimmandrake\scratch\Player.repaint_reload_ArchBig_2026-11-26.log`) reached the map with 0 "Could not load
reference" lines (R3: 7) and 0 abstract-class errors (R3: 11). The first exception after the load line is the pre-existing
`Could not do PostLoadInit on RimWorld.RitualOutcomeEffectWorker_FromQuality` (R3 has the same 2 lines).
The save took what any save on today's mods takes: renamed components (`RimMandrake.Wasteland.*` -> `RimMandrake.Wastes.*`,
`NightsideIce` -> `SleepingIce`), `RM_Thirst` on 20 pawns, aliased defs (`RSW_Ikee` -> `RM_Ikee`), filter rows of defs that no
longer load dropped, and the empty `VREArchon.GameComponent_TranscendentPawns` back (VRE Archon is on R3's 325 list;
stripped again 2026-12-05, above).
The VEE world layers (14,413 mutators, 805 landmarks) are unchanged: `VEE_WORLD_RENAME_ONE_STAMP_AT_END` owns them.

## Which save was current — measured 2026-10-24, R3

Appended by FOUNDRY (offline read, no game). The frozen block above is unchanged; only
the owner unfreezes it. This section records which file the evidence says is the newest
and most reliable world save, so nobody has to rebuild the answer from 40 file names.

**Current world save: `Saves\ASHKARR_DEV_START_2026-10-20_PARITY_QUIET_R3.rws`**
(13,495,112 bytes, sha256 `0a4f2eee6338ad34…`, since 2026-11-26: two offline strips with `save_ghost_defs.py`
(`RIMMANDRAKE_STRIP_CORPSE_TWINS_OF_PRUNED_RACES_CHECK_SAID_NONE`). First, its food filters' 324 rows that named the
implied `Corpse_<race>` (282) and `Meat_<race>` (42) defs of the races that `BIOMES_PORT_PRUNE_FORTY_TWO_HITCHHIKERS`
deleted (the result, sha256 `7605e1e8a18eb7bf…`, is in git at fcc062121b). Then 37 references to defs of older
deletions: 34 filter rows and 2 auto-slaughter rows (`RM_Barkwarden` with its `Corpse_`/`Meat_`, `RSW_EggTaozin`
(Un)`Fertilized`, `RM_WastelandScorchedStars`, `RUT_ScarRoach`) and the map thing `RM_CaveDripSource21193` on map 0.
Nothing else changed. `save_ghost_defs.py check` reads NONE for both name sets. The 2026-11-26 load log's 7 `AG_`
gene lines come from a custom-xenotype file at startup, not from this save. The file before it, 13,510,539 bytes, sha256
`b85c2319d8c32f96…`, is `…R3.rws.bak-pre-strip-implied-twins-2026-11-26` beside it and in
`D:\ClaudeWork\backups\saves_pre_strip_implied_twins_2026-11-26\`. That one dates from 2026-11-26: every reference to a def that
`BIOMES_PORT_PRUNE_FORTY_TWO_HITCHHIKERS` deleted was stripped offline (`SLAUGHTER_ROWS_PRUNE_GHOSTS_IN_PEN`, tool
`src/RimMandrake/Utils/save_ghost_defs.py`): 232 filter and list rows, 31 auto-slaughter rows, 4 drug-policy rows, 2
inventory things, the `RSW_PustuleHornets` faction (loadID 17) with its 24 relation rows; 2 worn-apparel `<stuff>`
repointed to `Leather_Plain`. Nothing else changed. One load of it on its 325-mod list (ArchBig, 2026-11-26,
`RIMMANDRAKE_LOAD_EDITED_CANONICAL_SAVE_ONCE_618_LINES_CUT_UNLOADED`) reached the map clean of the edit. The file
before it, 13,531,124 bytes, sha256 `1d569ea8e7a871e9…`, is `…R3.rws.bak-pre-strip-prune42-ghosts-2026-11-26` beside it and in
`D:\ClaudeWork\backups\saves_pre_strip_prune42_ghosts_2026-11-26\`. That one dates from 2026-11-07: the cut furnace-herd world leg was stripped offline
(`RIMMASTER_STRIP_CANONICAL_SAVE_OF_CUT_FURNACE_HERDS`): the `RimMandrake.Pyrelands.WorldComponent_RM_FurnaceHerdSeeder`
world component, the 2 `RM_FurnaceHerd` world objects (IDs 57, 58, with their 3 `RM_FurnaceBeast` member pawns) and those
pawns' 3 `BigAndSmall` `BS_scribedCache` entries; pure deletions (1,013 lines, 873 elements), no outside reference to any
removed id, `Pyrelands/diag/save_world_check.py` PASS. The file before it, 13,564,365 bytes, sha256 `cfeb45446ff2f188…`, is
`…R3.rws.bak-pre-strip-furnace-herds-2026-11-07` beside it and in
`D:\ClaudeWork\backups\saves_pre_strip_furnace_herds_2026-11-07\`. That one dates from 2026-11-03: 33 landmark names edited offline so no two
landmarks share a name and tile 2403 reads The Gaping Doom (`LANDMARK_NAMING_PASS_1`; table
`world/ASHKARR_R3_landmark_renames_2026-11-03.json`, tool `src/RimMandrake/Utils/landmark_rename_save.py`,
check `landmark_names_check.py`); only those 33 `<name>` lines changed. The file before it, 13,564,300 bytes, sha256
`2c6525bcc357f2eb…`, is `…R3.rws.bak-pre-landmark-names-2026-11-03` beside it and in
`D:\ClaudeWork\backups\saves_pre_landmark_names_2026-11-03\`. That one dates from 2026-11-02: the empty
`<li Class="VREArchon.GameComponent_TranscendentPawns">` game component was hand-deleted when VRE Archon left
the lists (`VRE_XENO_MODS_RETIRE_DEFOF_HOLDOUTS`); the file before it, 13,564,631 bytes, sha256 `24be08a2d76c732c…`,
mtime 2026-10-20 22:14 PDT, is `…R3.rws.bak-pre-drop-VREArchon-component-2026-11-02` beside it and matches the
copy in `D:\ClaudeWork\backups\Saves_20261023T0356\` byte for byte).

Evidence, in order:
- Owner card, 2026-10-20 9:38 PM PDT: "Dev start save -> PARITY_QUIET_R2", with labels70 and the
  region-import fix still to apply and re-save (OWNER.jsonl, note on `TIDAL_LOCK_RESTORE_SUN_STILL_COMMUTING`,
  2026-10-21T04:41:59Z).
- R2 was saved after the Celestial Rogues/Salvagers ban; check-save PASS (`CELESTIAL_ROGUES_SILENCE_GROUNDED_IN_ORBIT`
  closed 7ffc34b, 2026-10-21T03:52Z). Lineage: `_LOCKED` -> `_MOUNTAINS` -> `_RECORDLINKS` -> `_PARITY`
  -> `_PARITY_QUIET` (initialMapSize 325, `HOME_MAP_SIZE_RESTORE_ROOM_TO_STRETCH` 3742c2b6b; tidal lock verified,
  `TIDAL_LOCK_RESTORE_SUN_STILL_COMMUTING` 898817fa1) -> `_R2` -> `_R3`.
- R3 = R2 + labels70 applied live, dry run and readback both 0 mismatches over 71 features
  (`LABELS_SHRINK_APPLY_LIVE_SEVENTY_PERCENT` closed b262d9b9f, 2026-10-21T05:20Z, "saved in ..._PARITY_QUIET_R3").
  No separate "region-import fix" event exists in the ledger; the only labels/region work is the gate fix 4eecc31bc,
  which was applied in R3. Whether the owner meant anything more than that is UNMEASURED.
- `design/Jawa/worldbuilding/big_repaint_plan_2026-10-21.md` §1a measured R3 as "the de facto dev start":
  mod set MATCH with the 325 list, 21,872 tiles on our defs, 0 not ours, 0 unresolved.
- Re-read today: R3 has 325 `<modIds>`, `<worldPresetName>TidallyLocked`, `<initialMapSize>(325, 1, 325)`.
- The repaint save landed 2026-11-26 and replaced R3 as current (section above).
- **Repo copy:** `world/ASHKARR_DEV_START_2026-10-21_REPAINT.rws` replaced the R3 copy on 2026-11-26 (`landmark_names_check.py`
  fails if the canonical start's two copies part); the R3 copy had replaced the stale PAINT copy
  `ASHKARR_DEV_START_2026-10-20.rws` (unlocked, map 250) on 2026-11-02. The one dev-start pointer is `canon.yml`
  `planet.start_savegame`, read through `src/RimMandrake/Utils/canon_save.py`.
- Saves written after 10-21 (Autosave-*, `RM_fw_hose_proof_*`, `rm_proof_*`) are test sites, not world saves.

**Record only, 2026-11-06 (owner card: "What should happen to the 25 twin biomes? → Delete, save is record only: the
2026-09-12 file stays untouched on disk and is no longer expected to load correctly").** The 25 `RUT_` twin BiomeDefs
are deleted (`BIOME_TWINS_RETIRE_TWENTY_FIVE_FROZEN`); the 09-12 file stays on disk untouched as the owner's record,
and nothing may rely on it loading. The frozen block above no longer promises a loadable save.

**`CANONICAL_ASHKARR_START_2026-09-12.rws` (the frozen file above)** stays as the record the owner froze. It is
not usable as a planet on today's list: 616-mod set, fingerprint MISMATCH, 1,903 tiles on 3 hashes no current def
has (repaint plan §1a).

**Superseded** (kept on disk, never deleted here; the full list of 40 names is in
`/home/mandrake/.seat-tmp/FOUNDRY/superseded_saves.txt`):
- every other `CANONICAL_ASHKARR_START_*` variant (`_donorfree`, `_donorfree_p6b`, `.DONORFREE_CANDIDATE_2026-10-18`,
  `2026-10-18_DONORFREE`, `_REPAIRED`, and each of their `_AREAFIX`/`_AREAFIX2` copies). This was the 536/542-mod
  donor-free line from 10-15 to 10-19. The world remake replaced it, and AREAFIX2 fails on the PAINT list with an
  error storm (Orbit2 PlanetLayerDef missing; OWNER.jsonl game GOING_DOWN, 2026-10-20T07:10Z);
- every `.rws.bak-*` beside them (pre-edit backups of the frozen file and of 10-18_DONORFREE);
- `ASHKARR_DEV_SHIP/LANDED/FOUNDERS_2026-10-20` (the PAINT 83-mod set, from before the mountains and the lock fix,
  with 31k donor mutators) were MOVED out of Saves on 2026-11-02 to `D:\ClaudeWork\backups\saves_superseded_2026-10-21\`
  (sha256-verified copies; `REPAINT_SAVES_RETIRE_THREE_GHOST_STARTS`). The FOUNDERS `.bak-pre-founder-import` no
  longer existed in Saves or the backups by then;
- `ASHKARR_FALLLINE_LABEL26_2026-09-21`, `ASHKARR_LABELSIZES_2026-09-26`, `ASHKARR_LABELSIZES_DRAWCENTERFIX_2026-09-26`
  (September label experiments on the old world).

**Canon repointed (owner card 2026-10-25).** "Which saved world should the project treat as the canonical start? ->
Repoint to the 10-20 save." `canon.yml` `planet.start_savegame` now names
`ASHKARR_DEV_START_2026-10-20_PARITY_QUIET_R3.rws`. Six tools resolve their default through
`src/RimMandrake/Utils/canon_save.py` (reads that canon.yml line): `ashkarr_settle.py`, `world_layers_export.py`,
`vanilla_beast_carriers.py`, `saves_prune.py`, `save_adoption_check.py`, `Pyrelands/diag/save_world_check.py`.
`world_peak_decals.py` already defaulted to R3. The frozen 09-12 file above stays on disk as the owner's record
(saves_prune still protects every `CANONICAL_*` save).
