# Ecology batch collection contract

These are inputs to the later whole-version live plan. Build and all offline tests,
then the landed complete live plan and OPEN live gate precede any live pass.

Use two overlapping scenarios. First, generate fresh scrub maps across zero/one/ordinary
chance, switches and seeds. At the observation lane, retain natural ancient trees and
capture every shipped trunk/canopy variant at close/colony zoom, name and opened History,
then reload. Share these trees with completed animal rubs and real harvests; isolate
free shedding and base yield by item/event provenance. Read bank before credit, after
credit, reload, failed/interrupted/successful harvest and repeat. PASS: correct generation
controls, mature ancient named tree, matching complete pools at both scales, usable
unchanged UI/history, conserved bank paid once through actual harvest. FAIL: manually
spawned generation proof, missing/mismatched canopy, lost identity/history, premature
bank debit, fabricated item or repeat payout.

Second, beside those trees place Strangler stands and player/foreign wall candidates
with unwrappable/distant/destroyed controls. Observe natural long ticks and mid-wrap
reload, master/feature/trim switches and zero damage independently. Share the lane's
scrub/crust with grounded Surriks on all extension terrains, a hard-ground control,
natural prey, active ripple and actual Runway Bloom under/above ground. PASS: selected
adjacent target wraps and takes attributed damage, trim applies only as configured,
reload preserves target/wrap; swimmers travel submerged then surface to hit exact prey,
bloom leaves a new hole only when previously under, ripple never double-hides the swimmer.
FAIL: direct helpers substitute for natural actions, excluded targets wrap, wrong
trim/HP/persistence, no movement/strike, false bloom hole or double concealment.

Before mutation call designer_stage.py scene-begin with unique recovery save and full
settings/world/map/weather/actors/jobs/health/terrain/zone/incident digest. On every
outcome restore and verify that digest; failed recovery remains open. Preview finite
phases of at most 6000 observed ticks per predicate, using original production boundary
fields for long timings. No raid, flyer flight, focus or fullscreen. Honor owner-present
landmark/Surrik contracts. The fresh judge receives original temporal captures and raw
state/job transcripts, not a builder verdict. Both scenarios share one small-list deploy.

Exact read-only commands (registered in scenes.json):

- `python3 src/RimMandrake/LeaningScrub/validation_ecology.py scene_strangler --evidence <packet>`
- `python3 src/RimMandrake/LeaningScrub/validation_ecology.py scene_tree_landmark --evidence <packet>`
- `python3 src/RimMandrake/LeaningScrub/validation_ecology.py scene_tree_bank --evidence <packet>`
- `python3 src/RimMandrake/LeaningScrub/validation_ecology.py scene_surrik --evidence <packet>`

LSCRUB_ECOLOGY_EVIDENCE or context.ecology_evidence can supply the packet path. Packet:
scene (sc_<name>), build, mod_list_hash, scene_fp, look_id, observations (relative JSON
file), sha256. Preserve raw transcripts and capture files beside normalized observations;
normalization must read real values, never expected values. check_ecology.ARMS and each
checker define required channels. The selftest fixture documents schema only, and is
forbidden as live evidence. A valid sealed live_game PASS must match scene, fingerprint,
look, build and list, and explicitly cover every scene bar. Missing packet/channel/look
returns UNMEASURED; complete faulty behavior returns FAIL. A built reader claims no
live acceptance and no unavailable-game UNRUN.
