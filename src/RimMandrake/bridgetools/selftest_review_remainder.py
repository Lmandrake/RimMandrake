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
