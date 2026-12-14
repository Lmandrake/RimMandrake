#!/usr/bin/env python3
"""selftest_any_provider_launch_kinds.py: CLAUDE.md §Any provider can do any pipeline job guard.

Audits every LLM launch kind in maturation_dispatch.py (including maturation_autonomy.py) and list_dispatch.py.
Fails if any launch kind has no non-Claude provider route and no recorded, evidence-backed reservation, or if any
dispatcher launch site is unregistered.

Page: design/specs/2026-12-12-mod-in-game-provider/boundary.md
Item: RIMMANDRAKE_ROUTE_IN_GAME_VISIT_TO_ANY_PROVIDER
"""
import os
import sys
from pathlib import Path
from unittest.mock import patch

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
for _p in (HERE, os.path.join(REPO, "src", "RimMandrake", "Utils")):
    if _p not in sys.path:
        sys.path.insert(0, _p)

os.environ["RM_UNDER_SELFTEST"] = "1"


def check_all_launch_kinds():
    """-> (ok, failures_list): verify launch_providers registry covers every launch kind in both dispatchers."""
    import launch_providers as LP

    failures = []
    report = LP.audit_dispatcher_launch_kinds(REPO)
    if not report.get("ok"):
        failures.extend(report.get("failures") or ["audit_dispatcher_launch_kinds returned ok=False"])

    # Every registered LLM launch kind must either route to at least one non-Claude provider or carry an
    # evidence-backed reservation (provider, evidence, date).
    for kind, spec in sorted(LP.LAUNCH_KINDS.items()):
        providers = tuple(spec.get("providers") or ())
        non_claude = [p for p in providers if p != "claude"]
        res = spec.get("reservation")
        if not non_claude:
            if not (isinstance(res, dict) and res.get("provider") and res.get("evidence") and res.get("date")):
                failures.append("%s has no non-Claude provider route and no evidence-backed reservation" % kind)
        if not spec.get("route_setting"):
            failures.append("%s names no route_setting" % kind)
        if not spec.get("functions"):
            failures.append("%s names no dispatcher function(s)" % kind)

    # Every critical kind named in the census must be present in LAUNCH_KINDS.
    required_kinds = (
        "maturation.stage3_build",
        "maturation.cert_red_builder",
        "maturation.steward",
        "maturation.fixer_offline",
        "maturation.fixer_live",
        "maturation.holder_offline",
        "maturation.holder_live",
        "maturation.form_repair",
        "maturation.fault_repair",
        "maturation.bar_text_repair",
        "maturation.blind_cycle",
        "maturation.card_look",
        "maturation.look_cal",
        "maturation.walk_look",
        "maturation.in_game_visit",
        "maturation.in_game_share",
        "list.work",
        "list.direct",
        "list.kind_bundle",
        "list.judge",
        "list.live_check",
        "list.repair_check",
        "list.close_fix",
        "list.take",
        "list.chain_take",
        "list.lane_cause",
        "list.bundle_recovery",
    )
    for k in required_kinds:
        if k not in LP.LAUNCH_KINDS:
            failures.append("missing required launch kind in LAUNCH_KINDS: %s" % k)

    # Negative check: synthetic unrouted, unreserved kind must be flagged by validate_entry().
    bad_err = LP.validate_entry("synthetic.claude_only_no_reservation", {
        "dispatcher": "maturation_dispatch",
        "functions": ("fake_fn",),
        "needs": "offline",
        "route_setting": LP.SETTING,
        "providers": ("claude",),
        "reservation": None,
    })
    if not any("no non-Claude provider route" in err for err in bad_err):
        failures.append("validate_entry failed to reject an unrouted, unreserved Claude-only launch kind")

    # Positive check: synthetic reserved kind with evidence+date passes validate_entry().
    res_err = LP.validate_entry("synthetic.reserved_with_evidence", {
        "dispatcher": "list_dispatch",
        "functions": ("fake_fn",),
        "needs": "offline",
        "route_setting": "router.reservations",
        "providers": ("claude",),
        "reservation": {
            "provider": "claude",
            "evidence": "Owner ruling 2026-12-07: this job requires a Claude Code session.",
            "date": "2026-12-07",
        },
    })
    if res_err:
        failures.append("validate_entry wrongly rejected an evidence-backed reservation: %s" % res_err)

    # Add a second direct brief launch inside an existing registered function.
    autonomy = Path(REPO) / "src/RimMandrake/rimflow/maturation_autonomy.py"
    read_text = Path.read_text

    def read_with_extra_launch(path, *args, **kwargs):
        source = read_text(path, *args, **kwargs)
        if path == autonomy:
            launch = '        rc, text2, unit = MD.booked_host(hkw, do_launch('
            if launch not in source:
                raise AssertionError("could not plant the extra autonomy launch")
            source = source.replace(launch, '        do_launch(item, brief, model, row["cap"])\n' + launch, 1)
        return source

    with patch.object(Path, "read_text", read_with_extra_launch):
        extra = LP.audit_dispatcher_launch_kinds(REPO)
    if not any("unregistered autonomy launch" in err for err in extra["failures"]):
        failures.append("audit missed a second autonomy brief launch in _execute_one")

    return not failures, failures


def main():
    ok, failures = check_all_launch_kinds()
    if ok:
        import launch_providers as LP
        print("PASS  all %d dispatcher launch kinds have provider routes or evidence-backed reservations (%d zero-token)"
              % (len(LP.LAUNCH_KINDS), len(LP.ZERO_TOKEN_KINDS)))
        sys.exit(0)
    for f in failures:
        print("FAIL  %s" % f)
    sys.exit(1)


if __name__ == "__main__":
    main()
