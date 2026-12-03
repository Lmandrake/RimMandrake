# Warm runs boundary

Code: `src/RimMandrake/rimflow/left_open_continue.py`, `src/RimMandrake/rimflow/detached_helper.py`. The bundle rule reads the
guard `work_bundle.context_reading` in `src/RimMandrake/rimflow/work_bundle.py`.
Check: `src/RimMandrake/rimflow/selftest_left_open_continue.py`.
Offline simulation: yes. The account plan's notice, run records, logs, transcript, and launch arguments are
plain data. A fake systemd runner can observe admission and a fake account reader can expose a stale account
pin. Only a live switch can establish that Claude accepts the old session under the new login and continues
with the expected context and cache behavior.

## Accepts

A finished detached run with an open item and a LEFT OPEN decision, including old run records with the session
ID only in the result JSON. A writing stop that allows carry-on uses the same account wait. Accepts the account
plan's current notice and local Claude transcripts in the project folders.

## Does not survive

A transcript unavailable to the launcher, or a context at or above the limit with a progress record, calls for
a fresh session. A model change keeps its fresh-start rule. The stage-owned retry of
a voided judge and the hard-stop recovery of runs that never wrote a result have their own boundaries.

## Promises

- **a-checkpoint-resumes-on-the-next-account.** A LEFT OPEN continuation waits during a drain. The existing wait
  sweep releases it when the gate opens. The successor binds the new account and uses the original session ID
  with a copied transcript if the measured context is below 350k. A second step does not launch another successor.
- **an-unusable-checkpoint-starts-fresh.** A missing transcript or a context at the limit with progress starts
  a fresh session with the checkpoint.
- **a-blind-checkpoint-starts-fresh.** The launch's fresh-role marker, role, stage or brief identifies blind work
  before session selection. The fresh retry gets the original assignment and no earlier attempt's notes or verdict.
- **a-drain-at-launch-parks-the-checkpoint-again.** If the account gate closes between the continuation's check
  and the launch door's check, the launch refusal puts the continuation back in the existing wait sweep.
- **a-bundle-restart-resumes-its-session.** A work bundle restart (after a success, a spend stop or an account end
  with a member open) resumes the ended run's session when three things hold: its transcript is found, its context is
  measured under 350k, and the run did not ask for a fresh context. A run asks for a fresh context when its own guard
  (`work_bundle.context_reading`, the `work_bundle.py context` verdict) reads SAVE AND RESTART on that session, or
  when its result says "state saved, restart me".
- **a-resumed-bundle-reads-its-members-from-the-restart.** The bundle record holds the one list of members. A
  restart can add the home's new tickets (`note_restart`), and members can end between runs. The prompt of a resumed
  session names the members that are open now. It says that this list replaces the member list of the first brief.
  It names each joined ticket with the command that shows it, and it names the state file. No earlier brief is added
  to a resumed session's prompt.
- **a-bundle-that-asked-for-a-fresh-context-restarts-fresh.** A bundle restart is fresh, from its state file and its
  first brief, when its guard reads SAVE AND RESTART, its result says "state saved, restart me", its context is at or
  over 350k or UNMEASURED, or its transcript is gone.
- **a-builder-heading-about-blindness-keeps-its-checkpoint.** A builder's title can mention the blind boundary
  as a subject. This leaves its checkpoint in the successor's brief on both the resumed and fresh paths.

## Limit

350,000 tokens for a LEFT OPEN checkpoint, below the harness's 400,000-token ceiling. Carrying that much context increases every request,
and a miss after cache expiry or a model change can write it all again. The Nov 21 probe measured 0.72M–1.20M
weighted tokens for the first request of three large resumes. The Dec 1 Gemini audit measured 440k median cold
startup and 48 continuations consuming 79.2 run-hours. The higher threshold trades cache-write risk for less
elapsed time rebuilding context. See [the audit](../../2026-12-01-efficiency-audit/audit.md), sections 5 and 8.
