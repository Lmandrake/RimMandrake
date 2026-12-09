"""Diagnostic live probe: 6-cell limited pond (3x2, cap 30) draining into an 8-cell channel at depths D=1..4.
Exit 0 when every depth reads back rows and body stock; 2 if any depth could not be read (UNMEASURED)."""
import argparse
import sys, os, json
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "Utils"))
import rimbridge_client as rb


def _decode(r):
    if isinstance(r, dict) and r.get("content"):
        try:
            return json.loads(r["content"][0]["text"])
        except Exception:
            return {"success": False, "raw": r["content"][0].get("text") if isinstance(r["content"][0], dict) else r}
    return r if isinstance(r, dict) else {"success": False, "raw": r}


def run(call):
    out = {}
    unmeasured = []
    for D, (X, Z) in ((1, (30, 60)), (2, (30, 66)), (3, (30, 72)), (4, (30, 78))):
        site = (X - 12, Z - 1, 20, 4)
        call("jawa/clear_area", rect="%d,%d,%d,%d" % site, dryRun=False)
        call("jawa/set_terrain_batch", ops="Soil:%d,%d,%d,%d" % site)
        call("jawa/set_terrain_batch", ops="WaterShallow:%d,%d,3,2" % (X, Z))       # 6-cell limited pond, cap 30
        call("jawa/flowworks_body_report", x=X, z=Z, classify=True)
        for k in range(8):
            call("jawa/flowworks_excavation_drive", x=X - 1 - k, z=Z, deepenLevels=D, setBodyWaterM=-1)
        call("jawa/flowworks_pulse", count=60, x=0, z=0, w=0, h=0, includeBodies=False)
        r = call("jawa/flowworks_excavation_rect", x=X - 8, z=Z, w=8, h=1, onlyNonZero=False)
        b = (call("jawa/flowworks_body_report", x=X + 2, z=Z + 1, classify=False) or {}).get("body") or {}
        rows = r.get("rows") or []
        fills = [(q.get("d"), (None if q.get("dl") is None else q["dl"] // 10000)) for q in rows]
        stock = b.get("stock")
        out[D] = (fills, None if stock is None else round(stock, 2), b.get("activeCellCount"))
        print(D, out[D])
        if not rows or stock is None:
            unmeasured.append("D%d" % D)
    if unmeasured:
        print("UNMEASURED: missing rows or body stock for %s" % ",".join(unmeasured))
        return 2
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.parse_args(argv)
    h, p, t = rb.resolve_endpoint()
    S = rb.RimBridge(host=h, port=p, token=t, timeout=60.0)
    S.connect()
    try:
        return run(lambda tool, **kw: _decode(S.call(tool, kw) or {}))
    finally:
        try:
            S.close()
        except Exception:
            pass


if __name__ == "__main__":
    sys.exit(main())
