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


def mod(root, folder, pid, xml="<Defs/>", dll=b"D"):
    d = os.path.join(root, folder)
    about(d, pid)
    os.makedirs(os.path.join(d, "Content", "Defs"), exist_ok=True)
    os.makedirs(os.path.join(d, "Assemblies"), exist_ok=True)
    with open(os.path.join(d, "Content", "Defs", "a.xml"), "w", encoding="utf-8") as f:
        f.write(xml)
    with open(os.path.join(d, "Assemblies", folder + ".dll"), "wb") as f:
        f.write(dll)
    return d


def biome_lists():
    """Owner, 2026-12-25: "I think every biome tester map should just have Huge Things from now on, ok? It's fundamental to Baroque
    Biomes." A list that loads a mod of ours with a BiomeDef loads Huge Things, whoever wrote the list."""
    huge, biome = E.HUGE, "<Defs><BiomeDef><defName>B</defName></BiomeDef></Defs>"
    with tempfile.TemporaryDirectory() as d:
        game, cfg, mods = os.path.join(d, "game"), os.path.join(d, "ModsConfig.xml"), os.path.join(d, "game", "Mods")
        mod(mods, "SouthDrawsFront", E.SOUTH)
        mod(mods, "HugeThings", "Mandrake.RM.HugeThings", dll=b"OLD")
        mod(mods, "Swamp", "mandrake.rm.swamp", biome)
        mod(mods, "Kit", "mandrake.rm.kit", "<Defs><ThingDef/></Defs>")
        mod(mods, "Theirs", "other.biome", biome)
        head = ["brrainz.harmony", "ludeon.rimworld", "ludeon.rimworld.odyssey", "brrainz.rimbridgeserver"]
        listing(cfg, head + ["mandrake.rm.kit", "mandrake.rm.swamp"])
        ok, said = E.ensure(cfg, game, source=None)
        check("a run's list with a biome gets Huge Things before our mods, after the game's own",
              ok and active(cfg) == head + [huge, "mandrake.rm.kit", "mandrake.rm.swamp", E.SOUTH] and huge in said, (said, active(cfg)))
        before = os.stat(cfg).st_mtime_ns
        check("...and the next start changes nothing", E.ensure(cfg, game, source=None) == (True, "") and os.stat(cfg).st_mtime_ns == before)
        listing(cfg, head + ["mandrake.rm.swamp", "neku.largepawns"])
        E.ensure(cfg, game, source=None)
        check("Huge Things stands after Large Pawns, which its About.xml asks for",
              active(cfg)[-3:] == ["neku.largepawns", huge, E.SOUTH], active(cfg))
        listing(cfg, head + ["mandrake.rm.swamp", huge, E.SOUTH])
        E.ensure(cfg, game, source=None)
        check("a list whose run placed it keeps the run's place", active(cfg) == head + ["mandrake.rm.swamp", huge, E.SOUTH], active(cfg))
        for pids, what in ((["mandrake.rm.kit"], "a list with no biome of ours"), (["other.biome"], "a list with a stranger's biome")):
            listing(cfg, head + pids)
            E.ensure(cfg, game, source=None)
            check("%s stays without it" % what, huge not in active(cfg), active(cfg))
        commented = ("\n    <!-- <li>nals.facialanimation</li> -->"
                     "\n    <!-- <li>neku.largepawns</li> -->\n  ")
        listing(cfg, head + ["mandrake.rm.swamp"], tail=commented)
        ok, said = E.ensure(cfg, game, source=None)
        body_text = open(cfg, encoding="utf-8").read()
        check("commented-out mods in activeMods stay comments; Huge Things and South Draws Front land active outside them",
              ok and active(cfg) == head + [huge, "mandrake.rm.swamp", E.SOUTH]
              and "nals.facialanimation" not in said
              and "<!-- <li>nals.facialanimation</li> -->" in body_text
              and "<!-- <li>neku.largepawns</li> -->" in body_text, (said, active(cfg), body_text))
        before = os.stat(cfg).st_mtime_ns
        check("...and a list with trailing comments is unchanged on the next start",
              E.ensure(cfg, game, source=None) == (True, "") and os.stat(cfg).st_mtime_ns == before)
        block_comment = ("\n    <!-- <li>%s</li> -->"
                         "\n    <!-- <li>%s</li> -->"
                         "\n    <!--\n      <li>nals.facialanimation</li>\n      <li>neku.largepawns</li>\n    -->\n  ") % (huge, E.SOUTH)
        listing(cfg, head + ["mandrake.rm.swamp"], tail=block_comment)
        ok, said = E.ensure(cfg, game, source=None)
        body_text = open(cfg, encoding="utf-8").read()
        check("commented-out required mods and multi-line comment blocks stay comments while Huge Things and South Draws Front land active",
              ok and active(cfg) == head + [huge, "mandrake.rm.swamp", E.SOUTH]
              and "nals.facialanimation" not in said
              and ("<!-- <li>%s</li> -->" % huge) in body_text
              and ("<!-- <li>%s</li> -->" % E.SOUTH) in body_text
              and "<!--\n      <li>nals.facialanimation</li>\n      <li>neku.largepawns</li>\n    -->" in body_text,
              (said, active(cfg), body_text))
        before = os.stat(cfg).st_mtime_ns
        check("...and a list with commented required mods and multi-line comments is unchanged on the next start",
              E.ensure(cfg, game, source=None) == (True, "") and os.stat(cfg).st_mtime_ns == before)

        # the current build goes with it: on 2026-12-25 every game held an older Huge Things than the source
        repo = os.path.join(d, "repo")
        src = mod(repo, "HugeThings", huge, dll=b"NEW")
        os.makedirs(os.path.join(src, "Source"))
        dll = os.path.join(mods, "HugeThings", "Assemblies", "HugeThings.dll")
        listing(cfg, head + ["mandrake.rm.swamp"])
        ok, said = E.ensure(cfg, game, source=repo)
        check("the build that the step adds is the source's, without its Source folder", ok and open(dll, "rb").read() == b"NEW"
              and "build" in said and not os.path.exists(os.path.join(mods, "HugeThings", "Source")), said)
        with open(dll, "wb") as f:
            f.write(b"A RUN'S OWN")
        listing(cfg, head + [huge, "mandrake.rm.swamp"])
        E.ensure(cfg, game, source=repo)
        check("a build whose list names it was put there by the run: it stays", open(dll, "rb").read() == b"A RUN'S OWN")
        import shutil
        os.makedirs(os.path.join(mods, "HugeThings", "Textures"))
        open(os.path.join(mods, "HugeThings", "Textures", "a.png"), "w").close()
        listing(cfg, head + ["mandrake.rm.swamp"])
        mod(repo, "HugeThings", huge, dll=b"NEWER")
        E.ensure(cfg, game, source=repo)
        check("a source without pictures (a slim clone) leaves the game's pictures there",
              open(dll, "rb").read() == b"NEWER" and os.path.isfile(os.path.join(mods, "HugeThings", "Textures", "a.png")))
        bare = os.path.join(d, "frozen_tools")
        os.makedirs(bare)
        check("frozen tools that hold no mod take the build from the machine's bench clone",
              E.source_of([bare, repo]) == repo and E.source_of([bare]) is None)
        mod(repo, "HugeThings", huge, dll=b"NEW")
        shutil.rmtree(os.path.join(mods, "HugeThings"))
        listing(cfg, head + ["mandrake.rm.swamp"])
        ok, said = E.ensure(cfg, game, source=None)
        check("a biome list in a game without Huge Things says so with the repair", not ok and "HugeThings" in said and "deploy_custom_mods.py" in said, said)
        listing(cfg, head + ["mandrake.rm.swamp"])
        ok, said = E.ensure(cfg, game, source=repo)
        check("when Huge Things is absent from the game, the step installs the source's build and activates it",
              ok and active(cfg) == head + [huge, "mandrake.rm.swamp", E.SOUTH]
              and open(dll, "rb").read() == b"NEW" and "build" in said, (said, active(cfg)))

        inst = {p: {"packageId": p, "name": p, "deps": [], "after": [], "before": ["mandrake.rm.swamp"] if p == huge else [],
                    "dir": os.path.join(mods, f)} for p, f in (
            (MB.CORE, "x"), (MB.HARMONY, "x"), (MB.BRIDGE, "x"), (MB.ZOOM, "x"), ("mandrake.rm.gimmesomeslack", "x"), (E.SOUTH, "SouthDrawsFront"),
            (huge, "HugeThings"), ("mandrake.rm.swamp", "Swamp"), ("mandrake.rm.kit", "Kit"))}
        got = MB.resolve_tier("mods__mandrake_rm_swamp", inst)[0]
        check("a tier with a biome holds Huge Things, in front of the biome", huge in got and got.index(huge) < got.index("mandrake.rm.swamp"), got)
        check("a tier with no biome does not", huge not in MB.resolve_tier("mods__mandrake_rm_kit", inst)[0])
        good = ["ludeon.rimworld", *SL.DLC, SL.ZOOMS[0], SL.CHARACTER_EDITOR, SL.CHERRY, E.SOUTH, "mandrake.rm.swamp"]
        f = SL.judge({}, None, good, inst, set(), frozenset())[0]
        check("small_list.py fails a biome's list without it, with the repair", len(f) == 1 and huge in f[0] and "--mod HugeThings" in f[0], f)
        check("...and passes it with it", not SL.judge({}, None, good + [huge], inst, set(), frozenset())[0])
    src = os.path.join(REPO, "src", "RimMandrake", "HugeThings")
    check("Huge Things is in the source, with its built DLL", E._package_id(src) == huge and os.path.isfile(os.path.join(src, "Assemblies", "RM_HugeThings.dll")))
    check("the real biome folders read as biomes, the engine folder does not",
          E.holds_biome(os.path.join(REPO, "src", "RimMandrake", "Greentide")) and not E.holds_biome(src))


