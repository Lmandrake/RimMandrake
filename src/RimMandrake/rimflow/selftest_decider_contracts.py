#!/usr/bin/env python3
"""Selftest of decider_contracts.py: versioned identities and contracts of an offer, a placement and a result.

Each case is named after a promise of design/specs/2026-12-07-one-decider/boundary.md and asserts a concrete
wrong effect is prevented (not merely that a valid record shape is accepted). Five planted regressions run in
subprocesses (`--mutate NAME`) so the test suite itself is verified to catch contract-guard failures.

    python3 src/RimMandrake/rimflow/selftest_decider_contracts.py              all cases, then the five mutants
    python3 src/RimMandrake/rimflow/selftest_decider_contracts.py --mutate X   all cases with fault X planted
"""
import copy
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
UTILS = os.path.abspath(os.path.join(HERE, "..", "Utils"))
for _p in (HERE, UTILS):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import time_budget  # noqa: E402

try:
    import decider_contracts as DC  # noqa: E402
except ModuleNotFoundError as _exc:
    DC = None
    _IMPORT_ERR = _exc
else:
    _IMPORT_ERR = None

TEST_SECRET = b"decider-contracts-selftest-grant-secret-v1"
fails = []


def ok(cond, name, detail=""):
    print(("PASS " if cond else "FAIL ") + name + ("" if cond else "  " + str(detail)[:600]))
    if not cond:
        fails.append(name)


def expect_rejection(fn, expected_code, name, expected_field=None):
    try:
        fn()
    except DC.ContractRejection as exc:
        code_ok = exc.code == expected_code
        field_ok = expected_field is None or exc.field == expected_field
        effect_ok = bool(str(exc.prevented_effect).strip())
        ok(code_ok and field_ok and effect_ok, name,
           "got code=%r field=%r effect=%r msg=%r" % (exc.code, exc.field, exc.prevented_effect, exc.message))
        return exc
    except Exception as exc:  # noqa: BLE001
        ok(False, name, "expected ContractRejection(%s), got %s: %s" % (expected_code, type(exc).__name__, exc))
        return None
    ok(False, name, "expected ContractRejection(%s), but call succeeded" % expected_code)
    return None


def sample_job(item="RIMMANDRAKE_BUILD_DECIDER_CONTRACTS_VERSIONED_IDENTITIES", step="build", generation=2):
    return DC.JobIdentity(project="RimMandrake", item=item, step=step, generation=generation)


def sample_contract(source_revision="src-rev-100", contract_revision="contract-v1", check_revision="chk-rev-42",
                    authorized_effects=("clone_edit",)):
    return DC.AcceptanceContract(
        contract_revision=contract_revision,
        source_revision=source_revision,
        check_revision=check_revision,
        reference_revision=DC.OptionalReading.unknown("no external reference set applies"),
        required_outcomes=(
            DC.OutcomeSpec(
                outcome_id="contracts-red-to-green",
                description="Versioned identity and contract guards reject mismatched inputs",
                check_command="python3 src/RimMandrake/rimflow/selftest_decider_contracts.py",
            ),
        ),
        expected_pre_work_reading=DC.OptionalReading.measured(
            "expected assertion failure before implementation",
            source="pre_check",
            observed_at="2026-12-07T21:50:00Z",
        ),
        check_environment="offline",
        coverage_evidence=DC.OptionalReading.measured(
            "covers generation, check revision, grant and unknown-reading invariants",
            source="slice_spec",
        ),
        independent_reader_required=False,
        authorized_effects=authorized_effects,
    )


def sample_offer(job=None, offer_revision="offer-rev-1", source_revision="src-rev-100",
                 contract_revision="contract-v1", check_revision="chk-rev-42",
                 authorized_effects=("clone_edit",), permitted_effects=None,
                 provider_order=None, bundle_members=(), size_estimate=None):
    job = job or sample_job()
    contract = sample_contract(
        source_revision=source_revision,
        contract_revision=contract_revision,
        check_revision=check_revision,
        authorized_effects=authorized_effects,
    )
    return DC.Offer(
        schema_version=DC.SCHEMA_VERSION,
        offer_id="offer-" + job.item + "-g" + str(job.generation),
        offer_revision=offer_revision,
        job=job,
        item_revision="item-rev-9",
        source_revision=source_revision,
        dependency_revision="dep-rev-3",
        priority=10,
        ready_at="2026-12-07T21:51:00Z",
        kind="new_code_build",
        work_route="ticket",
        acceptance_contract=contract,
        verification_level=1,
        verification_evidence="selftest_decider_contracts.py observed red before implementation",
        reach="clone",
        permitted_effects=authorized_effects if permitted_effects is None else permitted_effects,
        files=("src/RimMandrake/rimflow/decider_contracts.py",),
        artifacts=("design/specs/2026-12-07-one-decider/boundary.md",),
        mod=None,
        required_tools=("python3",),
        exclusive_resources=(),
        pins=DC.PlacementPins(),
        independence_provenance=DC.OptionalReading.unknown("no prior maker exclusion applies"),
        provider_order=provider_order,
        bundle_members=bundle_members,
        size_estimate=size_estimate if size_estimate is not None else DC.OptionalReading.unmeasured("pre-assignment size not measured yet"),
    )


