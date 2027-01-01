#!/usr/bin/env python3
"""selftest_painted_planet.py - a walk list that lacks the planet is red, and the program that puts it there leaves every other list alone. Offline: the
mod is built once from HEAD of this clone into a folder of this test; the lists and the game folder are made up. Each check names what he would see."""
import contextlib
import gzip
import io
import os
import re
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
sys.path[:0] = [HERE, os.path.join(HERE, "maptable")]
import painted_planet as PP  # noqa: E402
import worldgeom  # noqa: E402

WALK = ["brrainz.harmony", "ludeon.rimworld", "ludeon.rimworld.odyssey", "brrainz.rimbridgeserver", "mandrake.rm.flowworks", "mandrake.rm.bluedesert"]
fails = []


def check(name, ok, detail=""):
    print(("ok   " if ok else "FAIL ") + name + ("" if ok else "  %s" % (detail,)))
    if not ok:
        fails.append(name)


def listing(path, ids):
    with open(path, "w", encoding="utf-8") as f:
        f.write("<ModsConfigData>\n  <version>1.7</version>\n  <activeMods>%s\n  </activeMods>\n  <knownExpansions>\n    <li>ludeon.rimworld.odyssey</li>\n"
                "  </knownExpansions>\n</ModsConfigData>\n" % "".join("\n    <li>%s</li>" % i for i in ids))
    return path


def run(*args, ref="HEAD", **env):
    """-> (exit, all that it said)"""
    out, was = io.StringIO(), dict(os.environ)
    os.environ.pop("RM_PAINTED_PLANET", None)
    os.environ.update(env)
    try:
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
            rc = PP.main([*args, "--repo", REPO, "--ref", ref])
    finally:
        os.environ.clear()
        os.environ.update(was)
    return rc, out.getvalue()


def raw(path):
    with open(path, "rb") as f:
        return f.read()


def times(folder):
    return {os.path.join(d, f): os.stat(os.path.join(d, f)).st_mtime_ns for d, _, fs in os.walk(folder) for f in fs}


def game(t):
    """-> (a game's Mods folder, its walk list without the planet)"""
    mods = os.path.join(t, "Mods")
    os.makedirs(mods)
    return mods, listing(os.path.join(t, "walk.xml"), WALK)


def t_a_walk_list_that_lacks_the_planet_is_red(t):
    mods, cfg = game(t)
    rc, said = run("check", cfg)
    check("a walk list with no planet is red: he would see a planet with other names", rc == 1, (rc, said))
    rc, said = run("install", mods, cfg)
    ids = PP.active(cfg)[2]
    check("the install names the planet in the walk list", rc == 0 and ids.count(PP.PID) == 1, (rc, said, ids))
    check("the walk list is then green", run("check", cfg)[0] == 0)
    rc, said = run("check", os.path.join(t, "none.xml"))
    check("a list that cannot be read is no finding about the list", rc == 3 and "COULD NOT LOOK" in said, (rc, said))
    # Baroque Biomes draws a world map, but a debug colony in it stands on a random planet of 119,904 tiles
    whole = listing(os.path.join(t, "whole.xml"), WALK[:4] + ["mandrake.rm.flowworks", PP.WHOLE])
    check("a walk list with Baroque Biomes and no planet is red too", run("check", whole)[0] == 1)
    rc, said = run("install", mods, whole)
    ids = PP.active(whole)[2]
    check("the install names the planet in front of Baroque Biomes", rc == 0 and PP.PID in ids and ids.index(PP.PID) < ids.index(PP.WHOLE) and run("check", whole)[0] == 0, (rc, said, ids))


def t_the_mods_of_the_list_win_over_the_planet(t):
    mods, cfg = game(t)
    run("install", mods, cfg)
    ids = PP.active(cfg)[2]
    check("the planet stands behind the game and in front of our first mod, so the run's own biome wins",
          [i for i in ids if i != PP.PID] == WALK and ids.index(PP.PID) == WALK.index("mandrake.rm.flowworks"), ids)
    # the world map code twice in one game would patch the game twice: each part that Baroque Biomes brings loads only without it
    home = os.path.join(mods, PP.FOLDER)
    folders = {f.text: f.get("IfModNotActive") for f in ET.parse(os.path.join(home, "LoadFolders.xml")).getroot().iter("li")}
    always = [f for f, no in folders.items() if no != PP.WHOLE]
    inside = lambda f, what: sorted(os.listdir(os.path.join(home, f.strip("/"), what))) if os.path.isdir(os.path.join(home, f.strip("/"), what)) else []
    check("beside Baroque Biomes the mod brings its own DLL and its bare defs, and no second world map code",
          always == ["/"] and inside("/", "Assemblies") == ["RimMandrake.PaintedPlanet.dll"] and not {"RM_MarkKinds.xml", "AsteroidLine"} & set(inside("/", "Defs")), (folders, inside("/", "Assemblies"), inside("/", "Defs")))
    other = [f for f, no in folders.items() if no == PP.WHOLE]
    check("without Baroque Biomes the mod brings the world map code itself", any("RimMandrake.Biomes.dll" in inside(f, "Assemblies") for f in other), folders)


