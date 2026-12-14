"""stations_030.py -- the stations of Gimme Some Slack 0.3.0's walk (7 new bars, 2 changed), staged on the walk map that is
up, read once and captured (RIMMANDRAKE_STAGE_SLACK_ZERO_THREE_WALK_NOW_SITTING_TRIAL). python.exe, the game's bridge held,
a list with Gimme Some Slack AND FlowWorks (the pump station needs FlowWorks: design/concepts/GimmeSomeSlack/version/small_list.json, tier joint__gimmesomeslack_walk__flowworks_list).

    python.exe src\\RimMandrake\\GimmeSomeSlack\\review\\stations_030.py <out dir> [--no-stage | --stage-only]

Everything sits on the free west ground of the walk map (x 8-95, z 37-116), clear of stand_020.py's site (x 17-62, z 57-92):
  39-42 a launch-ready gravship (20x20 pad at GX, GZ) with three overhead wires: ship pole -> ground pole (the one that will
        snap: the launch dialog names it), ship pole -> second ship pole (aboard: not named), a cut wire from a third ship pole
        to a second ground pole (not named). A battery and a lamp aboard on conduit (the flight keeps them one net).
  43    three masts in a row, the middle one destroyed: the west mast (live, a battery) drops its wire towards a steel wall that
        forces a turn; the east mast (dead) drops its wire on open ground, where it must curve down with no sharp bend
  44-45 the live fallen wire of 43, for the 'Live wires can shock' switch and its reach (Mod Settings, Overhead lines tab)
  46    a battery, a plain vanilla conduit run and a standing lamp: lit; with every switch of the mod off it stays lit, in vanilla art
  47    a FlowWorks pump built over a conduit run (the run goes on under it) and a second pump fed by a lead from beside, and a
        vanilla Heater on the same run (declares nothing: today's look)
Prints one row per read: PASS / FAIL / COULD NOT LOOK. Exit 0 all PASS, 1 any FAIL, 2 could not stage or read."""
import json
import os
import re
import shutil
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
GSS = os.path.dirname(HERE)
REPO = os.path.abspath(os.path.join(GSS, "..", "..", ".."))
sys.path[:0] = [GSS, os.path.join(GSS, "northstar"), os.path.join(os.path.dirname(GSS), "Utils"),
                os.path.join(os.path.dirname(GSS), "bridgetools")]
import validation as V  # noqa: E402
import validation_aerial as VA  # noqa: E402
from modcheck import reviewmap as RM  # noqa: E402
from gravship_scene import read_verdict, wire_warning  # noqa: E402
from gravship_fuel import is_fill_label  # noqa: E402

GX, GZ = 66, 46                                  # the gravship pad (20x20); its thruster's exhaust hangs off the south edge
G_RECT = (63, 37, 26, 37)                        # stations 39-42: pad, exhaust and the two ground poles
SHIP_POLE, SHIP_PARTNER, SHIP_CUT = (GX + 1, GZ + 14), (GX + 5, GZ + 17), (GX + 18, GZ + 14)
GROUND, GROUND_CUT = (GX + 1, GZ + 24), (GX + 18, GZ + 24)
AX, AZ = 58, 95                                  # station 43: masts at AX+2, AX+14, AX+26 on row AZ+5
M1, M2, M3 = (AX + 2, AZ + 5), (AX + 14, AZ + 5), (AX + 26, AZ + 5)
WALL = [(AX + 6, z) for z in range(AZ + 2, AZ + 9)]
F_RECT = (AX - 1, AZ - 3, 33, 18)              # the laid wires reach 3 cells south and 2 north of the masts' row band
LIVE_RECT = (AX - 1, AZ - 3, 16, 18)                 # stations 44-45: the live fallen wire and its wall
SX, SZ = 10, 97                                  # station 46
S_RECT = (SX - 2, SZ - 2, 16, 7)
PX, PZ = 30, 94                                  # station 47 (cord_entry_pump_live's geometry at origin PX, PZ)
P_RECT = (PX - 2, PZ - 1, 22, 9)
SITES = [(GX - 2, GZ - 9, 24, 36), (AX - 2, AZ - 1, 34, 13), S_RECT, P_RECT]
RECTS = {"39_launch_names_wires_that_snap": G_RECT, "43_fallen_wire_curves_onto_ground": F_RECT,
         "44_live_fallen_wire_shock": LIVE_RECT, "46_every_switch_off_vanilla_power": S_RECT, "47_cord_enters_pump_at_corner": P_RECT}
