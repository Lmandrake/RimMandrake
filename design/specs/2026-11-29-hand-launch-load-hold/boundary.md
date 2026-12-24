# Hand launch load hold: a hand launch waits while its machine is at or over its load line, boundary page

Version 0.1.0.

Code: `src/RimMandrake/rimflow/detached_helper.py` (`hand_load_hold`, `LOAD_READER`, `main`'s `--despite-load`,
`launch_on_host`), `src/RimMandrake/rimflow/run_host.py` (`plan` `despite_load`), `src/RimMandrake/rimflow/maturation_autonomy.py` (`launch_brief`, a program's caller) and the line in
`src/RimMandrake/rimflow/machine_line.py` (`hand_hold`; its page is
`design/specs/2026-11-29-machine-load-watch/boundary.md`). Tests: `src/RimMandrake/rimflow/selftest_detached_load_hold.py`
(the real `detached_helper.main` with the load reader and `launch()` stood in). Item:
`RIMMANDRAKE_WATCH_MACHINE_LOAD_OPS_MEASURES_NONE_HAND_LAUNCHES_SKIP`.

Why: on 2026-11-29 Archmagi's load read 38 to 50 on 14 cores for hours. The lane tick and the mod tick held their new
starts at the machine's line, and `detached_helper.py launch` (the Conductor's hand launches) read no load, so a hand
launch still started into the overloaded machine (the full account: the other page).

## The rule

A hand launch (`detached_helper.py launch` with no `--by-program`) on this machine holds while the larger of the 1 and 5
minute load averages is at or over the machine's line, `list_dispatch.json` `machine_load_per_core` times the cores (the
lane gate's own reading and line). The hold exits 2 and names its paths to pass: later, another machine (`--host`), or
`--despite-load "<why>"`, which starts the run and keeps the reason and the reading on its run record. A `--host` launch
passes the reason to the host's own launcher, which holds at the host's own line. A program's launch passed its own load
gate and is never held here. A load that cannot be read is said, and the launch goes on. Where the list tick's drain
runs, a held hand launch is queued instead (exit 3) and started when the load falls: `design/specs/2026-12-15-hand-launch-queue/boundary.md`. The tests here run with no drain, so the hold exits 2.

Offline simulation: yes. The test runs the real `detached_helper.main` with the load reader and `launch()` stood in.

## ACCEPTS

- `detached_helper.LOAD_READER`: a function that returns a reading `{"load1", "load5", "load15", "cores"}` or
  `{"could_not_look": why}` (a test). Without it, the real launch reads `machine_line.read_local`, and a test's stand-in
  `launch()` reads no machine.
- `run_host.plan(..., despite_load)`: the reason, or None.

## DOES NOT SURVIVE (not handled)

- **a-launch-into-a-load-that-is-still-rising.** The load averages lag the work that raises them: a hand launch read
  under the line can start just before the line is reached.

## PROMISES (each one is owed a test of the same name)

- **a-hand-launch-over-the-line-is-held-with-its-path-to-pass.** At or over the line, `main(["launch", ...])` exits 2,
  starts nothing, and names `--despite-load`.
- **a-named-reason-starts-it-and-the-record-keeps-it.** With `--despite-load WHY` the launch starts and its record
  fields carry WHY and the reading.
- **the-load-note-waits-for-no-publish.** A launch that `--despite-load` passed over the line writes one ledger note on
  its item in the run's clone and does not publish the note; the run's next ledger landing carries it to origin/main, and
  the finish step lands the seat's shard at the latest. Danger: on 2026-12-24 that publish took 3.5 min on a loaded
  Guardian for each of two queued launches, after their runs had started, and the list tick waited for both. Enforced by:
  `selftest_detached_load_hold.py::t_the_load_note_waits_for_no_publish` and
  `selftest_detached_helper.py::t_a_despite_load_launch_notes_the_item_in_the_ledger`.
- **a-programs-launch-is-never-held.** A launch with `--by-program` starts at the same load.
- **the-mod-ticks-own-launch-is-a-programs-launch.** The Maturation tick's launch
  (`maturation_autonomy.launch_brief`, a local one and a `--host` one) names `--by-program maturation`, so a steward or
  fixer that the tick's own load gate placed is never held here (Pyrelands's road-back fixer was held at 14.9 on 14
  cores, 2026-11-29).
- **under-the-line-a-hand-launch-starts.** Under the line the launch starts with no note.
- **a-load-that-cannot-be-read-is-said-and-the-launch-goes-on.** A reading that could not look starts the launch and
  says so.
- **a-host-launch-carries-the-reason-to-the-host.** `run_host.plan` puts `--despite-load WHY` on the host's launch, and
  `launch_on_host` hands the flag to `plan`.
