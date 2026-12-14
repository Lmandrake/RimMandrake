"""SWALE_CANAL_ART_REFERENCE_1: regenerate the debug map as RM_FloodedCanyon, cut a real FlowWorks
channel (RM_MapComponent_Excavation Deepen/TrySetBodyWaterM via jawa/flowworks_excavation_drive) in
three isolated segments - dry, half-filled, full - and screenshot it at review zoom.
Windows python.exe, repo root: python.exe src/RimMandrake/bridgetools/shoot_swale_canal.py"""
import json
import os
import sys
import time

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "Utils"))
import rimbridge_client as rb  # noqa: E402
from await_lifecycle import await_lifecycle  # noqa: E402

h, p, t = rb.resolve_endpoint()
S = rb.RimBridge(host=h, port=p, token=t, timeout=300.0)
S.connect()


def call(n, **a):
    r = S.call(n, a) or {}
    if isinstance(r, dict) and r.get("content"):
        try:
            r = json.loads(r["content"][0]["text"])
        except Exception:
            pass
    if isinstance(r, dict):
        r.pop("operation", None)
    return r


before_info = call("jawa/map_info")
tile = before_info.get("tile")
old_map_id = before_info.get("mapId")
if tile is None:
    print("UNMEASURED: jawa/map_info returned no tile: %s" % json.dumps(before_info)[:200])
    sys.exit(2)
call("jawa/world_tile_set", tiles=str(tile), biome="RM_FloodedCanyon", hilliness="Flat")
call("jawa/world_commit")
call("rimworld/execute_debug_action", path=r"Actions\Regenerate Current Map")
time.sleep(5)
lc = await_lifecycle(call, "map_ready", 300, settle=True, new_map_of=old_map_id)
if not lc.ok:
    print("UNMEASURED: the map was not ready after Regenerate Current Map: %s" % lc.reason)
    sys.exit(2)
after_biome = call("jawa/map_info").get("mapBiome")
if after_biome != "RM_FloodedCanyon":
    print("UNMEASURED: expected RM_FloodedCanyon after regen, got %r" % (after_biome,))
    sys.exit(2)

X0, Z0 = 110, 120
# dryRun=False: the companion's clear_area only reports what it would destroy unless told otherwise. The map is a
# scratch map regenerated above, so destroying what stands on the site loses nothing.
cl = call("jawa/clear_area", rect="%d,%d,%d,%d" % (X0 - 3, Z0 - 6, 36, 14), dryRun=False)
if cl.get("success") is not True or cl.get("dryRun") is not False:
    print("UNMEASURED: the site was not cleared, so the shots would show what stands on it: %s" % (str(cl)[:200],))
    sys.exit(2)
# Three 9x3 segments along a gentle S-curve, separated by 1-cell undug berms at i=9 and i=19 so
# per-body TrySetBodyWaterM (and flow ticks) keep dry (0.0m), half (0.5m), and full (1.0m) isolated.
SEGMENTS = (
    ("dry", range(0, 9), Z0, 0.0),
    ("half", range(10, 19), Z0 + 1, 0.5),
    ("full", range(20, 29), Z0 + 2, 1.0),
)
res = {"dry": 0, "half": 0, "full": 0}
want = {}
failed_cells = 0
for seg, cols, zc, water_m in SEGMENTS:
    seg_cells = [(X0 + i, zc + w) for i in cols for w in (-1, 0, 1)]
    want[seg] = len(seg_cells)
    for idx, (x, z) in enumerate(seg_cells):
        set_w = water_m if idx == len(seg_cells) - 1 else -1.0
        r = call("jawa/flowworks_excavation_drive", x=x, z=z, deepenLevels=2, setBodyWaterM=set_w)
        if r.get("success"):
            res[seg] += 1
        else:
            failed_cells += 1
print("dug:", res, "sample report:", json.dumps(call("jawa/canal_cell_report", x=X0 + 25, z=Z0 + 2))[:300])
if failed_cells or any(res[s] != want[s] for s in want):
    print("FAIL: excavation incomplete (dug=%s want=%s failed=%d)" % (res, want, failed_cells))
    sys.exit(1)
call("rimworld/step_game_ticks", ticks=60, timeoutMs=60000)
shots = []
for name, (x, w) in {"swale_all": (X0 - 2, 34), "swale_dry": (X0, 10), "swale_half": (X0 + 10, 10), "swale_full": (X0 + 20, 10)}.items():
    s = call("rimworld/screenshot_cell_rect", x=x, z=Z0 - 3, width=w, height=8, paddingCells=2, fileName=name)
    path = s.get("path") or s.get("filePath") or s.get("savedPath")
    if s.get("success") is False or s.get("isError") is True or not path:
        sys.exit("FAIL: %s screenshot was not saved: %s" % (name, str(s)[:200]))
    shots.append((name, path))
for s in shots:
    print(s)
