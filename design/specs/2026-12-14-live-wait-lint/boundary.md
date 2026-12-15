# BOUNDARY: a fixed wait or a long clock advance in live test code names what it is for, Design Version 0.1.0

Line: `RIMMANDRAKE_DEEP_CHECK_OF_LIVE_TEST_CODE_FOR_WASTED_TIME`, written 2026-12-14 (PST). The Conductor's brief, on the
user's order of 10:35 PM PST 2026-12-14 for a deep check of live tests for wasted time, pauses and long clock advances.
Review and ranked findings: `design/RimMandrake/live_test_waste_review_2026-12-14.md`.

Code: `src/RimMandrake/Utils/live_wait_lint.py` (all of it), `src/RimMandrake/Utils/live_wait_lint_baseline.json` (the
standing cases). Tests: `src/RimMandrake/Utils/selftest_live_wait_lint.py`, each `t_` function one promise by name.
Where it runs: a row of `src/RimMandrake/Utils/publish_tree_checks.json` (`live_wait_lint.py check`), selected when a
live scene or runner file, the baseline or the program changes. The row is not a form row: a red refuses the landing.

Offline simulation: yes. The check is a pure function of the Python files of a tree and, for the baseline's growth, of
one earlier commit's baseline; the tests build throwaway git repos with live files and run the real command.

## Why it exists

- A fixed wait costs its seconds on every visit, most of all while the game is paused. The Direct Sun herd scene waited
  a fixed 0.3 s before the first status read of each of about 690 runs of 30 ticks, with the game paused (208 s of
  856 s, ArchBig 2026-12-14; fixed in `70ce5fde96`).
- A clock advance longer than its claim needs is a risk, not a safety margin. The user, 2026-12-14: a long advance of
  game time "actually increases the odds of something strange happening, rather than reducing it". Measured:
  `scene_sun_by_height` advances 6,000 ticks on a random map and failed 1 run in 9 because the map's own heat reached
  the control colonist.
- Nothing asked the writer of a wait or an advance what it is for. Now a new or changed one must say it on its line.

## The commands

    python3 src/RimMandrake/Utils/live_wait_lint.py check [--base REV]   exit 0 no new case, 1 a case (each with REPAIR), 3 could not look
    python3 src/RimMandrake/Utils/live_wait_lint.py list                 every unmarked case of the tree, standing ones included
    python3 src/RimMandrake/Utils/live_wait_lint.py baseline             rewrite the baseline from this tree (`check` refuses a gain)

