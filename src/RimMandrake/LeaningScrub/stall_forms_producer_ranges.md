# Native Stall and vine collection ranges

This producer covers the exact five families and named arms in
`check_stall_forms.ARMS`. It uses original staged actor/stand/item identities,
native job origins, physical motion/progress and attributed damage. No direct
Stall pass, forced hunt, forced awakening, fabricated craft or positive grant
substitutes for production interactions. Setup and read remain separate.

The declared dimensions are the existing master/feature switches, actual
Normal/Stall/recovery weather, small/large bodies, idle/feed/flee, cover/motion/lee,
reachable/blocked prey, grounded traffic/no traffic, venom switches and damage
factor, current claim clocks and actual resource/craft/consumption lineage.
Every missing channel remains UNMEASURED. No raid or flyer flight is staged.
Airborne is a negative read of an already airborne condition only; the driver
never creates flight. Temporal appearance requires actual captures and a fresh
sealed look. Synthetic protocol tests establish no live outcome.

## Grounded native Stall hunter: bound before any live advance

The earlier prohibition on advancing any flight-capable species was our rule,
stronger than the owner's prohibition on testing flight. The native Zellik may
be observed on the ground only after this contract has an independent check.
No flight toggle, flight blocker, fake hunter or direct hunting helper belongs
in the scene. Flight-specific owner bars remain separate.

Native source inputs are the decompiled 1.6.4871 and1.7.5028 files under
`/mnt/d/ClaudeWork/build/rimworld-source/<version>/Assembly-CSharp/`: `RimWorld/Pawn_FlightTracker.cs`,
`Verse/AI/Pawn_JobTracker.cs`, `Verse/AI/Pawn_PathFollower.cs`, `Verse/Pawn.cs`,
`Verse/Pawn_HealthTracker.cs`, `Verse/AI/Pawn_MindState.cs`,
`Verse/AI/MentalStateHandler.cs`, `RimWorld/JobDriver_PredatorHunt.cs`,
`RimWorld/JobGiver_ReactToCloseMeleeThreat.cs`, and `Verse/AI/ThinkNode_QueuedJob.cs`.
Core `Defs/ThinkTreeDefs/Animal.xml` and `Defs/JobDefs/Jobs_Animal.xml` / `Jobs_Misc.xml`
were read in both the 1.6 backup selected by `game_paths.GAME_DATA` and installed 1.7.
No decompiled game implementation is copied into this repository.

Measured source identity (from the inputs' metadata and SHA256, also recorded by
`Utils/source_index/PROVENANCE_<version>.md`):

| Build | Assembly-CSharp MVID | Assembly-CSharp SHA256 |
|---|---|---|
|1.6.4871|61e41735-6189-4da4-9d21-0260257b5097|5cf1b5be399d5b1c9c56ca72c9d35b4ecf307feacf5859d04ac5a1aa5926356a|
|1.7.5028|6f7d697f-4f6a-4a0f-8b3d-f49f2df13554|2c7329071431f108378cc1d2c2b0d2a3dcebd5d3053d7bd4f60684fd00966919|

The observer reads the actual loaded JobDef flags. Wait, PredatorHunt, Ingest,
Flee, FleeAndCower and LayDown do not request flight; AttackMelee and GotoWander
do. The latter two are instrument controls and are never issued. FlightTick
cannot take off from its grounded branch; Notify_JobStarted is the relevant
native flight-start edge. A new/current job with either flight flag refuses the
contract. A different native source identity also refuses it.

The physical chamber is closed and empty apart from one healthy wild Zellik,
one healthy wild prey and the declared ground food/cover/windbreak. No other
pawn may block their paths. No fire, hostile, incident, mood-need or health
condition is admitted. The hunter starts on indefinitely ordered native Wait_Wander with JobTag Misc,
full food and rest. Loaded isIdle=false and actual mindState.IsIdle=false are
read back. This def is explicitly idle for the shipped StallHunt selection,
while native queueing treats it as nonidle. It is never released to wandering.
The actual occupied-rectangle separation must exceed three cells on an axis:
native PatherTick enters at most one cell per pawn per game tick and native
Touch melee needs adjacency. This is a derived safety bound, not a gameplay
number. The staged 29-cell gap is a test region inside the shipped 45-cell search
radius and is read back, never assumed.

Before any tick, the driver queues two actual player Wait jobs behind the
nonidle Wait_Wander and reads back both IDs, flags and the unchanged current
job. Native idle Wait is NOT used for arming: TryTakeOrderedJob replaces an idle
job even with queue:true. Wait_Wander with Misc is a distinct native nonidle
case and its queued branch enqueues the different Wait def. The queued jobs
protect even a wrong hunt attempt that immediately fails; the prefix attempt
counter catches that case, rather than relying on a successful-job postfix.

The scene stops at the exact native hunt-attempt tick using the scene library's
per-tick counter condition, then independently reads the successful current
PredatorHunt and its original job ID. Both movers can take at most one step on
that tick, so a reachable positive cannot attack, consume prey or finish before
the stop. The queued Wait IDs must remain intact before further ticks. The
driver never lets repeated invisible failed attempts drain the queued handoff.

The next phase stops at the first attributed attack or at the first guard edge,
with 6000 as the maximum predicate budget. It does not park the hunter for 6000
ticks after the attack. The guard reads health, mental/posture, food/rest, current
job, queue and path progress on every native tick. It rejects the first remembered
path blocker or stalled valid path: this precedes PatherTick's180-tick / remembered
blocker branch that can create flight-starting AttackMelee. No further tick is
played after a failed guard.

