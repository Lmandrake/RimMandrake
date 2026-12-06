**Most likely: a lifecycle/reentrancy problem around job completion.** The samples favor an intermittent transition; 2,500 clean ticks do not exclude one.

`CurToilIndex` merely returns an integer. Your comp short-circuits unless this is the ember driver, so it cannot directly emit this error. `CurToil` logs after checking that the driver’s `job` equals `pawn.CurJob`; the message does **not** identify the driver’s type. `SetupToils` clears/rebuilds the list without resetting the index. Advancing beyond the last toil normally calls `EndCurrentJob`. [JobDriver source](https://github.com/Chillu1/RimWorldDecompiled/blob/master/Verse.AI/JobDriver.cs)

Ranked hypotheses, with flight ordering still requiring verification against your loaded assembly:

1. **Read during teardown after the list was cleared.** Wander reaches its terminal index, 1; `EndCurrentJob`/replacement through `StartJob` clears its toils, but a reentrant callback reads the driver before its current-job association disappears. `CleanupCurrentToil` runs finish actions; distinguish that from actually clearing the list.  
   **One observation:** conditionally stack-log `get_CurToil` at `(index=1,count=0)`, including driver identity and whether it equals `jobs.curDriver`. A cleanup/replacement stack confirms this transient-read mechanism; an ordinary subsequent tick kills that version.

2. **Flight callback advances an uninitialized driver.** During `StartJob`, landing/takeoff handling through `Pawn_FlightTracker.Notify_JobStarted` could reenter advancement before `SetupToils` finishes. `ReadyForNextToil` against zero toils can advance toward termination. Flight presence alone proves nothing.  
   **One observation:** stack-log `ReadyForNextToil` whenever count is zero. A flight-origin call before setup supports this; no such call in a captured failing episode kills it.

3. **Rebuilding toils fails before the first yield.** A second `SetupToils` clears an already-progressed driver, retains index 1, then enumeration throws or a patch supplies an empty sequence. Vanilla recovery should replace the job; failed/reentrant recovery could expose this state.  
   **One observation:** trace `SetupToils` entry/exit identity, index and count. A rebuild entering at 1 and leaving empty confirms the precursor; successful nonempty setup excludes it.

4. **Another patch prematurely calls `ClearToils`.** The supplied job givers and ember driver never clear the wander driver’s list.  
   **One observation:** stack-log `ClearToils` for this pawn. A call on the active driver outside teardown confirms it; exclusively normal teardown calls kill this specific hypothesis.