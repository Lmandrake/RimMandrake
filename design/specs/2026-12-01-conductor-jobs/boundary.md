# Conductor jobs

Code: `src/RimMandrake/rimflow/run_codex_job.py`, `src/RimMandrake/rimflow/run_gemini_job.py`,
`src/RimMandrake/rimflow/job_clone_return.py`.

## Accepts

The launcher passes one job folder. It holds `item.txt` and `prompt.md`, with optional `{clone}` and `{job}`
substitutions. Codex also reads `whole.txt` and `sandbox.txt`. Gemini also reads `model.txt` and can resume a clone
named in `clone.txt`. Either runner accepts a borrowed working directory in `cwd.txt`.

The runners write `clone.txt` and `done.json`. Codex keeps `result.json`, `events.jsonl` and `spend.json`.
Gemini keeps each round's answer and stderr, plus `rounds.jsonl`. It ends on `DONE.md`, a round without a new
`progress.md` line, or a provider call that hits the lane's hang guard. The `done.json` receipt retains the provider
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
- **a borrowed directory stays.** With `cwd.txt`, either runner uses that directory and reports it as borrowed.
