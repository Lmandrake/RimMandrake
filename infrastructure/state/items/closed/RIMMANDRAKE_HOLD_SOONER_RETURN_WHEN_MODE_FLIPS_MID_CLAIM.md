## spec
Polish for Graffiti's `raider_pressure` bar, found by blind challenge cycle 2 on 2026-11-17.
The original `since + ret` scheduler could immediately dispatch a return when the player
switched an old claim from Larger to Sooner. The production fix landed in
`f031c9e1bca8032888513d7c3b55fa5e823af67b`: initialize the deadline with `now + ret`.

## criteria
a mode switch mid-claim schedules the return no earlier than the switch plus ret (or keeps since + ret only when that is still ahead)

## verify
Evidence: `observed/Graffiti/2026-12-15-sooner-return.md`.

`python3 src/RimMandrake/Graffiti/selftest_graffiti_sooner_return.py` compiles the
production Refresh body and kernel with fake engine services. The expired-claim
case was RED on `34566d88f5d1a4adfc27a9dc373de49ae4a014ab` and GREEN on
`7328f70d054c7994bb222eaca49a0e93ce7bbfa2` and the independent reader repair
`1fff9545cb88cddbf2a50d4d2f6ab1f8421108cc`.

The old `sc_raider_pressure` is now `sc_pressure_points_read`, selected by the
row `sooner_flip_mid_claim_returns_after_the_delay`. Live job
`J20261216T030648Z-f13cfe` on Steve1 at `7328f70d054c7994bb222eaca49a0e93ce7bbfa2`
passed all three requested rows. The switch read `claimAge >= 600250,
returnIn 600000, delay 600000`, covering the old claim requested by this ticket.
The fresh reader subsequently shortened future live probes to half the delay to
avoid dispatching a raid on a regressed build; the offline test covers expired
claims with one or two marks across the settings slider. Shipping C# is unchanged.
