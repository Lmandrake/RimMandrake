# BOUNDARY: the MATURATION_PAUSED alarm line, Design Version 0.1.0

Code: `src/RimMandrake/Utils/ops_watch.py` (`paused_past_line`, the `maturation.paused` reading of `c_maturation`),
`src/RimMandrake/rimflow/maturation_autonomy.py` (`_klass`'s paused clock `paused_since` / `paused_min`, `annotate`)
and the `maturation.paused` row of `src/RimMandrake/Utils/ops_watch_rules.json` (its `paused_min` line; the pipeline
fixture `src/RimMandrake/rimflow/fixtures/settings/Utils/ops_watch_rules.json` is the same file). Item:
`OPS_MATURATION_MOD_PAUSED_FYEB_TQUY`. Each promise has a test of its name in
`src/RimMandrake/Utils/selftest_paused_alarm_line.py`.

The case: with the line at "any paused mod", the alarm rang five times on 2026-12-11 (ops_watch `alarms_log.jsonl`
on Archmagi), each ring an Operations run and a work bundle; two rang on pauses the tick cleared itself in 29 and 42
min. Of 320 pause episodes 2026-11-15..12-12 (maturation dispatch `ticks.jsonl`) the median lasted 17 min and 75% under
54 min. The danger is a pause nobody acts on: 149 min (DirectSun, 2026-12-11), 1387 min (Graffiti, 2026-11-17),
2933 min (FlowWorks, 2026-11-16). The line is 60 min, the hour of `OPS_MATURATION_IDLE_ADVANCING_MOD`.

## ACCEPTS (the only inputs the code is built for)

- **a-dispatch-reading.** The tick's `reading.json`: its `paused` list (`"<Mod>: <status>"`) and per mod `paused_min`
  or, in a reading written before `paused_min`, `for_min`.

## DOES NOT SURVIVE (not promised)

- **a-mod-that-flaps.** A mod that leaves the paused class (a steward or fixer launched, an owner card) and pauses again
  starts a new clock, so a pause the pipeline keeps re-entering under the line never rings. The stalled and
  idle-advancing alarms and `maturation_dispatch.py status` still show it.

## PROMISES (each one is owed a test of the same name)

- **a-pause-the-pipeline-clears-within-the-line-does-not-ring.** A mod paused under `paused_min` minutes is not counted
  in `maturation.paused`; the reading says how many such brief pauses there are (`brief`).
- **a-pause-past-the-line-rings-and-names-the-mod.** A mod paused `paused_min` minutes or more is counted, and the
  reading's `first` names it with its minutes.
- **the-paused-clock-spans-pause-reasons.** The clock runs from the first tick in the paused class while the mod stays
  in it, whatever pause reason each tick gives (`cards_open` then `blocked` is one stretch); it ends when the mod
  leaves the class, and the dispatch reading carries `paused_min`.
- **a-reading-without-paused-min-reads-the-class-clock.** A paused mod with no `paused_min` is read by its `for_min`;
  one with neither is counted past the line, never as zero.

Later lists beside this page: `polish.md` (none yet).
