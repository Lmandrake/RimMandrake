# BOUNDARY: probe results, Design Version 0.2.0

Code: `src/RimMandrake/rimflow/probe_result.py`. Item: `RIMMANDRAKE_SHARE_PROBE_RESULT_TYPE_NINE_FILES_ROLL_OWN`. Each
promise has a test of its name in `src/RimMandrake/rimflow/selftest_probe_result.py`. The type keeps no state between
calls, so the page has no LIFE CYCLES.

## ACCEPTS (the only inputs the type is built for)

- **a-read-of-the-outside-world.** A function that reads systemd, a file, the store or another program returns one of
  four answers: `value(x)`, `empty()`, `could_not_look(cause)`, `failed(cause)`. Any Python value may be a value.

## DOES NOT SURVIVE (not promised)

- **a-caller-that-unwraps-by-hand.** A caller that catches `NotAnswered` and returns empty, or tests `kind` with a
  misspelt name: the type cannot see it.

## PROMISES (each one is owed a test of the same name)

- **probe-never-lies.** `could_not_look(cause)` and `failed(cause)` raise `NotAnswered` at once when used as a truth
  value (`x or []`), a list (iterated, `len`, indexed, `in`) or a number (`int`, `float`, an index), or unwrapped
  with `.value`. Never an ordinary answer.
- **blind-answers-keep-their-cause.** Each keeps its cause, which may not be blank. `str()` of one says which of the
  two it is and the cause, and printing one never raises.
- **looked-answers-read-plainly.** `value(x)` reads as `x` (truth, iteration, `len`, index, `in`, `int`, `.value`);
  `empty()` reads as an empty list and is false. Printed into a log or failure line (`%s`, `%r`), one reads as `x`
  (`[]` for empty) and never raises, as `control_kill_drill.py` and `selftest_control.py` print them.
- **four-answers-never-blur.** `kind` is exactly one of `value`, `empty`, `could_not_look`, `failed`, and `ok` is true
  for the first two only. `value()` of a blind answer raises instead of hiding it.

Later lists beside this page: `polish.md` and `next_version.md` (none yet).