def walk_lists():
    """The look of the interface is in each list that he walks, in front of our mods, and in no other list."""
    skin = "mandrake.rut.menushell"
    with tempfile.TemporaryDirectory() as d:
        game, cfg = os.path.join(d, "game"), os.path.join(d, "ModsConfig.xml")
        walk = ["brrainz.harmony", "ludeon.rimworld", "ludeon.rimworld.odyssey", "mandrake.rm.flowworks", "mandrake.rm.greentide"]
        listing(cfg, walk)
        ok, said = E.ensure_walk(cfg, game)
        check("a game without the Menu Shell: the list stays, and the line says what he misses",
              not ok and "plain windows" in said and active(cfg) == walk, (ok, said, active(cfg)))
        mod(os.path.join(game, "Mods"), "MenuShell", skin)
        r = subprocess.run([sys.executable, os.path.join(HERE, "every_list_mods.py"), "walk", cfg, game], capture_output=True, text=True)
        check("a walk's list gets the look in front of our first mod", r.returncode == 0 and active(cfg) == walk[:3] + [skin] + walk[3:],
              (r.stdout + r.stderr, active(cfg)))
        before = os.stat(cfg).st_mtime_ns
        check("...and a second start writes nothing", E.ensure_walk(cfg, game) == (True, "") and os.stat(cfg).st_mtime_ns == before)
        listing(cfg, ["ludeon.rimworld"])
        ok, said = E.ensure_walk(cfg, game)
        check("a list without Harmony stays", ok and active(cfg) == ["ludeon.rimworld"], said)
        listing(cfg, walk)
        E.ensure(cfg, game)
        check("a list that is not a walk does not get the look", skin not in active(cfg), active(cfg))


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

        # HARNESS_REPAIR_CAUSE_3A38C661_4: modcheck compose_test_list runs every_list_mods.ensure so its composed
        # list matches what game_instance.launch / rw_game.sh loads (no stale_load on mandrake.rm.southdrawsfront).
        sys.path.insert(0, os.path.join(HERE, "modcheck"))
        import runner as MR  # noqa: E402
        toy = "mandrake.rm.toy"
        listing(cfg, run_list)
        added = MR.compose_test_list([toy], config_path=cfg, zoom_installed=False, install_dir=game)
        check("modcheck compose_test_list adds South Draws Front when installed",
              south in active(cfg) and toy in active(cfg) and added == [toy], (added, active(cfg)))
        before = os.stat(cfg).st_mtime_ns
        check("...and launch every_list_mods.ensure is then a no-op (exact match with composed list)",
              E.ensure(cfg, game) == (True, "") and os.stat(cfg).st_mtime_ns == before)
        listing(cfg, run_list)
        added_existing = MR.compose_test_list(["mandrake.rm.greentide"], config_path=cfg, zoom_installed=False, install_dir=game)
        check("modcheck compose_test_list still adds South Draws Front when requested mod is already on the list",
              south in active(cfg) and added_existing == [], (added_existing, active(cfg)))
        listing(cfg, run_list)
        MR.compose_test_list([toy], config_path=cfg, zoom_installed=False, install_dir=os.path.join(d, "bare"))
        check("modcheck compose_test_list omits South Draws Front when not installed on that game",
              south not in active(cfg) and toy in active(cfg), active(cfg))
        listing(cfg, ["ludeon.rimworld"])
        MR.compose_test_list([toy], config_path=cfg, zoom_installed=False, install_dir=game)
        check("modcheck compose_test_list leaves a list without Harmony alone",
              south not in active(cfg) and toy in active(cfg), active(cfg))
        listing(cfg, ["brrainz.harmony", "ludeon.rimworld", "nals.facialanimation"])
        MR.compose_test_list([toy], config_path=cfg, zoom_installed=False, install_dir=game)
        check("modcheck compose_test_list drops retired mods to match launch",
              "nals.facialanimation" not in active(cfg) and south in active(cfg) and toy in active(cfg), active(cfg))
    biome_lists()
    walk_lists()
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
            SL.resolve = lambda *_a: (good + [south, E.HUGE], [])
            check("a biome walk save staged before Huge Things still fits its small list", SL.walk_save_why(root, "A", good, installed={}) is None)
            check("...and a save that lacks another mod does not", SL.walk_save_why(root, "A", good[:-1], installed={}) is not None)
    finally:
        SL.resolve = old_scan
    check("no tier names it by hand", not re.search(r'"mandrake\.rm\.southdrawsfront"', open(os.path.join(HERE, "modset_builder.py"), encoding="utf-8").read()))
    print(("FAIL: %d check(s)" % len(fails)) if fails else "PASS: every list holds South Draws Front, and a biome's list Huge Things")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
