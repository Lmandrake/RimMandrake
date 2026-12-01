"""station_048_rejoin.py -- walk station 48 of Gimme Some Slack 0.3.0 and its live scene, sc_rejoin_clears_cut_wire.
Fast add RIMMANDRAKE_CLEAR_CUT_SPAN_WHEN_NEW_LINKS_REJOIN_ITS_ENDS (owner, walk of 0.3.0, station 43, 2026-12-01: "I inserted
another pole between the first two (within range of linking now) and linking them added the new lines but left the old broken
ones on the ground. That's wrong behavior. Linking should have repaired the old lines.").
Bar rejoined_cut_wire_leaves_ground: "After the player links poles so that wire joins the two ends of a cut overhead wire
again, none of that cut wire is left on the ground."

python.exe, the game's bridge held, a list with Gimme Some Slack:

    python.exe src\\RimMandrake\\GimmeSomeSlack\\review\\station_048_rejoin.py <out dir> [--stage-only] [--planted]

--paused-walk <base save> loads the first walk, sweeps hostiles and stages station 48 while the clock holds. The walk
builder saves the result and captures stations 47 and 48. The live proof steps time to measure shock between sweeps.

Station 48 sits on free west ground of the walk map (x 16-39, z 41-51), clear of stations 1-47 and of stand_020.py's site.
Staging, in the order a player meets it: a battery and the west mast A, the east mast C 16 cells away, A linked to C; the
wire A-C is cut at its middle (both halves fall, the west half live from the battery); the middle mast B is built on the cut;
B is linked to A, then to C, each through CompAerialAnchor.TryLink (the Link wire gizmo's own call, AerialProbe link:). The
station the owner walks shows the end: three masts in a row, wires up, no wire on the ground. Its sign says how to see the
rule work again.

The scene's contract (kind A: the staging is deterministic, one valid run decides):
  claim       after the player links poles so that wire joins the two ends of a cut overhead wire again, none of that cut
              wire is left on the ground
  entry       CompAerialAnchor.TryLink, through AerialProbe link: (the gizmo's own call)
  opportunity A-C is Cut at both ends, each end holds its fallen half (cutPartner the other end), and the live west half
              gives shock cells (row 48_cut_staged; else the run is COULD NOT LOOK)
  success     after A-B only, A-C is still cut with both halves (the ends are not joined yet: row 48_unjoined_cut_stays);
              after B-C, no link A-C at either end, no fallen half of it, no shock cell in the station and no shock orphan
              (row 48_rejoined_cut_cleared)
  forbidden   A-B or B-C not up after its link, a span of A, B or C that the scene did not make, or a fallen wire on B
              (row 48_links_up_nothing_else)
  end         the reads after the second link and 30 ticks (the between-sweep contact rebuild)
--planted: the switch rejoinClearsCut off for the run (the planted fault): 48_rejoined_cut_cleared must FAIL.
Prints one row per read: PASS / FAIL / COULD NOT LOOK. Exit 0 all PASS, 1 any FAIL, 2 could not stage or read."""
import json
import os
import shutil
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
GSS = os.path.dirname(HERE)
sys.path[:0] = [GSS, os.path.join(GSS, "northstar"), os.path.join(os.path.dirname(GSS), "Utils"),
                os.path.join(os.path.dirname(GSS), "bridgetools")]
import validation as V  # noqa: E402
import validation_aerial as VA  # noqa: E402
from modcheck import reviewmap as RM  # noqa: E402

MARK = "RIMMANDRAKE_CLEAR_CUT_SPAN_WHEN_NEW_LINKS_REJOIN_ITS_ENDS"   # fast_add.py status finds station 48 by this text
STATION = "48_rejoined_cut_wire_leaves_ground"
X0, Z0 = 20, 46                                  # the west mast A
A, B, C = (X0, Z0), (X0 + 8, Z0), (X0 + 16, Z0)  # A-C is 16 cells: in a mast's link range (Longest span, 20 by default)
BATTERY = (X0 - 1, Z0)
RECT = (X0 - 4, Z0 - 5, 24, 11)                  # the station: the masts, the battery, the laid halves and the sign
rows = []