def sample_placement(offer=None, attempt_key="att-001", fencing_key="fence-001", writer_epoch=1,
                     control_revision="804", account_revision="acct-rev-12", member_jobs=None,
                     grant_override=None):
    offer = offer or sample_offer()
    attempt = DC.AttemptIdentity(attempt_key=attempt_key, fencing_key=fencing_key, job=offer.job)
    grant = grant_override or DC.make_grant(
        grant_id="grant-" + attempt_key,
        attempt_key=attempt_key,
        fencing_key=fencing_key,
        job=offer.job,
        writer_epoch=writer_epoch,
        issued_at="2026-12-07T21:52:00Z",
        offer_revision=offer.offer_revision,
        control_revision=control_revision,
        account_revision=account_revision,
        secret=TEST_SECRET,
    )
    members = member_jobs if member_jobs is not None else tuple(
        [offer.job] + [m.job for m in offer.bundle_members]
    )
    return DC.Placement(
        schema_version=DC.SCHEMA_VERSION,
        attempt=attempt,
        member_jobs=members,
        machine="Archmagi",
        harness="agy",
        model_provider="google",
        model="gemini-4-neon",
        effort="high",
        account_pools=("agy:gemini",),
        clone_rule="scratch-clone",
        brief_ref="runs/conductor_jobs/4d85e6c949484868ba40b709485bf7d5/prompt.md",
        artifact_refs=("design/specs/2026-12-07-one-decider/design.md",),
        acceptance_contract=offer.acceptance_contract,
        offer_revision=offer.offer_revision,
        control_revision=control_revision,
        account_revision=account_revision,
        choice_reason="eligible rung-1/2 candidate with open agy:gemini pool",
        exclusions=(
            DC.ExclusionReason(
                candidate="Archmagi/claude/sonnet/medium",
                reason="preserving shared claude pool",
                guard_or_gate="account_ranking",
            ),
        ),
        grant=grant,
        advisory_prediction=DC.OptionalReading.unknown("insufficient history for forward predictor"),
    )


def sample_result(placement=None, verdict="pass", cause_class="none", receipt_id="rcpt-001",
                  check_contract_revision=None, check_revision=None, base_revision=None,
                  unanswered_filing_refusals=(), artifact_ref=None, artifact_digest=None,
                  usage=None, progress=None, result_revision=None):
    placement = placement or sample_placement()
    contract = placement.acceptance_contract
    return DC.Result(
        schema_version=DC.SCHEMA_VERSION,
        receipt_id=receipt_id,
        job=placement.attempt.job,
        attempt=placement.attempt,
        sender="Archmagi/agy-adapter",
        base_revision=contract.source_revision if base_revision is None else base_revision,
        result_revision=result_revision if result_revision is not None else DC.OptionalReading.measured("commit-abc123", source="git"),
        artifact_ref=artifact_ref if artifact_ref is not None else DC.OptionalReading.measured("git:commit-abc123", source="git"),
        artifact_digest=artifact_digest if artifact_digest is not None else DC.OptionalReading.measured("sha256:deadbeef", source="git"),
        check_contract_revision=(
            contract.contract_revision if check_contract_revision is None else check_contract_revision
        ),
        check_revision=contract.check_revision if check_revision is None else check_revision,
        verdict=verdict,
        evidence="selftest_decider_contracts.py passed 13/13",
        unanswered_filing_refusals=unanswered_filing_refusals,
        progress=progress if progress is not None else DC.OptionalReading.measured("completed", source="adapter"),
        usage=usage if usage is not None else DC.OptionalReading.unmeasured("agy reports no token count"),
        cause_class=cause_class,
        recorded_at="2026-12-07T22:05:00Z",
    )


