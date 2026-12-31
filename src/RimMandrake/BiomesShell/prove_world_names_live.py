#!/usr/bin/env python3
"""Live proof of the names of lands and seas on the world map, and their pictures. Page: design/specs/2026-12-31-world-region-names/boundary.md.

  the-planet-carries-the-names  the regions of the loaded save are the names of names.xml, each once (UNMEASURED on a save with no stamp).
  names-are-drawn               the mod says that it draws its letters, with every region on a line of names.xml.
  game-names-put-away           with our names on, no name of the game shows; switched off they come back; on again they go.
  gone-from-orbit               letters at camera height 800 and 910, none at 1000 and over.
  switch-changes-the-picture    off: another picture; on again: the first picture, with the clock of the seas held.
  size-changes-the-picture      the size at 160%: another picture; at 100% again: the first picture.
  keeps-clear-of-signs          at five views no name touches a sign of a marked place or a seal; the views have signs, or it is UNMEASURED.
  cost                          what our drawing takes on the processor in a frame that lays the letters again (the camera moved), the
                                whole planet in view.

It needs a game with pictures and our planet loaded. It writes nothing to the planet. The caller holds the game:
    python3 src/RimMandrake/rimflow/game_lock.py run <game> --for "names proof" -- \\
        python3 src/RimMandrake/BiomesShell/prove_world_names_live.py --game <game> --pictures <folder> [--tag after] [--names on|off] [--only pictures|checks]
--names off takes the pictures with the names of the game (the "before"). Exit 0 PASS, 1 FAIL, 2 UNMEASURED.
"""
import argparse
import json
import os
import re
import sys
import time
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
UTILS = os.path.join(os.path.dirname(HERE), "Utils")
REPO = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
sys.path[:0] = [os.path.join(UTILS, "maptable"), UTILS]

OURS, SEA = "RimMandrake.Biomes.RM_WorldNames", "RimMandrake.Biomes.RM_WorldSeaLooks"
LABELS = os.path.join(REPO, "design", "specs", "2026-12-31-world-region-names", "labels.json")
NAMES = os.path.join(HERE, "WorldNames", "names.xml")
# picture: (the name whose middle tile the camera looks at, camera height). The whole globe fits the screen from about 580.
VIEWS = {
    "whole_day": ("The Anvil", 620), "whole_dusk": ("Twilight Sea", 620), "whole_night": ("Auroral Umbra", 620), "whole_far_day": ("The Anvil", 860),
    "middle_day": ("Dune Sea", 330), "middle_scald": ("The Scald", 300), "middle_dusk": ("Fall Line", 330), "middle_night": ("Nightspill", 330),
    "close_day": ("Cloudthief", 170), "close_scald": ("Cratercrown", 170), "close_dusk": ("Fever Wood", 170), "close_night": ("The Chill", 170),
}
SIGN_VIEWS = (("The Anvil", 620), ("Dune Sea", 620), ("Grey Sea", 450), ("Ashfall Range", 330), ("Dune Sea", 330))     # where names touched signs on 2026-12-31
SETTLE_S = 1.6           # wait-for: the camera stops after a look
ASKED_PART, STILL_PART = 0.0004, 0.00002      # share of the points of a picture that change by more than 24 of 255: moved at the first, still at the second
COST_MS = 2.0            # danger guarded: a drawing that takes a visible part of a frame of 16 ms on the world map


