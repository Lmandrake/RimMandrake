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
- **a borrowed directory stays.** With `cwd.txt`, either runner uses that directory and reports it as borrowed.
- **whole_job_clones_fetch_current_source.** Both runners fetch origin when making a new clone. On December 1,
  both routed canary clones missed the published acceptance test because the local mirror was behind.
- **whole_jobs_get_the_hang_guard.** Both provider calls receive a deadline of at least ten times
  the longest observed whole job. Gemini starts another round only within the same job deadline.
- **gemini_jobs_obey_the_account_plan.** Before cloning and before every subsequent round, `run_gemini_job.py` asks
  `account_plan.meter_answer` for the model's pool and stops without cloning or launching `agy` when the plan answers
  `NO` (at or under its leave line, or stopped). An unreadable plan (`COULD_NOT_LOOK`) does not block the round.

## LIMITS

Both whole-item runners allow 60 hours. A hung provider can hold a clone and a provider slot.
On 2026-12-01 the Codex lane's short deadline cut the bridge review during publication. The Gemini
report_cards job ran 21,288 seconds (MEASURED from `report_cards_gemini/rounds.jsonl` on December 1).
The test rounds its duration up to 5 hours 55 minutes, giving a 59-hour 10-minute minimum
(MEASURED calculation). Gemini rounds share the same elapsed-time budget.
