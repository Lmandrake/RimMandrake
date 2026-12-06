# BOUNDARY: the tick runs the preflight of a newly opened version in its own unit, Design Version 0.1.0

Code: `src/RimMandrake/rimflow/maturation_autonomy.py` (the `autopreflight` act: `_preflight_owed`,
`_preflight_unit_holds`, its branch in `execute`), `src/RimMandrake/rimflow/maturation_dispatch.py`
(`preflight_unit`, `preflight_worker`, `preflight_result`, the `preflight-unit` command), and
`src/RimMandrake/rimflow/control.py` (`FAMILIES["preflight"]`).
Items: `RIMMANDRAKE_RUN_PREFLIGHT_PROGRAM_WHEN_RECORD_NAMES_OLD_VERSION` and
`RIMMANDRAKE_FIX_NEW_VERSION_RUNS_ITS_PREFLIGHT_NOT_WAIT_FOR_HAND`, written 2026-12-06.
Each promise has a check of its name in `src/RimMandrake/rimflow/selftest_preflight_unit.py`
(the six tick-level checks also live in `src/RimMandrake/rimflow/selftest_maturation_autonomy.py`, `preflight_unit_checks`).

Why: on 2026-12-06 GimmeSomeSlack 0.4.0 (opened 00:12 PST) read PAUSED "preflight.json for 0.4.0: another version",
and Ignition 0.2.0 (opened 00:44 PST) waited on the same old record. The one preflight program
(`preflight.py`, page `design/specs/2026-12-05-preflight-one-program/boundary.md`) was built, and nothing launched it:
`maturation.py next` said "launch: none at this stage". Every next-version opening paused there. The program runs
the mod's offline tests: 43 s for Ignition 0.2.0 and more than 16 min for GimmeSomeSlack 0.4.0, measured 2026-12-06.
That is too long for the tick, so it runs in its own unit, as the game deploy does
(`design/specs/2026-11-24-game-deploy-own-unit/boundary.md`).

## ACCEPTS (the only inputs this is built for)

- **an-old-record.** A mod at Preflight (Stage 2) whose `version/preflight.json` is absent, unreadable or of another
  version, and whose `VERSION.json` reads this version, with an authorized lock (`maturation.design_version_locked`).
- **a-result-file.** `preflight/<Mod>.json` in the Dispatch state folder, written only by `preflight_worker`.

## DOES NOT SURVIVE (not promised)

- **a-record-of-this-version-that-refuses-to-stage-one.** A record of this version with a refusal that routes to
  Stage 1 is read as before: the mod reads blocked with the record's reason. The unit does not run again for it.
- **a-hand-edit-after-the-landing.** A test table changed after the unit landed its record is not read again until
  someone runs `preflight.py run <Mod> --write`.
- **two-units-for-one-mod.** The tick starts one unit for each version (its steward key). A unit started by hand beside
  it is not seen.

## PROMISES (each one is owed a check of the same name)

- **an-old-record-starts-the-preflight-unit.** The tick starts `maturation_dispatch.py preflight-unit <Mod>` in its own
  unit. It starts no steward run and no pause.
- **the-mod-reads-live-while-the-unit-runs.** The row reads `live` and names the unit. No second unit starts.
- **an-unsynced-landing-reads-settling.** When the unit ended and landed a commit that this tree does not hold yet, the
  row reads `settling`, never a pause.
- **the-landed-record-is-read-and-moves-the-mod.** The tick after the landing reads the record of this version, and the
  program exit moves the mod as it does for any record.
- **a-failed-unit-is-read-as-tried.** A unit that ended with a failure, or with no result, and left the old record is
  read as tried, with its own text. A transient failure is tried again within `launch_tries`. Else the row takes the
  act's repair route. No second unit starts on its own.
- **an-unlocked-version-starts-nothing.** A `VERSION.json` without an authorized lock starts no unit. The record's
  refusal stands.
- **a-table-refusal-starts-a-table-steward.** A record of this version whose refusals route only to Stage 2 and
  Stage 3, with at least one to Stage 2 (an absent or wrong test table), starts one steward run of kind
  `preflight_table`, keyed by the version and the set of its Stage 2 refusals. Its brief names each refusal, the
  table's form and the rerun `preflight.py run <Mod> --write`. The same refusals read again spend the same key, so
  no second run starts on an unchanged input; a Stage 1 refusal stays blocked. (Item
  `RIMMANDRAKE_REPAIR_UTILITYCREATURES_FORM_REFUSAL_AT_RUN_THREE`: a first version reached Stage 2 with no table, and
  nothing in the pipeline wrote one.)
- **the-unit-is-admitted-by-control.** `preflight_unit` goes through `control.launch_unit` under the registered
  `preflight` family in `control.FAMILIES`, with `RuntimeMaxSec=PREFLIGHT_MAX_S`, and `pipe off family:preflight`
  refuses the launch before `systemd-run`.
- **the-worker-writes-new-version-preflight-and-names-failure.** After `maturation.next_version` opens a next version
  at `preflight` with an older `preflight.json`, the tick starts the preflight unit through control and
  `preflight_worker` runs `preflight.py run <Mod> --write` so `preflight.json` carries the new version and a verdict
  and the next tick advances; when `preflight.py` cannot run (exit 2), the worker records `state="fail"` naming the
  error, leaves `preflight.json` untouched (never a pass), and the tick reads it as tried without advancing.

## LIMITS

- The unit's `RuntimeMaxSec` is 6 h (`PREFLIGHT_MAX_S`). Danger: a hung test keeps the mod `live` for good, and no
  other act starts on it. Evidence: `preflight.py` guards each test at 3600 s. The longest whole run measured is more
  than 16 min (GimmeSomeSlack 0.4.0, 2026-12-06). 6 h is more than 10 times that run. A unit stopped by the guard ends
  with no result, and is read as tried.

## Offline simulation

Yes: the real tick (`maturation_dispatch.tick`) runs against fake units, a fake result file and a fake git ancestry
check, over a hand-made concept in a temporary tree. The unit body (`preflight_worker`) runs for real on the first
real case; no game is in it.
