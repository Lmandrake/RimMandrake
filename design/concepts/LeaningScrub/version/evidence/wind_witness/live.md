# Last four bars: later-pass collection and commands

The offline build adds instruments only. No live PASS or game-unavailability
UNRUN is asserted here. Whole-mod build, all offline checks, the landed whole
live plan and report_cards.py live-gate OPEN precede the acceptance pass. These
instructions join the plan; they are not the plan for the other locked bars.

## Dense audio lane (Kind B, owner present)

Share the ordinary day/night, wind-fog, Stall and Gale transitions with the wind
calendar/working-wind scenario. Record normal mixer levels, effective SoundDefs,
actual weather/time, other sound sources, deployed source identity and package
list. Clear/fog ordinary weather must contain its wind bed and effective jungle
insect day/night bed. Keep original uncompressed PCM WAV recordings. Record
Stall, Gale, clear/fog returns, then matched mute/restore controls for each of
clear_day, clear_night, fog_day and fog_night. Preview finite observation phases
of at most 6000 ticks after each precondition settles; do not infer sound from a
screenshot or list of defs. No raid, flight, focus or fullscreen is staged.

Before mutations, use designer_stage.py scene-begin with unique recovery save
and full digest (settings file/static fields, weather/lock, clock, incidents,
actor jobs/health, terrain/roofs/zones/pollution, fixture and bystander IDs).
Restore save and settings on every exit, verify digest/identity, then scene-end.
Keep the game through the independent listening verdict without restaging.

Exact reader command:

`python3 src/RimMandrake/LeaningScrub/validation_wind_witness.py scene_wind_audio --evidence /absolute/audio/packet.json`

Without --evidence the reader uses LSCRUB_WIND_AUDIO_EVIDENCE. A packet has scene
sc_wind_audio, build, mod_list_hash, look_id, scene_fp and clips. Each clip has arm
(one of check_wind_audio.ARMS), relative file, sha256, recording (original session
identity), start_frame and end_frame in that recording. Frame span equals WAV
frame count. Different arms occupy disjoint intervals of each recording/rate.
Identical digital silence in quiet controls is legitimate. Hashes protect the
original bytes; distinct bytes do not establish different game regimes.

PASS: original nonempty recordings and a matching sealed live_game listening
verdict explicitly passing wind_audio and wind_sound; the listener hears correct
wind/insect beds, quieter Stall, restored ordinary wind and no stuck/doubled
loops. FAIL: silent ordinary/restored bed or a listener refusal. Missing,
truncated, tampered or unjudged recordings are UNMEASURED. Nonzero PCM is only
capture integrity, never the audibility verdict. The listener receives the
original WAVs and metadata, not the builder's verdict. Use judge_beside.run_look's
evidence_files/evidence_roots interface to copy recordings into its sealed room;
the driver passes pass_evidence returning audio_manifest_sha256 computed by
check_wind_audio.manifest_sha256(packet), so the native seal binds the exact
recordings and intervals. Its stock screenshot-only CLI does not by itself supply sound. A picture-only
look cannot satisfy this listening contract. A provider without audio playback
cannot supply the required listening verdict; retain the recordings for a
capable listener/owner-attended sitting rather than claiming a screenshot pass.
The scene's committed look contract includes the audio obligation explicitly.

## Deferred vaporator characterization (read-only exploration)

At the separately authorized sitting, share the natural ruins/camps census.

`bridge: src/RimMandrake/LeaningScrub/validation_wind_witness.py scene_vaporator`

Set LSCRUB_VAPORATOR_SITTING=authorized only for that authorized sitting. The
entry otherwise performs zero game calls. It reads jawa/running_mods,
jawa/list_things and, for present vaporator/wreck IDs, jawa/inspect_string. APIs
and field names were read from JawaBenchTerrainTools.cs and
JawaBenchNorthstarTools.cs. No deploy, spawn, setting, clock or recipe change.
Retain the raw replies with actual loaded identity. Present, absent and wreck-only
are observations, never acceptance or certification of wind_vaporator. Missing
or truncated observations remain UNMEASURED. The suite always records UNMEASURED
for acceptance, even after successful CHARACTERIZED output. No recovery mutation
is needed for these reads. Never run the deferred chain as a current prerequisite.

## Witness observation instrument (offline)

`python3 src/RimMandrake/LeaningScrub/validation_wind_witness.py scene_witness_observer`

Normalized schema is witness_observer.reconstruct and selftest_witness_observer.
Events carry contiguous seq, nondecreasing tick, observer ID, map and kind.
observe_act/contact record independently read maker ID/cell/map, observer cell,
awake and LOS; follow carries physical trace id/prev/maker/tick/cell/map;
reload carries saved target/evidence_tick/link/maker/map/status. wait, guess,
depart and evict complete the stream. Each displayed row includes seq, tick,
observer, map, status, target, evidence_tick, age. Independent evidence, not the
debug target, supplies reconstruction. Calls never mutate the inputs or AI.
The offline test covers witnessed, locally trailed unknown/identified, guessed,
lost, two makers, expiry and replay. Production event collection/shared witness
behavior remains a separate unbuilt census effect. The game cannot pass that
product effect merely because its observer's synthetic fixtures pass.
