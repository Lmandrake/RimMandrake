# Boundary: the Temporary Stop, the standing hold and the count of mods at once (`src/RimMandrake/rimflow/temporary_stop.py`)

Item RIMMANDRAKE_BUILD_THE_TEMPORARY_STOP_AS_AN_OFFICIAL_OBJECT. The user's ruling of 8:27 AM PST 2026-12-15: when the
user states a ban or a limitation, the record is a Temporary Stop with four parts: WHAT it bans, WHY (the intention),
WHEN it is expected to end (an event or a date), and WHEN it ages out no matter what. The default age-out is 1 day from
the start of the stop. The purpose: a temporary pause is never mixed with a long-standing rule. The user's words of
8:28 AM PST 2026-12-15: the count of mods that the pipeline works at once "is a normal pipeline control parameter ...
It's not a ban, stop, or pause when we set it to 1, 2, 3, etc." Why: seven launcher families stayed off from
2026-12-14 to his card answer of 8:21 AM PST 2026-12-15 under a stop with no end written, and a `pipe off` on Gimme
Some Slack stayed 43.5 h after its reason ended (design/specs/2026-11-26-pipe-off-end/boundary.md).

Code: `src/RimMandrake/rimflow/temporary_stop.py` (all of it), `src/RimMandrake/rimflow/control.py` (`_switch`, `stop`,
`cmd_switch`, `show`, `_switches_of_copy`), `src/RimMandrake/rimflow/control_snapshot.py` (`build`: the switch `extra`),
`src/RimMandrake/rimflow/maturation_dispatch.py` (`_tick`: the sweep and `count_gate`),
`src/RimMandrake/rimflow/control_settings.py` (`mod_pipeline.mods_at_once`).
Tests: `src/RimMandrake/rimflow/selftest_temporary_stop.py`.

OFFLINE SIMULATION: yes. Every promise below runs on a temporary control store and a fixed clock
(`selftest_temporary_stop.py`). The age-out is a comparison of two times, and the count is a pure function of the
  order, the count, the mod stages and the set of stopped mods; nothing on the page needs a game or a model.

## ACCEPTS

- **a-pipe-off.** `pipe off <target...> --why "<intention>" [--what "<what it bans>"] [--until "<expected end>"]
  [--ages-out <Nd|Nh|Nm | YYYY-MM-DD [HH:MM] Pacific>] [--owner-said "<his words>"]`. Each target is a control scope
  (`all`, a mod, `item:`, `stage:`, `family:`, `role:`, `game:`, `unit:`). One command writes one Temporary Stop over
  every target. `pipe on <target> --why "..."` ends it.
- **a-standing-hold.** `pipe off <target> --why "..." --standing "<the rule it stands on>"`: a hold under a long-standing
  rule. His own hold (`mod_owner_hold.py hold`, the owner layer) is a standing hold by its layer.
- **a-program-off.** Any other writer of a control switch (`pipe stop` on a scope, `pipeline_control.py off`,
  `pipeline_pause.py pause`, `control.import_live`): it goes through `control._switch` or `control.stop`, where the
  same repair applies.
- **the-count.** `./pipe set mod_pipeline.mods_at_once <N> --why "<evidence>"`: an integer from 0 to 50 (0 works no mod: every unfinished
  advancing mod that is neither stopped nor held reads WAITING). The order is
  the advancing order of `pipe queue`.
- **the-live-rows.** The switch rows of the control store; a row's `extra` JSON holds `temporary_stop` or `standing`.

## DOES NOT SURVIVE

- **an-expected-end-that-is-not-a-date.** An expected end written as an event ("after the step-through sitting") is
  shown, never read by a program; only a date or a `--end` condition of `pipe_off_end.py` can read DUE or lift.
