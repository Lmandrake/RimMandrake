#!/usr/bin/env python3
"""exp_rate.py <root> <out.json> [--film off]: the moat as staged plus narrow dug bodies filled to an exact notch; reads each
body's litres and the mod's climb depth through the first pulse and then for 15,000 ticks. Sitting probe; no row."""
import json, os, sys
ROOT = sys.argv[1]
for p in ("src/RimMandrake/FlowWorks/northstar", "src/RimMandrake/Utils", "src/RimMandrake/Utils/modcheck"):
    sys.path.insert(0, os.path.join(ROOT, *p.split("/")))
import concept_scenes as C
import validation_core as V
import test_site_saves as T
out = sys.argv[2]
B = V.Bridge()
res = {"calls": [], "snaps": []}
def rect(x, z, w, h):
    return [(x + i, z + j) for i in range(w) for j in range(h)]
BODIES = {  # name: (cells, notches, metres)
    "pit1x1_1.5": (rect(100, 100, 1, 1), 3, 1.5),
    "pit1x1_2.0": (rect(104, 100, 1, 1), 4, 2.0),
    "canal1x6_2.0": (rect(100, 106, 6, 1), 4, 2.0),
    "pond3x3_2.0": (rect(100, 112, 3, 3), 4, 2.0),
    "canal2x6_2.0": (rect(110, 106, 6, 2), 4, 2.0),
    "pond3x3_1.5": (rect(110, 112, 3, 3), 3, 1.5),
    "pit1x1_3of4": (rect(108, 100, 1, 1), 8, 3.0),
}
def tick():
    r = B.call("jawa/vitals", action="status")
    return (r.get("state") or {}).get("tick", r.get("ticksGame"))
try:
    T.load_site(B.call, "calm")
    S = C._Stage(B, res, "exp_rate")
    if "--film" in sys.argv:
        S.setting("canalFilmEnabled", sys.argv[sys.argv.index("--film") + 1] == "on", C.SHEET_SET)
    G = C._moat_stage(S, raised=True, raiders=False)
    BODIES["moat_ring"] = (G["ring"], C.MOAT_DEEP, C.MOAT_WATER_M)
    for name, (cells, n, m) in BODIES.items():
        if name == "moat_ring":
            continue
        S.dig(cells, n)
        S.fill(cells, m, C.WATER)
    res["staged"] = {name: [(q.get("d"), q.get("dl"), q.get("terrain")) for q in S.cells(cells)][:3] for name, (cells, n, m) in BODIES.items()}
    print("staged", json.dumps(res["staged"])[:900])
    def snap():
        row = {"t": tick()}
        for name, (cells, n, m) in BODIES.items():
            dl = [v for v in S.dl(cells) if v is not None]
            c0 = cells[0]
            pk = S.sc(C.NSP, "ProofClimb", "%d,%d;2" % c0)
            depth = next((x.split("=")[1] for x in pk.split() if x.startswith("depth=")), None)
            row[name] = {"min": min(dl) if dl else None, "max": max(dl) if dl else None, "sum": sum(dl), "depth": depth}
        res["snaps"].append(row)
        print(json.dumps(row)[:700])
    snap()
    S.ticks(226); snap()
    for _ in range(9):
        S.ticks(10); snap()
    while tick() < 3000:
        S.ticks(250); snap()
    while tick() < 15000:
        S.ticks_fed(1250, chunk=1250); snap()
    S.restore_settings()
finally:
    try:
        T.load_site(B.call, "calm")
    except Exception as e:  # noqa: BLE001
        res["reload_error"] = repr(e)
    with open(out, "w", encoding="utf-8") as fh:
        json.dump(res, fh, default=str, indent=1)
