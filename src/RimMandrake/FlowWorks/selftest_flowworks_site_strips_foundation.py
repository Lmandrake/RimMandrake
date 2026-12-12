"""RIMMANDRAKE_REPAIR_FLOWWORKS_SITE_READBACK_BRIDGE_TERRAIN_ABORTS_RUN: the FlowWorks live site strips a foundation-layer
terrain (a vanilla Bridge) before its Soil readback, instead of aborting the whole run.

Danger guarded: SteveDesktop job J20261210T142358Z-ecd67d (2026-12-10) lost every core_live_rows row: the reused map
held a vanilla Bridge on E5_sink_off's cells (220,6..9). In RimWorld 1.6+ Bridge is `isFoundation`, so it lives in
TerrainGrid.foundationGrid, which TerrainAt reads BEFORE the top grid. The site painted Soil on the top layer only
(`jawa/set_terrain_batch` without `clearOverlays=True`), read 'Bridge' back, and aborted "site readback".

Checks (offline, 0 ticks):
  - the MockBridge models the foundation grid as the companion tool does: a top paint without clearOverlays leaves
    the Bridge reading, a paint with clearOverlays=True strips it (else the run check below proves nothing);
  - the companion tool's source still strips any foundation under clearOverlays (the mock's model of it);
  - a mock live run whose map holds that Bridge reads L4_site_ready PASS and does not abort.

  python3 src/RimMandrake/FlowWorks/selftest_flowworks_site_strips_foundation.py
"""
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
NS = os.path.join(HERE, "northstar")
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
TOOL_CS = os.path.join(REPO, "src", "RimMandrake", "bridgetools", "JawaBench.BridgeTools", "JawaBenchTerrainTools.cs")
if NS not in sys.path:
    sys.path.insert(0, NS)

FAULT = "bridge_on_scene"
CELLS = [(220, 6), (220, 7), (220, 8), (220, 9)]
FAILS = []


def check(cond, msg, det=None):
    print("%s  %s%s" % ("PASS" if cond else "FAIL", msg, "" if cond or det is None else "  %r" % (det,)))
    if not cond:
        FAILS.append(msg)


def main():
    import validation_v2 as V

    # 1. the mock is able to see the defect: the fault places a foundation Bridge the top paint alone does not remove
    check(FAULT in V.MockBridge.FAULTS, "MockBridge knows the fault %s" % FAULT, sorted(V.MockBridge.FAULTS)[:5])
    mb = V.MockBridge([FAULT])
    before = [mb.terrain_of(c) for c in CELLS]
    check(before == ["Bridge"] * 4, "the fault's map reads Bridge on E5_sink_off (220,6..9)", before)
    mb.t_jawa_set_terrain_batch("Soil:220,6,1,4")
    plain = [mb.terrain_of(c) for c in CELLS]
    check(plain == ["Bridge"] * 4, "a top-layer Soil paint WITHOUT clearOverlays still reads Bridge (as live)", plain)
    mb.t_jawa_set_terrain_batch("Soil:220,6,1,4", clearOverlays=True)
    stripped = [mb.terrain_of(c) for c in CELLS]
    check(stripped == ["Soil"] * 4, "a Soil paint WITH clearOverlays=True reads Soil", stripped)

    # 2. the mock's model matches the companion tool: under clearOverlays it removes ANY foundation, not only Substructure
    with open(TOOL_CS, encoding="utf-8") as tool:
        src = tool.read()
    batch = re.search(r"^        public static async Task<object> SetTerrainBatch\(.*?^        \}", src, re.M | re.S)
    m = re.search(r"if \(clearOverlays[^\n]*\n\s*\{(.*?)\n\s*\}", batch.group() if batch else "", re.S)
    body = m.group(1) if m else ""
    check(re.match(r"\s*if\s*\(grid\.FoundationAt\(cell\)\s*!=\s*null\)\s*"
                   r"grid\.RemoveFoundation\(cell,\s*false\);", body),
          "JawaBenchTerrainTools.SetTerrainBatch strips any foundation under clearOverlays", body[:200])

    # 3. the site survives it: L4_site_ready PASS, no abort
    class A(object):
        mock, fresh_map, reset_settings, progress, max_job_ticks = True, False, False, None, 6000
        fault = [FAULT]
    res = V.run_live(A)
    st = {r["id"]: (r["status"], r["detail"][:240]) for r in res["rows"]}
    check(not res["aborted"], "the mock run with a Bridge on the site does not abort", res["aborted"])
    check(st.get("L4_site_ready", ("",))[0] == "PASS", "L4_site_ready reads PASS", st.get("L4_site_ready"))

    print("%s: %d failed" % ("GREEN" if not FAILS else "RED", len(FAILS)))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
