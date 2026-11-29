# Installed-mod scan: boundary page

Code: `src/RimMandrake/Utils/modset_builder.py` (`scan`, `_scan`, `_scan_base`, `SCAN_SEEN`, `SCAN_BASE_SEEN`,
`SCAN_KEEP_S`). Callers that keep: `src/RimMandrake/rimflow/build_match.py` (`_resolve_tier`, the pipeline tick's Stage 6
build match) and `src/RimMandrake/Utils/small_list.py`. Tests: `src/RimMandrake/Utils/selftest_modset_builder_mods_tier.py`
(offline). Item: `RIMMANDRAKE_DECIDE_WHAT_MOVES_INTO_WSL_CARD_PICKED_TIMING`. Measurement:
`design/specs/2026-11-26-slow-actions/wsl_move.md`.

Why: the scan reads the About.xml of every installed mod on the Windows drive (the DLC folder, 1,268 workshop mods, and a
local Mods folder). One pipeline tick on 2026-11-28 scanned two installs (ArchBig's Mods and ArchSmall's) and read the
shared DLC and workshop folders twice: 2,890 About.xml reads, 13 to 29 s of a 54 to 65 s dry tick.

## ACCEPTS

- `scan(local_mods=None, keep=False)`: `local_mods` names another install's Mods folder; `keep` asks for a kept read.

## DOES NOT SURVIVE (not handled)

- **an-edit-inside-the-keep.** A kept scan (`keep=True`) does not see an About.xml that changed less than `SCAN_KEEP_S`
  after the read it keeps. The default scan (`keep=False`) always reads again.

## PROMISES (each one is owed a test of the same name)

- **scan-read-once-per-process.** A second kept scan of the same folders in one process reads no About.xml again. A
  caller that edits its map does not change the next. The default scan reads the folders again. A scan that met an
  About.xml it could not parse is not kept.
- **scan-shares-folders.** Two kept scans that differ only in the local Mods folder read the DLC and workshop folders
  once. Each scan holds the DLC, the workshop and its own local mods only. The first folder that holds a packageId
  wins, in the order DLC, workshop, local. Only a folder that met an unparseable About.xml is read again.

## LIMITS

- `SCAN_KEEP_S = 1500` s, for both stores. Danger and evidence: the comment beside `SCAN_KEEP_S` in `modset_builder.py`.