def t_a_start_with_nothing_new_copies_nothing(t):
    mods, cfg = game(t)
    rc, said = run("install", mods, cfg)
    home = os.path.join(mods, PP.FOLDER)
    check("the game folder holds the mod", all(os.path.isfile(os.path.join(home, *p)) for p in (("About", "About.xml"), ("Planet", "planet.txt"), ("kit.json",))), said)
    was, text = times(home), raw(cfg)
    rc, said = run("install", mods, cfg)
    check("with nothing new a second start copies nothing and writes no list", rc == 0 and times(home) == was and raw(cfg) == text, said)


def t_the_start_of_a_walk_brings_the_planet_up_to_date(t):
    mods, cfg = game(t)
    run("install", mods, cfg)
    home, text = os.path.join(mods, PP.FOLDER), raw(cfg)
    planet = os.path.join(home, "Planet", "planet.txt")
    newest = raw(planet)
    with open(planet, "w", encoding="utf-8") as f:
        f.write("key|an-older-planet\n")     # a file that stands, with the planet of an older build
    with open(os.path.join(home, "kit.json"), "w", encoding="utf-8") as f:
        f.write("{}")                       # as an older build of main left it
    rc, said = run("refresh", mods, cfg)
    check("the start of a walk whose list names the planet brings an older one up to date",
          rc == 0 and raw(cfg) == text and raw(planet) == newest, (rc, said, raw(planet)[:40]))


def t_no_other_list_changes(t):
    other, old = game(t)
    text = raw(old)
    check("the start of an old walk leaves its list and its game alone", run("refresh", other, old)[0] == 0 and raw(old) == text and not os.listdir(other))
    check("RM_PAINTED_PLANET=0 leaves the list alone", run("install", other, old, RM_PAINTED_PLANET="0")[0] == 0 and raw(old) == text and not os.listdir(other))


def t_a_build_that_fails_puts_nothing_in(t):
    other, old = game(t)
    bare = listing(os.path.join(t, "bare.xml"), WALK[1:])
    text = raw(bare)
    rc, said = run("install", other, bare)
    check("a list that cannot hold the planet stays as it was, and the reason is said",
          rc == 3 and raw(bare) == text and not os.listdir(other) and "Harmony" in said, (rc, said, os.listdir(other)))
    old_text = raw(old)
    ref_mods = os.path.join(t, "Mods_ref")
    os.makedirs(ref_mods)
    rc, said = run("install", ref_mods, old, ref="no-such-ref")
    check("a missing ref puts nothing into the game or the list and says why",
          rc == 3 and raw(old) == old_text and not os.listdir(ref_mods) and "NOT PUT IN" in said, (rc, said, os.listdir(ref_mods)))
    build_mods = os.path.join(t, "Mods_build")
    os.makedirs(build_mods)
    was_build = PP.build

    def broken_build(*_a, **_k):
        raise PP.Refused("planted build fault")

    PP.build = broken_build
    try:
        rc, said = run("install", build_mods, old, RM_PAINTED_PLANET_STORE=os.path.join(t, "empty_store"))
    finally:
        PP.build = was_build
    check("a build that fails puts nothing into the game or the list and says why",
          rc == 3 and raw(old) == old_text and not os.listdir(build_mods) and "planted build fault" in said, (rc, said, os.listdir(build_mods)))
    # a planet painted with a biome that no dump names: a refusal, and never a map with desert in its place
    main = PP.Main(REPO, "HEAD")
    text = main.read(PP.planet_save(main)).decode("utf-8")
    names = {"biomes": set(), "rivers": set(), "roads": set(), "mutators": set()}
    for p in main.blob:
        if re.match(r"^world/map_table/[^/]+/states\.txt\.gz$", p):
            for k, v in PP.names_of(gzip.decompress(main.read(p)).decode("utf-8").splitlines()).items():
                names.setdefault(k, set()).update(v)
    names["biomes"] -= {"RM_Stillsand"}
    geom = worldgeom.Geometry(21872)
    try:
        PP.planet_lines(text, names, lambda t: [int(x) for x in geom.neighbours(t)])
        check("a biome of the planet that no dump names is refused", False, "no refusal")
    except PP.Refused as e:
        check("a biome of the planet that no dump names is refused", "no list of its tiles names" in str(e), e)