**Live code** is each `.py` file that matches `LIVE_GLOBS` of the program (the scene library and range runners in
`src/RimMandrake/Utils/`, and each mod's `live_*.py`, `*_live.py`, `scenes/`, `northstar/`, `proof/`, `live_probes/`,
`*_range.py`, `*range_scenes.py`, `validation*.py` and FlowWorks' `Tools/fw_scenes_*.py`), except a file whose name
starts with `selftest` or `test_`.

**A fixed wait** is a call of a function named `sleep` (`time.sleep(x)`, `self.W.sleep(x)`, `drv.sleep(x)`), whatever its
argument.

**A clock advance** is a number of game ticks handed to the game clock, when the number is a literal or an expression of
literals and names that the module binds once to literals:
- a keyword argument whose name holds `tick` (`ticks=`, `max_ticks=`, `waitTicks=`), except a name that holds `cap`,
  `guard`, `budget`, `limit`, `duration` or `ago` (a bound or a length of something else, never the ticks played), and
  except in a call that builds or writes a record (`dict`, `update`, `append`, `note`, ...: a reading, not an advance);
- when the call names a bridge tool in a string argument (`call(s, "jawa/pen_pin", ticks=...)`), only a tool that plays
  the clock (`CLOCK_TOOLS`: `jawa/safe_advance`, `jawa/run_until`, `rimworld/step_game_ticks`, ...) has its `ticks`
  read, and any tool its `waitTicks` (a played wait); another tool's ticks are a length, such as a pen pin's;
- `until=` of a call of `run` (`s.run(until=6000)`);
- a positional argument of a call of a function whose name ends in `advance` or `wait_ticks`, or is `ticks`, or ends in
  `step_ticks` / `step_game_ticks` (`advance(s, 6000)`, `t.wait_ticks(6000)`, `c.ticks(6000)`), or of a call that passes
  such a function first (`looked(A.advance, s, 6000)`);
- the default of a function parameter whose name holds `tick` (`def watch(s, ticks=5000)`), with the same exceptions.

**The tick line** is `TICK_LINE` = 2,500 ticks, one game hour. Only an advance over the line is a case.

**A marker** is a comment on a line of the call (or of the parameter), or on the line just above it:
`# wait-for: <what the wait is for>` for a fixed wait, `# advance-for: <what the claim reads in these ticks>` for an
advance. The text after the colon holds at least two words.

## ACCEPTS (the only inputs this is built for)

- **a-tree-of-this-repo.** A checkout whose root holds the live code (a glob that matches nothing is skipped).
- **a-git-base-for-the-growth-check.** `--base REV`, else `git merge-base HEAD origin/main` in that checkout.

## PROMISES

- **an-unmarked-fixed-wait-not-in-the-baseline-is-refused.** A fixed wait in live code with no `wait-for:` marker that is
  not a standing case prints `FAIL: UNMARKED WAIT <file>:<line>` and a `REPAIR:` line, and `check` exits 1.
- **an-unmarked-advance-over-the-line-not-in-the-baseline-is-refused.** A clock advance over the tick line with no
  `advance-for:` marker that is not a standing case prints `FAIL: UNMARKED ADVANCE <file>:<line> <ticks> ticks` and a
  `REPAIR:` line, and `check` exits 1.
- **an-advance-at-or-under-the-line-needs-no-marker.** An advance of `TICK_LINE` ticks or fewer is never a case.
- **a-marker-with-a-reason-clears-the-case.** A case with its marker and a reason of two words or more is not a case;
  a marker with an empty or one-word reason clears nothing. A `wait-for:` marker does not clear an advance, nor an
  `advance-for:` marker a wait.
- **a-standing-case-is-counted-not-refused.** An unmarked case whose file, kind and source text are an entry of the
  baseline, up to the entry's count, is counted on the count line and refuses nothing. A moved line keeps its entry; a
  changed line is a new case.
- **the-baseline-may-not-gain.** When a base is readable, a baseline entry (or a count) that the base's baseline did not
  hold makes `check` exit 1; so the standing cases can fall and never rise. With no readable base this part prints
  `baseline growth: COULD NOT LOOK (<why>)` and the rest of the check still decides.
- **a-file-that-does-not-parse-could-not-look.** A live file that Python cannot parse prints `COULD NOT LOOK: <file>`
  and `check` exits 3; it is never read as a file with no case. A missing or malformed baseline exits 3 the same way.
- **selftests-are-not-live-code.** A file named `selftest*` or `test_*` is never read.
- **baseline-keeps-only-the-unmarked.** `baseline` writes exactly the unmarked cases of the tree, each with its count.

## DOES NOT SURVIVE (not promised)

- **an-advance-whose-ticks-are-computed.** A tick count read from a variable bound at run time, an argument, or a name
  bound twice is not resolved, so it is not a case; the review page counts such loops by hand.
- **a-stop-and-read-loop-of-short-advances.** Many advances under the line in a loop each pass; only the run reading
  of the range (the WASTEFUL mark, not built in this version) sees their sum.
- **a-marker-that-states-a-false-reason.** The check reads that a reason is there, never that it is true.
- **an-advance-in-other-units.** An advance given in days or hours (`_wait_days(t, 0.5)`) or as a count of loop passes
  is not read as ticks, so it is not a case; the review page lists the ones it found.
- **a-wait-under-another-name.** A wait through `Event.wait`, `select` or a busy loop is not a fixed wait here.

## LIMITS

- **TICK_LINE = 2,500 ticks.** Danger: a clock advance longer than its claim needs lets the map's own events (heat,
  weather, wildlife, raids) reach the subject and spoil the verdict. Evidence: `scene_sun_by_height`'s 6,000-tick advance
  failed 1 run in 9 on the map's own heat (DirectSun, 2026-12-14); the herd dashes that `scene_animals_dash` waits
  5,000 ticks for were seen within 2,500 (`live_shade_spread.py`). The line only asks for a reason: an advance over it
  with its reason lands.
