# WB-item-RIMMANDRAKE-BUILD-COLDSTORAGE-SCENES-ON-THE-LIBRARY-20261210-195555

State: held. 1 member, 0 closed, 1 refused (held: pipe off ColdStorage).

- `RIMMANDRAKE_BUILD_COLDSTORAGE_SCENES_ON_THE_LIBRARY`: class REAL (tip check ejected bc43239fb4d0 by revert
  4628c781d7: proof_restore_check read coldstorage_scenes.py:422 unrestored-on-throw). Re-landed with the repair at
  97781affb1: `_set_setting` passes `_setting_text(value)` straight from its parameter, so the checker judges its call
  sites, each in a try whose finally runs `_restore_settings`. Red before, green after; a planted unguarded call reads
  red. Acceptance 0 missing, --check-contracts, selftest_coldstorage_scenes, selftest_coldstorage, selftest_run_until,
  selftest_tool_metadata green; list_shape HOLDS. Polish 979dc4ca60 (JawaBenchHands.cs ReaderNames drops drawn for a
  pawn; bridge build.py compiles; not deployed).
- Left: the fresh read of coldstorage_scenes.py (`fresh_reader.py read --fix 97781affb1
  src/RimStarWars/ColdStorage/coldstorage_scenes.py`) refuses under `pipe off ColdStorage` (ct_000910, his order). Run it
  and close the item after `pipe on ColdStorage`.
- Fixed with no ticket: this run was launched under that pipe off because the reopened item's prose stayed in
  items/closed/ and mod_work.prose_of read only items/<ID>.md. Fixed at 1ea25c6b45ba (promise
  a-reopened-items-prose-in-closed-holds-it); fresh read sealed, its reader repaired a test gap at f5b73be4a30b.

Next: after `pipe on ColdStorage`, the fresh read above, then close with sha 97781affb1.
