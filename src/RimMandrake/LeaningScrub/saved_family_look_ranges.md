# Fresh judge while the original saved station is still held

Declared before implementation. This helper varies original primary/auxiliary
map IDs/tiles/sizes, station rectangles, original subject IDs and presence,
native ticks/process/hand identity, current-map switching, temporal states,
image/file corruption, lock/build changes and sealed/unsealed judge outcomes.
It never stages, loads, restarts, deploys, ticks, releases a game or makes a
verdict. Offline fakes test transport and refusal only; they certify no mod bar.

A frame is landed in the scene entry of version/judge_look_scenes.json before
use. It has ordinary bars/capture_with/optional measured ppc plus saved_family:

```json
{
  "bars": ["concealment"],
  "capture_with": "screen",
  "saved_family": {
    "schema": 1,
    "checks": ["sc_concealment"],
    "range_scene": "runway_ecology",
    "settings_types": ["RimMandrake.LeaningScrub.RM_LeaningScrubSettings"],
    "stations": {
      "hidden_animal": {
        "map_path": ["look", "map"],
        "rect_path": ["look", "rect"],
        "subjects": {"animal": ["ids", "small"]}
      }
    },
    "states": {"hidden": {"stations": ["hidden_animal"], "allow_absent": []}}
  }
}
```

The checks are actual published test-table IDs. Each must name its own
range_scene, saved_range.py/read and the exact range_live.py visit command.
Legacy scene_* stage callbacks and owner flight collectors are not invoked.
Every selected locked bar must be decided by at least one selected check.

Selectors read the actual original staged manifest. map_path resolves an actual
range_maps record {mapId,tile,size,biome}; rect_path resolves its measured
[x,z,w,h], never a default100,100,50,50. Each subject path resolves its original
ThingID. Every state captures all stations in its declared observation group;
make separate honest frames for separate groups. settings_types names every
actual settings class that group can vary; its entire native field census is
read, without guessed fields or defaults. A bar that requires play zoom gives
its measured ppc in the published frame; no pixel density is invented. Rects
must fit actual native map bounds and every required original
must be in its own station. An explicitly declared station:role in allow_absent
records that exact original's absence; it never substitutes a replacement.
No world tile, defName, field, map size or camera density is invented.

Root integration, all after the existing live gate reads OPEN:

1. Land a frame for each unchanged-hand observation group. Construct
   FamilyLook(session,root,mod,published_sha,named_game,scene,staged,output_dir).
2. Inside the producer settings scope and before its finally/teardown runs,
   call capture(state, raw_observations, files=...) for each declared temporal
   state. A callback only at the outer family return is too late after internal
   reloads/restoration. Before changing settings/scene or closing its hand,
   call seal and handoff for that exact boundary. Raw
   observations have only native/events/traces/settings/commands channels;
   do not pass a builder verdict, explanation, expected result or leaning.
   Additional files are actual producer traces/audio/raw facts, copied and
   hashed by the helper. Fresh pictures and state reads are taken by the program.
3. While the last original state still stands, call seal(model=None). It uses
   judge_beside.look(kind=live_game, provider=codex), the normal cold boundary,
   published identity, official ledger sealing and the held original game.
   The caller may select the authorized Gemini route for an appropriate fresh
   reader; Claude routes refuse. It does not run the live remediation loop or
   change the mod in the pass.
4. Call before_handoff(reason) immediately before _end_hand/_load/close or the
   Vine startup process restart. Or use handoff(reason, actual_action, ...),
   which refuses to call the action without a matching official sealed verdict.
   Bind these calls in the common reload/teardown and startup restart callbacks;
   attaching a callback attribute alone intercepts nothing. Close/withdraw the
   completed group hook before subsequent cleanup, then create a new guard for
   the next actual observation group. before_handoff checks the frozen scene
   again; it cannot be postponed until after settings have already changed.
5. Retain returned verdict_path, evidence_dir and observed record beside the
   live row; publish the official verdict ledger. REFUSE/COULD NOT LOOK remains
   that result. Permission to finish a handoff never means a bar passed.

A hand change/reload/restart, even to identical IDs/ticks in the same process,
invalidates this guard. Make a new guard for the next original epoch. Earlier
sealed observations may accompany later raw family evidence, but this helper
never rebrands an earlier scene as a current live capture. Required temporal
states must exist before seal; choose honest committed groups and retain all
whole-family native coverage obligations. Missing frames, state, capture,
build/proc/hand identity or official seal stop the handoff; no guessed fallback.
The composed-mod identity reader must verify the actual composed payload.
Any identity refusal is propagated; there is no stand-in build or fallback.

Commands remain the landed dense range visit commands. This hook launches no
live game or judge offline. Source: saved_family_look.py.

The original API also reused prior PASS scope by build/mod-list alone, so a
changed retained state could read "no line item owes this look". The pipeline
scene_input unit supplies the legitimate changed-scene route. Any remaining
refusal propagates; this helper never spoofs prior results or changes look kind.
Real owner stop orders still take precedence: retain the state and release the
game by the standing stop path, recording that no look completed.

Code: `src/RimMandrake/LeaningScrub/saved_family_look.py` and `src/RimMandrake/LeaningScrub/selftest_saved_family_look.py`.
Tests: `src/RimMandrake/LeaningScrub/selftest_saved_family_look.py`.
Command: `python3 src/RimMandrake/LeaningScrub/selftest_saved_family_look.py`.

## PROMISES

- **published_frame_scope**: Actual committed check IDs, owned dense scenario,
  published selector frame and OPEN gate precede native access. Legacy staging
  callbacks and known identity/scope refusals have no fallback.
- **original_native_epoch**: Program images use exact original map/tile/size,
  station rectangles, original subjects and native clocks. Process, hand,
  lock/build/settings or gameplay-identity changes invalidate handoff; UI label
  changes do not. No load, tick, restaging, restart or deploy is performed.
- **immutable_temporal_evidence**: All required original states, real image and
  raw trace/audio files are copied/hashed, with distinct source basenames kept
  distinct. Missing/changed/cut evidence never supplies a sealed handoff.
- **official_sealed_boundary**: Only the existing cold judge and official
  validated ledger can seal. Forged/unsealed/missing-ledger records, builder
  verdicts/diagnoses/proof words and invalid native timestamps refuse. Synthetic
  offline REFUSE fixtures live only in disposable test trees and accept no mod.

Observed offline: module missing RED; nested builder verdict/future snapshot
clock RED; changed retained state artifact after seal RED; a complete flag with missing
native pose/identity fields RED. Restored code GREEN
16 test methods, including seven independent epoch-change regimes, native
primary250/auxiliary100 map controls, source-file collisions and cancellation/restoration refusal paths. This is instrument evidence, not a game or paid look.

FamilyLive.look_input_context() gives the pipeline's scene_input what this family
look staged: its test checks, range scene, stations with their subject roles, and
temporal states. Readings (ticks, pixels, observations, settings, census and file
bytes, thing ids, process and session) stay in each state's record as provenance
and decide nothing about whether a sealed look still applies (the owner's ruling
of 2026-12-15; look_input_identity.py). Test:
`test_look_identity_is_what_was_staged_never_a_reading` varies worker, process,
tick, one capture pixel and a raw observation (one identity), then changes a
station's subject role (another identity). The pipeline's scene_input storage and
scope live in judge_beside.py; this helper owns no model route or prior-result
override.
