#!/usr/bin/env python3
"""Source checks for the description fixes of the Bridge review's remainder (2026-12-13). No game or bridge.

Danger guarded: a tool description or refusal that promises a field, an action or a behaviour the code does not
have sends a caller to a reading that cannot exist (a None read as a value, a route that is always refused).
Findings: infrastructure/agents/outside_review/bridge_code_review_2026-12-13/DISPOSITION_remainder.md.
RM_REVIEW_SOURCE can point at a planted copy (the old source must read red).
"""
import os
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[3]
BRIDGE = Path(os.environ.get("RM_REVIEW_SOURCE", ROOT)) / "src/RimMandrake/bridgetools/JawaBench.BridgeTools"


def read(name):
    return (BRIDGE / name).read_text(encoding="utf-8-sig")


def tool(name, file):
    """The text of one [Tool] from its attribute to the next [Tool] attribute."""
    code = read(file)
    i = code.find('"%s"' % name)
    j = code.find("[Tool(", i + 1)
    return code[i:j if j > 0 else len(code)] if i >= 0 else ""


def checks():
    arg = read("JawaBenchArgGuard.cs")
    prefix = arg.split("private static void Prefix(", 1)[1].split("private static int TicksSafe", 1)[0]
    body_report = tool("jawa/flowworks_body_report", "JawaBenchFlowWorksNorthstarTools.cs")
    launch_check = tool("jawa/gravship_launch_check", "JawaBenchGravshipTools.cs")
    gravship = read("JawaBenchGravshipTools.cs")
    flight_gate = re.search(r"private static string GravshipLaunchBlockedReason\(\)\s*\{(.*?)\n        \}", gravship, re.S)
    room = tool("jawa/room_get", "JawaBenchStatTools.cs")
    bed = tool("jawa/set_bed_owner_type", "JawaBenchBedTools.cs")
    cache = tool("jawa/world_cache_audit", "JawaBenchCacheTools.cs")
    engine = tool("jawa/flowworks_engine_state", "JawaBenchFlowWorksNorthstarTools.cs")
    logs = tool("jawa/log_autoopen_suppress", "JawaBenchLogAutoOpenSuppress.cs")
    reset = tool("jawa/world_tile_cache_reset", "JawaBenchHostileTools.cs")
    aware = tool("jawa/awareness", "JawaBenchAwarenessTools.cs")
    launch = tool("jawa/gravship_launch", "JawaBenchGravshipTools.cs")
    land = tool("jawa/gravship_land", "JawaBenchGravshipTools.cs")
    lord = tool("jawa/lord_set_job", "JawaBenchLordJobTools.cs")
    audit = tool("jawa/tile_cache_audit", "JawaBenchDiagnosticTools.cs")
    aware_rd = re.search(r'ResultDescription = (".*?")\)\]', aware, re.S)
    return {
        # The stale-target throw must count as an observed call.
        "arg_guard_counts_stale_refusals": prefix.count("Interlocked.Increment(ref Bound);") == 1
            and 0 <= prefix.find("Interlocked.Increment(ref Bound);") < prefix.find("CheckReserved(arguments)"),
        # A zero room cap must refuse before it can report a bedroom as unprobed.
        "room_get_refuses_zero_limit": bool(re.search(r"if \(limit <= 0\) return Fail\(", room))
            and room.index("if (limit <= 0)") < room.index("cell.GetRoom(map)"),
        # An ID named explicitly and by a range is one scanned tile.
        "world_cache_audit_scans_distinct_ids": "foreach (int id in ids.Distinct())" in cache,
        # A pure footprint read has no observation from the index.
        "flowworks_body_report_leaves_unchecked_agreement_null": bool(re.search(
            r"bool\? indexAgrees = classify \? \(bool\?\)ReferenceEquals\(viaIndex, found\) : null;", body_report)),
        # Neither launch path may admit a second launch with a landing pending.
        "gravship_launch_check_uses_launch_flight_gate": bool(flight_gate)
            and all(state in flight_gate.group(1) for state in
                    ("CutsceneInProgress", "IsGravshipTravelling", "LandingAreaConfirmationInProgress"))
            and all("var blocked = GravshipLaunchBlockedReason();" in path
                    and "if (blocked != null) return Fail(blocked);" in path
                    for path in (launch_check, launch)),
        # GotoToil can update duties before throwing.
        "lord_set_job_reports_incomplete_duty_updates": "duty updates may be incomplete" in lord.split(
            "try { lord.GotoToil(starting); }", 1)[1]
            and "dutyAfter = PawnDutyName(p.pawn)" in lord.split("try { lord.GotoToil(starting); }", 1)[1],
        # A preceding override does not justify a cached label superseded by the last override.
        "tile_cache_audit_checks_effective_hilliness": "ExpectedHillinessLabel(t)" in audit
            and "cached == t.hilliness && !stale" in audit
            and "bool stale = cached != expected;" in audit
            and "t.Mutators.LastOrDefault(" in audit
            and 'verdict = stale ? "STALE" : "by design"' in audit,
        # Guessing from the parameter description misses an action the validator rejects.
        "log_suppress_dispatch_accepts_testerror": bool(re.search(
            r'if \(act != "get" && act != "suppress" && act != "restore" && act != "testerror"\)', logs)),
        # arg-guard-first-call-caveat-stale: the guard installs at registration; no reader of the caveat
        "arg_guard_states_no_lazy_first_call_caveat": "firstCallCaveat" not in arg and "LAZY (JAWABENCH_INIT_LINE_IS_LAZY_1)" not in arg,
        # arg-report-unknown-action-omits-own
        "arg_report_refusal_names_own": "Use 'report', 'clear', 'strict', 'lenient' or 'own'." in arg,
        # room-get-zero-rooms-inference-wrong-with-errors
        "room_get_zero_rooms_reading_counts_check_errors": "outdoorsCheckErrors 0 means" in room and "outdoorsSkipped, outdoorsCheckErrors, and rooms" in room,
        # bed-read-mode-not-in-result-description
        "bed_result_names_read_mode": "'set', 'read' or 'census'" in bed,
        # cache-audit-result-description-names-stalecount-not-returned
        "cache_audit_result_names_returned_fields": "staleCount" not in cache and "cachedCount" not in cache,
        # engine-state-reports-setting-not-engine
        "engine_state_reports_the_running_switch": 'GetProperty("DepthEngineActive"' in engine and "depthEngineActive = active" in engine,
        # log-suppress-param-omits-testerror
        "log_suppress_param_names_testerror": "'get' (default), 'suppress', 'restore' or 'testerror'." in logs,
        # tile-cache-verify-skips-one-field
        "tile_cache_reset_reads_back_all_five": "FiTmpSecondaryBiome.GetValue(t) != null) allNull = false" in reset,
        # awareness-result-description-names-counts-not-returned
        "awareness_result_names_no_counts": bool(aware_rd) and not re.search(r"\bcounts\b", aware_rd.group(1)),
        # gravship-launch-negative-outcome-description-false
        "gravship_launch_says_no_negative_outcome": "already set on the engine's launchInfo before this call" not in launch
            and "never has a negative landing outcome" in launch,
        # gravship-land-pause-claim-not-enforced
        "gravship_land_claims_no_pause": "left PAUSED" not in land,
        # lord-set-job-offers-impossible-route
        "lord_set_job_offers_no_impossible_route": "parameterless one's own" not in lord,
        # tile-cache-audit-says-every-disagreement-but-skips-temperatures
        "tile_cache_audit_says_temperatures_not_compared": "does NOT compare the temperature caches" in audit
            and "Temperature caches were not compared." in audit,
    }


def main():
    try:
        got = checks()
    except OSError as exc:
        print(f"COULD NOT LOOK at the companion source: {exc} - UNMEASURED, not a pass or a fail")
        return 1
    for name, ok in got.items():
        print(f"{'PASS' if ok else 'FAIL'} {name}")
    bad = sum(not ok for ok in got.values())
    print(f"review remainder: {len(got) - bad} checks passed of {len(got)}")
    return int(bad > 0)


if __name__ == "__main__":
    sys.exit(main())
