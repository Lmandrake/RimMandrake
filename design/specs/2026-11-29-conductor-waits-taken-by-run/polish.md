# Polish beside the page `boundary.md` (a dated wait that names the Conductor is taken by a run)

Lines here are not tickets. The next Work Bundle that changes the named file takes the line, does it, and removes it.

- `src/RimMandrake/rimflow/owed.py` `take_late`: a lane attempt marked `void` counts as a run since the date here, but
  `list_dispatch.decide` (`spent`) does not count it, so after a voided take run `take_check.py` reads green while the
  lane offers one more take run. The lane does the right thing; only the check reads green one tick early. Use
  `list_dispatch.spent` (failed and void both excluded) so the two read the same attempts.
- `src/RimMandrake/rimflow/owed.py` `named_waits`: `take_check.py` reads only BENCH items (`seat="BENCH"`), while the
  lane's take row reads every open item. Measured 2026-11-29: all 15 open waits that name the Conductor are BENCH items,
  so nothing is missed today. A wait set under another seat would get its take run and never read red.
