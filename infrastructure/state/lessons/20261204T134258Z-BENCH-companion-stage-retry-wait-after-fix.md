After a fix to the companion build lands, the test lane's stager does not retry a failed record for up to RETRY_S (30 min): companion_stage.json keeps 'tried', and every tick reprints 'failed'. To see the fix at once, drop the 'tried' field from that record and run one pass (companion_stage.py run in /home/mandrake/rm/dispatch); the next tick reads the new record.
item: RIMMANDRAKE_FIX_COMPANION_BUILD_FAILS_ON_ARCHBIG_ONE_SEVEN
home: skills/rimbridge-companion/SKILL.md
