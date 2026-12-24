#!/usr/bin/env python3
"""selftest_every_list_mods.py - every list a game of ours loads holds South Draws Front (owner, 2026-12-22: large plants and
animals sorted "in our entire game"). Offline: made-up installs and lists, and the real source files. Each check names the list
that would load without the sort."""
import json
import os
import re
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
sys.path.insert(0, HERE)
import every_list_mods as E  # noqa: E402
import game_instance as GI  # noqa: E402
import modset_builder as MB  # noqa: E402
import small_list as SL  # noqa: E402

fails = []


def check(name, ok, detail=""):
    print(("ok   " if ok else "FAIL ") + name + ("" if ok else "  %s" % (detail,)))
    if not ok:
        fails.append(name)


def about(path, pid):
    os.makedirs(os.path.join(path, "About"), exist_ok=True)
    with open(os.path.join(path, "About", "About.xml"), "w", encoding="utf-8") as f:
        f.write("<ModMetaData><packageId>%s</packageId></ModMetaData>" % pid)


def listing(path, ids, tail="\n  "):
    with open(path, "w", encoding="utf-8") as f:
        f.write("<ModsConfigData>\n  <version>1.7.5041 rev1065</version>\n  <activeMods>%s%s</activeMods>\n  <knownExpansions>\n"
                "    <li>ludeon.rimworld.royalty</li>\n  </knownExpansions>\n</ModsConfigData>\n" % (
                    "".join("\n    <li>%s</li>" % i for i in ids), tail))


def active(path):
    import modlist_swap
    return [x.lower() for x in modlist_swap.active_ids(path)] if hasattr(modlist_swap, "active_ids") else [
        li.text.strip().lower() for li in __import__("xml.etree.ElementTree", fromlist=["x"]).parse(path).getroot().find("activeMods")]