def changed(a, b):
    """The share of the points of two pictures that differ by more than 24 of 255 in a colour."""
    import numpy as np
    from PIL import Image
    a, b = (np.asarray(Image.open(p).convert("RGB"), dtype=np.int16) for p in (a, b))
    if a.shape != b.shape:
        return 1.0
    return float((abs(a - b).max(axis=2) > 24).mean())


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("--game", required=True)
    a.add_argument("--pictures", required=True)
    a.add_argument("--tag", default="after", help="the pictures are named <tag>_<view>.png")
    a.add_argument("--names", choices=("on", "off"), default="on")
    a.add_argument("--only", choices=("pictures", "checks"))
    a.add_argument("--views", default="", help="only these pictures, with commas")
    a = a.parse_args()
    import game as G
    G.use_game(a.game)
    out, rows = os.path.abspath(a.pictures), []
    os.makedirs(os.path.join(out, "dump"), exist_ok=True)
    with open(LABELS, encoding="utf-8") as fh:
        tile_of = {l["name"]: l["tile"] for l in json.load(fh)}
    plan = sorted(n.get("text") for n in ET.parse(NAMES).getroot().findall("name"))

    def row(promise, said, ok):
        rows.append("PASS" if ok is True else "FAIL" if ok is False else "UNMEASURED")
        print("%-10s %-28s %s" % (rows[-1], promise, said), flush=True)

    try:
        with G.Game(folder=os.path.join(out, "dump")) as g:
            def ask(type, method, *args):
                return str(g.call("jawa/static_call", type=type, method=method, **({"args": "|".join(args)} if args else {}))["result"])

            def look(tile, height):
                g.look(tile, height, select=False)
                time.sleep(SETTLE_S)      # wait-for: the world camera to reach the asked height and the names to be laid again before the picture is taken

            def report():
                r = ask(OURS, "Report")
                return r, {k: v for k, v in re.findall(r"(\w+)=(-?[\w.]+)", r.split("|")[0])}

            def shot(name):
                return g.picture(os.path.join(out, name + ".png"))

            try:
                g.call("jawa/world_selection", select=-1)
            except G.GameSays:
                pass
            have = sorted(r["name"] for r in g.regions())
            stamped = have == plan
            ask(OURS, "Switch", "on", "true" if a.names == "on" else "false")
            ask(OURS, "Switch", "size", "1")
            look(tile_of["The Anvil"], 620)
            time.sleep(4)   # wait-for: the planet is drawn for the first time
            ask(SEA, "Switch", "clock", "40")
            try:
                if a.only in (None, "pictures"):
                    for name, (label, height) in VIEWS.items():
                        if a.views and name not in a.views.split(","):
                            continue
                        look(tile_of[label], height)
                        shot("%s_%s" % (a.tag, name))
                        print("picture %s_%s  %s" % (a.tag, name, report()[0]), flush=True)
                if a.only in (None, "checks") and a.names == "on":
                    row("the-planet-carries-the-names", "%d regions in the save, %d names in names.xml%s" % (
                        len(have), len(plan), "" if stamped else "; not in the save: %s" % ", ".join(sorted(set(plan) - set(have))[:6])), True if stamped else None)
                    look(tile_of["The Anvil"], 620)
                    text, r = report()
                    plain = re.search(r"(\d+) of them with no row", text)
                    row("names-are-drawn", text, r.get("on") == "True" and int(r.get("letters", 0)) > 0 and int(r.get("names", 0)) == len(have)
                        and (not stamped or (plain is not None and plain[1] == "0")))
                    first = shot("check_on")
                    ask(OURS, "Switch", "on", "false")
                    time.sleep(SETTLE_S)   # wait-for: the game writes its own names again
                    off, r_off = shot("check_off"), report()[1]
                    ask(OURS, "Switch", "on", "true")
                    time.sleep(SETTLE_S)   # wait-for: the names of the game are put away
                    again, r_on = shot("check_on_again"), report()[1]
                    row("game-names-put-away", "names of the game that show: %s with ours off, %s with ours on" % (r_off.get("game"), r_on.get("game")),
                        int(r_off.get("game", -1)) > 0 and int(r_on.get("game", 1)) <= 0)
                    d_off, d_on = changed(first, off), changed(first, again)
                    row("switch-changes-the-picture", "off: %.5f of the picture changes; on again: %.5f" % (d_off, d_on),
                        True if d_off >= ASKED_PART and d_on <= STILL_PART else False if d_off <= STILL_PART or d_on >= ASKED_PART else None)
                    ask(OURS, "Switch", "size", "1.6")
                    time.sleep(SETTLE_S)   # wait-for: the next frame
                    big = shot("check_size_160")
                    ask(OURS, "Switch", "size", "1")
                    time.sleep(SETTLE_S)   # wait-for: the next frame
                    back = shot("check_size_100")
                    d_big, d_back = changed(first, big), changed(first, back)
                    row("size-changes-the-picture", "160%%: %.5f of the picture changes; 100%% again: %.5f" % (d_big, d_back),
                        True if d_big >= ASKED_PART and d_back <= STILL_PART else False if d_big <= STILL_PART or d_back >= ASKED_PART else None)
                    seen = {}
                    for height in (800, 910, 1000, 1090):
                        look(tile_of["The Anvil"], height)
                        seen[height] = int(report()[1].get("letters", -1))
                    row("gone-from-orbit", "letters drawn at each camera height: %s" % seen, seen[800] > 0 and seen[910] > 0 and seen[1000] == 0 and seen[1090] == 0)
                    touch = {"false": 0, "true": 0}
                    worst = []
                    for land, height in SIGN_VIEWS:
                        look(tile_of[land], height)
                        for keep in ("false", "true"):       # false: as if no sign stood. It shows that the reading can see a clash
                            ask(OURS, "Switch", "clear", keep)
                            time.sleep(0.3)      # wait-for: one drawn frame, in which the letters are laid again
                            said = ask(OURS, "Clashes")
                            touch[keep] += int(re.search(r"touch=(\d+)", said)[1])
                            if keep == "true" and "touch=0" not in said:
                                worst.append("%s at %d: %s" % (land, height, said))
                    row("keeps-clear-of-signs", "names that touch a sign or a seal in %d views: %d with the rule off, %d with it on %s" % (
                        len(SIGN_VIEWS), touch["false"], touch["true"], "; ".join(worst)), False if touch["true"] else True if touch["false"] else None)
                    look(tile_of["The Anvil"], 620)
                    ms = []
                    for i in range(8):                       # the camera turns a little each time, so the letters are laid again
                        look(tile_of["The Anvil" if i % 2 else "Dune Sea"], 620)
                        ms.append(float(report()[1].get("lay", "-1")))      # not ms=: its mean is that of the frames with the camera still
                    if min(ms) < 0:
                        row("cost", "the mod gave no time of a frame that laid the letters (lay= of Report)", None)
                    else:
                        row("cost", "our drawing in a frame that lays the letters, eight readings: most %.3f ms (the bar is %.1f)" % (max(ms), COST_MS), max(ms) <= COST_MS)
            finally:
                for call in ((OURS, "Switch", "on", "true"), (OURS, "Switch", "clear", "true"), (OURS, "Switch", "size", "1"), (SEA, "Switch", "clock", "-1")):
                    try:
                        ask(*call)
                    except G.GameSays:
                        pass
    except G.GameSays as error:
        rows.append("UNMEASURED")
        print("UNMEASURED: %s" % error)
    if a.only == "pictures" or a.names == "off":
        print("RESULT: pictures only, no reading")
        return 0 if "UNMEASURED" not in rows else 2
    got = "FAIL" if "FAIL" in rows else "UNMEASURED" if "UNMEASURED" in rows or not rows else "PASS"
    print("RESULT: %s (%d readings)" % (got, len(rows)))
    return {"PASS": 0, "FAIL": 1}.get(got, 2)


if __name__ == "__main__":
    sys.exit(main())
