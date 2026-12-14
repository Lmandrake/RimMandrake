"""stations_040.py -- the stations of Gimme Some Slack 0.4.0's walk (its new bars that a person can see and act on), staged on the
walk map that is up, read once and captured (in-game visit 1 of 0.4.0, item RIMMANDRAKE_DRIVE_GIMMESOMESLACK_IN_GAME_VISIT_ONE_RUN_FOUR).
python.exe, the game's bridge held, the walk small list (Gimme Some Slack; no FlowWorks needed).

    python.exe src\\RimMandrake\\GimmeSomeSlack\\review\\stations_040.py <out dir> [--no-stage | --stage-only]

Everything sits on the free middle ground of the walk map (x 100-172, z 104-139), clear of stations 12-14 (x 99-131, z <= 102),
15-17 (z >= 143), 28 (x >= 175) and the map's title label at (115, 108). Each plot is read first: a plot that holds a building or a
pawn is not staged (COULD NOT LOOK). The plants of the 5 rows south of each plot are cleared too: a tall jungle tree there draws over
the plot (the first walk save of 0.4.0 hid the pond line of station 50 behind the trees of rows 114-117).
  49  shock floor laid like a floor: two strips of RM_ShockFloor across a path, each on a battery and a power switch. South strip
      (row FZ + 2; z grows northward): switch closed, the floor sparks and zaps a crosser (the message names the body). North strip
      (row FZ + 6): switch open, dead and harmless.
  50  a live wire electrifies water: two cut overhead wires, each from a battery-fed mast; one falls into a fresh-water pond, one
      into a strip of shallow sea. The water around the live tips is electrified (inspect: 'Electrified: live wire at ...'), and
      the sea's reach is longer than the pond's. A switch in the pond line cuts it.
  51  wire work is a colonist job: three masts with no wire between them and a battery at the west one. Linking or unlinking a
      wire orders a job that a colonist walks to and does; the wire carries power only once it is strung.
Prints one row per read: PASS / FAIL / COULD NOT LOOK. Exit 0 all PASS, 1 any FAIL, 2 could not stage or read."""
import json
import os
import re
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
GSS = os.path.dirname(HERE)
sys.path[:0] = [GSS, os.path.join(GSS, "northstar"), os.path.join(os.path.dirname(GSS), "Utils")]
import validation as V  # noqa: E402
import validation_aerial as VA  # noqa: E402
from modcheck import reviewmap as RM  # noqa: E402

FX, FZ = 138, 122                                # station 49: shock floor strips on rows FZ + 2 (live) and FZ + 6 (dead)
F_RECT = (FX - 1, FZ, 20, 9)
LIVE_ROW, DEAD_ROW = FZ + 2, FZ + 6
FLOOR = 10                                       # cells of floor per strip
WX, WZ = 102, 118                                # station 50: pond on rows WZ+3..WZ+5, sea on rows WZ+13..WZ+15
W_RECT = (WX - 1, WZ, 32, 21)
POND_Z, SEA_Z = WZ + 4, WZ + 14
JX, JZ = 148, 106                                # station 51: masts on row JZ + 5
J_RECT = (JX - 1, JZ, 26, 12)
J_MASTS = [(JX + 2, JZ + 2), (JX + 12, JZ + 2), (JX + 22, JZ + 2)]
RETRACT_MASTS = [(JX + 2, JZ + 9), (JX + 18, JZ + 9)]
RECTS = {"49_shock_floor_zaps_crossers": F_RECT, "50_live_wire_electrifies_water": W_RECT, "51_wire_work_is_a_colonist_job": J_RECT}
rows = []


def configure_walk(stations):
    """Use the walk planner's three bay rectangles; standalone live checks keep their original defaults."""
    global FX, FZ, F_RECT, LIVE_ROW, DEAD_ROW, WX, WZ, W_RECT, POND_Z, SEA_Z
    global JX, JZ, J_RECT, J_MASTS, RETRACT_MASTS, RECTS
    by_source = {s["source_number"]: s for s in stations}
    F_RECT = tuple(by_source[49]["rect"])
    FX, FZ = F_RECT[0] + 1, F_RECT[1]
    LIVE_ROW, DEAD_ROW = FZ + 2, FZ + 6
    W_RECT = tuple(by_source[50]["rect"])
    WX, WZ = W_RECT[0] + 1, W_RECT[1]
    POND_Z, SEA_Z = WZ + 4, WZ + 14
    J_RECT = tuple(by_source[51]["rect"])
    JX, JZ = J_RECT[0] + 1, J_RECT[1]
    J_MASTS = [(JX + 2, JZ + 2), (JX + 12, JZ + 2), (JX + 22, JZ + 2)]
    RETRACT_MASTS = [(JX + 2, JZ + 9), (JX + 18, JZ + 9)]
    RECTS = {by_source[n]["name"]: by_source[n]["rect"] for n in (49, 50, 51)}