def main():
    south = E.SOUTH
    # the mod itself
    src = os.path.join(REPO, "src", "RimMandrake", E.EVERY[south])
    check("the mod is in the source, with its built DLL", E._package_id(src) == south
          and os.path.isfile(os.path.join(src, "Assemblies", "SouthDrawsFront.dll")), src)

    # every tier, so every small_list.json, joint walk and testq job
    ids = [MB.CORE, MB.HARMONY, MB.BRIDGE, MB.ZOOM, MB.CHARACTER_EDITOR, MB.CHERRY, "mandrake.rm.gimmesomeslack", south] + list(MB.DLC_IDS)
    inst = {p: {"packageId": p, "name": p, "deps": [], "after": [], "before": [], "dir": "/x/" + p} for p in ids}
    bare = sorted(t for t in MB.TIERS if south not in MB.resolve_tier(t, inst)[0])
    check("every tier of modset_builder resolves with South Draws Front (%d tiers)" % len(MB.TIERS), not bare, bare[:5])
    check("...and a tier built from its name", south in MB.resolve_tier("mods__mandrake_rm_gimmesomeslack", inst)[0])
    good = ["ludeon.rimworld", *SL.DLC, SL.ZOOMS[0], SL.CHARACTER_EDITOR, SL.CHERRY]
    f = SL.judge({}, None, good, {}, set(), frozenset())[0]
    check("small_list.py fails a list without it, with the repair", len(f) == 1 and south in f[0] and "--mod SouthDrawsFront" in f[0], f)
    check("...and passes the list with it", not SL.judge({}, None, good + [south], {}, set(), frozenset())[0])
    for m in SL.mods_with_lists(REPO):
        sp = json.load(open(SL.spec_path(REPO, m), encoding="utf-8"))
        if "packages" in sp:
            check("%s's small_list.json names it among its packages" % m, south in sp["packages"])
    check("the whole list names it", south in SL.full_list(REPO))

    # the list of the coming load, whoever wrote it
    with tempfile.TemporaryDirectory() as d:
        game, cfg = os.path.join(d, "game"), os.path.join(d, "ModsConfig.xml")
        about(os.path.join(game, "Mods", "SouthDrawsFront"), "Mandrake.RM.SouthDrawsFront")
        run_list = ["brrainz.harmony", "ludeon.rimworld", "brrainz.rimbridgeserver", "mandrake.rm.greentide"]
        for tail in ("\n  ", ""):
            listing(cfg, run_list, tail)
            ok, said = E.ensure(cfg, game)
            check("a run's own list gets it at the end, its order kept (tail %r)" % tail, ok and active(cfg) == run_list + [south] and south in said,
                  (said, active(cfg)))
        text = open(cfg, encoding="utf-8").read()
        check("...the expansions list and the version stand", text.count("ludeon.rimworld.royalty") == 1 and "1.7.5041 rev1065" in text)
        before = os.stat(cfg).st_mtime_ns
        check("a list that holds it is not written again", E.ensure(cfg, game) == (True, "") and os.stat(cfg).st_mtime_ns == before)
        listing(cfg, ["ludeon.rimworld"])
        check("a list without Harmony is left alone", E.ensure(cfg, game)[0] and active(cfg) == ["ludeon.rimworld"])
        listing(cfg, run_list)
        ok, said = E.ensure(cfg, os.path.join(d, "bare"))
        check("a game without the mod: the list is not changed and the line says so", not ok and "NOT INSTALLED" in said and active(cfg) == run_list, said)
        ok, said = E.ensure(os.path.join(d, "none.xml"), game)
        check("an unreadable list is COULD NOT LOOK, never a crash", not ok and "COULD NOT LOOK" in said, said)

        # the old face mods (user card 2026-12-23: "Now"): a list copied from a savegame still names them
        face = ["brrainz.harmony", "ludeon.rimworld", "Nals.FacialAnimation_steam", "lazyfridaystudio.genesexpandedeyes",
                "sd.fa.geneticheadsbiotech", "mlie.advancedbiomes", south]
        for tail in ("\n  ", ""):
            listing(cfg, face, tail)
            ok, said = E.ensure(cfg, game)
            check("the launch takes the old face mods out of a list and names them; every other mod keeps its place (tail %r)" % tail,
                  ok and active(cfg) == [face[0], face[1], face[3], face[5], south] and "nals.facialanimation" in said, (said, active(cfg)))
        listing(cfg, ["ludeon.rimworld", "nals.facialanimation"])
        check("...also out of a list without Harmony", E.ensure(cfg, game)[0] and active(cfg) == ["ludeon.rimworld"])

        # a tier swap (its list written by a tool that did not know the mod) still goes back after the launch added the line
        books = os.path.join(d, "books")
        listing(cfg, ["brrainz.harmony", "ludeon.rimworld"])
        first = open(cfg, "rb").read()
        MB.take_before_copy(cfg, os.path.join(books, "seat.b"), "t")
        listing(cfg, run_list)
        MB.record_tier_written(cfg, os.path.join(books, "seat.b"))
        E.ensure(cfg, game, books)
        try:
            MB.restore_before(cfg, os.path.join(books, "seat.b"))
            said = ""
        except MB.RestoreRefused as e:
            said = str(e)
        check("modset_builder --restore puts the first list back after the launch added the mod", open(cfg, "rb").read() == first, said)

        listing(cfg, run_list)
        old = GI.mods_config, GI.game_dir, GI.stamp_list
        GI.mods_config, GI.game_dir, GI.stamp_list = (lambda n=None: cfg), (lambda n=None: game), (lambda *_a: "; stamped")
        try:
            said = GI.launch_stamp("b")
        finally:
            GI.mods_config, GI.game_dir, GI.stamp_list = old
        check("game_instance.launch puts it in the list that the load reads", south in active(cfg) and said.endswith("; stamped"), said)
        listing(cfg, run_list)
        r = subprocess.run([sys.executable, os.path.join(HERE, "every_list_mods.py"), "ensure", cfg, game], capture_output=True, text=True)
        check("the command rw_game.sh runs does the same", r.returncode == 0 and south in active(cfg), r.stdout + r.stderr)
    launch = open(os.path.join(HERE, "game_instance.py"), encoding="utf-8").read()
    body = launch[launch.index("\ndef launch("):launch.index("\ndef launch_stamp(")]
    check("each start of game_instance.launch (ArchBig, a named game, a game on another machine) passes that step",
          body.count("launch_stamp(name)") == 3)
    rw = open(os.path.join(REPO, "infrastructure", "stevedesktop", "rw_game.sh"), encoding="utf-8").read()
    up = rw[rw.index("\nup() {"):rw.index("\n# A fresh or reset save-data folder")]
    check("rw_game.sh runs it before it starts game a", 0 < up.find("every_list_mods.py") < up.find("Start-Process -FilePath"))

    # a save or a row from before the mod came stands: it leaves nothing in a save
    old_scan = SL.resolve
    SL.resolve = lambda *_a: (good + [south], [])
    try:
        with tempfile.TemporaryDirectory() as root:
            os.makedirs(os.path.dirname(SL.spec_path(root, "A")))
            json.dump({"tier": "x"}, open(SL.spec_path(root, "A"), "w"))
            check("a walk save staged before the mod still fits its small list", SL.walk_save_why(root, "A", good, installed={}) is None)
            check("...and a save that lacks another mod does not", SL.walk_save_why(root, "A", good[:-1], installed={}) is not None)
    finally:
        SL.resolve = old_scan
    check("no tier names it by hand", not re.search(r'"mandrake\.rm\.southdrawsfront"', open(os.path.join(HERE, "modset_builder.py"), encoding="utf-8").read()))
    print(("FAIL: %d check(s)" % len(fails)) if fails else "PASS: every list holds South Draws Front")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
