# Judge calibration registry

One JSON file per judge family. The file name is the family name. `refusal_contract.load_calibration` reads this
folder. Spec: `design/specs/2026-11-12-refusal-contract-for-judges-and-gates.md` section 5.

- Only a CALIBRATED brief's verdict, either way, has a consequence: a refusal sends work back, a pass signs.
- A brief is CALIBRATED by a check on a brief hash whose case results show that every `planted` case
  ran and came out as planted, good and bad both (`refusal_contract.judge_cases`).
- A `model_check` family spends to run. It runs only on `refusal_contract.py calibrate --model <family>`. Its file
  keeps the paid record: `status`, `hash`, `last_run`, `was`, `reset_at`. An edit to a brief file keeps the family's
  status and makes it read `stale` (`refusal_contract.stale`); `judge_calibration_watch.py`, called by the tick, starts the
  calibration unit that renews it, and only a FAILED run removes the status. A row's `brief` names the text the judge
  reads, never the harness that runs its cases (`design/specs/2026-12-07-keep-judge-authority/boundary.md`).
- A `free_check` family is deterministic and costs about a second. Its file holds the definition only. Its status is
  generated where it is read: `refusal_contract.status` runs the free check and caches the result under the refusal
  store (`RM_REFUSAL_DIR`), keyed by the hash of the brief, the check and the planted cases. Never write a `status`,
  `hash` or `last_run` into a free family's file: `selftest_judge_calibration.py` refuses it.
- `cases` is prose about the corpora that a row was seeded from.
- The single file `infrastructure/state/judge_calibration.json` left git on 2026-11-30: its generated rows made
  conflicts and stale-file reds on most landings. `.gitignore` names it, so an old clone's write is not committed.
