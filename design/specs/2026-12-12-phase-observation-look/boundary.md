# BOUNDARY: a phase observation cannot accept a locked bar

Code: `src/RimMandrake/rimflow/phase_observation.py` and `src/RimMandrake/rimflow/judge_beside.py` and `src/RimMandrake/rimflow/overmeasure.py`.
Test: `python3 src/RimMandrake/rimflow/selftest_phase_observation.py`.

Declared before implementation. A committed saved-family matrix assigns actual
public check IDs, literal locked clauses, original-map roles, before/after
states and a source-hashed producer to each phase group. Live observations of
one execution epoch judge only that declared group. They keep normal live game
locks, published/loaded identity, immutable original captures and blind launch.
The canonical kind is phase_observation, with phase_only=true,
bar_acceptance=false, starts_fix=false and holds_card=false. Ordinary bar-pass,
card and overmeasure readers ignore these records. Support-only cross-family
groups remain explicitly nonaccepting without remapping their check. A separate
native-plus-complete-phase join decides acceptance.

Range: committed/missing/edited matrix or producer; wrong checks/bars/states;
clauses absent from locked wording; support-only cross-family groups; changed
original map/build/list/context; sealed/unsealed/void/pass/refused phase
records; actual run_look sealing and room-rebuild metadata; later refusal and
exact same-input reuse; attempted whole-bar reuse. Offline PASS fixtures live
only in a temporary FixtureMod tree; no LeaningScrub PASS or live/model is
produced.

## PROMISES

- **committed_phase_scope**: only source-hashed committed groups and literal locked clauses form phase criteria, with their actual check/bar/map/state binding and explicit nonaccepting support-only support.
- **canonical_nonacceptance**: canonical phase observations sealed by run_look cannot count as ordinary picture/bar/card/overmeasure acceptance or start a fix cycle, regardless of verdict.
- **matching_official_reuse**: phase reuse requires an original matching official nonvoid seal, build/list/context/group and scope; later same-context refusal and changed inputs owe a new observation.
