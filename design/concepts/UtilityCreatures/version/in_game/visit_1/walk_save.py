#!/usr/bin/env python3
"""walk_save.py -- the labelled savegame of UtilityCreatures 0.1.0 for the owner's walk (Stage 6 visit 1, item
RIMMANDRAKE_DRIVE_UTILITYCREATURES_IN_GAME_ACCEPTANCE_VISIT_ONE). Run under python.exe from the repo root on the game
that will hold the save (ArchBig), on the mod's small list:

    python.exe design/concepts/UtilityCreatures/version/in_game/visit_1/walk_save.py <save name> [<second save name>]

One fresh quick-test map holds:
  N1 AFTER  left to nature: the walled yard of sc_left_to_nature after two game days (loose digger and feller, a
            tiled pen and a wild-ground pen), every changed cell signed with the animal that changed it;
  N1 START  its twin: the same yard as it stood before any tick, with no animal (nothing sets it off);
  C1        clear trees: a trained feller penned beside a stand of grown oaks with a berry bush, tall grass, a chunk and
            a wall in the stand; a handler colonist takes it back to its pen after the command;
  C2        dig a pit: a trained digger beside open soil, one column of it in the home area;
  C3        refused at the drag: an untrained digger, soil beside stone tiles, bare ground;
  C4        the button and the Animals tab: trained and untrained beasts, a megavole and a muffalo;
  S1        the Mod Settings page (a note sign).
The command stations are staged after the two-day advance, so the trained animals' natures have not touched them.
Every station is one the owner acts on, except N1 (an aftermath, with its START twin). The second save name, if
given, writes the same map again (the early-look keeper).
"""
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", "..", "..", "..", ".."))
sys.path.insert(0, os.path.join(REPO, "src", "RimMandrake", "UtilityCreatures"))
sys.path.insert(0, os.path.join(REPO, "src", "RimMandrake", "Utils"))
sys.path.insert(0, os.path.join(REPO, "src", "RimMandrake", "Utils", "modcheck"))
import validation as V  # noqa: E402
import reviewmap as RM  # noqa: E402
import look_changed_labels as LC  # noqa: E402
from rimbridge_client import RimBridge, resolve_endpoint  # noqa: E402

MOD = "UtilityCreatures"
UC = "src/RimMandrake/UtilityCreatures/"


def nature_yard(b, cx, cz, animals):
    """The layout of sc_left_to_nature at (cx, cz); with animals=False the START twin (no animal)."""
    V._clear_site(b, cx - 20, cz - 20, cx + 20, cz + 20)
    V._call(b, "jawa/set_terrain_batch", ops="Soil:%s" % V._rect(cx - 18, cz - 18, cx + 18, cz + 18))
    home = (cx - 8, cz - 4, cx - 1, cz + 4)
    V._call(b, "jawa/spawn_batch", ops="Granite:%d,%d;Granite:%d,%d;Granite:%d,%d" % (cx + 4, cz - 2, cx + 4, cz - 1, cx - 4, cz + 2))
    V._call(b, "jawa/spawn_batch", ops="RM_Gravel:%d,%d,5" % (cx + 2, cz + 3))
    for pc in ((cx + 2, cz + 2), (cx - 14, cz - 14)):
        V._call(b, "jawa/flowworks_excavation_drive", x=pc[0], z=pc[1], deepenLevels=3)
    V._trees(b, [("Plant_TreeOak", x, cz + 6) for x in range(cx - 12, cx - 8)]
             + [("Plant_TreeBirch", x, cz + 8) for x in range(cx - 12, cx - 8)]
             + [("Plant_TreePoplar", cx - 16, cz + 16)])
    V._call(b, "jawa/set_terrain_batch", ops="Sand:%s" % V._rect(cx - 12, cz + 10, cx - 9, cz + 10))
    box = ["Wall:%d,%d" % (x, z) for x in range(cx - 17, cx - 14) for z in range(cz + 15, cz + 18) if (x, z) != (cx - 16, cz + 16)]
    V._call(b, "jawa/build_batch", ops=";".join(box), stuff="BlocksGranite", faction="player")
    V._trees(b, [("Plant_TreePine", x, cz - 11) for x in range(cx + 10, cx + 13)])
    fence = ["Fence:%d,%d" % (x, z) for x in range(cx + 8, cx + 15) for z in (cz - 14, cz - 8)]
    fence += ["Fence:%d,%d" % (x, z) for x in (cx + 8, cx + 14) for z in range(cz - 13, cz - 8)]
    V._call(b, "jawa/build_batch", ops=";".join(fence), stuff="WoodLog", faction="player")
    V._call(b, "jawa/build_batch", ops="PenMarker:%d,%d" % (cx + 11, cz - 13), faction="player")
    walls = ["Wall:%d,%d" % (x, z) for x in range(cx + 8, cx + 15) for z in (cz + 8, cz + 14)]
    walls += ["Wall:%d,%d" % (x, z) for x in (cx + 8, cx + 14) for z in range(cz + 9, cz + 14)]
    V._call(b, "jawa/build_batch", ops=";".join(walls), stuff="BlocksGranite", faction="player")
    V._call(b, "jawa/set_terrain_batch", ops="TileGranite:%s" % V._rect(cx + 9, cz + 9, cx + 13, cz + 13))
    V._call(b, "jawa/build_batch", ops="PenMarker:%d,%d" % (cx + 11, cz + 11), faction="player")
    V._trees(b, [("Plant_TreeOak", x, cz + 16) for x in range(cx + 9, cx + 12)])
    ring = ["Wall:%d,%d" % (x, z) for x in range(cx - 19, cx + 20) for z in (cz - 19, cz + 19)]
    ring += ["Wall:%d,%d" % (x, z) for x in (cx - 19, cx + 19) for z in range(cz - 18, cz + 19)]
    V._call(b, "jawa/build_batch", ops=";".join(ring), stuff="BlocksGranite", faction="player")
    V._home_after_builds(b, V._rect(cx - 20, cz - 20, cx + 20, cz + 20), V._rect(*home))
    cast = []
    if animals:
        for kind, x, z in (("RM_UtilityDigger", cx + 2, cz), ("RM_UtilityFeller", cx - 10, cz + 4),
                           ("RM_UtilityDigger", cx + 10, cz + 11), ("RM_UtilityFeller", cx + 12, cz + 11),
                           ("RM_UtilityDigger", cx + 10, cz - 10), ("RM_UtilityFeller", cx + 12, cz - 10)):
            cast.append(V._spawn(b, kind, x, z))
    return cast