Interruption is not reduced to normal completion. Native ReactToCloseMelee
rejects the prey of the current PredatorHunt and also rejects a pending player
job. Pawn_MindState excludes the current hunted prey from its manhunter roll;
the declared prey is wild, so it also lacks the faction required by that roll.
PredatorHunt neverFleeFromEnemies prevents a prey hit from starting a new flee
job; MentalStateHandler's individual panic path requires Humanlike, not Zellik.
Downing writes the Down health state before clearing jobs, so its native downed
job is grounded. The guard stops on any such health edge, before recovery could
return to idle thinking. New health, mental, hunger, path or unexpected-job edges
are recorded and refuse further advancement; they are never repaired in-scene.
External acts, unexpected world interference or a different loaded patch/source
composition invalidate the contract rather than broadening its safe-job list.

Only the bound acquisition/attack interval decides a positive grounded hunt.
Negative arms must read an actual native Stall pass with their real exclusion
and unchanged protected job while it is running. Feeding may complete normally;
its native Cleanup condition and event order distinguish completion from a
forbidden interruption. No minimum 6000-tick parking rule comes from the locked
bar: its scene budget is at most6000 ticks per predicate. Appearance still needs
the actual temporal captures and a fresh sealed look.


## Saved sidecar and independent readings

`stall_forms_range.stage` must run last in the range maker. It creates the ground
cast, native source plants and two ready natural coats; no fiber, felt or blanket
product is granted. Its final stage creates one native Zellik and two original
ground prey, a closed cage, ordinary fuzz cover, a windbreak sampled from the
actual downwind vector, and the hunter's actual loaded meat def as feeding food.
The hungry ground wait-cohort Hare and its native `Plant_Grass` are at x35, outside
the hunter's actual45-cell radius. The whole-map native candidate census still
refuses competing eligible prey before any enabled Stall phase. Eligibility is
the shipped `RM_StallHuntKernel.Prey` readout; native reachability and food
acceptability remain separate facts. A blocked line of sight does not remove a
competitor, because production `FindPrey` has no line-of-sight gate.

The maker saves the whole native hunter variant with its exact file SHA,
original IDs, map, stopped capture and native queued-job readbacks. It then
vanishes only the newly staged hunter, verifies every other living loaded pawn
ID and the game clock, and removes that absent sidecar-only alias from the main
binding set. An exceptional prerequisite refusal also removes this hunter
before any main-baseline clock. The two ground prey and physical fixtures stay.
The main baseline contains no flyer. This ordering ensures the sidecar includes
every other staged bay but no later scenario can accidentally retain its hunter.

`read` stages nothing. It verifies the sidecar save SHA before load, uses its
original hunter/prey IDs, and restores the current ground baseline in `finally`
after each hunt family, then reads the global all-loaded-map no-flight census.
Actual native food save-compression policy is recorded: only a compressible
feeding stack is resolved again by its exact def, cell and count; original
hunter, prey, stand and deciding product identities are never relaxed.

Every grounded phase reads the global native census and permits exactly the
original hunter on the selected map. `NativePort.hunt_until` uses the scene
library's end-of-every-tick predicates over the actual native counters and guard.
Any other loaded flyer, unsafe current/queued job, health/mental/posture/hunger,
biological-birthday or stalled-path edge refuses advancement. It never changes
flight state or blocks flight. The native flight-start hook is observation-only
and makes evidence incomplete if reached. This bound requires an independent
read before any live use.

All phases have a6000-tick maximum and contiguous actual-clock receipts. Native
job/hunt/sleeper/smother opportunities prove the deciding code had an actual
chance to run; a fixed minimum parking period is not substituted for that
opportunity. The busy-hunt control places a real Ingest immediately before an
actual500-tick native pass and reads its original job ID. A naturally successful
Cleanup is distinguished from InterruptForced, Incompletable or Errored.

Sleeper growth is compared at the native Wake entry/replacement edge. Natural
plant growth elsewhere in the phase remains recorded and may differ. The save
reload is followed by an actual watcher opportunity and another original-stand
read; no extra wake hit may appear. Airborne remains an owner-attended negative
with its exact capture/look commands; this producer never creates flight.

Claim packets retain full Duration, scheduled Duration, Start, Due, actual proof
scale and every frozen reload field. Proof compression changes only the
scheduled duration; full120..600-day entitlement remains immutable. Unstarted
claims retain native -1/0 clocks. Malformed raw fields stay separately recorded,
diagnosed and unchanged. Actual forty-plant harvests, two coat rub/bank/harvest
chains and two completed native tailoring jobs fund the two exact blanket IDs.
The insufficient arm makes an actual third bill attempt and independently
reads loaded-map ingredient totals; a label cannot manufacture scarcity.

Collection retains raw native frames/events/actions and normalized observations
in the current range session directory. A collection alone never grants PASS:
its exact before/action/control/reload capture commands and fresh sealed look
remain required. After that look, the exact packet command is
`python3 src/RimMandrake/LeaningScrub/stall_forms_producer.py seal --collection <absolute-collection.json> --look-id <sealed-look-id>`.
The existing locked validation scene reads the resulting `.packet.json` through
`LSCRUB_STALL_FORMS_EVIDENCE`; absent captures or look stay UNMEASURED.

Offline checks:
`python3 src/RimMandrake/LeaningScrub/selftest_stall_forms_producer.py` exercises the
same driver with native-protocol transport scripts, including all13 hunt arms
and13 current claim arms. It asserts original commands, exact predicate wiring,
no forced PredatorHunt, foreign-flyer/guard stops before any tick, exceptional
sidecar cleanup, missing production edges and retained measured failures.
`python3 src/RimMandrake/LeaningScrub/selftest_stall_forms_checks.py` covers the five
families, continuous clock bounds and generated growth/duration/origin regions,
all missing channels, retained old faults and new native chronology controls.
These scripted transports are instrument tests, never live acceptance evidence.
