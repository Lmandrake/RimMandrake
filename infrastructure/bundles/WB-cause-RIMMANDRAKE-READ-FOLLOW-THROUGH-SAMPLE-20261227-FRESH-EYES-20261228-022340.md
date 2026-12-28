# Work bundle WB-cause-RIMMANDRAKE-READ-FOLLOW-THROUGH-SAMPLE-20261227-FRESH-EYES-20261228-022340: state

Run: detached helper on Guardian, seat BENCH, 2026-12-27 PST. One run, no restart. Two groups, landed as one commit.

| member | class | cause | proof |
|---|---|---|---|
| RIMMANDRAKE_CLOSE_CLEARED_ALARM_ITEM_THAT_READS_WALK_WAIT | REAL | `list_dispatch` read a mod's cleared alarm item `walk_wait` before its close; past that row the stop on the mod's starts held it too; the named item carries an outcome check, so the ticket's "no effect" case alone would have missed it | `selftest_list_dispatch_alarm_item_closes_on_its_clear.py --promise cleared-alarm-closes-past-a-walk-wait`: 6 red before, PASS after |
| RIMMANDRAKE_DROP_LAUNCHED_RUN_MESSAGES_FROM_AUDIT_TALK_STREAM | REAL | the audit's machine-text rule did not know the names of launched runs; `said.from_launched_run` is now the one rule for both | `selftest_follow_through.py --only talk_needs_drops_a_launched_run_message`: 2 red before, PASS after |

Landed: fix 164975c9450a, polish 93aa2e7f43af, the fresh reader's repair 59eb396b8753 (Codex: no fault in the code, three
test gaps filled). Live readings, 2026-12-27 PST: the 7:01 PM tick on Archmagi closed
SELFTEST_FIX_FLOWWORKS_PIT_DRAW_CENSUS_KFMH true-reading; the audit's talk stream of that week reads 630 needs, not 637.
Next: nothing.
