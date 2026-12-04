"""Load 2 on Steve1 (1.7.5028): probes 5 (Pyrelands), 6 (ExplosiveKnockback), 7 (WreckedMachines) on one quicktest map."""
import sys, json, time
sys.path.insert(0, sys.argv[1])
from rimbridge_client import RimBridge, resolve_endpoint
host, port, token = resolve_endpoint()
OUT = r"D:\ClaudeWork\scratch\rm17probes\load2"
out = []
def rec(k, v):
    s = json.dumps(v, default=str); print(k, s[:600].encode("ascii", "replace").decode()); out.append({"k": k, "v": v})
def shot(rb, name, x, z, w, h, root):
    for i in range(2):
        r = rb.call("rimworld/screenshot_cell_rect", {"x": x, "z": z, "width": w, "height": h, "paddingCells": 0, "rootSize": root,
            "fileName": name, "suppressMessage": True, "includeTargets": False, "outputDirectory": OUT})
        time.sleep(1.5)
    return r.get("path")
with RimBridge(host, port, token) as rb:
    c = lambda t, **a: rb.call(t, a)
    step = sys.argv[2]
    if step == "state":
        rec("cam", c("rimworld/get_camera_state"))
    elif step == "start":
        rec("start", c("rimworld/start_debug_game_ready", readiness="visual", timeoutMs=600000, pauseIfNeeded=True))
    elif step == "probes":
        # base: a cleared 30x12 patch of soil at (100,100)
        rec("ground", c("jawa/set_terrain", x=100, z=100, width=30, height=12, terrainDef="Soil"))
        # probe 5: Pyrelands plants and the sand-label sites
        for i, d in enumerate(["RM_FE_Plant_EmberGrass", "RM_FE_Plant_ScorchFruit", "RM_FE_DeadGrass"]):
            rec("plant_" + d, c("rimworld/spawn_thing", defName=d, x=101 + 2 * i, z=101))
        rec("label_sites", c("jawa/mod_settings_field", typeName="RimMandrake.Pyrelands.PyrelandsAsh", action="get", field="LabelSitesPatched"))
        # probe 7: one wreck of each of two kinds
        for i, d in enumerate(["RM_WM_Autofarmer_Wrecked", "RM_WM_AutomatedSmelter_Wrecked"]):
            rec("wreck_" + d, c("rimworld/spawn_thing", defName=d, x=110 + 5 * i, z=102))
        # probe 6: a pawn beside a bomb blast
        p = c("jawa/spawn_pawn", kindDef="Colonist", x=124, z=104, faction="player")
        rec("ek_pawn", p)
        pid = p["pawns"][0]["id"]
        rec("ek_before", c("jawa/drawn_positions", pawnIds=pid))
        rec("ek_blast", c("jawa/map_explosion", center="122,104", damType="Bomb", radius=2.9))
        rec("step", c("rimworld/step_game_ticks", ticks=180))
        rec("ek_after", c("jawa/drawn_positions", pawnIds=pid))
        rec("ek_pawn_after", c("jawa/pawn_get", pawnIds=pid) if False else None)
        rec("shot_all", shot(rb, "load2_all", 99, 99, 32, 14, 9))
        json.dump({"pid": pid}, open(OUT + r"\ek_pid.json", "w"))
    json.dump(out, open(OUT + r"\%s.json" % step, "w"), indent=1, default=str)
