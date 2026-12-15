# polish: sitting stepper

- `src/RimMandrake/Utils/sitting_step.py:410` (`rows`): slices `p["part"][len("proof_all_"):]` without checking the prefix. For GimmeSomeSlack's `gravship_keep_off`, `gravship_keep_on`, `gravship_off_autolink`, and `launch_warning` parts, `list` prints `block eep_off`, `block eep_on`, `block ff_autolink`, and `block ning` (risk: garbled labels in `sitting_step.py list`).