def _handler(b, x, z, tries=8):
    """A colonist with Animals 20 and Handling at priority 1. A backstory can disable Handling while Animals stays
    settable (walk_v3 on ArchBig, 2026-12-10: 'Handling' is DISABLED for this pawn), so another colonist is spawned."""
    last = None
    for _ in range(tries):
        c = V._capable_colonist(b, x, z, "Animals")
        try:
            V._call(b, "jawa/set_work_priority", pawnId=c["sid"], workType="Handling", priority=1)
            return c
        except V.CouldNotAsk as e:
            last = e
    raise V.CouldNotAsk("no colonist of %d could take Handling: %s" % (tries, last))


def command_stations(b, wx, wz):
    V._clear_site(b, wx - 18, wz - 18, wx + 18, wz + 18)
    V._call(b, "jawa/set_terrain_batch", ops="Soil:%s" % V._rect(wx - 16, wz - 16, wx + 16, wz + 16))
    V._call(b, "jawa/set_terrain_batch", ops="TileGranite:%s" % V._rect(wx + 12, wz - 1, wx + 12, wz + 1))
    V._trees(b, [("Plant_TreeOak", x, wz + 6) for x in range(wx - 10, wx - 6)]
             + [("Plant_Berry", wx - 10, wz + 7), ("Plant_TallGrass", wx - 9, wz + 7)])
    V._call(b, "jawa/spawn_batch", ops="ChunkGranite:%d,%d" % (wx - 8, wz + 7))
    V._call(b, "jawa/build_batch", ops="Wall:%d,%d" % (wx - 7, wz + 7), stuff="BlocksGranite", faction="player")
    fence = ["Fence:%d,%d" % (x, z) for x in range(wx - 15, wx - 9) for z in (wz - 2, wz + 2)]
    fence += ["Fence:%d,%d" % (x, z) for x in (wx - 15, wx - 10) for z in range(wz - 1, wz + 2)]
    fence += ["FenceGate:%d,%d" % (wx - 12, wz + 2)]
    V._call(b, "jawa/build_batch", ops=";".join(fence), stuff="WoodLog", faction="player")
    V._call(b, "jawa/build_batch", ops="PenMarker:%d,%d" % (wx - 12, wz), faction="player")
    V._home_after_builds(b, V._rect(wx - 18, wz - 18, wx + 18, wz + 18), V._rect(wx + 4, wz - 1, wx + 4, wz + 1))
    dig = V._spawn(b, "RM_UtilityDigger", wx + 2, wz)
    dig_u = V._spawn(b, "RM_UtilityDigger", wx + 2, wz - 4)
    fel = V._spawn(b, "RM_UtilityFeller", wx - 13, wz)
    fel_u = V._spawn(b, "RM_UtilityFeller", wx - 12, wz - 6)
    V._spawn(b, "Megavole", wx, wz - 6)
    V._spawn(b, "Muffalo", wx - 3, wz - 6)
    handler = _handler(b, wx - 6, wz - 10)
    for a, tr in ((dig, "RM_Train_DigPit"), (fel, "RM_Train_ClearTrees")):
        V._call(b, "jawa/animal_train", pawn=a["sid"], trainable="Obedience", complete=True)
        V._call(b, "jawa/animal_train", pawn=a["sid"], trainable=tr, complete=True)
    for a in (dig_u, fel_u):
        V._call(b, "jawa/animal_train", pawn=a["sid"], trainable="Obedience", complete=True)
    V._ready(b, dig, fel, dig_u, fel_u)
    return {"dig": dig, "fel": fel, "dig_u": dig_u, "fel_u": fel_u, "handler": handler}


