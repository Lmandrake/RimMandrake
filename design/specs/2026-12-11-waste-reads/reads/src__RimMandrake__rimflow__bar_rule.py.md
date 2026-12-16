# Whole waste read: bar_rule.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 134.
Read all 151 lines at origin/main `bd34973ccfb83f5f2591659f26c40b59bb90c028` on 2026-12-16, 08:52 to 08:55 PST,
on the Work Desktop (detached worker w10). Source SHA256:
`e4212bdc1d1b1ae19b0379800bd75e668c425f62376bb248b4bc6b87f026c57d`; the source's newest commit is
`f7388124660ce7b3c67a34e27b62ab649c18afba` (2026-12-10).

## Before the read

No report under `reads/` covered this file. The newest clean record for the source is
`infrastructure/state/code_review/OUTSIDE_REVIEWER.jsonl`, dated 2026-11-19, before the 2026-12-11 rule date, so
it does not settle this read. The flag at `infrastructure/state/code_review/flags/BENCH.jsonl:666` (2026-12-11,
the burn-rate phrase fix) stays debt; this waste read neither clears that flag nor declares the component CLEAN.

## Callers

The module holds no state, opens no file and starts no subprocess. Its only file read is the `__main__` block, which a
person runs by hand on a verdict file.
- `coverage_judge.py` (import at line 83): `BR.BAR_KINDS` in two JSON schemas (lines 231, 1254), `BR.ADVISORY_KINDS`
  at line 1417, and `blocks`/`split` on each judge answer. The Designer role's timer reaches this module through
  `role_launch.py` at stage 5 (see the `coverage_judge.py` report). That makes this module a launch path, once for each
  judge answer.
- `coverage_calibration.py` (lines 510, 526, `CJ.BR.split`): a calibration run, started by hand.
- `designer_cleanse.py` (line 231, `bar_rule.DETECT`): the Designer's cleanse.
- `fast_add.py` (line 227, `BR.detect`): once at each `fast_add.py open`.
No `.timer` or `.service` file in `src/RimMandrake/Utils/systemd` or `infrastructure/*/` names this file directly.

## Measured findings

- **Wasteful work: none significant.** Measured here on macOS with `time.perf_counter`. Import takes 3.9 ms; the
  regular expressions compile once at import. `split` over every stored gap in the repo, 136 gaps from the 43 files
  under `design/concepts/` that hold a `"gaps"` list, takes 20.4 ms for each pass (mean of 20 passes) and returns 133
  blocking and 3 advisory. One judge answer holds a few gaps, so one launch pays well under 1 ms. That cost is
  negligible next to the judge's model call. `detect` stops at the first match and reads only the demand text. No
  whole-store read, no subprocess, and no loop-invariant recomputation was found.
- **Growth with no bound: none.** The module writes nothing.
- **Dead code: one dead value, listed, polish.** `ADVISORY_KINDS` (line 44) includes `"late"` as a `bar_kind`.
  However, `bar_kind` comes only from the judge's schema and the second reader's schema, and both are
  `enum: list(BR.BAR_KINDS)`. `BAR_KINDS` does not include `"late"`. Lateness is carried by `new_since == "late"` and
  is handled at line 110. Search: `grep -rn 'bar_kind.\{0,6\}"late"'` over `src` and `design/concepts` finds no
  producer. Recorded `bar_kind` values in `design/concepts`: 14 experience, 6 declared_data, 1 tuning_number, none
  late. Deleting the value would change nothing that can be reached. It costs no work at run time, so it is polish and
  was left in place, so that the file gains no edit and no reread for zero gain.
- **Two deciders of one fact: none in this file.** `designer_cleanse.py` reuses `DETECT` and `fast_add.py` reuses
  `detect`, so both call into this module and do not copy it.
- **A requirement that is gone: none.** Each rule that the module serves (the owner's ruling of 2026-11-16, the card
  of 2026-11-17 on polish, point 26 on late gaps) is in force in `design/RimMandrake/standing_rulings.md`
  §A passing bar is an experience and §The judge refuses flaws, not polish.

## Tests

`python3 src/RimMandrake/rimflow/selftest_bar_rule_tuning_numbers.py`: PASS, 0 failures (rc 0). Run once,
because no code changed.

## Fixes

None. No code changed, so no fresh read is owed.

## NOT READ

- The detector's accuracy on new phrasings is a question of what the check decides, not of waste, and is out of scope.
- The real frequency of judge launches on the Designer timer was not measured on this Mac: COULD NOT LOOK
  (no systemd here). The cost of each launch above does not depend on it.
