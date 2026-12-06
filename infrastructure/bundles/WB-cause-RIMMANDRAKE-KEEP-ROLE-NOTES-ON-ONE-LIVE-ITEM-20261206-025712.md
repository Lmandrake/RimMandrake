# Work bundle WB-cause-RIMMANDRAKE-KEEP-ROLE-NOTES-ON-ONE-LIVE-ITEM-20261206-025712

| ticket | class | outcome |
|---|---|---|
| OPS_MATURATION_IDLE_ADVANCING_MOD_CBFQ_PJIH | REAL (tool fault: idle clock counted a held mod's hold) | closed at 7ceda05c16 (maturation_dispatch.bench), live line on Archmagi's rm-maturation-dispatch.timer reading |
| RIMMANDRAKE_FIX_TIP_CHECK_RED_545554E9 | ALREADY FIXED by 1af69d6d4e | closed true-reading after the tip check's clear note |
| RIMMANDRAKE_FIX_TIP_CHECK_RED_FF8A9525 | REAL (outside_reviewer_keeper.py not on the starters list) | fixed at 7ceda05c16; b0c3b929a1 (outside reviewer) added the same entry, so 1649cb4b12 removed mine; census 7/7; closed true-reading after the tip check cleared it (3:55 UTC) |

Found without a ticket: fresh_read_beside sealed COULD NOT LOOK when a peer's commit on the same file landed before the
reader's repair (flag hash of the pre-rebase bytes). Fixed at 1649cb4b12 (names_landed), red on a planted fault, green.
Fresh reads: 7ceda05c16 (selftest PASS; work_starters.py FIX by the reader at 36937fed28, flagged; maturation_dispatch.py
already flagged), 1649cb4b12 (one test gap, covered by the reader at 0110598ed0).

Also found without a ticket: SteveDesktop's rm-verified-pointer refused its runner sync every 5 min from 1:26 to 7:39 PM
PST 2026-12-05. Two syncs of ~/rm/dispatch had run at once. Fixed at 26e4553ee7 (seat_sync: one sync lock per clone; red
without the lock, green with it). The clone was recovered by restoring one ledger file to HEAD's bytes (its dirty bytes
were a strict prefix of HEAD's). The unit synced at 7:47 PM PST. The missing alarm is filed as
RIMMANDRAKE_ALARM_STEVEDESKTOP_RUNNER_SYNC_REFUSED_SIX_HOURS_UNSEEN. Fresh read of 26e4553ee7: one test gap, covered at f93f6a8ee4.
