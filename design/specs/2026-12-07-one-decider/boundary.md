# BOUNDARY: one-decider contracts and versioned identities (`decider_contracts.py`), Design Version 0.1.0

Code: `src/RimMandrake/rimflow/decider_contracts.py`.
Design: `design/specs/2026-12-07-one-decider/design.md` (§3, §4.1–§4.3, §5, §6.1, §6.2, §6.4, §15 slice 1).
Item: `RIMMANDRAKE_BUILD_DECIDER_CONTRACTS_VERSIONED_IDENTITIES`.
Tests: `src/RimMandrake/rimflow/selftest_decider_contracts.py`.

Every later slice of the one decider reads these versioned identities and contracts. This slice changes no live lane
and calls no launcher, store, meter or external program.

Offline simulation: **yes**. Every contract, cross-contract guard and grant verifier is pure deterministic Python
over structured records and JSON payloads; the selftest runs the real validators directly against valid, malformed,
mismatched and tampered records, plus planted faults in the validator itself.

## ACCEPTS (the only inputs this is built for)

- **versioned-contract-records.** Schema version 1 records (Python dataclasses or JSON-decoded dicts) for
  `JobIdentity`, `AttemptIdentity`, `LifecycleRecord`, `OutcomeSpec`, `AcceptanceContract`, `PlacementPins`,
  `ProviderOrder`, `Offer`, `ExclusionReason`, `LaunchGrant`, `Placement`, `Result` and `OptionalReading`.
- **explicit-optional-readings.** An optional or currently unavailable measurement represented as an `OptionalReading`
  with status `measured` (carrying a non-None value, where `0`, `0.0`, `False`, `""`, `[]` and `{}` are valid
  measured values) or `unknown`, `unmeasured` or `could_not_look` (carrying `value=None` and a non-empty `reason`).
- **utc-instants.** ISO-8601 timestamps that explicitly name UTC (`Z` or `+00:00`), so instants compare without
  timezone ambiguity.
- **authenticated-grants.** Single-use `LaunchGrant` records signed and verified with HMAC-SHA256 over their canonical
  bound fields (`schema_version`, `grant_id`, `attempt_key`, `fencing_key`, `job`, `writer_epoch`, `issued_at`,
  `offer_revision`, `control_revision`, `account_revision`).

## DOES NOT SURVIVE (not handled)

- **live-claim-persistence-or-writer-fencing.** Durable storage of claims, outbox entries, writer replacement and
  single-use grant consumption belong to slices 2–4, not this pure contract module.
- **semantic-check-adequacy.** Validating a pinned `check_revision` and `contract_revision` prevents silent check
  swaps, but does not prove that a test expresses all of the user's intent (§4.1); running and classifying checks
  belongs to slice 5.
- **external-secret-distribution.** `verify_grant` checks the HMAC against the supplied key bytes; key rotation and
  transport across machines belong to the launcher/authority slices.
- **future-schema-migrations.** Records with a `schema_version` other than 1 are rejected rather than migrated in
  place until a newer version exists.

## PROMISES (each one is owed a test of the same name)

- **missing-required-field-rejected.** Missing, `None` or blank required fields (and unknown stray dict keys) on a
  job identity, acceptance contract, offer, placement, grant or result raise `ContractRejection` with
  `MISSING_REQUIRED_FIELD` (or `UNKNOWN_FIELD`), preventing an underspecified obligation, unauthenticated placement or
  unverified result from entering the decider.
- **unsupported-schema-version-rejected.** An offer, placement, grant, result or lifecycle record with a missing,
  boolean, non-integer or unsupported `schema_version` raises `ContractRejection` with `UNSUPPORTED_SCHEMA_VERSION`,
  preventing an incompatible producer payload from being misread.
- **offer-generation-mismatch-rejected.** `validate_offer_for_obligation` rejects an offer whose `job.generation` (or
  logical `(project, item, step)` identity) differs from the current obligation with `GENERATION_MISMATCH` (or
  `JOB_IDENTITY_MISMATCH`), preventing a stale generation from claiming the active job.
