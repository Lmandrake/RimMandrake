# Pyrelands 0.2.0 — blind challenge, cycle 1

Unit: RIMMANDRAKE_JUDGE_PYRELANDS_BLIND_CYCLE_ONE_TESTS_FIRST (seat BENCH, detached).

## Start time
2026-11-27T17:44:56Z (UTC), before any mod file was opened.

Blindness note: the launcher's brief told me to read the brief whole, and the brief carries the
"Steward's decisions" section in its own text, so I read that section before lane 1. It holds dated
Conductor hold/release/re-pin lines on 0.1.0 (no findings, no test results). Nothing else on the
sealed list was opened before lane 1 was committed.

## Lane 1
Resumed 2026-11-29T07:46Z (UTC) after the first run (stopped by pipe stop ct_000271, then killed from outside) left only the
skeleton; still blind: nothing on the sealed list was opened before this section was committed.

`lane1/run_lane1.py` (C# `lane1/BlindLane1.cs` against every Verse-free kernel file, plus Python reads of the settings, defs and
source) wrote `lane1/lane1_rows.jsonl`: **75 rows: 29 PASS, 4 INFO, 42 UNSETTLED, 0 FAIL** [measured].
- The 8 offline bars: every one has PASS rows and no FAIL (ash probe parts and refusals, the four ash cells, the bonus clock,
  black-rain watering, the ash-slider sweep; settings scribe defaults, slider ranges, masters, readers, world switch; plain
  switches and gates on conditions; engineered text; firebreak and breaker cut, sprayer kept; art paths resolve; the
  crestfeather's own picture and only the hawk dropping it).
- Stage-6 kernel halves, all PASS: Fire pace sweep, wind probes never sideways or back, carry plan conservation, foam-path
  target, furnace warmth and charge, roof wither conservation (deaths spread over 24 long ticks, 0.63..1.40 days), hawk
  letter, trophy and drop rules.
- 42 UNSETTLED rows are `not_kernel`, one per bar that proves at Stage 6 or later (every locked bar but the 8 offline);
  each names its kernel-half rows where it has them.
- INFO: (a) the probe's gate-off refusal text still names "the Baroque Biomes roster toggle", which the gate no longer
  reads (text only); (b) at slider edges (watered fertility at the cap 2.0, or set below dry) the bar's comparisons lose
  their sense by the player's own setting, never at shipped values; (c) "a game that still works with every switch off"
  is a runtime fact, not decidable offline; (d) every labelled def has a description.
- Three faults of lane 1's own new tests were seen on its first run and fixed before this record (harness, not the mod):
  a future-dated burn stamp counted as "age"; a `Biome == null` check matched as a biome-name read; the fire-clock
  label's generic "the biome's" (the standing-burn trait, biome data) matched as naming a biome.

## Lane 2 reruns
(not started)

## Planted
(not started)

## Faults
(not started)

## Fixes
(not started)

## Steward's decisions enacted
(not started)

## Tests edited
(not started)

## Unsettled
(not started)

## Exit
offline_bars: {ash_fertility_probe: red, biome_text_says_engineered: red, inv_firebreak_firefoam: red, inv_lightning_breaker: red, inv_settings_gate: red, inv_art_and_text: red, mechanics_switch_plain_no_biome: red, crestfeather_has_its_own_look: red}
problems_open: 0
exit_met: false

## Owed
The whole cycle: lane 1 (rows above), then lane 2. Item RIMMANDRAKE_JUDGE_PYRELANDS_BLIND_CYCLE_ONE_TESTS_FIRST stays open (LEFT OPEN note).
