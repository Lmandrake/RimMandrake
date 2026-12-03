# BOUNDARY: a version's stage spend lines are set at its lock from measurement, Design Version 0.1.0

Code: `src/RimMandrake/rimflow/spend_lines.py`, and its one caller `size_spend_lines` in
`src/RimMandrake/rimflow/maturation_dispatch.py` (a tick step before `decide`). Item:
`RIMMANDRAKE_SIZE_BUILDER_STOP_FROM_MEASURED_TOKENS_PER_BAR`. Written 2026-12-03. Each promise has a test of its name in
`src/RimMandrake/rimflow/selftest_spend_lines.py`.

The event: every mod version's stage line was `stage_ceiling_tokens` (250M weighted tokens), a number from no
measurement of the mod. At 5:27 PM PST 2026-12-02 the Conductor typed three lines by hand for the first advancing mod
(Ignition 0.1.0: 75M, 50M, 75M). The 75M line stopped the builder at 5:47 PM, but on a counting fault (the builder's
own launch cap was read as spent; `a-live-builders-launch-cap-is-not-its-spend` on the report-cards page), and the
Conductor took the lines back.

The rule: the line of a stage = the highest weighted tokens per new-or-changed bar that a finished version measured
at that stage, times this version's new-or-changed bars, times `MARGIN` (2). The floor is `FLOOR_RUNS` (2) of the stage's
run cap. The `stage_ceiling_tokens` setting caps both the measured line and the floor. The tick writes it as the mod's `pipe limit` with
`control.set_limit`, once per version and stage (idem key `spendline:<Mod>@<version>:<stage>`, and the tick state's
`spend_lines`). The act's why names the measurement: the rate, the version that gave it, the bar count and how it was
counted, the bound that set the line, and each version that could not be measured.

The measured figures on 2026-12-03 (offline build, weighted tokens per new-or-changed bar): ExplosiveKnockback 0.2.0
0.22M, FlowWorks 0.1.0 1.09M, GimmeSomeSlack 0.2.0 1.69M, 0.3.0 1.43M, Pyrelands 0.2.0 0.67M. An 18-bar first version
reads 75M (the floor), 50M (the floor) and 98M. Per bar of the whole table, the rates are 0.12M to 0.23M, and a 30-bar
first version would read a line near 21M against 43.7M that WreckedMachines 0.1.0 spent and was still spending. So the
count is new-or-changed bars (`maturation.round_scope`).

Offline simulation: yes. The step is a pure function of the concept records, the locked bars, the pass tags (stood in
by `maturation._tag_show`) and the settings; the test drives the real code on a temp tree and a temp control store.

## ACCEPTS (the only inputs the step is built for)

- **a-finished-version.** A record at `his_walk` or `passed`: the current `version/stage_record.json`, or one that
  next-version set aside as `version/stage_record_<version>.json`. Its spend: the current record through
  `version_spend_rows`; a set-aside record, its own rows plus `run_spend.jsonl` rows that ended from its `seeded.at` to
  its successor's. Its bars: the current record through `round_scope`; a set-aside first version, every bar at its pass
  tag; a set-aside next version, the bar ids new since the previous pass tag.
- **a-locked-version.** A record before `offline_build` whose `VERSION.json` is locked at the record's version, with
  `version/locked_bars.json` of that version.
- **the-settings.** `stage_ceiling_tokens`, `cap_tokens`, `blind_cap_tokens` and `ingame_cap_tokens` of the tick's
  config.

## DOES NOT SURVIVE (not promised)

- **a-changed-bar-of-a-set-aside-next-version.** A set-aside next version counts only the bar ids new since the
  previous tag; a bar whose words changed is not counted, so its rate reads higher (a higher line).
- **a-joined-spend-row.** A run recorded over several stages gives no rate to any of them (never split by a guess).
- **a-version-already-past-its-lock.** A version that reached its offline build before this page keeps its line
  (the ceiling, or a Conductor's `pipe limit`). Nothing is set mid-stage.
- **a-measurement-under-the-real-spend.** Spend rows from before weighted tokens (list dollars) and runs that no row
  recorded do not count, so a rate can read low. The floor of two run caps, capped at the stage ceiling, bounds the harm.

## PROMISES (each one is owed a test of the same name)

- **a-newly-locked-version-reads-its-line-from-the-finished-record.** A locked version with 18 bars and one finished
  version on record reads each measured stage's line from that record through `stage_spend`, not
  `stage_ceiling_tokens`; the act's why names the record; an unmeasured stage keeps the ceiling.
- **the-line-is-set-once-per-version.** The step writes one act per stage and version; the next tick and a tick with
  its state lost write none.
- **a-version-past-the-lock-is-not-sized.** A version at or past its offline build gets no line.
- **no-finished-version-leaves-the-ceiling.** With no finished version that measured a stage, no line is written for
  it and the ceiling stands, said.
- **an-unlocked-version-waits-for-its-bars.** A version that `VERSION.json` does not name as locked gets no line and is
  not marked sized; the tick after its lock sizes it.
- **the-floor-and-the-ceiling-bound-the-line.** A line is at least two run caps of its stage, up to
  `stage_ceiling_tokens`. If two run caps exceed the ceiling, the line is the ceiling. Its why names the bound that set it.
- **the-rate-counts-new-or-changed-bars-and-skips-joined-rows.** A finished next version's rate divides its stage spend
  by its new-or-changed bars; a joined row gives no rate.
- **a-later-conductor-limit-stands-over-the-line.** A `pipe limit` written after the line is the line. A line that
  stands on the mod at the lock (the previous version's, or a Conductor's, read through `PC.limit`) is replaced, and
  the act's why names it; `pipe undo` of that act gives it back.

Later lists beside this page: `polish.md` (none yet).
