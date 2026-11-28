A reader of a mod's in-game rows reads them in the stage's order (build_match._visit_rows: the early rows of visit k, then visit k's rows) and lets a spoiled row never replace a real one (live_kinds.later). Reading early_rows.jsonl as newest made an early FAIL of visit 1 beat later PASS rows (visit_first.red_deciders, fixed d83ab83abc).
item: RIMMANDRAKE_READ_FIX_2D27870C43_WITH_FRESH_EYES
