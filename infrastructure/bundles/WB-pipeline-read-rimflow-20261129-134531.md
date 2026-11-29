# WB-pipeline-read-rimflow-20261129-134531 state (stopped at an easy spot by pipe stop ct_000008, 2026-11-29)

Done:
- stage-host page `design/specs/2026-11-29-stage-host/boundary.md`: its `Code:` sentence was mid-line, so
  code_review_status read UNREADABLE for every file; moved to its own line at 7c1ffdbaf2.
- list_shape.py (RIMMANDRAKE_READ_FIX_AA0495B59B_WITH_FRESH_EYES): read, nothing significant, mark-clean at ee90381bad.
- chain_take_check.py (RIMMANDRAKE_READ_FIX_D97698EE14_WITH_FRESH_EYES): read, nothing significant, mark-clean at ee90381bad.
  Its live reading is on Archmagi: from SteveDesktop it prints COULD NOT LOOK (rc 2), which is honest.
- run_host.py (RIMMANDRAKE_READ_FIX_EA8B167ACE_WITH_FRESH_EYES): significant: read_facts turned a measured no push
  route into None (COULD NOT LOOK, against refused-by-name). Test red first, fixed at 5f34c985fa (push_route), flagged.
  Its fresh reader is the bundle end's to file (work_bundle.reader_step).

Next, in order (each still unread):
- seat_restart.py (RIMMANDRAKE_READ_FIX_2D4EE884EB_WITH_FRESH_EYES): `check` reads CLEAN on 6 pages.
- selftest_deploy_small_list.py (RIMMANDRAKE_READ_FIX_372AE0C19F_WITH_FRESH_EYES): NO PAGE; its page is
  design/specs/2026-11-29-deploy-small-list-mods/boundary.md (Tests line).
- selftest_repair_at_refusal.py (RIMMANDRAKE_READ_FIX_B14FA8D65B_WITH_FRESH_EYES): NO PAGE; its page is
  design/specs/2026-11-21-repair-at-the-refusal/boundary.md.
Then close each ticket whose `fresh_reader.py holds` check holds (or let list_effect close it).