def row(name, verdict, detail):
    rows.append((name, verdict, detail))
    print("%-14s %s  %s" % (verdict, name, json.dumps(detail, default=str)[:700]), flush=True)


def anchors(Br):
    return {(a["x"], a["z"]): a for a in Br.ap("census").get("anchors") or []}


def spans(a):
    return sorted((q.get("other"), q.get("state")) for q in a.get("links") or [])


def halves(a, partner):
    return [f for f in a.get("fallen") or [] if f.get("cutPartner") == partner]


def shock_in_station(c):
    x, z, w, h = RECT
    return [p for p in c.get("shockCellList") or [] if x <= p[0] < x + w and z <= p[1] < z + h]


def settle(Br, advance):
    Br.ap("poll")                                # the fallen halves' liveness, then the contact rebuild between sweeps
    if advance:
        Br.ticks(30)


def stage(Br, planted=False, *, advance=True):
    """-> (ids {A,B,C}, readings) or (None, why). Leaves the game as the station shows it: three masts, wires up."""
    s = "%d,%d,%d,%d" % RECT
    Br.call("rimworld/set_god_mode", enabled=True)
    Br.call("jawa/destroy_batch", rects=s, categories="Plant,Item,Filth,Building")
    Br.call("jawa/set_terrain_batch", ops="Soil:" + s, clearOverlays=True)
    Br.call("jawa/set_fog", action="unfog", rect=s)
    Br.call("jawa/set_roof_batch", ops="None:" + s)
    Br.ap("set:autoLink=False")                  # each span is named here; the walk's station 28 shows auto-link
    Br.ap("set:rejoinClearsCut=%s" % ("False" if planted else "True"))
    try:
        Br.call("jawa/build_batch", ops="Battery:%d,%d,0" % BATTERY, faction="player", wipeExisting=False)
        Br.call("jawa/build_batch", ops=V.ops("RM_AerialMast", [A, C]), faction="player", wipeExisting=False)
        Br.call("jawa/map_commit")
        for t in Br.call("jawa/list_things", defName="Battery", rect=s, limit=10).get("things") or []:
            Br.call("jawa/battery_set", thing=t.get("id") or t.get("thingId"), mode="setPct", value=1.0)
        if advance:
            Br.ticks(4)
        ab = anchors(Br)
        if A not in ab or C not in ab:
            return None, {"why": "masts A and C not built", "at": sorted(ab)}
        ia, ic = ab[A]["id"], ab[C]["id"]
        if spans(ab[A]) or spans(ab[C]):
            return None, {"why": "a fresh mast already holds a span (auto-link off)", "A": spans(ab[A]), "C": spans(ab[C])}
        Br.ap("link:%d,%d" % (ia, ic))
        if advance:
            Br.ticks(3)
        Br.ap("cut:%d,%d" % (ia, ic))            # an explosion's cut at the middle: both halves fall toward the cut point
        settle(Br, advance)
        cen = Br.ap("census")
        ab = {(a["x"], a["z"]): a for a in cen.get("anchors") or []}
        cut = {"A": spans(ab[A]), "C": spans(ab[C]), "halfA": len(halves(ab[A], ic)), "halfC": len(halves(ab[C], ia)),
               "shockInStation": len(shock_in_station(cen)), "fallenLiveA": ab[A].get("fallenLive")}
        Br.call("jawa/build_batch", ops=V.ops("RM_AerialMast", [B]), faction="player", wipeExisting=False)
        Br.call("jawa/map_commit")
        if advance:
            Br.ticks(4)
        ab = anchors(Br)
        if B not in ab:
            return None, {"why": "middle mast B not built on the cut", "cut": cut}
        ib = ab[B]["id"]
        Br.ap("link:%d,%d" % (ib, ia))           # the player's first link: B to A
        settle(Br, advance)
        cen1 = Br.ap("census")
        ab = {(a["x"], a["z"]): a for a in cen1.get("anchors") or []}
        one = {"A": spans(ab[A]), "C": spans(ab[C]), "halfA": len(halves(ab[A], ic)), "halfC": len(halves(ab[C], ia))}
        Br.ap("link:%d,%d" % (ib, ic))           # the second link: B to C rejoins A and C by up spans
        settle(Br, advance)
        return {"A": ia, "B": ib, "C": ic}, {"cut": cut, "one": one}
    finally:
        Br.ap("set:autoLink=True")
        Br.ap("set:rejoinClearsCut=True")        # the default again, planted or not
        Br.call("rimworld/set_god_mode", enabled=False)


