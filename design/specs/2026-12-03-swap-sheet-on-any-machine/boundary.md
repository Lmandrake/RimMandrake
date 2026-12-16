# BOUNDARY: a kept-art swap sheet builds on any machine and shows OLD beside NEW, Design Version 0.1.0

Code: `src/RimMandrake/Utils/art/artledger.py` (`ensure_stored`, `heal_live_store`), `src/RimMandrake/Utils/art/art.py`
(`doctor --heal-store`), `src/RimMandrake/Utils/art/art_sheet.py` (`_reference_dupes`, `_find_terrain_png`, and its picture checks that call
`ensure_stored`) and `src/RimMandrake/Utils/art_eval/shadow.py` (`shown_references`). Item:
`RIMMANDRAKE_SHOW_MURRINCATCH_SWAP_SHEET_ON_ARCHMAGI`. Written 2026-12-03. Each promise has a test of its name in
`src/RimMandrake/Utils/art/selftest_art_store_heal.py`. The rest of these files is not on this page.

Each machine has its own art store. A picture installed on one machine (SteveDesktop) reaches the other (Archmagi) only
as its Textures file in git. Before this page, a sheet built on Archmagi gave such a picture no true-scale panel (gate
req 2 refused the sheet), and a swap sheet lost its OLD panel when the kept picture's bytes were also a column.

## ACCEPTS (the only inputs this is built for)

- **a-live-slot-of-the-ledger.** `Index.live`: (mod, rel) to the live sha, with the Textures file in this clone.
- **a-kept-reference.** A `kept_*.png` path that `shadow.kept_references` wrote: the owner's kept picture a redraw
  replaced.
- **a-candidate-file.** A judged candidate file named in the art-eval run's `source_files`.

## DOES NOT SURVIVE (not promised)

- **a-displaced-picture-only-on-another-machine.** A picture that is no longer live and whose bytes are only in another
  machine's store has no file to come back from. Its sheet column stays without a picture.
- **a-file-edited-by-hand.** A Textures file whose bytes differ from the ledger's live sha is never stored under that
  sha. Its row stays without a panel until `art.py doctor` names it and someone installs the right picture.

## PROMISES (each one is owed a test of the same name)

- **live-picture-bytes-come-from-its-textures-file.** When this machine's store lacks a live picture's bytes and the
  slot's Textures file hashes to the ledger's sha, `ensure_stored` puts the file's bytes in the store and answers True.
- **no-other-bytes-under-a-sha.** A file whose bytes are not the sha, or a sha that no live slot names, is never stored.
- **purged-or-banned-never-put-in.** A purged or banned sha is never put in the store through this door.
- **heal-live-store-dry-run-writes-nothing.** `heal_live_store` lists every live slot whose bytes the store lacks, with
  its status (would heal, healed, disk differs, purged, banned). The dry run writes nothing.
- **doctor-heal-store.** `art.py doctor` reports the count of live pictures with no bytes in the store and writes
  nothing; `art.py doctor --heal-store` puts them in.
- **old-panel-kept-beside-its-column.** A swap sheet row keeps its OLD (`kept_*`) panel even when the same bytes are a
  column of the row. A plain reference whose bytes are a column is still dropped.
- **named-sized-facing-keeps-its-scale-panel.** An explicitly labelled reference with its own measured size remains
  visible even when its bytes are a column of the row. A primary east panel does not replace a named swimming north
  or corpse comparison. An unnamed or unsized duplicate reference still drops. Test:
  `selftest_named_reference_scale.py::named_sized_facing_keeps_its_scale_panel`.
- **deleted-candidate-file-not-shown.** A candidate file that no longer exists is not sent to the sheet (it would show
  as "missing:" in place of a picture), and the drop is named on stderr.
- **ground-texture-comes-from-the-vanilla-tex-folder.** `art_sheet._find_terrain_png` finds a vanilla ground texture in
  `scale_panel.VANILLA_TEX`, the folder where the scale panel finds the vanilla human (`RM_VANILLA_TEX` on a machine
  with no `D:\Luke` mirror). Found 2026-12-03 on SteveDesktop: the path named Archmagi's mirror, so gate req 2 refused a
  sheet with "terrain Soil: texture Terrain/Surfaces/Soil not found" while `RM_VANILLA_TEX` held `Soil.png`.

Later lists beside this page: `polish.md` and `next_version.md` (none yet).
