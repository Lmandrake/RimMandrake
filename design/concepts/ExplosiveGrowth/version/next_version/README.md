# ExplosiveGrowth: work owed to its next version

ExplosiveGrowth (a composed engine member of Baroque Biomes, `mandrake.rm.biomes`) has no Maturation Pipeline record yet.
This page holds what the last Workshop item on it (`EXPLOSIVE_PLANT_GROWTH_1`, done 2026-12-10 at `568897e41714`) left
for the version that takes it into the pipeline. Owner lore for that version: `owner_lore_2026-12-01.md` beside this page.

## Proof hooks: a fresh read of `568897e41714` (no fault found that changes a reading)

These are minor faults in proof-only code. No one fixed them in that run, because each C# change needs a live re-run of
`probe_stalled`. The advancing list (`./pipe settings mod_pipeline.advancing`) did not hold ExplosiveGrowth, so game work
on the mod could not start.

- `RM_MapComponent_ExplosiveGrowth.DebugRunFullPass` does not test the gate that the tick tests
  (`!ExplosiveGrowthSettings.On || !RM_ExplosiveGrowthRegistry.Ready`). risk: with the engine off, one proof call steps
  frozen charges and sets `plantsRun`, so StepPlants runs until the next scheduled pass. Fix: return early on that gate.
- `DebugRunFullPass` calls `BeginSweep` while a live sweep is in progress (the tick waits for `ledger.SweepDone`).
  risk: the charges that the cut sweep did not reach lose that sweep's time. Fix: step the rest of the current sweep
  first, then begin the new one.
- `ProofStalled` runs `Pass`, and `Pass` ticks ruptures, so each call is one more rupture exposure roll for a pawn in a
  rupture zone. risk: an extra mutation roll on a map where a proof runs during an active rupture.
- `validation.py` `probe_stalled` compares `r` with a fixed 0.4, but `stuntedMultiplier` is a Mod Settings slider
  (0.1 to 2). risk: a run with a changed setting reads FAIL while the game is right. Fix: `ProofStalled` prints the
  setting, and the check compares with that value.
- The control arm of `probe_stalled` cannot show whether the spill wets the dry native: a dry 0.5 charge also survives
  one pass. With `chargeHours` = 1 and a long time since the last sweep, the control charge can pop, and the row reads
  FAIL while the game is right. risk: a weak control, and a false FAIL at extreme settings.

## Soak routes that other mods own (the engine side is ready)

`ExplosiveGrowthAPI.Soak` and the roster's `soakWeathers` are ready. No system calls them for these three routes:
`red_water` (Contagion rain), `scald_melt` (the Scald) and the Greentide extract. Each one is work in its own mod, and
each mod needs its own design pass.

## Retired with the GREEN levels

The X2 perf gate (TPS with soaked plants at 90% or more of soak-off) and the X3/X5 north-star soak-route bars were
`GREEN-MIN` criteria (A4, A5). The Conductor's standing ruling (`standing_rulings.md` §North-star validation state,
`3ecb17371e3e`) retired that level. When this mod enters the Maturation Pipeline, its Designer decides whether a
perf bar and soak-route bars return as locked bars.