def read(Br, ids, staged):
    ia, ib, ic = ids["A"], ids["B"], ids["C"]
    cut, one = staged["cut"], staged["one"]
    ok = (("Cut" in [s for o, s in cut["A"] if o == ic]) and ("Cut" in [s for o, s in cut["C"] if o == ia])
          and cut["halfA"] >= 1 and cut["halfC"] >= 1 and cut["shockInStation"] > 0)
    row("48_cut_staged", "PASS" if ok else "COULD NOT LOOK", cut)
    stays = ((ic, "Cut") in one["A"] and (ia, "Cut") in one["C"] and one["halfA"] >= 1 and one["halfC"] >= 1)
    row("48_unjoined_cut_stays", "PASS" if stays else "FAIL", one)
    cen = Br.ap("census")
    ab = {(a["x"], a["z"]): a for a in cen.get("anchors") or []}
    a, b, c = ab.get(A) or {}, ab.get(B) or {}, ab.get(C) or {}
    after = {"A": spans(a), "B": spans(b), "C": spans(c), "halfA": len(halves(a, ic)), "halfC": len(halves(c, ia)),
             "fallenA": len(a.get("fallen") or []), "fallenB": len(b.get("fallen") or []), "fallenC": len(c.get("fallen") or []),
             "shockInStation": shock_in_station(cen), "shockOrphans": cen.get("shockOrphans"), "shockCellsFresh": cen.get("shockCellsFresh")}
    gone = (not any(o == ic for o, _ in after["A"]) and not any(o == ia for o, _ in after["C"]) and after["halfA"] == 0 and
            after["halfC"] == 0 and after["fallenA"] == 0 and after["fallenC"] == 0 and not after["shockInStation"] and
            after["shockOrphans"] == 0)
    row("48_rejoined_cut_cleared", "PASS" if gone else "FAIL", after)
    # the forbidden effects, read apart from the clearing (with the switch off A-C stays cut, and that is row 48_rejoined_cut_cleared's)
    up = ([q for q in after["A"] if q != (ic, "Cut")] == [(ib, "Up")] and after["B"] == sorted([(ia, "Up"), (ic, "Up")]) and
          [q for q in after["C"] if q != (ia, "Cut")] == [(ib, "Up")])
    row("48_links_up_nothing_else", "PASS" if up and after["fallenB"] == 0 else "FAIL",
        {"A": after["A"], "B": after["B"], "C": after["C"], "fallenB": after["fallenB"]})
    return cen


def signs(Br):
    # RIMMANDRAKE_CLEAR_CUT_SPAN_WHEN_NEW_LINKS_REJOIN_ITS_ENDS: station 48, the last on the walk map (no station number moves)
    op = RM.sign_book(X0 - 3, Z0 + 3, "48", "Linking around a cut wire clears it",
                      look="Three masts in a row, wired west to middle to east. The middle mast was built on a cut wire between the two "
                           "end masts and linked to both: the cut wire's fallen halves went away. Nothing lies on the ground.",
                      do="Select the middle mast, Unlink all. Link the west mast to the east mast. Dev mode: drop an explosion under that "
                         "wire, it is cut and its halves fall. Then link the middle mast to the west mast (the halves stay) and to the "
                         "east mast: the fallen halves go away. Mod Settings, Overhead lines: 'Linking around a cut wire clears its "
                         "fallen halves' turns it off.")
    lab = RM.label_line(X0 + 1, Z0 + 5, "48 LINKING AROUND A CUT WIRE CLEARS IT")
    print("signs", str(Br.call("jawa/review_sign", action="place", ops=op))[:200])
    print("labels", str(Br.call("jawa/review_label", action="add", ops=lab))[:200])