def t_missing_required_field_rejected():
    offer_dict = sample_offer().to_dict()
    for field in ("offer_id", "offer_revision", "source_revision", "dependency_revision", "verification_evidence"):
        broken = copy.deepcopy(offer_dict)
        del broken[field]
        expect_rejection(lambda b=broken: DC.Offer.from_dict(b), "MISSING_REQUIRED_FIELD",
                         "missing-required-field-rejected: offer omits %s" % field, expected_field=field)

    blank_job = sample_offer().to_dict()
    blank_job["job"]["step"] = "   "
    expect_rejection(lambda: DC.Offer.from_dict(blank_job), "MISSING_REQUIRED_FIELD",
                     "missing-required-field-rejected: blank job.step rejected", expected_field="job.step")

    stray = sample_offer().to_dict()
    stray["check_rev"] = "typo-field"
    expect_rejection(lambda: DC.Offer.from_dict(stray), "UNKNOWN_FIELD",
                     "missing-required-field-rejected: unknown typo field on offer rejected")

    res_dict = sample_result().to_dict()
    for field in ("receipt_id", "sender", "check_contract_revision", "check_revision", "evidence"):
        broken = copy.deepcopy(res_dict)
        broken[field] = ""
        expect_rejection(lambda b=broken: DC.Result.from_dict(b), "MISSING_REQUIRED_FIELD",
                         "missing-required-field-rejected: blank result.%s rejected" % field, expected_field=field)

    plc_dict = sample_placement().to_dict()
    plc_dict["account_pools"] = []
    expect_rejection(lambda: DC.Placement.from_dict(plc_dict), "MISSING_REQUIRED_FIELD",
                     "missing-required-field-rejected: placement with empty account_pools rejected",
                     expected_field="account_pools")


def t_unsupported_schema_version_rejected():
    offer_dict = sample_offer().to_dict()
    for bad, label in ((99, "future v99"), (0, "zero"), (True, "boolean True"), ("1", "string '1'"), (None, "None")):
        broken = copy.deepcopy(offer_dict)
        broken["schema_version"] = bad
        expect_rejection(lambda b=broken: DC.Offer.from_dict(b), "UNSUPPORTED_SCHEMA_VERSION",
                         "unsupported-schema-version-rejected: offer schema_version=%s" % label,
                         expected_field="schema_version")

    res_dict = sample_result().to_dict()
    res_dict["schema_version"] = 2
    expect_rejection(lambda: DC.Result.from_dict(res_dict), "UNSUPPORTED_SCHEMA_VERSION",
                     "unsupported-schema-version-rejected: result schema_version=2",
                     expected_field="schema_version")

    plc_dict = sample_placement().to_dict()
    del plc_dict["schema_version"]
    expect_rejection(lambda: DC.Placement.from_dict(plc_dict), "UNSUPPORTED_SCHEMA_VERSION",
                     "unsupported-schema-version-rejected: placement missing schema_version",
                     expected_field="schema_version")


def t_offer_generation_mismatch_rejected():
    current_job = sample_job(generation=3)
    stale_offer = sample_offer(job=sample_job(generation=2))
    expect_rejection(
        lambda: DC.validate_offer_for_obligation(stale_offer, current_job),
        "GENERATION_MISMATCH",
        "offer-generation-mismatch-rejected: stale generation 2 cannot claim generation 3 obligation",
        expected_field="job.generation",
    )

    other_job = sample_job(item="RIMMANDRAKE_OTHER_ITEM", generation=3)
    expect_rejection(
        lambda: DC.validate_offer_for_obligation(stale_offer, other_job),
        "JOB_IDENTITY_MISMATCH",
        "offer-generation-mismatch-rejected: different logical job rejected",
        expected_field="job",
    )

    matching = sample_offer(job=current_job)
    DC.validate_offer_for_obligation(matching, current_job, expected_check_revision="chk-rev-42",
                                     expected_source_revision="src-rev-100")
    ok(True, "offer-generation-mismatch-rejected: matching generation and revisions accepted")