def row(name, verdict, detail):
    rows.append((name, verdict, detail))
    print("%-14s %s  %s" % (verdict, name, json.dumps(detail, default=str)[:700]), flush=True)


def rect_s(r):
    return "%d,%d,%d,%d" % r


def plot_free(B, name, r):
    """A plot holds no building and no pawn before it is staged (the walk map's own stations must not be wiped)."""
    got = B.call("jawa/list_things", rect=rect_s(r), includePawns=True, limit=400)
    taken = [t for t in got.get("things") or [] if t.get("category") in ("Building", "Pawn") or t.get("isPawn")]
    if got.get("isCompleteList") is not True or taken:
        row("plot_free " + name, "COULD NOT LOOK", {"rect": r, "taken": [(t.get("def") or t.get("defName"), t.get("x"), t.get("z")) for t in taken][:8],
                                                    "complete": got.get("isCompleteList")})
        return False
    return True


def clear(B, r):
    s = rect_s(r)
    B.call("jawa/destroy_batch", rects=s, categories="Plant,Item,Filth")
    B.call("jawa/destroy_batch", rects=rect_s((r[0], r[1] - 5, r[2], 5)), categories="Plant")   # tall plants south draw over the plot
    B.call("jawa/set_terrain_batch", ops="Soil:" + s, clearOverlays=True)
    B.call("jawa/set_fog", action="unfog", rect=s)
    B.call("jawa/set_roof_batch", ops="None:" + s)


def charge(B, r):
    for t in B.call("jawa/list_things", defName="Battery", rect=rect_s(r), limit=40).get("things") or []:
        B.call("jawa/battery_set", thing=t.get("id") or t.get("thingId"), mode="setPct", value=1.0)


