# Whole waste read: polish_door.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 170.
Read all 93 lines at origin/main `13ccb9c3796bc8976e5374de3b1b43d6d219b2d5` on 2026-12-16 (09:18 PST),
on the Work Desktop (macOS). Source SHA256: `85b67dceaa0b92b9e9628f927387ce7cfdd082eda1984fcf0d1aa049e862bbd8`.
The source's newest commit was `01170049ea38e632d8fde11c0898dbebd95d0055`.

## Before the read

No reads/ report covered this file. The newest clean record was
`infrastructure/state/code_review/OUTSIDE_REVIEWER.jsonl`, 2026-12-09 (cleanCount 4), which is before the
2026-12-11 settle date, so this read was owed.

## Recurring caller and measured findings

The one caller is `src/RimMandrake/Utils/publish.py::polish_door_check`, called once per `./publish` landing
(publish.py near line 4126), so the file is on the landing path. No timer or loop imports it. The
`selftest_publish_conflict_first.py` test wraps the same call.

- **Git calls per landing, listed, not significant.** For a run with neither `RM_ROLE_UNIT` nor
  `RM_DETACHED_UNIT` set, `check` makes 0 git calls (measured, 0.000 s). For a helper run it makes 3:
  `rev-parse --verify`, `diff -U0 ... -- *polish.md` and `diff --name-only`. The medians of 5 runs in this clone
  were 17.0 ms, 33.2 ms and 21.5 ms (about 72 ms total; one whole `check` took 0.043 s warm). A landing runs
  whole-tree and pipeline checks that take seconds or more, so 72 ms per landing is not significant.
- **Two deciders of one fact (changed paths), listed as polish.** `changed_paths` repeats
  `publish.py::_changed_since_origin`, which the same landing computes just after `polish_door_check`. The two
  differ: publish uses `--no-renames -z` and returns None on a git failure; `changed_paths` uses neither. A rename
  shows only the new path here, so a polish line that names the old path of a renamed file is not returned. Passing
  publish's list into `check` would save one git call (21.5 ms) per helper landing and remove the second decider,
  but it changes what the check reads, so this read reports it and does not make it.
- **A failed git read is treated as "nothing found", listed.** `added_lines` and `changed_paths` ignore
  `returncode`; a failed diff gives an empty list and `check` returns None, the same answer as "no polish line".
  The check is advisory only (the landing continues), so the cost of the wrong silence is one missed advisory.
  The `rev-parse` guard covers the common failure (no origin). Not fixed: the fix changes the check's output.

No dead code, growth with no bound, or retired requirement was found: each function has a reachable caller,
the module keeps no state and writes nothing, and the polish rule it enforces stands in
`design/RimMandrake/standing_rulings.md` §Touching code has a cost.

## Tests

`python3 src/RimMandrake/Utils/selftest_polish_door.py`: ALL PASS (rc 0) before the read. No code changed, so
no after run was owed.

## NOT READ

The whole-landing time of `./publish`, against which the 72 ms is weighed, was not measured in this run
(the "seconds or more" is from the landing's check list, not a reading). How often helper runs land per day
was not measured, so no daily total is claimed. Linux `/proc` and systemd timer readings were not needed:
the file has no timer caller.
