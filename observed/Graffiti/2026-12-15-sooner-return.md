# Sooner mode after an expired claim

Ticket: `RIMMANDRAKE_HOLD_SOONER_RETURN_WHEN_MODE_FLIPS_MID_CLAIM`.

The production fix already landed in `f031c9e1bca8032888513d7c3b55fa5e823af67b`:
`GameComponent_RaiderPressure.Refresh` initializes the first Sooner deadline with
`now + ret`. This run adds regression evidence; it changes no shipping C# or DLL.

## Offline readings

Command: `python3 src/RimMandrake/Graffiti/selftest_graffiti_sooner_return.py`.
The test compiles the production Refresh body and pressure kernel, substituting
engine services for the clock, standing marks, notifications and raid execution.
The clock is 2,000,000 ticks and the existing claim is 1,200,000 ticks old.
The expired-claim cases cover both one and two standing marks.

| Pressure push | Return delay | Remaining after switch | Returns fired |
|---|---:|---:|---:|
| 1.1 | 818182 | 818182 | 0 |
| 1.5 | 600000 | 600000 | 0 |
| 3 | 300000 | 300000 | 0 |

All five cases passed: expired-claim switch, new Sooner claim, stable deadline
and one return at due, cancellation and re-entry through Larger, and cancellation
when disabled or the last mark disappears. The executable Refresh from
`34566d88f5d1a4adfc27a9dc373de49ae4a014ab` (the fix's parent), supplied with
`--source`, failed the expired-claim case with `returns=1` and no pending return.
The new-claim, due-time and cancellation controls stayed green on that old source.

Command: `python3 src/RimMandrake/Graffiti/selftest_graffiti_scene_readings.py`.
All three cases passed. The added case first failed on the original scene because
no old-claim clock setup occurred. At `7328f70d054c7994bb222eaca49a0e93ce7bbfa2`, the scene set the paused
clock past the full delay with a declared time exception, read the Sooner
deadline, cancelled Sooner, and restored the clock. No days of simulation
weathered away the fixture.

## Game evidence

The former `sc_raider_pressure` was replaced by `sc_pressure_points_read` on
2026-12-05. The relevant component is
`sooner_flip_mid_claim_returns_after_the_delay`; the scene’s 3,000-tick wait did
not reproduce the ticket's claim older than 15/push days.

Targeted job: `J20261216T030648Z-f13cfe`, submitted against
`7328f70d054c7994bb222eaca49a0e93ce7bbfa2` with:

```
python3 src/RimMandrake/Utils/testq/testq.py submit Graffiti --rows sooner_flip_mid_claim_returns_after_the_delay --purpose fix --by BENCH --sha 7328f70d054c7994bb222eaca49a0e93ce7bbfa2 --for-item RIMMANDRAKE_HOLD_SOONER_RETURN_WHEN_MODE_FLIPS_MID_CLAIM --lane stevedesktop
```

The job finished DONE on Steve1 at 2026-12-15 19:11:33 PST, modcheck exit 0.
All three requested rows passed; six rows after the targeted prefix were NOT_RUN.
The deciding row read:

```
sooner_flip_mid_claim_returns_after_the_delay PASS
claimAge >= 600250, returnIn 600000, delay 600000
```

The claim age exceeds the setting's 600000-tick delay, and the faction still has
the entire delay remaining after the switch. The pressure prerequisite read three
standing marks for Fur of wanfakott, pressure True, returned False, and no pending
return in Larger mode. Larger raid points were 1500 versus vanilla and control
faction points of 1000.

## Independent read

The sealed fresh read of `7328f70d054c7994bb222eaca49a0e93ce7bbfa2` found that a
future regressed scheduler could dispatch a real raid before the expired-claim
live probe reported failure. The reader repaired the scene to use half the delay
while retaining the full-delay assertion. Expired claims stay in the offline
harness, whose FireReturn is a fake; the reader also added two-mark coverage and
made the scene replay require a real transition through Sooner. The repair landed
as `1fff9545cb88cddbf2a50d4d2f6ab1f8421108cc`. The scene was flagged under the
one-read contract; the flag records the apparatus repair, not a shipping C# defect.
Both offline commands passed on the repair. No shipping C# changed between the
expired-claim live receipt and the reader repair, so the game measurement still
applies to the ticket's scheduling criterion.

The live probe measures scheduling in an actual game with a declared clock
exception. The live probe does not measure natural passage of days, weather survival, or raid
generation. The current half-delay live fixture was replayed offline, not rerun in
the game during this job.
