# Whole waste read: enomem_read.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 187.
Read all 35 lines (1,104 bytes) at origin/main `c2772754a94d3fe484fd55afbf2eb7de9746f01e` on
2026-12-16 by detached waste worker w9 on the Work Desktop (macOS). Source SHA256:
`d8ca347e6f3c2578931cd801bd6bf067a576ff68a43c4c1e9df625a7f1071246`.

## Before the read

The source matched origin/main. Its only commit is `d4e19d74fa` (dispatch: retry Windows drive reads on ENOMEM).
The newest clean record was `infrastructure/state/code_review/OUTSIDE_REVIEWER.jsonl:1311`, 2026-12-03, at the
same SHA256. It is older than the 2026-12-11 rule date, so this read was owed. No report for this file was in
`reads/`. The file is not flagged.

## Recurring callers

Queue timer chain: `rm-clone-return.timer` → `rm-clone-return.service` → `detached_helper.py` → this module.
Importers on origin/main: `detached_helper.py` (`retry_read(os.listdir, ...)`), `role_launch.py`, `list_dispatch.py`,
`maturation_dispatch.py`, `maturation_read_cache.py`, `maturation_autonomy.py`, `designer_stage.py`, `doorbell.py`,
`Utils/ops_watch.py` and `Utils/restart_reconcile.py`. So the module is on timer and dispatcher paths.

## Measurements

- **Work per call on success.** A counted `retry_read` call made 1 attempt of the wrapped operation. A
  `read_json` call opens the file once and parses it once. Measured with `timeit` (20,000 calls on a
  small JSON file): direct `open` + `json.load` 38.6 µs, `read_json` 53.9 µs, so about 15 µs of overhead
  for each call, from the closure and the `try`. The overhead is negligible next to the 9p read it guards.
- **Work on a lasting ENOMEM.** A wrapped operation that always raises ENOMEM was tried 4 times (3 retries
  plus the last attempt), with 3.5 s of sleep in all, and then the error propagated. That is the documented cap
  (`RETRY_DELAYS`, boundary `design/specs/2026-12-02-windows-drive-read-retries/boundary.md`). The cap names its
  danger: a held dispatcher. It is not a speed bar.
- **Import cost.** `python3 -X importtime -c "import enomem_read"` read 5.3 ms to 15.8 ms cumulative over three
  runs. The module's own work is near zero, and the time goes to the stdlib `json` and `time` imports that its callers already load.

## Findings

No waste or rot finding met the method's evidence bar:
- Wasteful work: none. Each attempt is one open on a new stream. No store is read twice, and no subprocess is started.
- Unbounded growth: none. The module writes nothing.
- Dead code: none. `retry_read`, `read_file` and `read_json` each have importers on the path above (grep of `src/`).
  `RETRY_DELAYS` has no reader outside the module. It is a module constant, and the selftest relies on it through the attempt count.
- Two deciders of one fact: none found. The repo has no second ENOMEM retry helper that this module duplicates.
  `ops_watch.read_json_answer` reads through `enomem_read.read_json` (shared-reading-helper boundary).
- Retired requirement: none. The 9p ENOMEM refusal is still the documented reason for the retry.

No code changed, so no fresh read is owed.

## Tests

`python3 src/RimMandrake/Utils/selftest_enomem_read_retried.py`: 6 tests OK. This was run once on unchanged
origin/main; no change followed, so no after run was needed.

## NOT READ

The real ENOMEM rate on the Windows drive's 9p client was not measured here, because the Work Desktop is macOS
with no 9p mount: COULD NOT LOOK. Enabled timers and live call frequency were not measured, for the same reason
(no systemd). No game or bridge was touched.
