# Weather plain saved-range adapter

Range written before implementation, 2026-12-12. The adapter varies the loaded
weather roster (ordinary wind, fog, three windy twins, Stall, Gale and Clear),
feature controls, original roofed/unroofed organic and mechanoid actors, native
raid eligibility workers, and ten autonomous scent regimes at slider endpoints
4/30 and default16. Each phase uses the existing scene session and the catalog's
6000-tick ceiling. Initial cast, terrain, roofs and plants are staged once; reads
never create actors or reset their health, jobs' outcomes, resource balances or
position by teleport. Setup walking is an observed native Goto on the original
actor, bounded separately before the autonomous scent phase begins. Seven saved
actors (three scent subjects, one person, three exposure subjects) fit160x180.

Production decision logic stays in shipped C#; this adapter gathers actual
engine readings and feeds existing validation/check_scent offence readers.
Protocol tests generate missing, malformed, refused, changed-identity and leaking
control channels; their scripted transports prove the instrument, never RimWorld.
The native observer is read-only and reports errors instead of default values.
Its API signatures are Snapshot(string originalPawnIDs) and Weight(string defName).
It invokes native read methods only: WindManager.BaseWindSpeedAt, pawn capacity
GetLevel and IncidentWorker.ChanceFactorNow; never AI/job/tick/incident writers.
The game-reference1.6 API is the repo's Directory.Build.props build contract;
verified source is /mnt/d/ClaudeWork/rimmandrake/decomp/rw16/all/{Verse,RimWorld}.

## Entry and metadata

Module: src/RimMandrake/LeaningScrub/weather_plain_range.py
Entry points: stage(session,bay), read(session,staged)
SIZE=[160,180]; disturbs=[weather,wind]; interferers=[fire,hostile,downed,error].
The range must carry the actual RM_LeaningScrub biome/Lean extension.
Before staging, provide the existing wind-scene input
LSCRUB_WIND_TILES=<map-free tile east of substellar meridian>,<map-free west tile>.
The generated values are read/checked, never assumed from those labels.
The stage generates first A, first B, drops A, then independent second A before
the saved range. B and second A survive the range save and are read after load.
Missing tile inputs refuse before map/bay mutation. No map generation occurs in
read. Source imports, native observer and loaded def inputs join fingerprints.

Returned per-bar readings: weather_calendar,wind_sound,lean_heading,plant_lean,
gale_dust,gale_exposure,gale_raid_weight,upwind_scent,wind_vaporator,wind_plain,
gale_drawing,wind_audio,raid_weight,scent. Shared raw channels keep distinct keys.
A successful numeric reading can PASS. Visual numeric/capture bundles return
CAPTURED with visual_acceptance=False and the required fresh-look command;
CAPTURED is instrument readiness, never a visual acceptance PASS. Audio requires
original PCM plus an actual matching listening seal. Deferred vaporator returns
CHARACTERIZED with acceptance=False; it is never upgraded to acceptance.

Exact offline command:
python3 src/RimMandrake/LeaningScrub/selftest_weather_plain_range.py

Exact range commands after root registers the complete range and gates permit:
python3 src/RimMandrake/Utils/range_live.py rehearse LeaningScrub --game <game> --scene weather_plain
python3 src/RimMandrake/Utils/range_live.py visit LeaningScrub --game <game> --scene weather_plain

## Cases, limits and remaining live observations

The400-case seeded raw/factor/offset generator reads WindManager's actual interval
rescaling formula, not the incorrect additive shorthand raw*factor+offset.
Range endpoints are read from native WindSpeedRange. Numerical tolerance1e-5 is
float-readback comparison tolerance exercised by that generator. Stall's0.05,
heading's0.1degree and Gale'ssix60-tick samples come from existing scene checks.
The range saves original fixture IDs only after loaded defs say saveCompressible
is false. The observer validates finite native fields and original pawn IDs;
missing channels withhold a verdict. Settings are restored across cancellation,
all restores are attempted and original interruption survives failed restoration.

Scent consumes the unmodified check_scent.offences native cast protocol. Ordinary
Goto reset jobs run before observation; they cannot substitute for attributed
JobGiver_AnimalFlee starts. stop_job mode=stopall uses Pawn_JobTracker.StopAll,
which cleans the current job/queue without immediate TryFindAndStartJob; the
next simulated tick is therefore inside the recorded native session. Positive
4/16/30, no-person-in-range, off, downwind, beyond16, beyond4, predator and tame
phases reuse the same original subjects. A subject that leaves its declared
region is UNMEASURED with the existing checker reason, never counted as a mod
failure or reset into place. Other original subjects remain in Wait jobs.

Not covered offline: Unity rendering or actual PCM, actual AI job choice,
weather transitions, native capacity changes, save persistence and the fresh
listening/visual verdict. No live/deploy/config change ran in this build.
Root must integrate/build the prepared read-only observer before a rehearsal.
Gale material-loader isolated texture-resolution arms remain existing offline
coverage; this adapter captures actual active overlay motion and state only.

Fresh visual commands (published commit and actual held scene required):
python3 src/RimMandrake/rimflow/judge_beside.py look LeaningScrub live_game --sha <published commit> --scene sc_wind_plain
python3 src/RimMandrake/rimflow/judge_beside.py look LeaningScrub live_game --sha <published commit> --scene sc_gale_drawing
Audio's exact evidence reader:
python3 src/RimMandrake/LeaningScrub/validation_wind_witness.py scene_wind_audio --evidence <absolute original PCM packet.json>
The existing wind_witness/live.md contract specifies all16 original clips and
sealed listening. The adapter consumes LSCRUB_WIND_AUDIO_EVIDENCE (or the session
weather_audio_evidence attribute); it invents no sound or recording interval.

## Offline build evidence,2026-12-12

Test-first readings: missing adapter RED; missing required APIs RED9; standalone
validator import RED; omitted loaded fields RED; failed setting restoration
masked original cancellation RED; compact saved-actor requirements RED2. The
completed protocol suite is GREEN22/22 plus400 generated transform regimes,
worst0 rejected-valid/missed-invalid cases, limit0. Walking tests reject an
accepted Goto that never physically arrived and a phase ending at its limit.
Exposure collector fixtures reject missing original actors, roof/mech leaks,
unchanged actual hearing and absent organic deafening through the existing
checker. Source checks reject action/tick/resource methods in the native reader.
These are offline instrument results; no product behavior was observed here.

The actual native room helper calls GenDebug.ClearArea and destroys existing
actors inside its rectangle. A test-first fixture with that exact destructive
behavior went RED in four staging/reading cases: the original indoor actor was
missing. Room and roof preparation now precede the original cast; all22tests
pass, including explicit room-before-cast ordering and original indoor identity.
The actual print-ledger/scope generator also passes15494assertions across1000
manifests; variant coverage follows each actual loaded manifest, not a count
of all unrelated plant texture folders.

Affected original suites remained green: selftest_check_scent.py12cases;
selftest_wind_witness_checks.py13cases with922 witness streams;
selftest_scrub_wind.py and its11 planted breaks. Python modules
compile. The staging C# still needs root's atomic source include/build and
compiled_static_api.check_static_api on the shipped DLL for Snapshot:1,Weight:1.
No outside persistent output file was created by this adapter unit.
