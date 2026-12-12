# Automatic original-scene phase boundaries

Declared before implementation. One context surrounds saved_range.read. It
wraps the actual Scene instance's run, _look, _end_hand, _load and _arm methods;
run normally keeps the same hand. Poll/read calls do not launch judges. Complete
native runs and synchronous native receipts accumulate into one phase. Before
settings restoration, map departure, destructive edits, hand close/load or the
Vine restart's existing _end_hand, the dirty original is captured and sealed once.
A successful handoff clears that phase. Unticked setup and counter-only phases
receive no visual PASS. No legacy scene callback, staging, deploy or flight is
invoked by this context.

Range: primary and auxiliary retained maps, declared bay/aux rectangles or the
actual entire auxiliary map, original manifest paths/IDs, native before/after
census, complete Scene trace files, native observer replies, same-hand polls,
restore/reload/restart boundaries, cancellation and real STOP, judge failure,
reused official seals, numeric-only and deferred/owner-only policy. Fakes certify
the transport only; no game/model is used offline.

The selector generator emits one frame per dense range family, using actual
published test IDs whose entry is saved_range.py/read and their real range
visit command. Root supplies actual settings classes and optional current
round-scope IDs/numerical-only checks. Deferred/out-of-round and owner collector
checks are listed as excluded. No frame guesses a defName, map tile or central
100,100,50,50 rectangle. The fixed selectors name a normalized `look` record:
actual retained map identity, its declared original bay plus auxiliary rectangle
envelope (or measured full auxiliary bounds), and a real original anchor. The
hook additionally records every original identity and its source manifest paths,
presence/absence and native positions; the anchor never substitutes for that
full original census.

Use `with SavedFamilyHooks(session, root, mod, published_sha, named_game,
family, staged, output_dir, owned_maps): saved_range.read(session, staged)`.
owned_maps is the driver's measured retained {mapId,tile,size,biome} list.
Land generator output in judge_look_scenes.json first. All existing producer
internal calls then pass through the wrapper, including Vine startup's real
_end_hand before process stop. No explicit producer callback is required.
An optional explicit `phase_boundary(reason)` uses the same guarded path.

The hook captures before the first native run and after a completed phase,
retains original trace bytes plus semantic native projections, and obtains
ordinary camera scale from the native camera/probe replies. Capture parts are
stitched by existing play_zoom at that measured scale; a fresh judge decides
whether the recorded view satisfies a visual bar. It never invents a ppc.
Synchronous property Take receipts and actual fire/damage actions are also
phase evidence. Recorder Stop/Read calls are observed, not replayed as gameplay.

On a real STOP or cancellation it writes hook_state.json, restores wrappers and
allows the enclosing Scene's existing cleanup/release path. It launches no new
look while stopping. A failed judge blocks destructive handoff without an
automatic retry loop; the controller retains the state and original error.
Root can explicitly finish the stop path; a missing seal never becomes PASS.
The hook does not own the game lock and never independently releases it.


UI windows are captured with the verified native `rimworld/take_screenshot`
command before their original close/restore. World rectangles use native
screenshot_cell_rect tiles and the existing measured calibration/stitch helpers
without clear_ui. UI captures retain their full-screen mode in the contract;
they are never described as isolated world crops. Both modes retain actual
camera facts; numerical-only phases do not acquire visual acceptance.

A synchronous native helper that changes and restores a scene entirely inside
one native call cannot expose its temporary state to this Python boundary.
This hook records only actual returned raw facts; an internal temporary view
requires its producer's native captures/observation before the restoration.
No temporary configured state or positive proof string is accepted as a look.
Actual native losses/incomplete traces latch the changed original BEFORE an
error can fall through to load; real cancellation/STOP still permits cleanup.

Dependency: the official scene-input/reusable seal API in published commit
83c7304f867c365ec17d8a4bbd0213a63b68678a. Reuse consumes the original
program-validated sealed record unchanged; it never reconstructs a PASS.

Code: `src/RimMandrake/LeaningScrub/saved_family_hooks.py` and `src/RimMandrake/LeaningScrub/saved_family_frames.py` and `src/RimMandrake/LeaningScrub/selftest_saved_family_hooks.py`.
Test: `python3 src/RimMandrake/LeaningScrub/selftest_saved_family_hooks.py`.

## PROMISES

- **same_hand_phase_boundary**: real Session.run keeps its hand through polls; original completed phases seal before restoration, close/reload/restart, or map departure, without judging untouched setup.
- **native_original_capture**: synchronous taking and UI observations retain original before/after states; measured world captures and native full-screen UI captures do not clear the original UI, and geometry/IDs derive from measured retained manifests.
- **stop_and_lost_evidence**: a lost native trace or failed judge blocks destruction without a paid retry; cancellation and actual STOP record state and restore cleanup access even if checkpoint output itself fails.
- **honest_scope_and_reuse**: generated frames use actual range/read test IDs, exclude legacy/owner/deferred entries, refuse read staging/foreign maps, and consume official identical-input seals unchanged without granting numerical-only visual PASS.

The injected flight_check receives the unchanged actual Scene.run arguments.
The saved reader uses its strict original grounded-hunter predicate validator;
the default still uses loaded_map_flights.require_clear. Safety-only native
census packets remain raw records and never create a visual finding alone.
