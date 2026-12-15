# A sealed live look stands for what it looked at

Code: `design/specs/2026-12-12-live-look-input-reuse/evidence.json`, `src/RimMandrake/rimflow/judge_beside.py`, `src/RimMandrake/rimflow/overmeasure.py`, `src/RimMandrake/rimflow/look_input_identity.py`, `src/RimMandrake/LeaningScrub/saved_family_look.py`, `src/RimMandrake/rimflow/selftest_live_look_input_reuse.py`, `src/RimMandrake/rimflow/selftest_report_cards.py`, `src/RimMandrake/rimflow/selftest_live_judge_remediation.py`, `src/RimMandrake/Utils/boundary_pages.d/2026-12-12-live-look-input-reuse.boundary.md.json`, `src/RimMandrake/Utils/pipeline_tests.d/tests/rimflow.selftest_live_look_input_reuse.py.json`, `design/specs/2026-12-12-live-look-input-reuse/boundary.md`.
Tests: `src/RimMandrake/rimflow/selftest_live_look_input_reuse.py`.
Command: `python3 src/RimMandrake/rimflow/selftest_live_look_input_reuse.py`.

The owner's ruling of 2026-12-15 governs this page: a measurement that was valid when it was made stands until concrete
evidence says it does not apply; "something changed somewhere" is no such evidence (`design/RimMandrake/standing_rulings.md`
§A valid measurement stands until evidence says it does not apply).

## PROMISES

- **changed_subject_or_bar_owes_a_look**: A sealed live look is identified by what it was OF: the scene's committed contract, the bars' words, and the producer's staging (its stations with their subject roles, its test checks and range scene, its states). A look whose contract, staging or bar words differ is owed. The one harm this guards: a pass carried onto a scene or a bar it never looked at.
- **readings_decide_nothing**: Readings of the game never enter the identity: capture pixels, ticks, state-read values, census and file bytes, settings values, scene fingerprints, thing ids, process ids, worker and session names. A sealed pass of a scene stands across them, and the reuse helper returns the original seal. The ordinary producer reads no game for the identity, and nothing rechecks the game between scope and judge. The readings stay in the sealed record as provenance (`tick_start`, `scene_fp`, each state's record).
- **same_inputs_keep_their_pass**: The same scene and bar words on the same build and mod list reuse their valid sealed pass. Other intervening scenes cannot evict that pass; a later refusal of the same scene and bar does. A scene label alone is not another scene. A seal whose stamp was made before 2026-12-15 (it held readings) is matched by the identity recomputed from its own commit: the committed contract and bar words there, which are what that look was given. A seal that cannot be recomputed (a saved-family look, an unreadable commit) keeps its stamp and matches no new look.
- **scope_and_overmeasure_agree**: The official look scope, the sealed record and the over-measurement reader share one identity. A scene of another contract, staging or bar words is owed; an unchanged passed scene remains OVER if a caller reruns it. The owner's untouched earlier-version walk pass and the build/list guards stay in force.
- **producer_context_is_checked**: The look calls the producer's context hook and binds the committed contract and bar words itself. A caller cannot supply a scene digest. A context that names no staging (none, empty, or readings alone) gives no identity.

## Not yet decided

- The build and mod-list guards still set a pass aside on any change to a deployed file of the mod or any mod of its list. By the ruling, only a change in what the bar shows should. What must be decided first: which reader names the files a live bar shows (`_item_touched_since` answers it for blind looks and has not been measured for live bars).
- The identity holds the words of every bar of the scene, so a change to one bar's words also owes the scene's other bars. What must be decided first: a seal that records each bar's own criterion hash, so a prior pass is matched per bar.

Offline fixtures only: synthetic verdicts live in disposable records; no mod or game acceptance is claimed and no paid
judge or game is launched.