def t_offer_check_and_source_revision_mismatch_rejected():
    offer_dict = sample_offer(source_revision="src-rev-100").to_dict()
    offer_dict["acceptance_contract"]["source_revision"] = "src-rev-OLD"
    expect_rejection(
        lambda: DC.Offer.from_dict(offer_dict),
        "SOURCE_REVISION_MISMATCH",
        "offer-check-and-source-revision-mismatch-rejected: offer and contract source_revision conflict",
        expected_field="acceptance_contract.source_revision",
    )

    offer = sample_offer(source_revision="src-rev-100", check_revision="chk-rev-41")
    expect_rejection(
        lambda: DC.validate_offer_for_obligation(offer, offer.job, expected_check_revision="chk-rev-42"),
        "CHECK_REVISION_MISMATCH",
        "offer-check-and-source-revision-mismatch-rejected: stale check_revision rejected at intake",
        expected_field="acceptance_contract.check_revision",
    )

    expect_rejection(
        lambda: DC.validate_offer_for_obligation(offer, offer.job, expected_source_revision="src-rev-101"),
        "SOURCE_REVISION_MISMATCH",
        "offer-check-and-source-revision-mismatch-rejected: stale source_revision rejected at intake",
        expected_field="source_revision",
    )


def t_offer_effect_escalation_and_malformed_bundle_rejected():
    expect_rejection(
        lambda: sample_offer(authorized_effects=("clone_edit",), permitted_effects=("clone_edit", "outside_game_write")),
        "EFFECT_ESCALATION",
        "offer-effect-escalation-and-malformed-bundle-rejected: permitted_effects exceeding contract rejected",
        expected_field="permitted_effects",
    )

    expect_rejection(
        lambda: DC.ProviderOrder(provider="gemini", authority="", reason="owner prefers gemini"),
        "MISSING_REQUIRED_FIELD",
        "offer-effect-escalation-and-malformed-bundle-rejected: provider order without authority rejected",
        expected_field="authority",
    )

    # Duplicate logical job inside bundle_members must be rejected so claims never collide
    dup_member = sample_offer(job=sample_job(item="RIMMANDRAKE_MEMBER_A", generation=1))
    dup_member_2 = sample_offer(job=sample_job(item="RIMMANDRAKE_MEMBER_A", generation=2))
    expect_rejection(
        lambda: sample_offer(bundle_members=(dup_member, dup_member_2)),
        "BUNDLE_CONFLICT",
        "offer-effect-escalation-and-malformed-bundle-rejected: duplicate logical bundle member rejected",
        expected_field="bundle_members",
    )

    # Nested bundle-inside-bundle must be rejected
    leaf = sample_offer(job=sample_job(item="RIMMANDRAKE_LEAF", generation=1))
    nested = sample_offer(job=sample_job(item="RIMMANDRAKE_MID", generation=1), bundle_members=(leaf,))
    expect_rejection(
        lambda: sample_offer(bundle_members=(nested,)),
        "BUNDLE_CONFLICT",
        "offer-effect-escalation-and-malformed-bundle-rejected: nested bundle_members rejected",
        expected_field="bundle_members",
    )


def t_placement_identity_and_grant_tampering_rejected():
    offer = sample_offer()
    placement = sample_placement(offer=offer)
    DC.validate_placement_for_offer(placement, offer, grant_secret=TEST_SECRET)
    ok(True, "placement-identity-and-grant-tampering-rejected: valid signed placement passes")

    # Wrong generation on placement relative to offer
    stale_offer = sample_offer(job=sample_job(generation=1))
    stale_placement = sample_placement(offer=stale_offer)
    expect_rejection(
        lambda: DC.validate_placement_for_offer(stale_placement, offer, grant_secret=TEST_SECRET),
        "GENERATION_MISMATCH",
        "placement-identity-and-grant-tampering-rejected: stale placement generation rejected for offer",
        expected_field="attempt.job.generation",
    )

    # Stale offer_revision on placement
    newer_offer = sample_offer(offer_revision="offer-rev-2")
    expect_rejection(
        lambda: DC.validate_placement_for_offer(placement, newer_offer, grant_secret=TEST_SECRET),
        "OFFER_REVISION_MISMATCH",
        "placement-identity-and-grant-tampering-rejected: stale offer_revision rejected",
        expected_field="offer_revision",
    )

    # Sneaked extra member job not present in the offer
    extra_job = sample_job(item="RIMMANDRAKE_UNOFFERED_JOB", generation=1)
    sneak_placement = sample_placement(offer=offer, member_jobs=(offer.job, extra_job))
    expect_rejection(
        lambda: DC.validate_placement_for_offer(sneak_placement, offer, grant_secret=TEST_SECRET),
        "MEMBER_SET_MISMATCH",
        "placement-identity-and-grant-tampering-rejected: unoffered member_jobs entry rejected",
        expected_field="member_jobs",
    )

    # Tampered grant: changing control_revision after signing must fail verify_grant
    tampered_dict = placement.to_dict()
    tampered_dict["control_revision"] = "805"
    tampered_dict["grant"]["control_revision"] = "805"
    tampered = DC.Placement.from_dict(tampered_dict)
    expect_rejection(
        lambda: DC.validate_placement_for_offer(tampered, offer, grant_secret=TEST_SECRET),
        "INVALID_GRANT",
        "placement-identity-and-grant-tampering-rejected: tampered control_revision breaks grant signature",
        expected_field="grant.signature",
    )

    # Tampered writer_epoch in grant must fail verify_grant
    epoch_dict = placement.to_dict()
    epoch_dict["grant"]["writer_epoch"] = 99
    epoch_tampered = DC.Placement.from_dict(epoch_dict)
    expect_rejection(
        lambda: DC.verify_grant(epoch_tampered.grant, TEST_SECRET),
        "INVALID_GRANT",
        "placement-identity-and-grant-tampering-rejected: tampered writer_epoch breaks grant signature",
        expected_field="grant.signature",
    )


