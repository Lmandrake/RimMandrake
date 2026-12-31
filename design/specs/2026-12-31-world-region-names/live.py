#!/usr/bin/env python3
"""live.py - the two steps of a stamp of the names that need the running game. Page: boundary.md beside this file.

    live.py copy <game> <save> <new name> <folder>   copy the save to the new name, load the copy, and dump its planet to <folder>/planet
    live.py load <game> <save>                       load a save as it is

Neither writes a save that is there: `copy` refuses a new name that exists. The caller holds the game (game_lock.py).
The whole stamp of a save of the planet, with the game up on the mods of the planet (modset_builder.py --tier worldmap):

    live.py copy <game> <save> <working name> <folder>
    stamp_names.py <folder>/planet <list.jsonl> --base <save>
    python3 src/RimMandrake/Utils/maptable/cli.py replay <list.jsonl> --save-as <small name> --game <game>
    python3 src/RimMandrake/Utils/maptable/carry.py <the full save.rws> <small name.rws> <a new name.rws>

Exit 0 done, 2 the game did not do it (the line says why).
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
UTILS = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(HERE))), "src", "RimMandrake", "Utils")
sys.path[:0] = [os.path.join(UTILS, "maptable"), UTILS]


def main(argv=None):
    a = list(sys.argv[1:] if argv is None else argv)
    if not ((len(a) == 5 and a[0] == "copy") or (len(a) == 3 and a[0] == "load")):
        print(__doc__)
        return 2
    import cli                      # before use_game: that puts the folder of rimflow, which has a cli of its own, in front
    import edits as E
    import game as G
    G.use_game(a[1])
    try:
        if a[0] == "copy":
            os.makedirs(a[4], exist_ok=True)
            with G.Game(folder=a[4]) as g:
                cli.load_copy(g, a[2], a[3])
                p = g.dump("planet")
                print("loaded %s, a copy of %s; its planet (%d tiles, %d names of regions) is in %s" % (
                    a[3], a[2], len(p.tiles), len(p.regions), os.path.join(a[4], "planet")))
        else:
            with G.Game() as g:
                g.to_menu()
                g.call("rimworld/load_game_ready", saveName=a[2], ignoreModCompatibility=True)
                g.look(altitude=cli.GLOBE)
                print("loaded %s: %d names of regions" % (a[2], len(g.regions())))
    except (G.GameSays, E.Refused) as error:
        print("NOT DONE: %s" % error)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
