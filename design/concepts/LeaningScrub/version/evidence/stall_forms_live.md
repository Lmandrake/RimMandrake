# Assigned live-pass inputs and readings

This is a batch contract for the later whole-version live plan, not permission to
run a game. Offline build and Blind challenge must complete before the plan runs.
The current gate is REFUSED; no pass, UNRUN record, game claim or deploy is asserted.
Source/Defs gaps remain in the independent build census. The observations below
can fail those implementations; new entry points do not certify the product.

Use two dense overlapping scenarios on the supported small list. Before mutation,
verify build/list identity, call designer_stage.py scene-begin with a unique recovery
save and complete digest, and capture settings, actors, map, weather, jobs, health,
world and incident state. Restore the save/settings and verify the digest after
all outcomes. A failed recovery remains open. Never fly a pawn, stage a raid, focus
or fullscreen a game. Owner-present scene contracts still require attendance.

1. Stall ecology: one shared quiet observation lane supplies small/large idle and
   feeding/fleeing cohorts, grounded hunters, visible and covered prey, and wall lee.
   Normal -> Stall -> Normal and matched switches decide wait, selection, approach,
   attack and actual concealment together. Keep ripple enabled. Read natural
   RM_MapComponent_StallHunt job provenance from original job taps, exact prey IDs,
   motion and damage source/target IDs; a direct giver call cannot substitute.
   A hidden-only and blocked-only opportunity and a positive visible lane must be
   captured. Busy jobs retain identity and advance; their actor alone moving is
   insufficient. Wait phases sample 600 ticks; hunt exclusions 6000 ticks.
   PASS: small idle wait with moving matched controls; large and priority jobs stay
   active; visible reachable prey naturally approached/attacked; hidden/blocked prey
   excluded; bare, moving and lee revelation agrees with selection. FAIL: missing
   positive behavior, interrupted jobs, forced/ordinary hunt substitution, hidden
   target, failed approach or damage, false concealment, or blocked wait control.
2. Vine work: dormant stands and known grounded traffic share a lane with an actual
   fiber harvest, tailoring bench, felt and two distinct blankets. Observe original
   growth across replacement, victim inclusion/grounded state and shared venom
   controls; reload awake and verify no repeat wake hit. Airborne state is a negative
   read only, never automated flight. Craft with 40 fiber and 15 felt, interrupt
   before consumption, retry and duplicate an order; read exact consumed item and
   stand/claim identities. Compare saved duration/due before and after tuning/reload.
   Read full production 120/600-day fields offline and compressed just-before/at-due
   live boundaries; hold due while disabled and pay once on enable. Invalid/overflow
   raw fields must be diagnosed without conversion. PASS: unchanged growth, one
   awakening, exactly eligible controlled hits, one crafted blanket/claim, frozen
   countdown, held payout and exactly one eventual payment. FAIL: growth inflation,
   bypassed damage controls, repeat hit, fabricated craft, wrong blanket/stand,
   consumption on interruption, changed due, early/disabled/double payment, or silent
   invalid-state conversion. A missing observation is UNMEASURED, never acceptance.

The exact commands (the scene record retains each separately) are:

- `bridge: src/RimMandrake/LeaningScrub/validation.py scene_stall_wait`
- `bridge: src/RimMandrake/LeaningScrub/validation.py scene_stall_predation`
- `bridge: src/RimMandrake/LeaningScrub/validation.py scene_ix_conceal_hunt`
- `bridge: src/RimMandrake/LeaningScrub/validation.py scene_sleeper`
- `bridge: src/RimMandrake/LeaningScrub/validation.py scene_smother_claim`

These are captured-observation readers, like validation_edges.py; they do not stage
or mutate a map. The live driver supplies LSCRUB_STALL_FORMS_EVIDENCE (or the context's
stall_forms_evidence attribute) per command. The JSON packet contains scene, build,
mod_list_hash, scene_fp, look_id, observations (relative file), and sha256 of the
original normalized observations file. The scene is sc_<name>, except
ix_conceal_hunt retains ix_. Observation arrays have every named arm in check_stall_forms.ARMS;
check_stall_forms.FIELDS and check_arm define mandatory channels and predicates.
Fields are normalized observations, not guessed bridge member paths. Preserve raw
bridge transcripts and captures alongside the normalized file for the fresh judge.
The synthetic fixture in selftest_stall_forms_checks.py demonstrates the schema only;
it is forbidden as live evidence. Never derive observation values from expectations.
Claim invalid_value is the actual malformed saved duration/due read, not a Boolean
claim that a diagnosis occurred. Missing current-schema duration/due fields are a
product gap, not evidence of frozen countdown behavior.

Ask judge_beside.py for the matching live_game scene with original temporal records
and captures. judge_look_scenes.json contains the five scene contracts. The reader
requires an unvoided valid seal, exact look/scene fingerprint/build/list identity,
and PASS for all scene bars. It returns UNMEASURED until the fresh look exists, FAIL
for faulty complete observations, and PASS only for agreeing observations and look.
The fresh judge receives the records and bars, never this builder's verdict.
