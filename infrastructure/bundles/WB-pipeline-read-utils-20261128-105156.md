# WB-pipeline-read-utils-20261128-105156 (pipeline:read-utils)

14 fresh-reader tickets over 24 files. Five Opus fresh-reader subagents (rm-builder), one per file group, each read its
files once against their boundary pages by `src/RimMandrake/rimflow/roles/code_review.md` and ran the pages' tests.
Reports: `D:\ClaudeWork\scratch\WB-read-utils-20261128\report_{model,review,reap,ops,misc}.md`.

| member | outcome | commits |
|---|---|---|
| RIMMANDRAKE_READ_FIX_A01DAF8197_WITH_FRESH_EYES | done: pipeline_tests.json, model.py READ-CLEAN; selftest_lease.py FLAGGED earlier | records 0b2aa235ed |
| RIMMANDRAKE_READ_FIX_F0DFA9CAF7_WITH_FRESH_EYES | done: code_review_status.py FIXED + FLAGGED (build cache keyed by mod); 3 others CLEAN | c8f2b6b21c, polish 2ccccaa9d5 |
| RIMMANDRAKE_READ_FIX_95AD69625C_WITH_FRESH_EYES | done: scratch_reap.py FLAGGED earlier; selftest_own_dirs.py CLEAN | 0b2aa235ed |
| RIMMANDRAKE_READ_FIX_40475C6BCD_WITH_FRESH_EYES | done: + selftest_wrong_check_fixed_in_sitting.py CLEAN | 0b2aa235ed |
| RIMMANDRAKE_READ_FIX_B1391F1A47_WITH_FRESH_EYES | done (outcome-check tick): selftest_door_reads.py CLEAN | 0b2aa235ed |
| RIMMANDRAKE_READ_FIX_4F1902EB85_WITH_FRESH_EYES | done (tick): three deploy selftests CLEAN | 0b2aa235ed |
| RIMMANDRAKE_READ_FIX_95AD69625C_87CE32_WITH_FRESH_EYES | done (tick): selftest_scratch_reap_folder_time.py CLEAN | 0b2aa235ed |
| RIMMANDRAKE_READ_FIX_CDEC189BC4_1AED43_WITH_FRESH_EYES | done (tick): fleet_mods.py, selftest_tick_repeat_work.py CLEAN | 0b2aa235ed |
| RIMMANDRAKE_READ_FIX_DB371E01AA_025B33_WITH_FRESH_EYES | done: selftest_subject_aliases_memo.py CLEAN | 0b2aa235ed |
| RIMMANDRAKE_READ_FIX_3490524308_WITH_FRESH_EYES | done (tick): selftest_waitalive.py FIXED + FLAGGED (stop-store case) | 29d865648e |
| RIMMANDRAKE_READ_FIX_59AAD62301_WITH_FRESH_EYES | done (tick): ops_watch.py, selftest_ops_watch_series_enomem.py CLEAN | 0b2aa235ed |
| RIMMANDRAKE_READ_FIX_CF0F3C91D0_WITH_FRESH_EYES | done (tick): selftest_scene_library.py FIXED + FLAGGED (unknown --game before script) | 29d865648e |
| RIMMANDRAKE_READ_FIX_1D01FA608B_AFEE3C_WITH_FRESH_EYES | done (tick): selftest_scratch_reap_preserve_enomem.py CLEAN | 0b2aa235ed |
| RIMMANDRAKE_READ_FIX_60634DB0DB_WITH_FRESH_EYES | done (tick): selftest_launch_behind.py FIXED + FLAGGED (eager start, direct start) | 29d865648e |

Also, with no ticket: two false promise lines (scene-library a-name-not-built-says-so; wrong-check
one-build-is-the-last-rows) and a stale long-waits mutant anchor (37/38 -> 38/38) corrected at eed14681e6; polish lines
beside eight pages at c638fb3116.

Next context needs nothing: every member has its outcome. Context: one group, `work_bundle.py context` not run.