def stage_paused_walk(Br, save):
    """Reuse station 47 on the first walk and add station 48 while the clock holds."""
    load = Br.call("rimworld/load_game_ready", saveName=save, pauseIfNeeded=True)
    game = Br.call("jawa/companion_handshake").get("game") or {}
    if load.get("success") is False or game.get("programState") != "Playing" or game.get("save") != save:
        raise RuntimeError(f"could not load the first walk {save}: {load}")
    Br.call("rimworld/pause_game", pause=True)
    tick = Br.call("rimworld/get_game_info").get("ticksGame")
    time.sleep(2)
    if tick is None or Br.call("rimworld/get_game_info").get("ticksGame") != tick:
        raise RuntimeError(f"the first walk did not hold at tick {tick}")
    cleared = Br.call("jawa/kill_hostiles", destroyCorpses=True)
    pawns = Br.call("jawa/list_pawns", limit=2000).get("pawns")
    if cleared.get("success") is False or not isinstance(pawns, list) or any(p.get("hostile") and not p.get("dead") for p in pawns):
        raise RuntimeError(f"could not clear hostiles from the first walk: {cleared}")

    # A plant in the first walk covers the western pump's cord entry.
    Br.call("jawa/destroy_batch", rects="36,96,1,1", categories="Plant")
    ids, staged = stage(Br, advance=False)
    if ids is None:
        raise RuntimeError(f"station 48 could not be built: {staged}")
    ia, ib, ic = ids["A"], ids["B"], ids["C"]
    for phase in ("cut", "one"):
        reading = staged[phase]
        if not ((ic, "Cut") in reading["A"] and (ia, "Cut") in reading["C"]
                and reading["halfA"] and reading["halfC"]):
            raise RuntimeError(f"station 48 lacked the two fallen halves at {phase}: {reading}")

    masts = anchors(Br)
    expected = {A: [(ib, "Up")], B: sorted([(ia, "Up"), (ic, "Up")]), C: [(ib, "Up")]}
    for cell, links in expected.items():
        mast = masts.get(cell) or {}
        if spans(mast) != links or mast.get("fallen"):
            raise RuntimeError(f"station 48 at {cell} has links {spans(mast)} and fallen wire {mast.get('fallen')}")
    signs(Br)
    Br.call("rimworld/jump_camera_to_cell", x=39, z=97)
    Br.call("rimworld/set_camera_zoom", rootSize=10)
    if Br.call("rimworld/get_game_info").get("ticksGame") != tick:
        raise RuntimeError(f"the clock moved from tick {tick} while staging the second look")
    print(f"Second look staged at tick {tick}: {staged}, then west–middle and middle–east up with no fallen wire")


def main(a):
    out = a[0]
    os.makedirs(out, exist_ok=True)
    planted = "--planted" in a
    Br = VA.A()
    if "--paused-walk" in a:
        stage_paused_walk(Br, a[a.index("--paused-walk") + 1])
        return 0
    ids, staged = stage(Br, planted)
    if ids is None:
        row("48_staged", "COULD NOT LOOK", staged)
    elif "--stage-only" in a:            # walk_stage.json's rebuild step: stage and sign; the walk reads it by eye
        signs(Br)
        return 0
    else:
        signs(Br)
        read(Br, ids, staged)
        log = []
        d = V.shot(Br, "gss030_" + STATION + ("_planted" if planted else ""), RECT, log, pad=1,
                   root=max(4.0, max(RECT[3], RECT[2] * 9.0 / 16.0) / 2.0 + 3.0))
        if d and os.path.exists(str(d)):
            shutil.copy(str(d), os.path.join(out, STATION + ("_planted" if planted else "") + ".png"))
        else:
            row("capture " + STATION, "COULD NOT LOOK", log[-1:])
    with open(os.path.join(out, "station_048_rows%s.json" % ("_planted" if planted else "")), "w", encoding="utf-8") as f:
        json.dump({"planted": planted, "rows": rows}, f, indent=1, default=str)
    bad = [r for r in rows if r[1] != "PASS"]
    return 0 if not bad else 2 if any(r[1] == "COULD NOT LOOK" for r in bad) else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