def stage(B):
    B.ap("defaults")                             # every switch at its shipped value: shock on, floors on, liquid on, wire jobs on
    B.ap("set:autoLink=false")
    if plot_free(B, "49", F_RECT):
        clear(B, F_RECT)
        for z in (LIVE_ROW, DEAD_ROW):
            B.call("jawa/build_batch", ops="Battery:%d,%d,1;PowerConduit:%d,%d,0;PowerConduit:%d,%d,0;PowerSwitch:%d,%d,0" % (FX, z, FX + 2, z, FX + 3, z, FX + 4, z),
                   faction="player", wipeExisting=False)
            B.call("jawa/build_batch", ops=V.ops("RM_ShockFloor", [(FX + 5 + i, z) for i in range(FLOOR)]), faction="player",
                   wipeExisting=False)
        B.call("jawa/map_commit")
        charge(B, F_RECT)
        B.ticks(4)
        switch = B.probe("flick:%d,%d=off" % (FX + 4, DEAD_ROW))
        if not isinstance(switch, dict):
            row("49 dead switch opened", "COULD NOT LOOK", {"why": "the switch probe returned no record"})
        else:
            row("49 dead switch opened", "PASS" if switch.get("success") else "COULD NOT LOOK", switch)
    if plot_free(B, "50", W_RECT):
        clear(B, W_RECT)
        B.call("jawa/set_terrain_batch", ops="Sand:%d,%d,20,7;WaterShallow:%d,%d,16,5;WaterOceanShallow:%d,%d,13,5;WaterOceanDeep:%d,%d,5,5" % (
            WX + 4, SEA_Z - 3, WX + 5, POND_Z - 2, WX + 5, SEA_Z - 2, WX + 18, SEA_Z - 2))
        # battery, switch and mast touch: battery (1 x 2) at WX + 1, switch at WX + 2, the mast at WX + 3 (both rows)
        B.call("jawa/build_batch", ops="Battery:%d,%d,0;PowerSwitch:%d,%d,0;RM_AerialMast:%d,%d,0;RM_AerialMast:%d,%d,0" % (
            WX + 1, POND_Z, WX + 2, POND_Z, WX + 3, POND_Z, WX + 10, POND_Z), faction="player", wipeExisting=False)
        B.call("jawa/build_batch", ops="Battery:%d,%d,0;PowerSwitch:%d,%d,0;RM_AerialMast:%d,%d,0;RM_AerialMast:%d,%d,0" % (
            WX + 1, SEA_Z, WX + 2, SEA_Z, WX + 3, SEA_Z, WX + 10, SEA_Z), faction="player", wipeExisting=False)
        B.call("jawa/map_commit")
        charge(B, W_RECT)
        B.ticks(4)
        ab = VA.anchors_by_pos(B.ap("census"))
        pairs = [((WX + 3, POND_Z), (WX + 10, POND_Z)), ((WX + 3, SEA_Z), (WX + 10, SEA_Z))]
        if all(p in ab for pair in pairs for p in pair):
            B.ap("set:wireWorkIsJob=false")      # the staging strings and cuts the two wires at once; he sees the cut wires, not a job
            for a, b in pairs:
                B.ap("link:%d,%d" % (ab[a]["id"], ab[b]["id"]))
            B.ticks(3)
            for a, b in pairs:
                B.ap("cut:%d,%d" % (ab[a]["id"], ab[b]["id"]))
            B.ap("set:wireWorkIsJob=true")
            B.ticks(4)
            B.ap("poll")
            B.ticks(260)                          # the liquid sources rebuild on the aerial sweep at the latest
        else:
            row("50 masts", "COULD NOT LOOK", {"anchors": sorted(ab)})
    if plot_free(B, "51", J_RECT):
        clear(B, J_RECT)
        B.call("jawa/build_batch", ops="Battery:%d,%d,0" % (JX + 1, JZ + 2), faction="player", wipeExisting=False)
        B.call("jawa/build_batch", ops=V.ops("RM_AerialMast", J_MASTS + RETRACT_MASTS), faction="player", wipeExisting=False)
        B.call("jawa/map_commit")
        charge(B, J_RECT)
        B.ticks(4)
        anchors = VA.anchors_by_pos(B.ap("census"))
        if all(p in anchors for p in RETRACT_MASTS):
            a, b = (anchors[p]["id"] for p in RETRACT_MASTS)
            B.ap("set:wireWorkIsJob=false")
            try:
                B.ap("link:%d,%d" % (a, b))
                B.ticks(3)
                B.ap("cut:%d,%d" % (a, b))
                B.ticks(300)                      # let the explosion smoke fleck dissipate before the walk save pauses
            finally:
                B.ap("set:wireWorkIsJob=true")
        else:
            row("51 broken-wire pair", "COULD NOT LOOK", {"anchors": sorted(anchors)})


def read_floor(B):
    name = "49 live strip sparks, dead strip does not"
    expected_live = {(FX + 5 + i, LIVE_ROW) for i in range(FLOOR)}
    expected_dead = {(FX + 5 + i, DEAD_ROW) for i in range(FLOOR)}
    expected = expected_live | expected_dead

    floors = B.call("jawa/list_things", defName="RM_ShockFloor", rect=rect_s(F_RECT), limit=F_RECT[2] * F_RECT[3])
    if floors.get("success") is not True or floors.get("isCompleteList") is not True:
        row(name, "COULD NOT LOOK", {"floors": floors})
        return
    present = {(t["x"], t["z"]) for t in floors["things"]}
    missing = expected - present
    if missing:
        row(name, "FAIL", {"missing": sorted(missing)})
        return

    width = B.call("jawa/map_info").get("sizeX")
    comp = B.call("jawa/map_comp_read", comp="RM_MapComponent_Aerial", members="shockFloorCells")
    rendered = (comp.get("values") or {}).get("shockFloorCells")
    # The bridge renders dictionary entries as [cellIndex, thing] and appends a count when truncated.
    entry = r"\[(\d+), [^\[\]]+\]"
    if (type(width) is not int or width <= max(x for x, _ in expected) or
            comp.get("success") is not True or not isinstance(rendered, str) or
            not re.fullmatch(r"\[(?:" + entry + r"(?:, " + entry + r")*)?\]", rendered)):
        row(name, "COULD NOT LOOK", {"sizeX": width, "contacts": comp})
        return
    live_indices = {int(index) for index in re.findall(entry, rendered)}
    live = {(x, z) for x, z in expected if z * width + x in live_indices}
    row(name, "PASS" if live == expected_live else "FAIL",
        {"north_dead": sorted(expected_live - live), "south_live": sorted(live & expected_dead)})


