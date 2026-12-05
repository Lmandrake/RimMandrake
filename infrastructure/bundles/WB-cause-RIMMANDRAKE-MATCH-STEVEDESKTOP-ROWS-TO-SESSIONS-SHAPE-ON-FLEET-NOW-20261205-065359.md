# WB-cause-RIMMANDRAKE-MATCH-STEVEDESKTOP-ROWS-TO-SESSIONS-SHAPE-ON-FLEET-NOW-20261205-065359

Worker: detached BENCH run, clone RIMMANDRAKE_SEND_STEVEDESKTOP_RUN_ACTIVITY_TO_FLEET_NOW.det (SteveDesktop). Started 2026-12-04.

## Members and class (step 1)

- RIMMANDRAKE_SEND_STEVEDESKTOP_RUN_ACTIVITY_TO_FLEET_NOW: REAL. The STEVEDESKTOP section of Archmagi's FLEET_NOW drew each
  SteveDesktop detached Claude run as "activity unknown" with no context: steve_reading.py sent only unit, item, seat, model and
  launch time, and augur's agent_jobs.from_claude_run hard-set "the writer sends no activity time". rm-codex-host-* units had no
  item because augur's local unit_jobs reader on SteveDesktop did not list them (UNIT_GLOBS), though their job.json holds it.

## Groups done

- One group (one cause: the SteveDesktop writer's rows). MandrakeWorkflows 37cde790 (+ feb55ed9): new
  augur.dashboard.unit_sessions reads fleet.sessions of the host's own Augur snapshot by unit; from_claude_run and
  render.claude_run_row word activity as SESSIONS does; unit_jobs lists rm-codex-host-*. RimMandrake 98e007d7: the one ssh probe
  runs unit_sessions; each claude_runs row gets active_at, status, context, window, or could-not-look in active_why.
  Tests red on the base, green after: selftest_steve_reading (t_steve_claude_runs_carry_activity_and_context,
  t_steve_one_ssh_per_probe), augur test_a_remote_claude_run_shows_its_activity_and_context_like_a_session,
  test_a_codex_host_unit_is_listed_here_with_its_item_from_job_json, test_dashboard_unit_sessions.py. Full augur suite 823
  passed, 3 failed that fail on the base too.
- Fresh reads: fresh_reader on 98e007d7 found nothing in steve_reading.py; it repaired an older selftest gap (f24534c0). Blind
  GPT read of the augur diff found one Problem ({"fleet": [1]} crashed unit_sessions), fixed test first in feb55ed9.
- Live: Archmagi FLEET_NOW at 23:27:19 PST, STEVEDESKTOP shows 6 runs with context and "working · Nm ago"; 0 "activity
  unknown". No rm-codex-host unit ran during the run, so that row was seen only in the test.
- Found on the way, filed: RIMMANDRAKE_STOP_DISPATCH_CLONE_FLIPPING_FILES_TO_OLD_BYTES (Archmagi's ~/rm/dispatch keeps
  rewriting published files with their pre-commit bytes; seat_sync, the tick's child, wrote them 4 s after restore_stale).

## Outcome

RIMMANDRAKE_SEND_STEVEDESKTOP_RUN_ACTIVITY_TO_FLEET_NOW closed on 98e007d7.
