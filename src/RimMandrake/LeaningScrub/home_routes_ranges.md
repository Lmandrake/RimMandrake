# Route station: declared situations

The adapter stages original colony actors, resource stacks, a stockpile, an armed
shortcut and an independently controlled clear detour once. Readers use those
saved identities. Each branch restores its actual baseline save before changing
orders. No helper moves a pawn, completes a haul or edits a permission token.

The protocol varies automatic hauling with a detour, no safe route, reopened detour and obstruction during a planned journey. Named travel and selected-stack haul cover completion, cancellation and active-chain save/reload. Controls include an unrelated pawn and a body above the loaded physical threshold. Ordinary work uses the actual
work AI and an enabled Hauling work type. Explicit crossings use only the shipped
RM_ExpeditionRoute and RM_ExpeditionHaul jobs. A generic forced Goto is a negative
control; its playerForced flag grants no permission. Native body sizes are read,
not written. The large body must first demonstrate ordinary free-cell movement.

The independent record reads native positions, job identity/start time, next path
cell, carried item and health, and original hazard identity/growth. Production
scope and contact projections come from the separate runtime capture. Change-only
native tracks are expanded only inside a checked complete run: the native recorder
samples every tick and emits changes. A missing first value, bad terminal record,
identity link, dropped row, unrecorded tick or unavailable original hazard refuses
the observation. The same route_observer checker reads both ledgers. Save/load
splits a capture into two segments; actual tick and job/scope equality must hold
at that boundary. Missing observations never become an empty successful channel.

The bounded offline sweep challenges stream gaps, wrong pawn/job/map identity, foreign permission and omitted lifecycle events. Other challenges cover sparse samples, body controls, wrong destination, missing pickup/return, save mismatch, control inputs and stage/read separation. The challenges are protocol fixtures, not simulated RimWorld AI.
Each reading prints its worst fault count, zero fault limit and observed cases.
The phase ceiling is the existing route contract's 6000 game ticks; the ordinary
no-path observation uses the same ceiling. Geometry and stack counts are fixture
dimensions; they are not gameplay tuning. No raid or flyer flight is staged.

Full home-route acceptance also requires the locked forty-colonist, twenty-delivery,
two-route maintenance workload, two Gale onsets, wilderness spread, and developed
exclusions for both creep and Walking. Useful wind work is shared with the joined
colony station. Token reconciliation alone cannot decide those growth, upkeep,
landmark or wind bars. The route adapter must return only the bars for which it
collects all required readings; unsampled obligations remain UNMEASURED.


The adapter module is `src/RimMandrake/LeaningScrub/home_routes_range.py`.
Its bay is 64x56, with `disturbs=["none"]`, `reads_needs=true`, and fire,
hostile, downed, error and non-Clear weather interferers. The module emits
`ordered_crossing_policy` and `ordered_travel`; the remaining home showcase bars
need their own growth/upkeep/wind readings in the composite scenario.

The exact offline command is
`python3 src/RimMandrake/LeaningScrub/selftest_home_routes_range.py`.
The staged live reader is `home_routes_range.read(session, staged)` inside
`python3 src/RimMandrake/Utils/range_live.py visit LeaningScrub --game <free-game> --scene home_routes_expedition`.
The composite manifest must include the other scenario readers before that visit.
No game command ran during this build. A real authorized pass still decides
native hauling, reservation feasibility, permission scope, physical blocking,
recalculation after the gate control, and actual saved-chain continuation.

The native session bindings are restored after each load, preserving original
cast aliases. The bridge's standard job track tolerates an actual null job.
Paused reads use the engine's `Job.ToString` serializer to obtain an independent
current job identity; production exports never supply that identity. Persisted
actor/job/cell/health/growth and scope clocks are compared across reload. The
unsaved native path cache remains visible without becoming a saved-state promise.

Cancellation follows the final native sample at the same paused tick. The full
streams and direct before/after cancellation reads remain in scene evidence.
The half-open route checker receives the earlier chain window. The independent
all-cell safety check still reads the boundary sample and all later samples.
No cancellation boundary can conceal an unauthorized movement or retained scope.