TAG = re.compile(r"<[^>]+>")
rows = []


def row(name, verdict, detail):
    rows.append((name, verdict, detail))
    print("%-14s %s  %s" % (verdict, name, json.dumps(detail, default=str)[:700]), flush=True)


def clear(B, r):
    s = "%d,%d,%d,%d" % r
    B.call("jawa/destroy_batch", rects=s, categories="Plant,Item,Filth,Building")
    B.call("jawa/set_terrain_batch", ops="Soil:" + s, clearOverlays=True)
    B.call("jawa/set_fog", action="unfog", rect=s)
    B.call("jawa/set_roof_batch", ops="None:" + s)


def charge(B, rect):
    for t in B.call("jawa/list_things", defName="Battery", rect="%d,%d,%d,%d" % rect, limit=40).get("things") or []:
        B.call("jawa/battery_set", thing=t.get("id") or t.get("thingId"), mode="setPct", value=1.0)


def anchors(B):
    return {(a["x"], a["z"]): a for a in B.ap("census").get("anchors") or []}


def linked(a, b):
    return any(q.get("other") == b["id"] and q.get("state") == "Up" for q in a.get("links") or [])


def SHIP_IDS(*ids):
    return set(ids)


def ship_links(B):
    """-> the ship's spans as sorted (cell, cell, state) rows, each once."""
    pos = anchors(B)
    by = {a["id"]: c for c, a in pos.items()}
    cells = {SHIP_POLE, SHIP_PARTNER, SHIP_CUT, GROUND, GROUND_CUT}
    out = set()
    for c in cells:
        for q in (pos.get(c) or {}).get("links") or []:
            o = by.get(q.get("other"))
            out.add((min(c, o), max(c, o), q.get("state")) if o else (c, None, q.get("state")))
    return sorted(out, key=str)


SHIP_WANT = sorted({(min(SHIP_POLE, GROUND), max(SHIP_POLE, GROUND), "Up"), (min(SHIP_POLE, SHIP_PARTNER), max(SHIP_POLE, SHIP_PARTNER), "Up"),
                    (min(SHIP_CUT, GROUND_CUT), max(SHIP_CUT, GROUND_CUT), "Cut")}, key=str)


def stage_ship(B):
    """prove_gravship.py's ship (its recipe knows each engine gate), at GX, GZ on the walk map; vanilla Odyssey fuel."""
    B.call("jawa/set_substructure_batch", action="set", rect="%d,%d,20,20" % (GX, GZ), doLeavings=False)
    for op in ("GravEngine:%d,%d" % (GX + 10, GZ + 10), "PilotConsole:%d,%d" % (GX + 5, GZ + 10),
               "ChemfuelTank:%d,%d" % (GX + 14, GZ + 10), "SmallThruster:%d,%d,0" % (GX + 10, GZ + 1)):
        r = B.call("jawa/build_batch", ops=op, faction="PlayerColony")
        if not r.get("success") or r.get("failed"):
            row("ship_built " + op.split(":")[0], "COULD NOT LOOK", r)
    B.call("jawa/map_commit", full=True)
    occ = [z for z in range(GZ - 2, GZ + 4) if any(t.get("defName") == "SmallThruster" for t in
                                                  (B.call("rimworld/get_cell_info", x=GX + 10, z=z).get("cell") or {}).get("things", []))]
    if occ:
        zone = "%d,%d,1,5" % (GX + 10, min(occ) - 5)
        B.call("jawa/set_substructure_batch", action="remove", rect=zone, doLeavings=False)
        B.call("jawa/destroy_batch", rects=zone, categories="All")
        B.call("jawa/map_commit", full=True)
    tank = [t for t in B.call("jawa/list_things", defName="ChemfuelTank", limit=5).get("things") or []]
    B.call("rimworld/set_god_mode", enabled=True)
    filled = False
    if tank:
        B.call("rimworld/click_cell", x=tank[0].get("x"), z=tank[0].get("z"))
        for g in B.call("rimworld/list_selected_gizmos").get("gizmos") or []:
            if is_fill_label(g.get("label")):
                filled = bool(B.call("rimworld/execute_gizmo", gizmoId=g.get("gizmoId") or g.get("id")).get("success"))
                break
    B.call("rimworld/clear_selection")
    # aboard: a battery and a lamp on one conduit run (the flight keeps them one net); the three ship poles and two ground poles
    B.call("jawa/build_batch", ops="Battery:%d,%d,0" % (GX + 2, GZ + 6), faction="player", wipeExisting=False)
    B.call("jawa/build_batch", ops=V.ops("PowerConduit", [(GX + 2, GZ + z) for z in range(7, 14)]), faction="player", wipeExisting=False)
    B.call("jawa/build_batch", ops="StandingLamp:%d,%d" % (GX + 3, GZ + 12), faction="player", wipeExisting=False)
    for c in (SHIP_POLE, SHIP_PARTNER, SHIP_CUT, GROUND, GROUND_CUT):
        B.ap("place:RM_AerialMast:Industrial:%d,%d:god" % c)
    B.ticks(3)
    pos = anchors(B)
    ida, idc, idp, ig1, ig2 = [(pos.get(c) or {}).get("id") for c in (SHIP_POLE, SHIP_PARTNER, SHIP_CUT, GROUND, GROUND_CUT)]
    if None in (ida, idc, idp, ig1, ig2):
        row("ship_poles_built", "COULD NOT LOOK", {"at": sorted(pos)})
        return
    want = {frozenset((ida, ig1)), frozenset((ida, idc)), frozenset((idp, ig2))}
    for a, b in ((ida, ig1), (ida, idc), (idp, ig2)):
        B.ap("link:%d,%d" % (a, b))
    B.ticks(2)
    for a in anchors(B).values():               # a span the station does not name would make the dialog lie (station 40)
        for q in a.get("links") or []:
            if a["id"] in SHIP_IDS(ida, idc, idp, ig1, ig2) and frozenset((a["id"], q.get("other"))) not in want:
                B.ap("unlink:%d,%d" % (a["id"], q.get("other")))
    B.ap("cut:%d,%d" % (idp, ig2))
    B.call("rimworld/set_god_mode", enabled=False)
    charge(B, (GX, GZ, 20, 20))
    B.ticks(600)                                 # the tank registers with the thruster; CompTickRare refreshes it
    row("ship_fuelled", "PASS" if filled else "FAIL", {"tank": len(tank)})


