"""Load 1 on Steve1 (RimWorld 1.7): Gimme Some Slack walk save; probes 1 (cords), 2 (signs), 3 (Cherry Picker)."""
import sys, json, time
sys.path.insert(0, sys.argv[1])
from rimbridge_client import RimBridge, resolve_endpoint
SAVE = "GSS_030_WALK_17PROBE_NODBH"
OUT = r"D:\ClaudeWork\scratch\rm17probes\load1"
ST = {1: (141, 41, 18, 9), 15: (11, 143, 42, 28), 39: (63, 37, 26, 37)}
SET = "RimMandrake.GimmeSomeSlack.GimmeSomeSlackSettings"
host, port, token = resolve_endpoint()
log = []
def rec(k, v):
    s = json.dumps(v, default=str)
    print(k, s[:700]); log.append({"k": k, "v": v})
with RimBridge(host, port, token) as rb:
    c = lambda t, **a: rb.call(t, a)
    step = sys.argv[2]
    if step == "load":
        rec("load", c("rimworld/load_game", saveName=SAVE, ignoreModCompatibility=True))
        for i in range(120):
            st = c("rimbridge/get_bridge_status")["state"]
            if st.get("playable") and st.get("hasCurrentGame") and not st.get("longEventPending"):
                break
            time.sleep(2)
        rec("state", st)
    elif step == "shots":
        rec("camera0", c("rimworld/get_camera_state"))
        rec("lod0", c("jawa/mod_settings_field", typeName=SET, action="get", field="lod"))
        rec("style", c("jawa/mod_settings_field", typeName=SET, action="get", field="style"))
        for lod in ("true", "false"):
            rec("setlod_" + lod, c("jawa/mod_settings_field", typeName=SET, action="set", field="lod", value=lod))
            for zoomname, root in (("walk", 0), ("close", 9.0)):
                for n, (x, z, w, h) in ST.items():
                    r = c("rimworld/screenshot_cell_rect", x=x, z=z, width=w, height=h, paddingCells=1, rootSize=root,
                          fileName="s%02d_lod%s_%s" % (n, lod, zoomname), suppressMessage=True, includeTargets=False,
                          outputDirectory=OUT)
                    rec("shot_s%02d_lod%s_%s" % (n, lod, zoomname), {k: r.get(k) for k in ("success", "path", "filePath", "rootSize", "camera", "error")})
        rec("lod_end", c("jawa/mod_settings_field", typeName=SET, action="get", field="lod"))
json.dump(log, open(OUT + r"\log_%s.json" % sys.argv[2], "w"), indent=1, default=str)