def t_result_generation_and_attempt_fencing_rejected():
    current_offer = sample_offer(job=sample_job(generation=3))
    current_placement = sample_placement(offer=current_offer, attempt_key="att-002", fencing_key="fence-002")

    # Old-generation result arrives late
    old_gen_placement = sample_placement(offer=sample_offer(job=sample_job(generation=2)),
                                         attempt_key="att-002", fencing_key="fence-002")
    old_gen_result = sample_result(placement=old_gen_placement)
    expect_rejection(
        lambda: DC.validate_result_for_placement(old_gen_result, current_placement),
        "GENERATION_MISMATCH",
        "result-generation-and-attempt-fencing-rejected: stale-generation result cannot land",
        expected_field="job.generation",
    )

    # Old attempt's late result arrives after replacement
    old_attempt_placement = sample_placement(offer=current_offer, attempt_key="att-001", fencing_key="fence-001")
    old_attempt_result = sample_result(placement=old_attempt_placement)
    expect_rejection(
        lambda: DC.validate_result_for_placement(old_attempt_result, current_placement),
        "ATTEMPT_MISMATCH",
        "result-generation-and-attempt-fencing-rejected: superseded attempt result rejected",
        expected_field="attempt.attempt_key",
    )

    # Same attempt key but stale fencing key
    stale_fence_placement = sample_placement(offer=current_offer, attempt_key="att-002", fencing_key="fence-OLD")
    stale_fence_result = sample_result(placement=stale_fence_placement)
    expect_rejection(
        lambda: DC.validate_result_for_placement(stale_fence_result, current_placement),
        "FENCING_MISMATCH",
        "result-generation-and-attempt-fencing-rejected: stale fencing key rejected",
        expected_field="attempt.fencing_key",
    )


def t_result_check_and_contract_revision_mismatch_rejected():
    placement = sample_placement()
    wrong_check = sample_result(placement=placement, check_revision="chk-rev-STALE")
    expect_rejection(
        lambda: DC.validate_result_for_placement(wrong_check, placement),
        "CHECK_REVISION_MISMATCH",
        "result-check-and-contract-revision-mismatch-rejected: mismatched check_revision rejected",
        expected_field="check_revision",
    )

    wrong_contract = sample_result(placement=placement, check_contract_revision="contract-v0")
    expect_rejection(
        lambda: DC.validate_result_for_placement(wrong_contract, placement),
        "CONTRACT_REVISION_MISMATCH",
        "result-check-and-contract-revision-mismatch-rejected: mismatched check_contract_revision rejected",
        expected_field="check_contract_revision",
    )

    # Main moved / contract updated while run was in flight
    updated_contract = sample_contract(source_revision="src-rev-101", contract_revision="contract-v2",
                                       check_revision="chk-rev-43")
    stale_result = sample_result(placement=placement)
    expect_rejection(
        lambda: DC.validate_result_for_placement(stale_result, placement, current_contract=updated_contract),
        "CONTRACT_REVISION_MISMATCH",
        "result-check-and-contract-revision-mismatch-rejected: result checked against old contract rejected",
        expected_field="check_contract_revision",
    )

    # Base revision moved on a pass verdict even if contract/check names matched
    moved_source_contract = sample_contract(source_revision="src-rev-101")
    expect_rejection(
        lambda: DC.validate_result_for_placement(stale_result, placement, current_contract=moved_source_contract),
        "SOURCE_REVISION_MISMATCH",
        "result-check-and-contract-revision-mismatch-rejected: pass built on moved base_revision rejected",
        expected_field="base_revision",
    )


