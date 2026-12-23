When you copy a HanSolo builder run's tools/ folder into a review run, leave out tools/.scratch: TheForge-20261222T175824Z keeps a whole repo copy there (tools/ measured 1.1 GB on Guardian, 2026-12-23), and a plain cp -R carries it into every review. mk_review_first.sh and mk_review_next.sh in D:\ClaudeWork\hansolo\steward_scripts now use rsync --exclude .scratch. A builder whose tools read its scratch/ folder (GelatinousSlime: scratch/walk_stage.json and scratch/game) needs those files copied by hand, because the scripts do not copy scratch/.
distinct: that lesson is a folder the copy MISSES (inspiration); this one is a 1.1 GB folder the copy must leave out, and the scratch files it must add
item: NONE
home: src/RimMandrake/rimflow/roles/conductor_cards/hansolo_steward.md