def stage_fallen(B):
    B.call("jawa/build_batch", ops=V.ops("Wall", WALL), stuff="Steel", faction="player", wipeExisting=False)
    B.call("jawa/build_batch", ops="Battery:%d,%d,0" % (AX + 1, AZ + 5), faction="player", wipeExisting=False)
    B.call("jawa/build_batch", ops=V.ops("RM_AerialMast", [M1, M2, M3]), faction="player", wipeExisting=False)
    B.call("jawa/map_commit")
    charge(B, (AX, AZ + 4, 3, 3))
    B.ticks(4)
    ab = anchors(B)
    if not all(m in ab for m in (M1, M2, M3)):
        row("fallen_staged", "COULD NOT LOOK", {"anchors": len(ab)})
        return
    for a, b in ((M1, M2), (M2, M3)):
        if not linked(ab[a], ab[b]):
            B.ap("link:%d,%d" % (ab[a]["id"], ab[b]["id"]))
    B.ticks(3)
    B.ap("kill:%d" % ab[M2]["id"])
    B.ticks(4)
    B.ap("poll")
    B.ticks(8)


def stage_vanilla(B):
    x, z = SX, SZ
    B.call("jawa/build_batch", ops="Battery:%d,%d,0" % (x, z), faction="player", wipeExisting=False)
    B.call("jawa/build_batch", ops=V.ops("PowerConduit", [(i, z) for i in range(x + 1, x + 10)]), faction="player", wipeExisting=False)
    B.call("jawa/build_batch", ops="StandingLamp:%d,%d,0" % (x + 9, z + 1), faction="player", wipeExisting=False)
    B.ticks(3)
    charge(B, S_RECT)


def stage_pump(B):
    x0, z0 = PX, PZ
    run = [(x, z0 + 2) for x in range(x0 + 1, x0 + 13)]
    B.call("jawa/build_batch", ops="Battery:%d,%d,0" % (x0, z0 + 2), faction="player", wipeExisting=False)
    B.call("jawa/build_batch", ops=V.ops("PowerConduit", run + [(x0 + 9, z0 + 3)]), faction="player", wipeExisting=False)
    for d, c in (("RM_LiquidPump", (x0 + 5, z0 + 2)), ("RM_LiquidPump", (x0 + 9, z0 + 4)), ("Heater", (x0 + 13, z0 + 2))):
        r = B.call("jawa/build_batch", ops="%s:%d,%d" % (d, c[0], c[1]), faction="player", wipeExisting=False)
        if not r.get("success") or r.get("failed"):
            row("pump_built " + d, "COULD NOT LOOK", r)
    B.call("jawa/map_commit")
    charge(B, P_RECT)