def t_result_unanswered_refusal_and_unverified_artifact_cannot_pass():
    placement = sample_placement()
    expect_rejection(
        lambda: sample_result(placement=placement, verdict="pass",
                              unanswered_filing_refusals=("exit 6: missing --not-now evidence",)),
        "UNANSWERED_FILING_REFUSAL",
        "result-unanswered-refusal-and-unverified-artifact-cannot-pass: pass with unanswered filing refusal rejected",
        expected_field="unanswered_filing_refusals",
    )

    # A non-pass result MAY carry unanswered filing refusals so the end record preserves them (§11.1)
    held_end = sample_result(
        placement=placement,
        verdict="fail",
        cause_class="form_fault",
        unanswered_filing_refusals=("exit 6: missing --not-now evidence",),
    )
    DC.validate_result_for_placement(held_end, placement)
    ok(not DC.allows_landing(held_end, placement),
       "result-unanswered-refusal-and-unverified-artifact-cannot-pass: fail record preserves refusal and blocks landing")

    # Passing result without measured artifact digest must be rejected
    expect_rejection(
        lambda: sample_result(placement=placement, verdict="pass",
                              artifact_digest=DC.OptionalReading.unknown("digest skipped")),
        "UNVERIFIED_ARTIFACT",
        "result-unanswered-refusal-and-unverified-artifact-cannot-pass: pass without artifact_digest rejected",
        expected_field="artifact_digest",
    )

    # Even on a non-pass result, supplying an artifact_ref without an artifact_digest is rejected
    expect_rejection(
        lambda: sample_result(placement=placement, verdict="fail", cause_class="work_failure",
                              artifact_ref=DC.OptionalReading.measured("git:commit-xyz"),
                              artifact_digest=DC.OptionalReading.unmeasured("forgot hash")),
        "UNVERIFIED_ARTIFACT",
        "result-unanswered-refusal-and-unverified-artifact-cannot-pass: artifact_ref without digest rejected",
        expected_field="artifact_digest",
    )


def t_could_not_look_distinct_from_fail_and_pass():
    placement = sample_placement()
    cnl = sample_result(
        placement=placement,
        verdict="could_not_look",
        cause_class="system_failure",
        artifact_ref=DC.OptionalReading.unmeasured("check environment unavailable"),
        artifact_digest=DC.OptionalReading.unmeasured("check environment unavailable"),
        result_revision=DC.OptionalReading.unmeasured("no commit evaluated"),
    )
    DC.validate_result_for_placement(cnl, placement)
    ok(not DC.allows_landing(cnl, placement),
       "could-not-look-distinct-from-fail-and-pass: COULD_NOT_LOOK never allows landing")
    ok(not DC.is_semantic_failure(cnl),
       "could-not-look-distinct-from-fail-and-pass: COULD_NOT_LOOK is not a semantic work failure")

    # Contrast: true work failure IS a semantic failure; check_contract_fault is NOT
    work_fail = sample_result(placement=placement, verdict="fail", cause_class="work_failure")
    contract_fault = sample_result(placement=placement, verdict="fail", cause_class="check_contract_fault")
    ok(DC.is_semantic_failure(work_fail) and not DC.is_semantic_failure(contract_fault),
       "could-not-look-distinct-from-fail-and-pass: work_failure escalates, check_contract_fault does not")

    passing = sample_result(placement=placement, verdict="pass", cause_class="none")
    ok(DC.allows_landing(passing, placement),
       "could-not-look-distinct-from-fail-and-pass: valid pass allows landing")