def read(B):
    read_floor(B)
    pond = B.ap("liquidat:%d,%d" % (WX + 7, POND_Z))
    sea = B.ap("liquidat:%d,%d" % (WX + 11, SEA_Z))
    ok = pond.get("live") is True and "Electrified:" in (pond.get("inspect") or "") and sea.get("live") is True and \
        (sea.get("reach") or 0) > (pond.get("reach") or 0)
    row("50 pond and sea electrified, sea reaches farther", "PASS" if ok else "FAIL" if pond.get("success") else "COULD NOT LOOK",
        {"pond": pond, "sea": sea})
    ab = VA.anchors_by_pos(B.ap("census"))
    present = [m for m in J_MASTS if m in ab]
    links = sum(len(ab[m].get("links") or []) for m in present)
    row("51 three masts, no wire yet", "PASS" if len(present) == 3 and links == 0 else "COULD NOT LOOK", {"masts": present, "links": links})
    v = B.call("jawa/mod_settings_field", typeName="RimMandrake.GimmeSomeSlack.Aerial.AerialSettings", action="get", field="wireWorkIsJob").get("value")
    row("51 wire work is a job (setting)", "PASS" if str(v) in ("True", "true") else "FAIL", {"value": v})


def signs(B):
    ops = [RM.sign_book(FX - 1, FZ + 8, "49", "Shock floor zaps crossers",
                        look="Two strips of shock floor across the path, laid cell by cell like a floor. South strip: its power switch is closed, the floor sparks. North strip: switch open, dark.",
                        do="Draft a colonist across the south strip: zapped, and the message names who and how it hit them. Cross the north strip: nothing. Close its switch: it sparks too."),
           RM.sign_book(WX - 1, WZ + 9, "50", "Live wire electrifies water",
                        look="Two cut overhead wires. The live half of the south one lies in a fresh-water pond, the north one in shallow sea. The water near each live tip crackles; inspect a water cell: 'Electrified: live wire at ...'. The sea carries it farther than the pond.",
                        do="Open the power switch beside the south battery: the pond stops crackling at once. Walk a colonist into the sea strip: shocked."),
           RM.sign_book(JX - 1, JZ + 10, "51", "Wire work is a colonist job",
                        look="South: three masts, no wire between them; a charged battery at the west one. North: a separate pair with a cut wire.",
                        do="Link the south west mast to its middle: a colonist strings it before power flows. Unlink it: power stays until the job ends. Select a north mast and Retract broken wires: a colonist coils its broken wire.")]
    labels = [RM.label_line(FX - 1, FZ + 9, "49 SHOCK FLOOR"), RM.label_line(WX - 1, WZ + 19, "50 LIVE WIRE IN WATER"),
              RM.label_line(JX - 1, JZ + 11, "51 WIRE WORK IS A JOB")]
    print("signs", str(B.call("jawa/review_sign", action="place", ops="\n".join(ops)))[:200])
    print("labels", str(B.call("jawa/review_label", action="add", ops="\n".join(labels)))[:200])


def main(a):
    if not a:
        print(__doc__)
        return 2
    out = a[0]
    os.makedirs(out, exist_ok=True)
    B = VA.A()
    if "--no-stage" not in a:
        stage(B)
        signs(B)
    if "--stage-only" in a:              # walk_stage.json's rebuild step: stage and sign; the reads and captures run after
        return 2 if any(r[1] != "PASS" for r in rows) else 0
    read(B)
    for name, rc in RECTS.items():
        log = []
        d = V.shot(B, "gss040_" + name, rc, log, pad=1, root=max(4.0, max(rc[3], rc[2] * 9.0 / 16.0) / 2.0 + 3.0))
        if d and os.path.exists(str(d)):
            shutil.copy(str(d), os.path.join(out, name + ".png"))
            print("shot", name)
        else:
            row("capture " + name, "COULD NOT LOOK", log[-1:])
    with open(os.path.join(out, "stations_040_rows.json"), "w", encoding="utf-8") as f:
        json.dump(rows, f, indent=1, default=str)
    bad = [r for r in rows if r[1] != "PASS"]
    return 0 if not bad else 2 if any(r[1] == "COULD NOT LOOK" for r in bad) else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
