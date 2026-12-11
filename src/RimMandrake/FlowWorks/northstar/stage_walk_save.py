#!/usr/bin/env python3
"""stage_walk_save.py NAME OUT_DIR -- build the FlowWorks walk map on the calm test site and save it as NAME.

The one `run` step of the rebuild in design/concepts/FlowWorks/version/walk_stage.json (it replaces visit 4's stage_walk.sh).
walk_stage.py runs it in Windows python (the bridge phase's interpreter), so walk_map.py's bridge calls reach the game.

  1. The calm site save RM_TestSite_calm_v3 (250 x 250, no hostile faction) is copied to a disposable name,
     FW_WALKBASE_<NAME>, in the aimed game's Saves (copied in first from ArchBig's Saves, where the site saves are
     registered, when that game has none). A fresh quicktest map is no base: it came up in a biome where water draws
     wrong, which walk_map.py refuses (visit 4, 2026-12-07).
  2. walk_map.py --load <that copy> runs inside save_guard.py (--current-slot none: the game holds no keeper), so a
     save_game that writes the wrong slot can only hit the copy, and every keeper is checked unchanged afterwards.
  3. The copy is deleted, whatever the outcome.

Exit: walk_map.py's (0 staged and saved; 1 staged with notes that say a thing was not done; 3, 4, 5 refused or no map),
or 2 when the calm site save is in no Saves folder (could not look, not a fault of the map).
"""
import os
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
UTILS = os.path.join(HERE, "..", "..", "Utils")
if UTILS not in sys.path:
    sys.path.insert(0, UTILS)
CALM = "RM_TestSite_calm_v3"


def calm_sources(saves, a_saves):
    """-> [path] of the calm site save, in this game's Saves first, then ArchBig's (pure)."""
    return [os.path.join(d, CALM + ".rws") for d in (saves, a_saves)]


def park_old(saves, name, stamp):
    """Move a save NAME.rws left by an earlier rebuild aside to NAME_before_<stamp>.rws, so the guard never meets a name in use
    (it admits no overwrite) and the earlier map stays. -> the new path, or None when there was none."""
    old = os.path.join(saves, name + ".rws")
    if not os.path.exists(old):
        return None
    new = os.path.join(saves, "%s_before_%s.rws" % (name, stamp))
    os.rename(old, new)
    return new


def main(argv):
    if len(argv) != 2:
        print("usage: stage_walk_save.py NAME OUT_DIR")
        return 2
    name, out = argv
    import game_instance
    from game_paths import SAVES
    src = next((p for p in calm_sources(SAVES, game_instance.a_saves_dir()) if os.path.exists(p)), None)
    if src is None:
        print("COULD NOT LOOK: the calm site save %s.rws is in no Saves folder (%s, %s)" % (CALM, SAVES, game_instance.a_saves_dir()))
        return 2
    import time
    parked = park_old(SAVES, name, time.strftime("%Y%m%d_%H%M%S"))
    if parked:
        print("an earlier %s moved aside to %s" % (name, parked), flush=True)
    base = "FW_WALKBASE_%s" % name
    dst = os.path.join(SAVES, base + ".rws")
    if os.path.exists(dst):
        os.remove(dst)                                  # a crashed earlier run's copy
    try:
        shutil.copyfile(src, dst)
        print("calm site %s -> %s" % (src, dst), flush=True)
        py = sys.executable
        argv = [py, "-u", os.path.join(UTILS, "save_guard.py"), "run", "--current-slot", "none", "--target", name, "--",
                py, "-u", os.path.join(HERE, "walk_map.py"), "--load", base, "--out", out, "--save-name", name]
        return subprocess.run(argv).returncode
    finally:
        if os.path.exists(dst):
            os.remove(dst)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
