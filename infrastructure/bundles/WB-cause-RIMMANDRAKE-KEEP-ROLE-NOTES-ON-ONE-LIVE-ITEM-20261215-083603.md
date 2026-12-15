# WB-cause-RIMMANDRAKE-KEEP-ROLE-NOTES-ON-ONE-LIVE-ITEM-20261215-083603

State: done. 1 member, 1 closed.

- `LIVE_RESTORE_RM_FAMILY_CLEAN`: step A keep (the alarm read true: SteveDesktop's `family_clean.py check` failed on
  every run from 2026-12-14 19:29 PST, so `~/.local/state/rm-family-clean/check_ok.txt` aged past 30 h). Cause: the
  screenshots citation search (`git grep -F -w -f`, one pattern per name) ran past its 3600 s guard at ~20k names, and
  every would-remove row read UNMEASURED. Step C fixed at b0156fbf84 (corpus read once; promise
  citation_search_scales_to_names, red on the old code), polish a09e94e04f (failed-removal leftovers retried next run;
  the polish line done), fresh reader repair d416299890. Live run 2026-12-15 01:19 PST: 96 s, 8.7 GB removed, check
  HOLDS; the sweep read kept (63ee2b30f8). Closed at b0156fbf84 with its live promise (a916a1b6f9).

Next: nothing in this bundle.
