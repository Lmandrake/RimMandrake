# Boundary: the class of each ended run, written silently beside today's delivery

Code: `src/RimMandrake/rimflow/run_end_class.py`, called from `detached_helper.py` (the finish of a detached run and
the return of its clone), `whole_jobs.py` (`record_end`, the end of a Codex or Gemini job) and `run_host.py`
(`relay_ends`, the line of a run that ended on SteveDesktop). Tests: each promise has a test of its name in
`src/RimMandrake/rimflow/selftest_run_end_class.py`. Item:
`RIMMANDRAKE_BUILD_CONDUCTOR_REBUILD_STEPS_FOUR_A_SIX_AND_SEVEN` (step 4, first class, of
`design/specs/2026-12-04-conductor-review/summary_and_plan.md`).

The need: run ends reach the Conductor window as log lines and wakes, and both reviews of 2026-12-04 found that
routine machine events crowd the window. The plan: "first the classing of ended runs, running silently beside today's
delivery for a week". Codex's warning stands: "closed, with its commit on main" is too weak a test of a good end (a fix
can be landed and not running; an art run can have something for him). So nothing is hidden yet. Each end gets a
class and its reasons in a side file. A week of rows is compared with what today's rule delivered. Then a later step
decides what moves.

Offline simulation: no. The classifier is a pure function of the facts of one end; the tests feed it real ends.

## What it writes

One JSON line per run end in `<dispatcher state>/run_end_classes.jsonl` (`RM_RUN_END_CLASS_FILE` overrides):
`at` (ISO UTC), `kind` (`detached`, `clone_return`, `slender`, `relayed`), `unit`, `item`, `class` (`quiet`: it
ended well and needs no reading by the Conductor; `read`: it needs reading), `reasons` (each reason, in words; a
quiet end has the one reason why it is quiet), `delivered` (true when today's rule wrote a Conductor log line or a
wake for it), and `rule` (the classifier's version).

`run_end_class.py report [--since D] [--until D]` counts the rows by class and by delivery, and lists the rows of the
two cells that matter for the next step: `read` and not delivered (today's rule hid an end that needs reading), and
`quiet` and delivered (the window read an end that it need not).

## ACCEPTS

- **the-facts-of-one-end.** A dict built at the end: the run's status words (`success (exited 0)`, `killed: …`,
  `error`, `done`, …), its item's state and closer when read, OWED words, filing refusals, a remainder filed, a
  machine restart, its last message (`run_end_wake.report_of`), a bundle or a kept clone, and the step lines.

## DOES NOT SURVIVE (not promised)

- **a-host-without-the-state-folder.** A row that cannot be written is lost, and the end goes on. Nothing is read
  from the file but `report`.
- **an-end-that-no-hook-sees.** A run that ends without its finish (the tick's dead-run chore finishes it later; the
  row is written then).

## PROMISES (each one is owed a test of the same name)

- **classing-changes-no-delivery.** The hooks only append to the side file. A hook that raises, or a file that cannot
  be written, changes nothing in the finish, the return, the job end or the relay: the log line, the wake and the
  record are as they were.
- **an-end-that-went-well-is-quiet.** A detached run that ended success, whose item this run closed, with no OWED
  words, no filing refusal, no remainder, no restart, a readable last message that names no LEFT OPEN and nothing for
  the owner, is `quiet`. A run that ended success and left its item open with a LEFT OPEN note is `quiet` only if no
  reason to read applies. Its quiet reason is "work left: left_open_continue carries it on" (a continuation that is
  refused writes its own line). A clone
  return with no bundle, no kept clone and no failed step is `quiet`.
- **an-end-that-needs-reading-names-why.** Each of these makes the class `read`, with one reason each: an end that is
  not success; a last message that cannot be read, or is empty; OWED words; a filing refusal; a remainder filed; a
  machine restart; an item state that cannot be read; an item closed by another unit; an item still open with no
  LEFT OPEN note; a last message that names something for the owner (his look, his review, his walk, a sheet for him,
  "bring him", "tell him"); a last message that says the change is not live yet ("must restart", "is not running",
  "nothing restarts it": the Messenger run of 2026-12-03, rm-detached-bench-rimmandrake-add-messenger-open-verb-he-o-1796390314,
  ended quiet by today's rule with "The live Messenger window must restart to learn the verb");
  a clone kept or leftovers bundled; a failed step. A Codex or Gemini job end on an open ticket without `build_mod` is
  `read` with the reason that its clean-up acts are still the Conductor's (until step 4 moves that class).
- **a-done-mod-build-end-is-quiet.** A Codex or Gemini job (`kind == "slender"`) with `build_mod` set (a tick-sent mod
  build) that ends `done` with no `copy_error` is `quiet` even while its ticket stays open, because the Maturation tick
  reads the ended build. A `done` slender job with no `copy_error` on a closed ticket (`done`, `dropped`, `superseded`)
  is also `quiet`. A non-`done` status, a `copy_error`, or a `done` job without `build_mod` on an open ticket stays
  `read`.
- **a-relayed-end-keeps-the-host-class.** A run that ended on SteveDesktop takes the class that the host's finish kept
  on its record (`end_class`). A record without one is classed from its own words; its item state is not read there,
  so it reads `read`.
- **the-report-names-the-two-cells.** `report` counts by class and delivery over the range and lists each `read` row
  that was not delivered and each `quiet` row that was. A missing file reads UNMEASURED (exit 3), never 0; a line
  that is not JSON is counted as unreadable and named.

## LIMITS

None. Each hook appends one line; `report` reads the file once.

Later lists beside this page: `polish.md` (none yet).
