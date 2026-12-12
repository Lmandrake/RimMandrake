# Joined colony walk: declared situations

The driver reads the shipped game jobs, resource holders and production capture;
it contains no replacement harvest, rub, fuel or smother decision. The fixture
contains forty fed, living colonists, two mature sweetlines, two ready shearable
Muffalo, two claim stands, a Twitcher, original expedition stacks, a wood/cane
stove, tailoring benches and a wind turbine. A harvested tree is never regrown.
The second tree holds a separate real rub deposit through the save.

The protocol sweep varies missing actors, changed identities, absent return,
absent production, non-burning fuel, changed claim duration, missing reload,
unpowered work, unbanked felt, clock overruns and living sentinels. Two orders
start from the identical saved baseline. Every job/predicate phase has the
contract's 6000-tick ceiling; polls count elapsed game ticks and retain sampled
jobs, needs, health and physical counts. A timeout refuses the observation.
Initial coat readiness and plant maturity are fixture preconditions, never
outcomes. The reader never repeats the fixture writes, resets a coat, regrows a
tree or replaces an actor. The same harvested tree and separate bank tree remain
through the actual mid-run reload. Initial expert worker skills, disabled
automatic animal handling, and the stove's manual-refuel policy are explicit
player fixture settings; the work and resource changes are actual completed jobs.

Each arm previews seventeen fixed phases and one to three useful bulk cooking
jobs, at most twenty phases. Every phase keeps its actual first/last independent
snapshots, bounded clock, sampled jobs/positions/needs, labor and physical counts.
An unfinished phase remains on the failing record. Three explicitly bounded
production captures per arm retain full item/holder snapshots and event order.
The investigator's declared 100000-event/object bounds prevent unbounded
retention; an overflow refuses the observation. Only the long smother scheduling
edge is compressed to 6000 ticks. The original configured 120–600-day frozen
duration and actual start/due fields are read and retained independently.

Loaded definitions must retain original IDs (`saveCompressible=false`) for every
identity-bearing actor, holder and resource. Native map compression applies to
explicitly compressible stone/chunks, not WoodLog, RawRice, Steel or the mod's
authored resources and plants. Such a loaded-def change refuses preflight rather
than rebinding a promised original identity. Unrelated compressed items are
explicitly outside the economy instrument's declared item scope.

The range adapter is `src/RimMandrake/LeaningScrub/colony_walk_range.py`, size
96x96, `disturbs=["wind"]`, `reads_needs=true`, with fire, hostile, downed, error
and non-Clear weather interferers. The actual map must be 250x250, as the saved
colony contract specifies. Setup returns its measured original-ID manifest;
`read(session, staged)` never calls setup. The locked catalog entry remains
`bridge: src/RimMandrake/LeaningScrub/validation.py scene_colony_walk`; its direct
bridge route requires `LSCRUB_COLONY_WALK_STAGED` naming the adapter result JSON.
The range route calls the identical driver directly from the landed plan:
`python3 src/RimMandrake/Utils/range_live.py visit LeaningScrub --game <free-game> --scene colony_walk`.
These commands are written for the live pass; none ran during this build.

This bounded walk does not cover arbitrary maps, all crafting skills, all
weather histories or arbitrary colony population sizes. Those dimensions belong
to their own deciding checks; this joined scene tests the fixed saved-colony
contract in both action orders. It stages neither raids nor flyer flight.
