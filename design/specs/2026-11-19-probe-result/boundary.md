# BOUNDARY: probe results and the could-not-look lint, Design Version 0.1.0

Code: `src/RimMandrake/rimflow/probe_result.py` (the type) and `src/RimMandrake/Utils/could_not_look_lint.py` (the
lint). Design: `design/specs/2026-11-18-review-growth-cycle/01-design.md` §5.5, parts 1 and 2. Item:
`RIMMANDRAKE_SHARE_PROBE_RESULT_TYPE_NINE_FILES_ROLL_OWN`. Written 2026-11-19. Each promise has a test of its name in
`src/RimMandrake/rimflow/selftest_probe_result.py`, and a deliberately broken stand-in that turns that test red in
`src/RimMandrake/rimflow/acceptance/probe_result_promise_breaks_accept.py`. Neither part keeps state between calls, so
the page has no LIFE CYCLES.

## ACCEPTS (the only inputs the two parts are built for)

- **a-read-of-the-outside-world.** A function that reads systemd, a file, the store or another program returns one of
  four answers: `value(x)`, `empty()`, `could_not_look(cause)`, `failed(cause)`. Any Python value may be a value.
- **pipeline-python-files.** The lint reads the `.py` files matched by `pipeline_files` in
  `src/RimMandrake/Utils/pipeline_tests.d` (selftests skipped), or only the files named after `--files`.

## DOES NOT SURVIVE (not promised)

- **a-caller-that-unwraps-by-hand.** A caller that catches `NotAnswered` and returns empty, or tests `kind` with a
  misspelt name: the type cannot see it.
- **an-empty-built-another-way.** `x if x else []`, `rows = []` inside an `except`, an empty returned through a
  variable: the lint sees only the two shapes it names, and an allowlisted line is read by a person, not by the lint.
- **a-file-that-does-not-parse.** The lint names it UNREADABLE and exits 3; it lints nothing in it.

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
- **lint-sees-both-shapes.** The lint names `file:line` for `<call> or []` (also `{}`, `()`, `0`, `None`, `""`) and for
  an `except` whose body returns one of those. A `.get(...)` on the left reads a mapping already in hand and is not
  flagged; neither is `getattr(...)` (an object in hand), a string constant's `.join(...)`, a name or an attribute on
  the left (the first two added 2026-11-19 by RIMMANDRAKE_LAUNCH_LINT_READS_AFTER_HE_RULES_PAGE_STRICTNESS, which read
  both as lint misreads).
- **lint-allowlist-is-counted.** A hit beyond its allowlist count (key: file, function, shape) is red, exit 1; a line
  moving inside its function changes nothing. A fixed hit leaves slack, which `--prune` removes, together with the
  `reasons` entry of a key no longer allowed (`reasons`: per key, one line per place, its class from reading it).
- **lint-reports-new-places-in-the-nightly.** In a hand run the lint exits 1 on a hit beyond the allowlist and 3 on a
  file it cannot parse, naming each; `--shadow` prints the same and exits 0. `--report [PATH]` prints the same, writes
  the new places and unreadable files to PATH (default `<RM root>/could-not-look/new_places.json`) and exits 0. Its row
  in `publish_tree_checks.json` is `nightly_only` with `--report`: the nightly runs it and reports; the door and the
  tip check never select it, so it refuses no landing and holds no pointer. The allowlist stays as its record.
  Danger it guards: a read that fails becomes the same empty answer as a read that found nothing, and work goes on as
  if nothing were there. Evidence for reporting in place of refusing (2026-12-11,
  `design/specs/2026-12-11-tests-earn-their-place/replay.md` and `boundary.md` part 3): its allowlist held 501 places,
  310 classed NOT A COLLAPSE, 136 RARE and 51 unread; 28 commits touched it in a week; it went red on the tip check in
  169 of 293 runs, in 10 breaks that each held the last-verified pointer; and no red of it in the week named a place
  that a reader then classed a collapse. A refusal that is almost always a reclassing costs every landing, and the
  user's words of 2026-12-11: "That could be catastrophic if a lint checker voids a whole run after passing just
  because of a style violation". (Armed as a refusing check 2026-11-19 by RIMMANDRAKE_ARM_COULD_NOT_LOOK_LINT_299_PLACES_ALLOWED;
  report-only 2026-12-11 by RIMMANDRAKE_DOOR_AND_TEST_SELECTION_STYLE_FAULTS_STOP_AT_THE.)

Later lists beside this page: `polish.md` and `next_version.md` (none yet).