def main(argv):
    names = argv[1:]
    if not names:
        print("usage: walk_save.py <save name> [<second save name>]")
        return 2
    host, port, token = resolve_endpoint()
    with RimBridge(host, port, token) as b:
        S = V.Scene("walk", b)
        fm = V._fresh_map(b)
        V._calm(S)
        V._hold_home_colonists(S)
        cx, cz, _ = V._map_centre(b)                 # nature AFTER at the centre + 40; its START twin 70 south
        after = nature_yard(b, cx, cz, animals=True)
        sids = [a["sid"] for a in after]
        for _ in range(24):                          # two game days, every cast animal fed (not about needs)
            V._protect_colony(b, sids)
            V._advance(b, 5000)
        nature_yard(b, cx, cz - 70, animals=False)  # stage START on the final paused tick
        wx, wz = cx - 80, cz                         # the command stations, west of the centre
        cast = command_stations(b, wx, wz)
        for p in S.notes.get("home_colonists_drafted", []):
            V._call(b, "jawa/set_draft", pawnId=p, drafted=False)
        signs_after = V._signs(b)

        cells = [
            {"key": "N1", "name": "Left to nature", "inputs": [UC + "Source", UC + "Defs", UC + "validation.py"]},
            {"key": "C1", "name": "Clear trees", "inputs": [UC + "Source", UC + "Defs"]},
            {"key": "C2", "name": "Dig a pit", "inputs": [UC + "Source", UC + "Defs"]},
            {"key": "C3", "name": "Refused at the drag", "inputs": [UC + "Source/Kernel/RM_OrderKernel.cs", UC + "Source/RM_CompUtilityCreature.cs"]},
            {"key": "C4", "name": "The button and the Animals tab", "inputs": [UC + "Source/Kernel/RM_GizmoRuleKernel.cs", UC + "Defs/TrainableDefs"]},
            {"key": "S1", "name": "Mod Settings", "inputs": [UC + "Source/UtilityCreaturesMod.cs"]},
        ]
        lab = LC.label_cells(MOD, cells)
        L = lambda key, name: LC.sign_name(name, (lab.get("labels") or {}).get(key))  # noqa: E731
        ops = [
            RM.sign_book(cx - 6, cz - 16, "N1", L("N1", "Left to nature AFTER"),
                         clause="Two game days of the animals' own natures, nothing ordered.",
                         look="Pits outside the home area, mined rock, the pit by the gravel raised; felled oaks and birches, saplings of those kinds only (none on the sand strip, no poplar); each changed cell's inspect line names the animal; the pens.",
                         do="Mouse over a changed cell and an animal; read the inspect lines.",
                         decide="Does each nature feel like the animal's own, and do the pens hold it (the tiled pen changes nothing; the wild pen only inside its fence)?"),
            RM.sign_book(cx - 6, cz - 86, "N1", L("N1", "Left to nature START"),
                         clause="The same yard as it stood before any tick: no animal, so nothing has changed here.",
                         look="Compare with N1 AFTER, 70 cells north.", do="Look only.", decide="Is the before/after difference what the natures did?"),
            RM.sign_book(wx - 12, wz + 4, "C1", L("C1", "Clear trees"),
                         clause="A trained feller in its pen; a stand of four oaks with a berry bush, tall grass, a chunk and a wall in it.",
                         look="The feller leaves through the gate, fells each oak, leaves the rest, then a handler ropes it back.",
                         do="Select the feller, press its command button, drag over the stand (the bush, grass, chunk and wall included).",
                         decide="Is one drag one clearing, done far faster than a colonist, and is the wood right?"),
            RM.sign_book(wx + 4, wz + 3, "C2", L("C2", "Dig a pit"),
                         clause="A trained digger beside open soil; the left column of the plot is in the home area.",
                         look="It digs every cell of the drag to the colonist dig depth, home column included, with spoil beside it, then stands free.",
                         do="Select the digger, press its command button, drag a 2x3 box over the plot.",
                         decide="Is it a big, rough job done fast, and does a meal or a nap give it up with a reason?"),
            RM.sign_book(wx + 11, wz + 3, "C3", L("C3", "Refused at the drag"),
                         clause="Soil beside stone tiles; bare ground; an untrained digger (no command button).",
                         look="A reason on screen at once, the animal does not move, nothing is dug.",
                         do="Drag the trained digger over soil and tiles together; drag the feller over bare ground.",
                         decide="Is each reason clear at the click?"),
            RM.sign_book(wx - 2, wz - 8, "C4", L("C4", "The button and the Animals tab"),
                         clause="Trained digger and feller, an untrained pair, a megavole and a muffalo.",
                         look="Only the trained pair shows the command button; the new trainable's column sits after Guard on the Animals tab, offered to the two species only.",
                         do="Select each animal; open the Animals tab.", decide="Are the button and the column where you expect them?"),
            RM.sign_book(wx, wz - 13, "S1", L("S1", "Mod Settings"),
                         clause="Options > Mod Settings > Utility Creatures.",
                         look="The commands switch, each nature's switch and frequency, the command work speed, at the shipped defaults.",
                         do="Open the page; switch things off and back.", decide="Is every switch plain, and the defaults right?"),
        ]
        if lab.get("notes"):
            ops.append(RM.sign_book(wx, wz - 15, "NOTES", "Removed since your last look", clause=" / ".join(lab["notes"])))
        placed = RM.place_signs(V_LiveWrap(b), ops)
        results = []
        for name in names:
            parked = park_old(_saves_dir(), name, time.strftime("%Y%m%d_%H%M%S"))
            if parked:
                print("an earlier %s moved aside to %s" % (name, parked), flush=True)
            res = RM.save_keeper(V_LiveWrap(b), name, saves=_saves_dir(), signs=ops)
            results.append(res)
            if res.get("ok"):
                LC.record(MOD, name, cells)
        print(json.dumps({"fresh_map": fm, "after_cast": [a["sid"] for a in after], "command_cast": {k: v["sid"] for k, v in cast.items()},
                          "nature_signs": len(signs_after), "placed": placed.get("count") if isinstance(placed, dict) else placed,
                          "labels": lab, "saves": results, "stations": {"N1_after": [cx, cz], "N1_start": [cx, cz - 70], "commands": [wx, wz]}},
                         indent=1, default=str))
        return 0 if all(r.get("ok") for r in results) else 1


