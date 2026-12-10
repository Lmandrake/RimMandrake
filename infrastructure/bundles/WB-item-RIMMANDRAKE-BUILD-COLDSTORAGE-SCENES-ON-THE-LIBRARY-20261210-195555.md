# WB-item-RIMMANDRAKE-BUILD-COLDSTORAGE-SCENES-ON-THE-LIBRARY-20261210-195555

State: in progress. 1 member.

- `RIMMANDRAKE_BUILD_COLDSTORAGE_SCENES_ON_THE_LIBRARY`: class REAL (the tip check ejected bc43239fb4d0 with revert
  4628c781d7: proof_restore_check read coldstorage_scenes.py:422 unrestored-on-throw). Revert of the revert applied;
  red seen (selftest_proof_restore_check FAIL 1). Fix: `_set_setting` passes its value straight from its parameter
  (`_setting_text(value)`), so the checker sees it as a setter wrapper and judges its call sites, each inside a try whose
  finally runs `_restore_settings`. Green; a planted unguarded call site reads red (line 1841), the real file green.
- Polish: bridge-v2-hands polish line on `VerseHost.ReaderNames` (drawn listed for a pawn) done in JawaBenchHands.cs;
  bridge build.py compiles (plan only, not deployed).

Next: offline set green, publish, fresh reader, close.