- **offer-check-and-source-revision-mismatch-rejected.** An offer whose `acceptance_contract.source_revision` disagrees
  with `offer.source_revision`, or whose `check_revision` or `source_revision` disagrees with the obligation's required
  revision in `validate_offer_for_obligation`, is rejected (`SOURCE_REVISION_MISMATCH` / `CHECK_REVISION_MISMATCH`),
  preventing verification against a stale tree or wrong test revision.
- **offer-effect-escalation-and-malformed-bundle-rejected.** An offer whose `permitted_effects` exceeds
  `acceptance_contract.authorized_effects`, whose `provider_order` omits authority or reason, or whose
  `bundle_members` carries duplicate logical jobs or nested bundles is rejected (`EFFECT_ESCALATION`,
  `MISSING_REQUIRED_FIELD`, `BUNDLE_CONFLICT`), preventing privilege escalation, unauthenticated provider pins and
  duplicate bundle claims.
- **placement-identity-and-grant-tampering-rejected.** `validate_placement_for_offer` rejects a placement whose
  attempt job/generation, `offer_revision`, contract/check revision or `member_jobs` disagrees with the offer, or whose
  `LaunchGrant` mismatches the placement or fails `verify_grant` after any bound field (such as `control_revision`,
  `attempt_key` or `writer_epoch`) is modified, preventing stale-policy or forged starts.
- **result-generation-and-attempt-fencing-rejected.** `validate_result_for_placement` rejects a result whose
  `job.generation`, `attempt_key` or `fencing_key` mismatches the current placement (`GENERATION_MISMATCH`,
  `ATTEMPT_MISMATCH`, `FENCING_MISMATCH`), preventing an old or replaced attempt's late result from landing or
  mutating state.
- **result-check-and-contract-revision-mismatch-rejected.** `validate_result_for_placement` rejects a result whose
  `check_contract_revision` or `check_revision` mismatches the current acceptance contract (or whose `base_revision`
  mismatches `current_contract.source_revision` on a `pass` verdict), preventing a result checked against a weakened or
  superseded contract from closing the obligation.
- **result-unanswered-refusal-and-unverified-artifact-cannot-pass.** A `Result` with `verdict="pass"` and any
  `unanswered_filing_refusals`, or without both measured `artifact_ref` and `artifact_digest` (or with a measured
  `artifact_ref` lacking a measured `artifact_digest`), is rejected (`UNANSWERED_FILING_REFUSAL` /
  `UNVERIFIED_ARTIFACT`), preventing unfinished filing refusals or unverified artifacts from landing.
- **could-not-look-distinct-from-fail-and-pass.** A `Result` with `verdict="could_not_look"` is accepted as a valid
  contract, `allows_landing` returns `False`, and `is_semantic_failure` returns `False`, preventing an unavailable
  check from closing the obligation or triggering model escalation.
- **explicit-unknown-optional-reading-preserved-not-invented.** An explicit `unknown`, `unmeasured` or
  `could_not_look` `OptionalReading` on an offer, placement or result is accepted, round-trips through `to_dict()` /
  `from_dict()` with `value=None`, raises `UnmeasuredReadingError` on `.require_measured()`, `bool()`, `int()` or
  `float()`, and rejects any non-measured reading carrying a non-None value (`INVENTED_UNKNOWN_VALUE`), preventing
  callers from fabricating `0` cost, `0` room or a fake reading.
- **nonterminal-lifecycle-requires-owner-evidence-and-next-action.** A `LifecycleRecord` in any nonterminal state
  (`offered`, `prepared`, `start_authorized`, `running`, `result_held`, `landing_or_handoff`, `waiting`,
  `execution_unknown`) rejects missing `owner`, `last_evidence` or `next_action`, preventing ownerless or abandoned
  obligations; terminal states (`done`, `cancelled`) require terminal `last_evidence` and valid UTC `recorded_at`.
- **planted-contract-faults-caught.** Five planted regressions in the validator (ignoring generation mismatch, ignoring
  check-revision mismatch, inventing `0` for an unknown optional reading, allowing a `pass` with unanswered filing
  refusals, skipping grant signature verification) each run in a subprocess (`--mutate`) and each turns its guarding
  case red.