def stage(B):
    B.call("rimworld/set_god_mode", enabled=True)
    for r in SITES:
        clear(B, r)
    B.ap("defaults")
    B.ap("set:autoLink=False")                   # a mast placed next to another links itself: the stations name each span
    stage_vanilla(B)
    stage_pump(B)
    stage_fallen(B)
    stage_ship(B)
    B.call("rimworld/set_god_mode", enabled=False)
    B.ap("set:autoLink=True")                    # the default again (the walk's own station 28 shows auto-link)
    B.ticks(200)                                 # vanilla lights a new lamp only after PowerNetTick (lesson 20261124T173325Z)


def launch_text(B):
    """Open the launch confirmation exactly as the Launch button does (GravshipUtility.PreLaunchConfirmation), read its text,
    capture it, cancel it. No flight."""
    eng = [t for t in B.call("jawa/list_things", defName="GravEngine", limit=5).get("things") or []]
    if not eng:
        return None, "no grav engine"
    close = lambda: B.call("jawa/window_list_close", action="close", typeName="Dialog_MessageBox", closeAll=True, doCloseSound=False)  # noqa: E731
    close()
    r = B.call("jawa/static_call", type="RimWorld.GravshipUtility", method="PreLaunchConfirmation",
               args="%s|noop" % (eng[0].get("id") or eng[0].get("thingId")))
    try:
        rows_ = (B.call("jawa/window_list_close", action="list") or {}).get("windows") or []
        boxes = [w for w in rows_ if str(w.get("type", "")).endswith("Dialog_MessageBox")]
        text = TAG.sub("", boxes[-1].get("text") or "") if boxes else None
        shot = B.call("rimworld/take_screenshot", fileName="gss030_launch_dialog_%d" % (time.time_ns() // 1000000), suppressMessage=True)
    finally:
        close()
    return text, {"call": str(r)[:200], "shot": shot.get("path") or shot.get("filePath")}


def read(B, out):
    # 39: the dialog names the ground pole (its cell), not the aboard partner nor the cut pole's partner
    text, how = launch_text(B)
    if text is None:
        row("39_launch_names_ground_pole", "COULD NOT LOOK", how)
    else:
        named = not read_verdict(wire_warning(text), [GROUND], {SHIP_POLE, SHIP_PARTNER, SHIP_CUT, GROUND_CUT})
        row("39_launch_names_ground_pole", "PASS" if named else "FAIL", {"text": text[-500:]})
        src = how.get("shot")
        if src and os.path.exists(src):
            shutil.copy(src, os.path.join(out, "39_launch_dialog.png"))
    got = ship_links(B)
    row("39_42_ship_spans_as_staged", "PASS" if got == SHIP_WANT else "FAIL", {"got": got, "want": SHIP_WANT})
    st = B.call("jawa/gravship_status")
    row("ship_ready", "PASS" if st.get("engineCount") == 1 and not st.get("travelling") else "FAIL",
        {k: st.get(k) for k in ("engineCount", "travelling")})
    ins = B.call("jawa/inspect_string", defName="SmallThruster")
    lines = [ln for th in (ins.get("things") or ins.get("results") or []) for ln in (th.get("inspect") or [])]
    bad = [ln for ln in lines if any(k in ln for k in ("Not functional", "Not connected", "Blocked", "must be outside"))]
    row("ship_thruster_active", "PASS" if lines and not bad else "FAIL", {"failing": bad, "lines": lines[:6]})
    # 43-45
    fp = B.ap("fallenpts")
    wires = fp.get("wires") or []
    w1 = [w for w in wires if tuple(w.get("at") or ()) == M1]
    w3 = [w for w in wires if tuple(w.get("at") or ()) == M3]
    worst = 0.0
    for w in w3:
        for arc, deg, at in VA.kink_turns(w["pts"]):
            worst = max(worst, deg)
    row("43_fallen_open_ground_no_kink", "COULD NOT LOOK" if not w3 else "PASS" if worst < VA.KINK_DEG else "FAIL",
        {"wiresAtM1": len(w1), "wiresAtM3": len(w3), "worstTurnDeg": round(worst, 1), "limitDeg": VA.KINK_DEG})
    ab = anchors(B)
    live = (ab.get(M1) or {})
    row("44_live_wire_down", "PASS" if w1 else "COULD NOT LOOK", {"m1": {k: live.get(k) for k in ("fallen", "live", "netLive")}})
    # 46: the lamp lit over plain conduit
    from validation_aerial import observed_power
    on = observed_power(B.ap("net:%d,%d" % (SX + 9, SZ + 1)), "StandingLamp")
    row("46_lamp_lit_on_conduit", "PASS" if on else "FAIL" if on is False else "COULD NOT LOOK", {"on": on})
    # 47: pumps stand, cords drawn
    c = B.probe("rect:%d,%d,%d,%d" % P_RECT)
    row("47_pump_cords_drawn", "PASS" if isinstance(c, dict) and c.get("cordEdges") else "COULD NOT LOOK",
        {"cordEdges": (c or {}).get("cordEdges") if isinstance(c, dict) else str(c)[:200]})


def settings_shots(B, out):
    """The Mod Settings window, Overhead lines tab, scrolled to 'Live wires can shock' and to 'Warn before wires snap at
    launch': one capture each. Best effort: a capture that cannot be made is a COULD NOT LOOK row, never a stop."""
    try:
        opened = B.call("rimworld/open_mod_settings", modId="RimMandrake.GimmeSomeSlack.GimmeSomeSlackMod", replaceExisting=True)
        target = "window:%s:%s" % (opened["dialog"]["windowId"], opened["dialog"]["windowType"])
    except Exception as e:  # noqa: BLE001
        row("settings_window", "COULD NOT LOOK", {"open": str(e)[:300]})
        return

    def elements():
        lay = B.call("rimworld/get_ui_layout", surfaceId=target, timeoutMs=15000)
        return [e for s in lay.get("surfaces") or [] for e in s.get("elements") or []]
    try:
        els0 = elements()
        lab = next((e for e in els0 if (e.get("label") or "").strip() == "Overhead lines"), None)
        tab = None
        if lab:                                  # the tab's label is not actionable: click the button under it
            r0 = lab.get("screenRect") or {}
            cx, cy = r0.get("x", 0) + r0.get("width", 0) / 2, r0.get("y", 0) + r0.get("height", 0) / 2
            tab = next((e for e in els0 if e.get("kind") == "button" and e.get("actionable", True) and
                        (e.get("screenRect") or {}).get("x", 1e9) <= cx <= (e.get("screenRect") or {}).get("x", 0) + (e.get("screenRect") or {}).get("width", 0) and
                        (e.get("screenRect") or {}).get("y", 1e9) <= cy <= (e.get("screenRect") or {}).get("y", 0) + (e.get("screenRect") or {}).get("height", 0)), None)
        if tab:
            B.call("rimworld/click_ui_target", targetId=tab["targetId"])
            time.sleep(0.5)
        want = {"Live wires can shock": "44_45_settings_live_wires_can_shock", "Warn before wires snap at launch": "41_settings_warn_before_wires_snap"}
        got = {}
        for _ in range(14):
            els = elements()
            for lab, name in want.items():
                if name not in got and any((e.get("label") or "").strip() == lab for e in els):
                    time.sleep(0.4)
                    s = B.call("rimworld/take_screenshot", fileName="gss030_%s_%d" % (name, time.time_ns() // 1000000), clipTargetId=target,
                               clipPadding=0, suppressMessage=True)
                    p = s.get("path") or s.get("filePath")
                    if p and os.path.exists(p):
                        shutil.copy(p, os.path.join(out, name + ".png"))
                        got[name] = p
            if len(got) == len(want):
                break
            sc = [e for e in els if e.get("kind") == "scroll_view"]
            if not sc or (sc[0].get("scroll") or {}).get("atBottom"):
                break
            B.call("rimworld/scroll_ui_target", targetId=sc[0]["targetId"], deltaY=300, timeoutMs=15000)
            time.sleep(0.3)
        row("settings_captures", "PASS" if len(got) == len(want) else "COULD NOT LOOK", {"got": sorted(got), "tab": bool(tab)})
    finally:
        B.call("jawa/window_list_close", action="close", typeName="Dialog_ModSettings", closeAll=True, doCloseSound=False)
    for f in ("shockOn", "shockReach", "warnSnapAtLaunch", "keepWiresOnGravship"):
        v = B.call("jawa/mod_settings_field", typeName="RimMandrake.GimmeSomeSlack.Aerial.AerialSettings", action="get", field=f).get("value")
        row("setting " + f, "PASS" if str(v) in ("True", "true", "All") else "FAIL", {"value": v})


def signs(B):
    gx, gz = GX - 2, GZ + 27
    ops = [RM.sign_book(gx, gz, "39", "Launch names the wire that will snap",
                        look="The ship pole on the pad's west side is wired to a pole on the ground north of the pad. Launch: the confirmation names that ground pole and its cell. It does not name the aboard-to-aboard wire, nor the cut wire on the east side.",
                        do="Select the pilot console, Launch, pick a nearby tile: read the dialog, then Cancel."),
           RM.sign_book(gx + 2, gz, "40", "Unlinked wire is forgotten",
                        do="After 39: Cancel, select the ground pole, unlink the wire to the ship pole, Launch again: the dialog names no pole."),
           RM.sign_book(gx + 4, gz, "41", "Warning switch off",
                        do="Options, Mod Settings, Gimme Some Slack, Overhead lines: untick 'Warn before wires snap at launch'. Launch: the dialog names no pole; the wire still snaps if you fly."),
           RM.sign_book(gx + 6, gz, "42", "Wires aboard fly with the ship",
                        do="Last (the flight leaves this map): Launch for real to a nearby tile, land. The aboard span is still up and the aboard lamp still lit; the ground wire snapped."),
           RM.sign_book(AX - 1, AZ + 11, "43", "Fallen wire curves onto the ground",
                        look="The middle mast is gone. East: the dead wire curves down onto open ground like a loose cable, no sharp bend. West: the live wire turns only where the steel wall forces it."),
           RM.sign_book(AX + 1, AZ + 11, "44", "Live wires can shock (switch)",
                        do="Mod Settings, Overhead lines: untick 'Live wires can shock', draft a colonist onto the west live wire: no shock. Tick it again: the shock comes back."),
           RM.sign_book(AX + 3, AZ + 11, "45", "Shock reach under the switch",
                        look="Under 'Live wires can shock': How far shock reaches, Only downed lines or All (default All). No None choice: None is the switch."),
           RM.sign_book(SX - 2, SZ + 4, "46", "Every switch off: vanilla power",
                        do="Mod Settings: switch every feature of Gimme Some Slack off (both tabs). The lamp stays lit, the conduit is drawn vanilla, no red error. Switch them back on after."),
           RM.sign_book(PX - 2, PZ + 7, "47", "Cord enters the pump at a corner",
                        look="West pump: the conduit runs on under it. Middle pump: fed from beside. Each cord meets the pump at a corner, on a diagonal, never at a pipe port. East: a vanilla heater keeps today's look.")]
    labels = [RM.label_line(GX, GZ + 30, "39-42 GRAVSHIP LAUNCH: WIRES THAT SNAP"), RM.label_line(AX, AZ + 13, "43-45 FALLEN WIRE CURVE, SHOCK SWITCH"),
              RM.label_line(SX - 2, SZ + 6, "46 EVERY SWITCH OFF: VANILLA POWER"), RM.label_line(PX - 2, PZ + 9, "47 CORD ENTERS PUMP AT CORNER")]
    print("signs", str(B.call("jawa/review_sign", action="place", ops="\n".join(ops)))[:200])
    print("labels", str(B.call("jawa/review_label", action="add", ops="\n".join(labels)))[:200])


def main(a):
    out = a[0]
    os.makedirs(out, exist_ok=True)
    B = VA.A()
    if "--no-stage" not in a:
        stage(B)
        signs(B)
    if "--stage-only" in a:              # walk_stage.json's rebuild step: stage and sign; the reads and captures run after
        return 0
    read(B, out)
    settings_shots(B, out)
    for name, rc in RECTS.items():
        log = []
        d = V.shot(B, "gss030_" + name, rc, log, pad=1, root=max(4.0, max(rc[3], rc[2] * 9.0 / 16.0) / 2.0 + 3.0))
        if d and os.path.exists(str(d)):
            shutil.copy(str(d), os.path.join(out, name + ".png"))
            print("shot", name)
        else:
            row("capture " + name, "COULD NOT LOOK", log[-1:])
    with open(os.path.join(out, "stations_030_rows.json"), "w", encoding="utf-8") as f:
        json.dump(rows, f, indent=1, default=str)
    bad = [r for r in rows if r[1] != "PASS"]
    return 0 if not bad else 2 if any(r[1] == "COULD NOT LOOK" for r in bad) else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