def t_explicit_unknown_optional_reading_preserved_not_invented():
    # Round-trip offer, placement, and result carrying explicit unknown/unmeasured readings
    offer = sample_offer(size_estimate=DC.OptionalReading.unknown("no prior size reading"))
    offer_rt = DC.Offer.from_dict(json.loads(json.dumps(offer.to_dict())))
    ok(offer_rt == offer and offer_rt.size_estimate.status == "unknown" and offer_rt.size_estimate.value is None,
       "explicit-unknown-optional-reading-preserved-not-invented: offer unknown size_estimate round-trips with None")

    placement = sample_placement(offer=offer)
    placement_rt = DC.Placement.from_dict(json.loads(json.dumps(placement.to_dict())))
    ok(placement_rt == placement and placement_rt.advisory_prediction.status == "unknown"
       and placement_rt.advisory_prediction.value is None,
       "explicit-unknown-optional-reading-preserved-not-invented: placement unknown prediction round-trips")

    result = sample_result(
        placement=placement,
        verdict="no_start",
        cause_class="route_down",
        result_revision=DC.OptionalReading.unmeasured("process never started"),
        artifact_ref=DC.OptionalReading.unmeasured("process never started"),
        artifact_digest=DC.OptionalReading.unmeasured("process never started"),
        usage=DC.OptionalReading.unmeasured("agy reports no token usage"),
        progress=DC.OptionalReading.could_not_look("no progress file written"),
    )
    result_rt = DC.Result.from_dict(json.loads(json.dumps(result.to_dict())))
    ok(result_rt == result and result_rt.usage.status == "unmeasured" and result_rt.usage.value is None
       and result_rt.progress.status == "could_not_look" and result_rt.progress.value is None,
       "explicit-unknown-optional-reading-preserved-not-invented: result unmeasured usage round-trips with None")

    # Trying to coerce an unknown/unmeasured reading to 0/False/float must raise, never invent 0
    for op_name, op in (
        ("require_measured", lambda r: r.require_measured()),
        ("int", int),
        ("float", float),
        ("bool", bool),
    ):
        try:
            op(result_rt.usage)
        except DC.UnmeasuredReadingError:
            ok(True, "explicit-unknown-optional-reading-preserved-not-invented: %s(unmeasured) refuses to invent value"
               % op_name)
        else:
            ok(False, "explicit-unknown-optional-reading-preserved-not-invented: %s(unmeasured) invented a value!"
               % op_name)

    # Measured 0 is accepted and distinct from unknown
    zero_usage = DC.OptionalReading.measured(0, source="meter")
    ok(zero_usage.is_measured and zero_usage.require_measured() == 0 and int(zero_usage) == 0,
       "explicit-unknown-optional-reading-preserved-not-invented: measured 0 stays distinct from unknown")

    # Reject a non-measured reading that sneaks in a fabricated value (e.g. status="unknown", value=0)
    expect_rejection(
        lambda: DC.OptionalReading(status="unknown", value=0, reason="invented zero"),
        "INVENTED_UNKNOWN_VALUE",
        "explicit-unknown-optional-reading-preserved-not-invented: unknown with value=0 rejected",
        expected_field="value",
    )

    # Reject bare JSON null in place of an OptionalReading object
    bad_result_dict = result.to_dict()
    bad_result_dict["usage"] = None
    expect_rejection(
        lambda: DC.Result.from_dict(bad_result_dict),
        "INVALID_OPTIONAL_READING",
        "explicit-unknown-optional-reading-preserved-not-invented: bare null usage rejected",
        expected_field="usage",
    )


def t_nonterminal_lifecycle_requires_owner_evidence_and_next_action():
    job = sample_job()
    for state in DC.NONTERMINAL_STATES:
        rec = DC.LifecycleRecord(
            schema_version=DC.SCHEMA_VERSION,
            job=job,
            state=state,
            owner="decider",
            last_evidence="observed " + state,
            next_action="reconcile " + state,
            recorded_at="2026-12-07T21:55:00Z",
        )
        ok(DC.LifecycleRecord.from_dict(rec.to_dict()) == rec,
           "nonterminal-lifecycle-requires-owner-evidence-and-next-action: valid %s round-trips" % state)

    expect_rejection(
        lambda: DC.LifecycleRecord(
            schema_version=DC.SCHEMA_VERSION,
            job=job,
            state="execution_unknown",
            owner="",
            last_evidence="host disconnected",
            next_action="probe supervisor",
            recorded_at="2026-12-07T21:55:00Z",
        ),
        "MISSING_REQUIRED_FIELD",
        "nonterminal-lifecycle-requires-owner-evidence-and-next-action: ownerless execution_unknown rejected",
        expected_field="owner",
    )

    expect_rejection(
        lambda: DC.LifecycleRecord(
            schema_version=DC.SCHEMA_VERSION,
            job=job,
            state="waiting",
            owner="decider",
            last_evidence="account line reached",
            next_action=None,
            recorded_at="2026-12-07T21:55:00Z",
        ),
        "MISSING_REQUIRED_FIELD",
        "nonterminal-lifecycle-requires-owner-evidence-and-next-action: waiting without next_action rejected",
        expected_field="next_action",
    )

    # Naive (non-UTC) timestamp rejected so instants can always be compared in UTC
    expect_rejection(
        lambda: DC.LifecycleRecord(
            schema_version=DC.SCHEMA_VERSION,
            job=job,
            state="done",
            owner=None,
            last_evidence="landed sha abc123",
            next_action=None,
            recorded_at="2026-12-07T13:55:00",
        ),
        "INVALID_TIMESTAMP",
        "nonterminal-lifecycle-requires-owner-evidence-and-next-action: naive timestamp rejected",
        expected_field="recorded_at",
    )

    done_rec = DC.LifecycleRecord(
        schema_version=DC.SCHEMA_VERSION,
        job=job,
        state="done",
        owner=None,
        last_evidence="landed sha abc123",
        next_action=None,
        recorded_at="2026-12-07T21:55:00Z",
    )
    ok(DC.LifecycleRecord.from_dict(done_rec.to_dict()) == done_rec,
       "nonterminal-lifecycle-requires-owner-evidence-and-next-action: terminal done accepts None owner/next_action")