class V_LiveWrap(object):
    """reviewmap's helpers call B.call(tool, **kw); the RimBridge client takes (tool, params)."""

    def __init__(self, b):
        self.b = b

    def call(self, tool, **kw):
        return self.b.call(tool, kw)


def park_old(saves, name, stamp):
    """Move a keeper NAME.rws left by an earlier rebuild aside to NAME_before_<stamp>.rws: save_keeper refuses a name in
    use, and walk_stage.json's rebuild runs this script under the same name each time. -> the new path, or None."""
    old = os.path.join(saves, name + ".rws")
    if not os.path.exists(old):
        return None
    new = os.path.join(saves, "%s_before_%s.rws" % (name, stamp))
    os.rename(old, new)
    return new


def _saves_dir():
    """The game's Saves folder, as reviewmap.saves_stat reads it (Windows side under python.exe). A named game
    (`game_instance.py env ArchSmall` exports RM_GAME_USERDATA, carried by WSLENV) keeps its own Saves; USERPROFILE's
    LocalLow is ArchBig's, so a save on ArchSmall was stat'ed in the wrong folder (visit 3, 2026-12-11)."""
    own = os.environ.get("RM_GAME_USERDATA")
    if own:
        return os.path.join(own, "Saves")
    return os.path.join(os.environ.get("USERPROFILE", ""), "AppData", "LocalLow", "Ludeon Studios", "RimWorld by Ludeon Studios", "Saves")


if __name__ == "__main__":
    sys.exit(main(sys.argv))
