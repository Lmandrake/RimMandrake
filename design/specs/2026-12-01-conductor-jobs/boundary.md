# Conductor jobs

Code: `src/RimMandrake/rimflow/run_codex_job.py`, `src/RimMandrake/rimflow/run_gemini_job.py`,
`src/RimMandrake/rimflow/job_clone_return.py`.

## Accepts

The launcher passes one job folder. The job folder holds `item.txt` and `prompt.md`, with optional `{clone}` and `{job}`
substitutions. Codex also reads `whole.txt` and `sandbox.txt`. Gemini also reads `model.txt` and can resume a clone
named in `clone.txt`. Either runner accepts a borrowed working directory in `cwd.txt`.

The runners write `clone.txt` and `done.json`. Codex keeps `result.json`, `events.jsonl` and `spend.json`.
Gemini keeps each round's answer and stderr, plus `rounds.jsonl`. Gemini ends on `DONE.md`, a round without a new
`progress.md` line, or a provider call that hits the whole-job hang guard. The `done.json` receipt retains the provider
result and adds `clone_return` with a status and any recovery paths or reason.

## Failures outside the boundary

A killed runner can leave a clone for the scratch sweep. Return requires Git, a readable systemd user manager, and
writable job and run-store folders. Each job folder has one launcher. A clone may enter use through another job or
process, so the runner checks for both before saving and again before removal.

## PROMISES

- **an owned clone returns with its work saved.** Both runners remove an ended, landed clone. After fetching,
  they save unlanded commits in the detached-run bundle and put a binary patch for worktree changes in `patch.diff`.
  The bundle also carries staged, untracked and ignored work under the detached-run rules. The receipt names the paths.
- **a clone stays when return is unsafe.** A live process, another active job unit, a Git operation, or a failed
  preservation step keeps the clone. The receipt gives the reason.
- **job_end_return_survives_hook_cleanup_failure.** An ended, fully pushed job still returns its owned clone when removal of temporary harness hooks fails. The return preserves any remaining hook files and records the receipt before the cleanup error propagates.
- **an_object_lender_stays_for_its_borrower.** Return keeps a clone while another repository borrows its objects, and keeps the clone when the borrower map cannot be read. The scratch reaper's borrower scan supplies the evidence before removal. The reaper remains available for ordering returns after borrowers finish.
- **an_ended_jobs_kept_clone_is_returned_once_clean.** The hourly return sweep (`detached_helper.py return --all`,
  `job_clone_return.return_ended`) returns again an ended job's clone that its own return kept, once `retry_gate` reads
  clean: no live process, job unit, Git operation or borrower; no tracked change and no untracked byte (the reaper's
  `dirty_files`); every commit's patch on origin/main after a fetch. Otherwise the clone waits for the reaper's 24 h and the
  sweep says why. Danger: a publish check tree borrows the last publishing clone, so the job-end return was kept and never
  retried; on 2026-12-13 18 ended Codex clones (about 50 GB) held Archmagi under its pool floor. Test:
  `selftest_stray_cx_return.py`.
- **a borrowed directory stays.** With `cwd.txt`, either runner uses that directory and reports it as borrowed.
- **whole_job_clones_fetch_current_source.** Both runners fetch origin when making a new clone. On December 1,
  both routed canary clones missed the published acceptance test because the local mirror was behind.
- **whole_jobs_get_the_hang_guard.** Both provider calls receive a deadline of at least ten times
  the longest observed whole job. Gemini starts another round only within the same job deadline.

## LIMITS

Both whole-item runners allow 60 hours. A hung provider can hold a clone and a provider slot.
On 2026-12-01 the Codex lane's short deadline cut the bridge review during publication. The Gemini
report_cards job ran 21,288 seconds (MEASURED from `report_cards_gemini/rounds.jsonl` on December 1).
The test rounds its duration up to 5 hours 55 minutes, giving a 59-hour 10-minute minimum
(MEASURED calculation). Gemini rounds share the same elapsed-time budget.