def _plant_ignore_generation():
    orig = DC.validate_offer_for_obligation

    def weak(offer, expected_job, *, expected_check_revision=None, expected_source_revision=None):
        aligned = DC.JobIdentity(expected_job.project, expected_job.item, expected_job.step, offer.job.generation)
        return orig(offer, aligned, expected_check_revision=expected_check_revision,
                    expected_source_revision=expected_source_revision)

    DC.validate_offer_for_obligation = weak


def _plant_ignore_check_revision():
    orig = DC.validate_result_for_placement

    def weak(result, placement, *, current_contract=None):
        patched = DC.Result(
            schema_version=result.schema_version,
            receipt_id=result.receipt_id,
            job=result.job,
            attempt=result.attempt,
            sender=result.sender,
            base_revision=result.base_revision,
            result_revision=result.result_revision,
            artifact_ref=result.artifact_ref,
            artifact_digest=result.artifact_digest,
            check_contract_revision=result.check_contract_revision,
            check_revision=(current_contract or placement.acceptance_contract).check_revision,
            verdict=result.verdict,
            evidence=result.evidence,
            unanswered_filing_refusals=result.unanswered_filing_refusals,
            progress=result.progress,
            usage=result.usage,
            cause_class=result.cause_class,
            recorded_at=result.recorded_at,
        )
        return orig(patched, placement, current_contract=current_contract)

    DC.validate_result_for_placement = weak


def _plant_invent_zero_for_unknown():
    DC.OptionalReading.__int__ = lambda self: 0 if not self.is_measured else int(self.value)


def _plant_allow_pass_with_refusal():
    DC._check_result_pass_refusals = lambda result: None


def _plant_skip_grant_signature():
    DC.verify_grant = lambda grant, secret: None


MUTANTS = {
    "ignore_generation": _plant_ignore_generation,
    "ignore_check_revision": _plant_ignore_check_revision,
    "invent_zero_for_unknown": _plant_invent_zero_for_unknown,
    "allow_pass_with_refusal": _plant_allow_pass_with_refusal,
    "skip_grant_signature": _plant_skip_grant_signature,
}


def t_planted_contract_faults_caught():
    for name in MUTANTS:
        r = subprocess.run(
            [sys.executable, os.path.abspath(__file__), "--mutate", name],
            capture_output=True,
            text=True,
            timeout=time_budget.CALL_S,
        )
        red = [ln for ln in r.stdout.splitlines() if ln.startswith("FAIL ")]
        ok(r.returncode == 1 and bool(red),
           "planted-contract-faults-caught: %s is caught" % name,
           r.stdout[-600:] + r.stderr[-600:])
        if red:
            print("     %s turns red: %s" % (name, "; ".join(x[5:85] for x in red[:2])))


def main(argv):
    if DC is None:
        print("FAIL decider_contracts module missing: %s" % _IMPORT_ERR)
        return 1
    cases = (
        t_missing_required_field_rejected,
        t_unsupported_schema_version_rejected,
        t_offer_generation_mismatch_rejected,
        t_offer_check_and_source_revision_mismatch_rejected,
        t_offer_effect_escalation_and_malformed_bundle_rejected,
        t_placement_identity_and_grant_tampering_rejected,
        t_result_generation_and_attempt_fencing_rejected,
        t_result_check_and_contract_revision_mismatch_rejected,
        t_result_unanswered_refusal_and_unverified_artifact_cannot_pass,
        t_could_not_look_distinct_from_fail_and_pass,
        t_explicit_unknown_optional_reading_preserved_not_invented,
        t_nonterminal_lifecycle_requires_owner_evidence_and_next_action,
    )
    if "--mutate" in argv:
        MUTANTS[argv[argv.index("--mutate") + 1]]()
    for t in cases:
        t()
    if "--mutate" not in argv:
        t_planted_contract_faults_caught()
    print("decider contracts: %d case(s) failed" % len(fails))
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