def t_each_def_on_the_planet_comes_with_the_mod(t):
    mods, cfg = game(t)
    run("install", mods, cfg)
    home = os.path.join(mods, PP.FOLDER)
    with open(os.path.join(home, "Planet", "planet.txt"), encoding="utf-8") as f:
        rows = [line.rstrip("\n").split("|") for line in f]
    tiles = [r for r in rows if r[0] == "tile"]
    check("the planet has every tile once, in order", [int(r[1]) for r in tiles] == list(range(21872)), len(tiles))
    check("it has lands, towns, peoples and asteroids", {"region", "town", "people", "rock"} <= {r[0] for r in rows})
    defs = [e for d, _, fs in os.walk(os.path.join(home, "Defs")) for f in fs if f.endswith(".xml") for e in ET.parse(os.path.join(d, f)).getroot()]
    have = {(e.tag, e.findtext("defName")) for e in defs}
    stands = {("BiomeDef", r[2]) for r in tiles} | {("TileMutatorDef", m) for r in tiles for m in r[12].split(";") if m} | {("LandmarkDef", r[13].split(":")[0]) for r in tiles if r[13]}
    stands |= {("FactionDef", r[1]) for r in rows if r[0] == "people"}
    lost = sorted(s for s in stands if PP.OURS.match(s[1]) and s not in have)
    check("each def of ours that stands on the planet comes with the mod", not lost, lost[:5])
    foreign = {c for e in defs if (e.tag, e.findtext("defName")) in stands for x in e.iter() for c in [x.get("Class"), x.text if re.search("Class$", x.tag) else None]
               if c and "." in c.strip() and not c.startswith("RimMandrake.Biomes.")}
    check("no def asks for the code of a mod that is not in the list", not foreign, foreign)
    folk = [e for e in defs if e.tag == "FactionDef"]
    check("each people has a leader to choose and sends no raid", folk and all(e.find("fixedLeaderKinds/li") is not None and e.findtext("canStageAttacks") == "false"
                                                                            and {k.text for k in e.iter("kindDef")} == {"Settlement"} for e in folk))


def t_canon_names_the_newest_world_save(t):
    """The save that he sees is the newest world save of this repo. On 2026-12-31 a newer one lay beside it for three hours, and canon.yml named the older."""
    r = subprocess.run(["git", "-C", REPO, "log", "--diff-filter=A", "--format=", "--name-only", "--", "world/ASHKARR_*.rws"], capture_output=True, text=True)
    saves = [x for x in r.stdout.split("\n") if x and "_SMALL" not in x and os.path.exists(os.path.join(REPO, x))]
    if r.returncode or not saves:
        print("UNMEASURED: git names no world save of this clone: %s" % r.stderr.strip()[-200:])
        return
    named = PP.planet_save(PP.Main(REPO, "HEAD"))
    check("canon.yml (planet.start_savegame) names the newest world save", named == saves[0], "it names %s, the newest is %s: name it, or keep the new file out of world/" % (named, saves[0]))


def main():
    with tempfile.TemporaryDirectory() as t:
        os.environ["RM_PAINTED_PLANET_STORE"] = os.path.join(t, "store")
        for test in (t_a_walk_list_that_lacks_the_planet_is_red, t_the_mods_of_the_list_win_over_the_planet, t_a_start_with_nothing_new_copies_nothing,
                     t_the_start_of_a_walk_brings_the_planet_up_to_date, t_no_other_list_changes, t_a_build_that_fails_puts_nothing_in,
                     t_each_def_on_the_planet_comes_with_the_mod, t_canon_names_the_newest_world_save):
            here = os.path.join(t, test.__name__)
            os.makedirs(here)
            test(here)
    print("%d failed" % len(fails) if fails else "all passed")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
