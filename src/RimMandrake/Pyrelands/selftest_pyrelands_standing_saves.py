#!/usr/bin/env python3
"""Every Pyrelands live scene loads its own standing save (his order of 2026-12-14 11:14 PM: "move to saved maps that are
tightly controlled for testing purposes for all future tests"; design/RimMandrake/standing_rulings.md §A saved test map
stands until a reason changes it).

Offline. Reads the route's Pyrelands manifest, design/concepts/Pyrelands/version/live_plan.md, design/concepts/Pyrelands/version/range_saves.json and
src/RimMandrake/Utils/scene_sitting_run.py (the route that reloads the site before each scene):
  * every scene of the route is a scene of the live plan and a bay of exactly one standing save;
  * every standing save is a Pyrelands site save that northstar_site.py can load (NS_Pyrelands_site_<k>_<fp12>_<tag>);
  * the route's reload command for a scene names that scene's save (a quiet scene gets the quiet save, a census scene
    the natural site), and a scene with no bay keeps the registered site.

The danger it guards: Steve1 2026-12-14, the route reloaded one save, the natural site with 33 wild animals, 11 of them
predators, before every scene; a scene ran amid the biome's wild cast though it reads none of it, and a run that
skipped the reload ran on the map the last scene left (stranded colonists, UNMEASURED rows).

  python3 <this file>     exit 0 = PASS, 1 = FAIL
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, "..", "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "src", "RimMandrake", "Utils"))
import scene_sitting_run as R  # noqa: E402

FAILS = []


def check(what, ok, got=None):
    print("%s  %s%s" % ("ok  " if ok else "FAIL", what, "" if ok else " -- %r" % (got,)))
    if not ok:
        FAILS.append(what)


def main():
    scenes = [row[1] for row in R.MANIFEST["Pyrelands"]]   # the scenes the route reloads the site for
    plan = open(os.path.join(ROOT, "design", "concepts", "Pyrelands", "version", "live_plan.md"), encoding="utf-8").read()
    stray = [s for s in scenes if s.startswith("sc_") and s not in plan]
    # the route named sc_grass_regreens, a scene the live plan, scenes.json and the test table call sc_grass_regrows
    check("every sc_ scene of the route is a scene of the live plan (the route names no stale scene)", not stray, stray)
    doc = json.load(open(os.path.join(ROOT, "design", "concepts", "Pyrelands", "version", "range_saves.json"),
                         encoding="utf-8"))
    owner = {}
    for row in doc["saves"]:
        for b in row.get("bays") or []:
            owner.setdefault(b["name"], []).append(row["save"])
    check("scenes.json names scenes (the reader can see them)", len(scenes) > 10, len(scenes))
    loose = [s for s in scenes if len(owner.get(s, [])) != 1]
    check("every scene is a bay of exactly one standing save", not loose, [(s, owner.get(s)) for s in loose])
    prefix = R.site_prefix("Pyrelands")
    check("every standing save is a site save northstar_site.py loads (%s<tag>)" % prefix,
          all(r["save"].startswith(prefix) for r in doc["saves"]), [r["save"] for r in doc["saves"]])
    for sid in scenes:
        cmd = R.pre_for("Pyrelands", sid, ROOT)
        tag = cmd[cmd.index("--tag") + 1]
        want = owner.get(sid, [prefix + "?"])[0][len(prefix):]
        check("the route reloads %s's own save (%s)" % (sid, want), tag == want, tag)
    cmd = R.pre_for("Pyrelands", "sc_no_such_scene", ROOT)
    check("a scene with no bay keeps the registered site (v030)", cmd[cmd.index("--tag") + 1] == "v030", cmd)
    check("a quiet scene and a census scene get different saves (the reader is not blind to the bay)",
          R.pre_for("Pyrelands", "sc_three_skies", ROOT) != R.pre_for("Pyrelands", "sc_populations", ROOT))
    print("PASS" if not FAILS else "FAIL: %d" % len(FAILS))
    return 0 if not FAILS else 1


if __name__ == "__main__":
    sys.exit(main())
