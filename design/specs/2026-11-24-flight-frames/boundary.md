# BOUNDARY: the flight probes and the flapping-bird judge (BRIDGE v2.0), Design Version 0.1.0

Code: `src/RimMandrake/Utils/flight_frames.py` (all of it), `flight` and `ProbeTrack` in
`src/RimMandrake/Utils/scene_cond.py`, the `pawn.flight.*`/`pawn.anim.*` reads (`BindFlight`, `SelectedState`) in
`src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchCondProbes.cs`, and
`src/RimMandrake/bridgetools/scene_flight_takeoff_and_flap.py`.
Item: `RIMMANDRAKE_BUILD_FLIGHT_PROBES_STATE_AND_FRAME_NO_PICTURES`. Design: `../2026-11-23-bridge-v2/05_build_design.md`
§Decision 3, `../2026-11-23-bridge-v2/02_needs_design.md` worked example 3. Tests: `src/RimMandrake/Utils/selftest_flight_frames.py`.
Sitting replay: `src/RimMandrake/bridgetools/selftest_flight_scene_window.py`.

The probes `pawn.flight.state|lerp_tick|height` and `pawn.anim.name|start_tick|graphic|texpath|facing|in_view` (one `pawn` arg)
are in both twins of the condition core (`JawaBenchCondCore.cs`, `Utils/conds.py`) and are read in
`JawaBenchCondProbes.cs`: reflection reads of the flight tracker's private `flightState`/`lerpTick`, and the body
node's `TryGetAnimationGraphicState`. No Harmony patch, no write, no picture. While an animation plays and the body
node is not built, `graphic` and `texpath` read status `unbound`, not `""`: `PawnRenderer.SetAnimation` empties the
node lookup (`PawnRenderTree.SetDirty`), only a draw rebuilds it, and `DynamicDrawManager.DrawDynamicThings` draws only
the things in the camera view. `in_view` reads the cull job's first test: the view rect expanded by 1 holds the pawn's
`DrawPos` cell, on the current map (fog, snow depth and gravship bounds are not read). `scene_cond.flight(pawn)` records
the eight judged probes and three context tracks (`in_view`, `pawn.pos` x and z) in `s.run` as named probes
(`{name, probe}` of `jawa/run_until`). `Utils/flight_frames.py` judges the series. The scene in `bridgetools/scene_flight_takeoff_and_flap.py` is the owner's act (worked example 3).

## ACCEPTS

 one row per tick per bird, from a kept `scene_trace_v1` or by hand; a kind's prefix, frame count and
ticks per frame from our def XML (`kind_of`; a value inherited through `ParentName` is not followed).

## DOES NOT SURVIVE

 a downed flyer (the keyframe worker shows no frame while downed); a tick of
facing change that also restarts the animation late by more than one tick; vanilla kinds (`kind_of` reads our src
only; pass the kind by hand); what reaches the screen after the selected frame (the owner's eye).

## PROMISES (each one is a test `t_<name>` in `selftest_flight_frames.py`)

- **a-full-flight-passes.** A whole natural flight reads PASS, read through the track names that `scene_cond.flight()`
  records, and the run is SUCCESS.
- **a-second-coat-flies-in-its-own-frames.** A flier in a second coat (`alternateGraphics`) passes in the frames
  `<coat texPath>_Flying_<n>_<facing>` (`RM_CoatFlight.cs` of Creature Behaviors); a flight that changes coat in the air is `TEXPATH`.
- **a-skipped-state-fails.** A step that `Pawn_FlightTracker.FlightTick` never makes is `STATE_SKIP`: MOD FAILURE.
- **a-flip-book-that-repeats-one-frame-fails.** One whole loop on one frame is `FROZEN`.
- **a-frame-held-for-the-wrong-number-of-ticks-fails.** A frame other than `GetKeyframeForTick` of the def's ticks per
  frame is `FRAME`. Frame 0 shows 1 tick and the last frame 3*tpf-1 ticks; that pattern is expected.
- **a-landing-that-keeps-a-flying-picture-fails.** A fly picture from the second Grounded tick on is `LANDED_FLYING`.
- **a-bird-still-in-the-air-at-the-limit-is-not-judged.** It is no miss; beside a bird that passed, the run is SUCCESS.
- **no-bird-took-off-is-an-allowed-miss.** RANDOM MISS.
- **the-asset-audit-names-a-missing-texture.** `<prefix><i>_<east|north|south>.png` for every frame (female set too).
- **an-unavailable-frame-read-is-not-a-wrong-frame.** A frame read with status `unbound` (body node not built: off
  camera) is not judged on its tick, and the flight still reads PASS on the frames that were seen. Each flight states
  `frames_unavailable` and, when `in_view` was recorded, `frames_unavailable_in_view`. The same ticks as an ok `""`
  are `FRAME`: a node that selects no frame is a wrong frame. FROZEN counts only frames seen in a row.
- **a-flight-never-seen-for-one-loop-is-not-judged.** A flight with no run of one whole loop of seen frames in a row
  ((n+1)*tpf ticks) is not judged: alone, COULD NOT LOOK, never PASS. A fault on a tick that was seen (a state skip,
  a wrong frame) still fails it.

## Sitting replay promises

- **replay-preserves-complete-and-early-flights.** Each tick keeps the values read on that tick. A flight that
  started before capture stays unjudged and a later complete flight gets a verdict.
- **replay-accepts-a-complete-flight-with-animation-start-gaps.** Both frame fields may be empty on the tick
  a new animation starts. `PawnRenderer.SetAnimation` clears the node lookup via `PawnRenderTree.SetDirty`.
  The probe can see the new animation while the body node is still absent. Each selected frame must match the
  clock, including frame 0 at later loop boundaries. A flight still in progress at the limit stays unjudged.
- **replay-rejects-a-frame-missing-after-animation-start.** The judge fails a blank frame that persists into the
  next tick.

Both fixture traces come from the probe before 2026-12-03, which wrote an ok `""` for a missing body node. On that
probe a blank outside an animation's start tick cannot be told from a wrong frame, so the 2026-11-27 replay reads
MOD FAILURE. Its second flight is blank on all 821 ticks and its first from tick 21052 to the landing, with the camera
at Closest (161,155..175,164); the 2026-11-28 replay, with the wider camera, has single blank ticks at animation
changes only. That fits the culling above (item `RIMMANDRAKE_CLASSIFY_FLIGHT_FRAME_GAPS_OFF_CAMERA`). A sitting on
the current probe tells the two apart: `unbound` with `in_view` false is the camera, an ok `""` is the mod.

The replay fixtures retain the eight probe tracks of one RM_Skinflap from each full ArchBig window. Unused
tracks and metadata were removed and row numbers and the closing count were updated. Tick numbers, probe
statuses and probe values are the recorded ones.

| Sitting | Source trace | Pawn | Build's frames and ticks per frame |
|---|---|---|---|
| 2026-11-27 | `20261127T003643_script_ArchBig_19916/trace_run_abf0cce7be.jsonl` | `RM_Skinflap24292` | 8 and 4 |
| 2026-11-28 | `20261128T090446_script_ArchBig_53668/trace_run_55cd26d5d1.jsonl` | `RM_Skinflap24288` | 12 and 3 |
