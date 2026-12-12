# A live look reuses the native inputs it actually judged

Code: `design/specs/2026-12-12-live-look-input-reuse/evidence.json`, `src/RimMandrake/rimflow/judge_beside.py`, `src/RimMandrake/rimflow/overmeasure.py`, `src/RimMandrake/rimflow/look_input_identity.py`, `src/RimMandrake/rimflow/selftest_live_look_input_reuse.py`, `src/RimMandrake/rimflow/selftest_report_cards.py`, `src/RimMandrake/rimflow/selftest_live_judge_remediation.py`, `src/RimMandrake/Utils/boundary_pages.d/2026-12-12-live-look-input-reuse.boundary.md.json`, `src/RimMandrake/Utils/pipeline_tests.d/tests/rimflow.selftest_live_look_input_reuse.py.json`, `design/specs/2026-12-12-live-look-input-reuse/boundary.md`.
Tests: `src/RimMandrake/rimflow/selftest_live_look_input_reuse.py`.
Command: `python3 src/RimMandrake/rimflow/selftest_live_look_input_reuse.py`.

## PROMISES

- **changed_native_inputs_owe_a_look**: An original live scene is identified by its committed contract and criteria plus the program's native input context. Different original subjects/maps, temporal states, settings, native observations or capture pixels may owe a fresh look on an unchanged build. Worker/session/transport names alone do not.
- **same_inputs_keep_their_pass**: The same actual inputs on the same build and mod list reuse their valid sealed pass. Other intervening scenes cannot evict that pass. A new worker, another PNG filename, or PNG metadata alone does not justify another judge. Historical records without the new input identity keep legacy behavior when no input context is requested; they do not assert a context they never recorded.
- **scope_and_overmeasure_agree**: The official look scope, sealed record and over-measurement reader share the native input identity. A changed scene is owed; an unchanged passed scene remains OVER if a caller reruns it. His untouched earlier-version walk pass and existing build/list guards stay in force.
- **producer_context_is_checked**: The look calls the program bridge's native context hook and binds the actual committed scene/criteria itself. A caller cannot supply a free-form scene digest to force a reread. The ordinary live evidence producer can identify its captures/state reads, and saved-family producers can add their validated original states and observations. Missing or unreadable input evidence gives no invented identity.

Range before repair: two original scenes A/B and return A; same payload/list
versus changed build/list; actor/map/pose/settings/native facts/capture pixels;
PNG filenames/text metadata; new worker/session metadata outside the program's
semantic context; multiple sealed historical passes/refusals by scene. Exercise
the actual look entry, scope and over-measurement adapters using temporary Git
records and native-transport fixtures. Synthetic fixture verdicts exist only in
these disposable records; no mod or game acceptance is claimed and no paid judge
or game is launched. Clock fields that a producer declares as native temporal
evidence remain inputs; a worker's wall clock is never an input identity.

The former single-capture fixture used arbitrary text. It now supplies actual PNG pixels and expects the scope read, packet capture and pre-launch stability read. All three run on the same paused original station; no scene is restaged. The earlier generation fence is established before the new scope read.

`reusable_live_look` re-reads the actual producer context and committed criteria and returns the original sealed record unchanged. Changed payload/list/inputs, a later same-context refusal, or distinct partial prior seals cannot be presented as one new seal. The helper records no launch or verdict.

The full production CLI remediation simulation also retains exact build-to-capture equality using decodable PNG pixels. Its source repair, refusal, form correction, circle, lock-loss, account-stop, scene-scope and blind-round cases keep their original verdict and model-call assertions. Native scope and pre-launch reads are additional captures, never additional model calls.

Additional input-region check before repair: a committed scene alias whose contract, criteria, original native facts and decoded pixels are identical is only a label. It must not defeat unchanged-input reuse or the over-measurement guard. A genuinely different contract/native regime remains owed.
