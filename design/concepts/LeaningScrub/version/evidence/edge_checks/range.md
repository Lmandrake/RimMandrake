# Shedding, shokka and shirrel deciding observations

Scope: RIMMANDRAKE_AUTOBUILD_LEANINGSCRUB_FORTYSIX_BARS_LEFT, LeaningScrub 0.1.0.
The six locked bars retain their wording, tiers and Stage 6 proof obligations.
The checks consume observations from the landed live pass; the offline fixtures test
instruments, never establish that a live bar holds. No game is driven in this build.

## Range, written before implementation

Shedding varies wind bearing, stand growth, Gale onset versus continued Gale,
feature/master and contact-damage switches, downwind length, map-edge clipping,
walkability, exposed ground passer identity, damage attribution and litter age.
Read the actual pre/post litter IDs and cells, source stand, setting values and
injury events. Check no-onset, disabled, immature and damage-off controls separately.
Compare lifetime to the loaded filth def, with just-before/at-boundary decay
observations from compressed time; do not spawn litter to prove deposition.

Shokka varies mirrored edge geometry, cover/no cover, prey crossing at/off the
held edge, seed, interruption and ordinary predator hunting. Read natural job
provenance, held and attack positions, exact predator/prey IDs, and injury source.
A flat hold followed by a crossing-triggered attack is the positive. A chase,
assigned hunt, an attack before crossing, or an ordinary PredatorHunt is a failure.
The shipped ambush is a stub: this check is expected to refuse its observations.

Shirrel varies all cardinal winds and juvenile/adult graphic groups, sweetline
home, other eligible launch tree with launchFromAnyTree, no eligible tree, feature
off, non-Gale, busy and cooldown. The owner-present contract stages twenty wild
idle shirrels. Observe actual airborne trajectory, takeoff/landing, flight frames
and facing, saved home identity, and return. Capability and a stationary picture
never establish motion. No code in these checks launches, advances or tests flight.
Actual flight observations are collected only in the separately authorized owner
sitting, after the live gate opens.

Generator: four cardinal wind rotations x two reflected/translated layouts x
juvenile/adult graphics, plus valid control observations; checker mutations remove
or corrupt each required channel and displace geometry near its boundaries. These
are instrument fixtures, not a replacement implementation of game decisions.
Continuous wind/terrain/seed combinations, Unity rendering, natural random chances
and live injury/AI integration remain the live pass's observations. The checks
print worst offence count, zero allowed offences, and case count.

## Evidence and live plan

Use two dense scenarios in the complete version live plan: Gale onset and litter
contact/decay; edge ecology with shokka crossings and the owner-attended shirrel
batch. Each calls its checks with one captured evidence packet. Keep the existing
scene contracts' save/digest restoration and build-match obligations. The packet
is the recorded reading, never a script to stage or mutate the game.

Commands (set LSCRUB_EDGE_EVIDENCE to the absolute packet path before the pass):

- `python3 src/RimMandrake/LeaningScrub/validation_edges.py scene_shedding`
- `python3 src/RimMandrake/LeaningScrub/validation_edges.py scene_shokka`
- `python3 src/RimMandrake/LeaningScrub/validation_edges.py scene_shirrel_flight`

Each command accepts `--evidence /absolute/packet.json` as an explicit alternative.
A missing observation is UNMEASURED and exits nonzero. Corrupt or failing readings
are FAIL. A passing numerical reading still needs the fresh visual judge's sealed
live-game PASS covering the scene on the packet's loaded build. The checker reads
that record through judge_beside, not a builder-written `looks_good` flag.
The final Stage 6 driver records build identity and the live row as usual.

The packet's `scene` key selects the entry; `build` holds the loaded build hash;
`mod_list_hash` identifies the loaded list; `look_id` selects the sealed judge
record and `scene_fp` matches the program-captured scene fingerprint; `captures` maps source paths relative to the packet to SHA-256 hashes;
`arms` holds the observation arrays described by the checker. Keep source bridge
traces, captures and settings/loaded-def reads beside the packet and include every
one in `captures`. The fields are normalized evidence, not invented game members.
Use the existing cast job-start taps for natural/forced provenance and existing
read_paths/list_things/health reads for identities and state. Retain unnormalized
source outputs so the judge can compare the packet with what actually happened.

Offline simulation: yes for the deciding observation checks; no new game decision
model is needed because this batch changes instruments only.

For each packet, retain these normalized channels with the original source outputs:

- Shedding arms: stand/root/wind, actual length and growth threshold, pre/post Gale
  state and ticks, feature/contact switches, litter ID/cell/birth censuses,
  ground passer and contact cell, attributed injury events, selected loaded-def
  lifetime and litter presence immediately before/at expiry. The quiet arms start
  without litter; damage-off observes naturally deposited litter.
- Shokka arms: held edge/cover and actual crossing cell/tick, predator/prey IDs,
  timestamped positions before, at and after crossing, the full natural job-start
  and damage event arrays, with a full 6000-tick observation phase. The no-cover
  control crosses the same edge; the off-edge control uses a displaced lane.
- Shirrel arms: actual switches/eligibility, wind and loaded glide limits, twenty
  actor IDs/wild status/age group, saved and reloaded home IDs, time-ordered
  grounded/airborne positions, actual directional frame indices and grounded
  return. Quiet controls cover 6000 ticks. A grounded batch member does not
  invent a twenty-out-of-twenty launch quota; no observed launch is UNMEASURED.

Frame/litter appearance and the edge's flat-hold silhouette remain the sealed
judge's visual questions. Normalizing these channels is part of recording the
live pass, like recording its row; the checker does not fabricate a bridge read
for an unbuilt shokka behaviour, infer pixels from capability, or treat this
packet format as a new game API.

The committed `version/judge_look_scenes.json` supplies all three visual-look
contracts, their six locked bar IDs and earlier states. The observation lane is
the central 50-cell fifth of the existing 250-cell site map. Before the live look,
stage within that lane and seal each named earlier state with
`python3 src/RimMandrake/rimflow/judge_beside.py capture LeaningScrub --sha <published-build> --scene <sc_scene> --state <state>`.
After the states are captured, request
`python3 src/RimMandrake/rimflow/judge_beside.py look LeaningScrub live_game --sha <published-build> --scene <sc_scene>`.
These are future live-pass commands; this offline build runs neither command.

2026-12-12 native-record repair range, before edits: Shokka crossing varies translated/rotated integer-cell transitions from outside the shipped two-cell niche radius into its boundary/interior, with a separate stationary predator hold. A prey does not share the predator cell. A native PredatorHunt is credited only when its real caller chain is path-follower traffic -> RM_MapComponent_AmbushTraffic.Moved -> RM_CompNativeEcology.NotifyTraffic, with the same predator/prey and crossing tick; ordinary JobGiver_GetFood, forced jobs, missing/wrong caller, stationary prey, already-inside transitions, broken cover and remote traffic remain challenges. The two-cell distance is an implementation fact in RM_EcologyKernel.Crossing, not a new bar. These fixtures decide only checker behavior.