- **a-tick-that-does-not-run.** The age-out binds at admission by itself (the row's `until`); the record of the lift
  and its log line wait for the next Maturation tick. A stopped tick timer is `rm-deadman`'s alarm, not this page's.
- **a-row-written-by-raw-sql-at-runtime.** A switch row written outside the five writers named in
  `UNCLASSED_WRITERS_ALLOWED` is not repaired at runtime; the publish scan refuses such a site in code.

## PROMISES

- **a-stop-with-no-age-out-gets-one-day.** A control switch-off written with no age-out becomes a Temporary Stop whose
  `ages_out_at` is its start plus `DEFAULT_AGE_OUT_S` (1 day), and the row's `until` is that time.
- **a-missing-part-is-filled-and-marked.** A part not given is filled (expected end `not stated`, age-out 1 day, what
  `new starts on <target>`) and `pipe off` prints the four-part template with each filled part marked
  `MISSING: ask him once`; nothing is refused for a missing part.
- **a-stop-past-its-age-out-lifts-and-logs.** `sweep` lifts every Temporary Stop at or past its age-out as one control
  act whose why carries the four parts, and writes one `TEMPORARY STOP AGED OUT` line with the four parts to the
  Conductor log; the daily digest reads the act from the store (`delegated_digest.py`, source `store_act`).
- **a-standing-hold-never-ages-out.** A standing hold (a `--standing` row or an owner-layer row) has no `until`, and
  `sweep` never lifts it, whatever the clock.
- **an-unclassed-switch-off-is-refused-at-publish.** `publish_scan` refuses any source file that writes a switch row
  outside the writers that classify (`UNCLASSED_WRITERS_ALLOWED`), so no new code path makes an UNCLASSED row; the
  scan runs at `./publish` through this page's test row.
- **the-migration-changes-no-on-or-off-state.** `migrate` writes only `extra` and `until` on today's unclassed rows; for
  every scope, the set of blocking rows is the same before and after the migration, and a migrated stop of his ages
  out one day after the migration.
- **pipe-show-prints-two-lists.** `lists` prints TEMPORARY STOPS (each with its four parts and the time left) and
  STANDING HOLDS (each with its rule); a row that is neither prints under UNCLASSED.
- **a-stop-whose-expected-end-has-passed-reads-due.** A Temporary Stop whose expected end is a date in the past reads
  `DUE` in `lists` and in the mod line of `pipe show` (and so in `./now`).
- **a-waiting-mod-reads-waiting-never-off.** A mod outside the count reads
  `WAITING (place k in line; the count of mods at once is N)` (where `k` is its place in the waiting line) in
  `pipe show` and in the tick's row. No such line holds the words OFF, stopped, paused or switched off.
- **the-count-admits-the-first-mods-in-order.** `count_order` admits the first N mods of the advancing order that are
  neither stopped, held nor passed, and `count_gate` removes every launch of a waiting mod from the tick.
- **a-passed-mod-takes-no-place.** `count_order` excludes mods at stage `passed` from both worked and waiting places.
  An unfinished mod retains its relative order; an unknown stage still takes a place. A new unfinished version
  takes a place again.
- **the-count-gate-skips-passed-mods.** The dispatcher's current rows supply stages to `count_order`, so a passed mod
  before an unfinished mod cannot withhold the unfinished mod's launch. Existing rows and live runs stay intact.
- **pipe-show-excludes-passed-mods-from-the-count.** `pipe show` reads `version/stage_record.json` under
  `concepts_dir()` directly (without importing `maturation.py`, so minimal clones stay green), so the worked and
  waiting lists exclude passed mods even before the next tick. A passed mod reads `PASSED (takes no count place)`;
  an unfinished mod outside the advancing order retains its existing label.
- **the-copy-carries-the-class.** The SteveDesktop copy (`control_snapshot.build`, `control._switches_of_copy`) carries
  `temporary_stop` and `standing`, so the two lists read the same on both machines.
- **each-limit-names-its-danger.** `DEFAULT_AGE_OUT_S` names its danger and evidence.

## LIFE CYCLES

- **a Temporary Stop:** written by `pipe off` (or any writer through `control._switch` / `control.stop`) → binds at
  once → reads DUE when its dated expected end passes → lifted by `pipe on` or, at `ages_out_at`, by the admission
  reading of `until` at once and by `sweep` in the next Maturation tick (rm-maturation-dispatch.timer), which records
  the act and the log line.
- **the count:** read by every tick; a mod's place changes when a stop or hold on a mod before it is written or lifted,
  or when a mod passes or starts an unfinished version.
  A mod that moves from worked to WAITING keeps its live run; only new launches wait.

Later lists beside this page: `polish.md`.
