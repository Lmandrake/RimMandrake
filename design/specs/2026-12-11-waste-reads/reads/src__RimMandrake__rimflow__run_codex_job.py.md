# Whole waste read: run_codex_job.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 166.
Read all 95 lines (5,300 bytes) at origin/main `124413786e14f22e8901442a4cc9365ceedc6b68` on
2026-12-16 (09:10–09:25 PST), by detached waste worker w1 on the Work Desktop (macOS). Source SHA256:
`e41aa3836f6de9ef93a8718a55468d80178eb09096bd03b51d5bf9f981bc3e7f` (equal to origin/main's blob).

## Before the read

No report in `reads/` covered this file. The newest clean record is
`infrastructure/state/code_review/OUTSIDE_REVIEWER.jsonl:3643`, 2026-12-08, before the rule date. The later
flag at `infrastructure/state/code_review/flags/BENCH.jsonl:650` (2026-12-10, `{job}` literal substitution)
stays as debt; this read neither clears the flag nor declares the component CLEAN. The source's newest commit is
`f7eb76c3a8` (2026-12-13).

## Callers

- Launch path: `whole_jobs.run` (`whole_jobs.py:887,1030`) imports the module and calls `run_codex_job.run(job)`
  once per admitted Codex whole job. There is one call per job, not a loop.
- The queue's timer chain (`rm-clone-return.timer` → `detached_helper.py` → `job_clone_return.py` → this file) is a
  string match only: `job_clone_return.py:61` and `whole_jobs.py:1093` look for the literal `run_codex_job.py` in a
  unit Description, to recognise legacy units. The timer never imports or runs this module.
- Tests: `selftest_conductor_jobs.py`, `selftest_stop_hold.py`, `selftest_climb_for_stuck_runs.py`,
  `selftest_whole_jobs.py`.

## Findings (five categories)

- **Wasteful work: none significant.** One `run` with `whole.txt`, `model.txt`, `sandbox.txt` and `cwd.txt` (the
  `whole_jobs` shape) was measured with Codex, hooks and `finish_job` mocked: 5 file opens (`item.txt`, `clone.txt`,
  `prompt.md`, `sandbox.txt`, `model.txt`), 0.83 ms. That cost is spent once in front of a provider call that has a
  60-hour hang guard. Each input is read once, and no store is scanned.
- **Growth with no bound: none.** The module keeps no state. It writes `clone.txt` once per job and the provider's
  files go to the job folder (their retention belongs to `codex_lane` and the job folder's owner, NOT READ here).
- **Dead code: polish, listed.** The non-whole `RULES` branch (line 64) runs only when `whole.txt` is absent. The
  one production launcher (`whole_jobs.py:972`) always writes `whole.txt` for Codex, and no other in-repo caller
  makes a job folder for this runner (search: `grep -rn run_codex_job` over `src` and `infrastructure`; `.py`, `.sh`,
  `.ps1`, `.service`, `.timer`). The 2026-12-04 Conductor packet names a hand door to a copy outside the repo
  (`.../scratch/codex_jobs/run_codex_job.py`), so a hand-made folder without `whole.txt` may still reach the branch.
  `selftest_conductor_jobs.py:60` tests the branch. The branch is 7 lines in a launch-once tool, and its removal
  would change behaviour for a hand door: polish, not removed.
- **Two deciders of one fact: none.** Prompt substitution, sandbox (`CL.job_sandbox`) and the hang guard
  (`WHOLE_JOB_HANG_S`) each have a single owner. The `model`/`effort` file read duplicates the pattern in
  `run_gemini_job.py`, but each file is read in one place: polish.
- **A requirement that is gone: polish, listed.** `RULES_WHOLE` still tells Codex it "may use ...
  new_machinery_review.py / fresh_reader.py file". `new_machinery_review.py file` now survives only as a
  "compatibility command" that reads additions (`new_machinery_review.py:150`). `fresh_reader.py file` is an alias of
  `read` (`fresh_reader.py:561`). Both commands still work, so the brief is not false. The cost of the wording is
  prompt tokens only (one line per job). Polish.

No significant finding, so no code was changed.

## Tests (unchanged code)

- `selftest_stop_hold.py`, `selftest_climb_for_stuck_runs.py`, `selftest_whole_jobs.py`: rc 0 (148, 124 and 37 PASS lines).
- `selftest_conductor_jobs.py`: rc 1 on macOS. Run test by test, the four run_codex_job promises pass
  (`t_codex_substitutes_paths_literally`, `t_codex_entry_point_passes_the_named_sandbox`,
  `t_whole_jobs_get_the_hang_guard`, `t_a_borrowed_directory_stays`), and so do `t_whole_job_clones_fetch_current_source`
  and the Gemini tests. The 8 failures all come from `job_clone_return.active_job`, which reads `/proc/self/cgroup` and runs
  `systemctl` (Linux only). These failures are pre-existing on unchanged origin/main and are outside this file.

## NOT READ

- `codex_lane.run_codex`, `make_clone`, `job_sandbox`; `stop_hold` hooks and canary; `job_clone_return.finish_job`;
  `fulltext.clip`. These are owned by their own queue entries.
- A real Codex launch, and the clone-return path on Linux (`/proc`, systemd): COULD NOT LOOK on macOS.
- How long job folders are kept, and how fast they grow: NOT READ.
