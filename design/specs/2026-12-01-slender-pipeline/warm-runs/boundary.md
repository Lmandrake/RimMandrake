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

- **a-checkpoint-starts-fresh-on-the-next-account.** A LEFT OPEN continuation waits during a drain. The existing wait
  sweep releases it when the gate opens. The successor binds the new account and starts fresh from the checkpoint and the
  first brief, because Claude Code refuses to resume a session of another account
  (`design/specs/2026-12-20-per-process-accounts/boundary.md`, a-resume-on-another-account-starts-fresh). A second step
  does not launch another successor.
- **a-checkpoint-resumes-on-its-own-account-after-the-wait.** When the gate opens on the account of the session, the
  successor uses the original session ID with a copied transcript if the measured context is below the current checkpoint
  line.
- **an-unusable-checkpoint-starts-fresh.** A missing transcript or a context at the limit with progress starts
  a fresh session with the checkpoint.
- **a-blind-checkpoint-starts-fresh.** The launch's fresh-role marker, role, stage or brief identifies blind work
  before session selection. The fresh retry gets the original assignment and no earlier attempt's notes or verdict.
- **a-drain-at-launch-parks-the-checkpoint-again.** If the account gate closes between the continuation's check
  and the launch door's check, the launch refusal puts the continuation back in the existing wait sweep.
- **a-builder-heading-about-blindness-keeps-its-checkpoint.** A builder's title can mention the blind boundary
  as a subject. This leaves its checkpoint in the successor's brief on both the resumed and fresh paths.

## Limit

The LEFT OPEN checkpoint line is `context.checkpoint_resume_max_tokens` in the control store.
Read `./pipe settings context.checkpoint_resume_max_tokens` at the decision. The holder rotation line
is separate: `./pipe settings context.holder_max_tokens`. Carrying that much context increases every request,
and a miss after cache expiry or a model change can write it all again. The Nov 21 probe measured 0.72M–1.20M
weighted tokens for the first request of three large resumes. The Dec 1 Gemini audit measured 440k median cold
startup and 48 continuations consuming 79.2 run-hours. The higher threshold trades cache-write risk for less
elapsed time rebuilding context. See [the audit](../../2026-12-01-efficiency-audit/audit.md), sections 5 and 8.
