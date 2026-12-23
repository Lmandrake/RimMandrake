#!/usr/bin/env python3
"""selftest for big_mods.py and the group half of biomes_compose.py (design/specs/2026-12-23-join-any-big-mod/boundary.md).
One `t_` function for each promise of the page. Synthetic src trees in a private temp folder, and one read of the real
src/big_mods.json. No game, no network, no deploy.

    python3 src/RimMandrake/Utils/selftest_big_mods.py
"""
import copy
import json
import os
import shutil
import sys
import tempfile
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
PRIV = tempfile.mkdtemp(prefix="st_big_mods_")
tempfile.tempdir = os.environ["TMPDIR"] = os.environ["RM_COMPOSE_TMP"] = PRIV
import big_mods as B                    # noqa: E402
import biomes_compose as BC             # noqa: E402
import deploy_custom_mods as D          # noqa: E402

FAILS = []
QUIET = lambda *a, **k: None  # noqa: E731
REAL = os.path.dirname(os.path.dirname(HERE))


def check(name, cond, detail=""):
    print(("ok    " if cond else "FAIL  ") + name + ("" if cond else "\n      " + str(detail)[:900]))
    if not cond:
        FAILS.append(name)


def write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(text)


def about(pid, name, version="1.0.0", extra=""):
    return ("<ModMetaData><name>%s</name><packageId>%s</packageId><modVersion>%s</modVersion>%s</ModMetaData>"
            % (name, pid, version, extra))


WALK = {"run": "Walked", "verdict": "20261201T000000Z", "build": "1.0.0"}


def world(label):
    """-> src root of a small, faultless tree: a Star Wars group (Alpha passed, Beta passed, Gamma not), a general group,
    a biomes list, one mod alone and one test tool."""
    src = os.path.join(PRIV, label, "src")
    mods = {"RimStarWars/Alpha": ("mandrake.rsw.alpha", "RSW_Alpha"), "RimStarWars/Beta": ("mandrake.rsw.beta", "RSW_Beta"),
            "RimStarWars/Gamma": ("mandrake.rsw.gamma", "RSW_Gamma"), "RimMandrake/Wind": ("mandrake.rm.wind", "RM_Wind"),
            "RimMandrake/Marsh": ("mandrake.rm.marsh", "RM_Marsh"), "RimMandrake/Solo": ("mandrake.rm.solo", "RM_Solo"),
            "RimUtinni/Tool": ("mandrake.rut.tool", "RUT_Tool")}
    for folder, (pid, dn) in mods.items():
        base = os.path.join(src, folder)
        write(os.path.join(base, "About", "About.xml"), about(pid, folder.split("/")[1]))
        write(os.path.join(base, "Defs", dn + ".xml"), "<Defs><ThingDef><defName>%s</defName></ThingDef></Defs>" % dn)
    data = {"supportedVersions": ["1.6", "1.7"], "author": "t", "groups": {
        "biomes": {"name": "Fake Biomes", "tier": "RimMandrake", "packageId": "mandrake.rm.biomes", "target": "Fake.Biomes",
                   "joined": True, "join_list": "RimMandrake/Biomes.compose.json", "joined_from_other_groups": {},
                   "parts": [{"folder": "RimMandrake/Marsh", "name": "Marsh"}]},
        "sw": {"name": "Fake Wars", "tier": "RimStarWars", "packageId": "mandrake.rsw.wars", "target": "RimStarWars.Wars",
               "joined": False, "description": "d", "parts": [
                   {"folder": "RimStarWars/Alpha", "name": "Alpha", "walk": dict(WALK)},
                   {"folder": "RimStarWars/Beta", "name": "Beta", "walk": dict(WALK)},
                   {"folder": "RimStarWars/Gamma", "name": "Gamma"}]},
        "sky": {"name": "Sky", "tier": "RimMandrake", "packageId": "mandrake.rm.sky", "target": "RimMandrake.Sky",
                "joined": False, "description": "d", "parts": [{"folder": "RimMandrake/Wind", "name": "Wind"}]}},
        "alone": [{"folder": "RimMandrake/Solo", "name": "Solo"}],
        "never_shipped": [{"folder": "RimUtinni/Tool", "name": "Tool"}]}
    save(src, data)
    write(os.path.join(src, "RimMandrake", "Biomes.compose.json"), json.dumps({
        "target": "Fake.Biomes", "compose_wave": 0, "shell": {"source": "Shell", "assemblies": []},
        "about": {"name": "Fake Biomes", "packageId": "mandrake.rm.biomes", "author": "t",
                  "supportedVersions": ["1.6", "1.7"], "description": "d"},
        "entries": [{"key": "Marsh", "source": "Marsh", "label": "Marsh", "wave": 0, "group": "biome"}]}))
    write(os.path.join(src, "RimMandrake", "Utils", "mod_roadmap.json"),
          json.dumps({"verdicts": {"Walked": {"20261201T000000Z": "passed"}}}))
    return src, data


def save(src, data):
    write(os.path.join(src, "big_mods.json"), json.dumps(data))


def build(src, group="sw"):
    """-> (composed folder, refusal text or None)"""
    D.forget_all()
    try:
        return BC.build(src, D.tree, [], log=QUIET, group=group)[1], None
    except BC.ComposeError as e:
        return None, str(e)


def faults(src):
    return "\n".join(B.problems(src))


def roots(out, version):
    return [(li.text, dict(li.attrib)) for li in ET.parse(os.path.join(out, "LoadFolders.xml")).getroot().find("v" + version)]


# ------------------------------------------------------------------ the list
def t_every_shipped_folder_has_one_home():
    src, data = world("home")
    check("a faultless tree has no fault", faults(src) == "", faults(src))
    write(os.path.join(src, "RimUtinni", "Newcomer", "About", "About.xml"), about("mandrake.rut.newcomer", "N"))
    f = faults(src)
    check("a mod folder that no list names is a fault, by name", "RimUtinni/Newcomer" in f and "REPAIR" in f, f)
    shutil.rmtree(os.path.join(src, "RimUtinni", "Newcomer"))
    twice = copy.deepcopy(data)
    twice["alone"].append({"folder": "RimStarWars/Alpha", "name": "Alpha"})
    save(src, twice)
    check("a folder in two places is a fault", "RimStarWars/Alpha" in faults(src), faults(src))
    gone = copy.deepcopy(data)
    gone["alone"].append({"folder": "RimMandrake/Ghost", "name": "Ghost"})
    save(src, gone)
    check("a line whose folder does not exist is a fault", "RimMandrake/Ghost" in faults(src), faults(src))
    gone["alone"][-1]["planned"] = "not built yet"
    save(src, gone)
    check("a planned part needs no folder", faults(src) == "", faults(src))
    real = B.problems(REAL)
    check("the real list has no fault", real == [], "\n".join(real))


def t_a_part_has_the_tier_of_its_big_mod():
    src, data = world("tier")
    wrong = os.path.join(src, "RimStarWars", "Gamma", "Defs", "RSW_Gamma.xml")
    write(wrong, "<Defs><ThingDef><defName>RUT_Gamma</defName></ThingDef></Defs>")
    f = faults(src)
    check("a def name of another tier is a fault, with its count", "RimStarWars/Gamma" in f and "1 def" in f, f)
    data["groups"]["sw"]["parts"][2]["tier_exception"] = "a known reason"
    save(src, data)
    check("a known exception with its reason is no fault", faults(src) == "", faults(src))
    check("the check prints each known exception", any("a known reason" in x for x in B.exceptions(src)), B.exceptions(src))
    write(wrong, "<Defs><ThingDef><defName>RSW_Gamma</defName></ThingDef></Defs>")
    check("an exception that is true no longer is a fault", "RimStarWars/Gamma" in faults(src), faults(src))
    src, data = world("tier2")
    data["groups"]["sky"]["parts"].append(data["groups"]["sw"]["parts"].pop())
    save(src, data)
    check("a folder of another tier is a fault", "RimStarWars/Gamma" in faults(src), faults(src))


def t_a_passed_walk_agrees_with_his_verdicts():
    src, data = world("walk")
    road = os.path.join(src, "RimMandrake", "Utils", "mod_roadmap.json")
    write(road, json.dumps({"verdicts": {"Walked": {"20261201T000000Z": "fix asked"}}}))
    check("a walk whose verdict asks for a fix is a fault", "RimStarWars/Alpha" in faults(src), faults(src))
    write(road, json.dumps({"verdicts": {"Walked": {"20261201T000000Z": "passed", "20261202T000000Z": "fix asked"}}}))
    check("a later verdict that asks for a fix takes the pass back", "RimStarWars/Alpha" in faults(src), faults(src))
    os.remove(road)
    check("verdicts that cannot be read are named so", "COULD NOT LOOK" in faults(src), faults(src))


def t_the_biomes_join_list_agrees():
    src, data = world("agree")
    m = json.load(open(BC.manifest_path(src)))
    m["entries"].append({"key": "Wind", "source": "Wind", "label": "Wind", "wave": 0, "group": "kit"})
    write(BC.manifest_path(src), json.dumps(m))
    check("a joined folder of another group is a fault", "RimMandrake/Wind" in faults(src), faults(src))
    data["groups"]["biomes"]["joined_from_other_groups"] = {"RimMandrake/Wind": "a known reason"}
    save(src, data)
    check("named with its reason, it is no fault", faults(src) == "", faults(src))
    ok, why = B.ready(src, "sky", data["groups"]["sky"]["parts"][0])
    check("such a part cannot join its own group as well", not ok and "Fake Biomes" in why, why)


def t_the_list_order_follows_the_load_order():
    src, data = world("order")
    write(os.path.join(src, "RimStarWars", "Alpha", "About", "About.xml"),
          about("mandrake.rsw.alpha", "Alpha", extra="<loadAfter><li>mandrake.rsw.beta</li></loadAfter>"))
    f = faults(src)
    check("a part that stands before one it loads after is a fault", "RimStarWars/Alpha" in f and "RimStarWars/Beta" in f, f)
    data["groups"]["sw"]["parts"].reverse()
    save(src, data)
    check("in the right order it is no fault", faults(src) == "", faults(src))


# --------------------------------------------------------------- the joining
def t_any_group_joins():
    src, _ = world("join")
    out, why = build(src)
    check("a Star Wars group joins", why is None, why)
    if why:
        return
    check("each part lies below Parts/, never Biomes/", os.path.isfile(os.path.join(out, "Parts", "Alpha", "Defs", "RSW_Alpha.xml"))
          and not os.path.exists(os.path.join(out, "Biomes")), os.listdir(out))
    ab = ET.parse(os.path.join(out, "About", "About.xml")).getroot()
    check("the joined mod has the group's name and package id",
          (ab.findtext("name"), ab.findtext("packageId")) == ("Fake Wars", "mandrake.rsw.wars"), ET.tostring(ab))
    check("no shared settings screen and no biome list is written",
          not os.path.exists(os.path.join(out, "Biomes.roster.xml")) and not os.path.exists(os.path.join(out, "Assemblies")),
          os.listdir(out))
    check("an unknown group is refused by name", "nowhere" in (build(src, "nowhere")[1] or ""), build(src, "nowhere"))


def t_only_a_passed_part_joins():
    src, data = world("passed")
    out, why = build(src)
    check("the part without a walk stays out", why is None and sorted(os.listdir(os.path.join(out, "Parts"))) == ["Alpha", "Beta"],
          why or os.listdir(os.path.join(out, "Parts")))
    write(os.path.join(src, "RimStarWars", "Beta", "About", "About.xml"), about("mandrake.rsw.beta", "Beta", "0.9.9"))
    out, why = build(src)
    check("a folder older than the build he walked stays out",
          why is None and os.listdir(os.path.join(out, "Parts")) == ["Alpha"], why)
    ok, why = B.ready(src, "sw", data["groups"]["sw"]["parts"][1])
    check("the reason names both versions", not ok and "0.9.9" in why and "1.0.0" in why, why)
    f = faults(src)
    check("a passed build that has not landed is no fault of the list", f == "", f)
    check("a group with no passed part is refused, each part with its reason",
          "Wind" in (build(src, "sky")[1] or "") and "walk" in build(src, "sky")[1], build(src, "sky"))
    write(os.path.join(src, "RimMandrake", "Utils", "mod_roadmap.json"),
          json.dumps({"verdicts": {"Walked": {"20261201T000000Z": "passed", "20261202T000000Z": "fix asked"}}}))
    check("a pass that a later verdict took back does not join", "Alpha" in (build(src)[1] or ""), build(src))


def t_the_biomes_join_as_before():
    src, _ = world("biomes")
    out, why = build(src, "biomes")
    check("a biome with no walk still joins, below Biomes/",
          why is None and os.path.isfile(os.path.join(out, "Biomes", "Marsh", "Defs", "RM_Marsh.xml")), why)
    m = BC.load_manifest(REAL)
    check("the real list still joins all 32", len(BC.composed_entries(m)) == 32 == len(m["entries"]), len(BC.composed_entries(m)))


def t_a_part_keeps_its_own_load_folders():
    src, _ = world("folders")
    a = os.path.join(src, "RimStarWars", "Alpha")
    write(os.path.join(a, "LoadFolders.xml"),
          '<loadFolders><v1.6><li>/</li><li IfModActive="other.mod">WithOther</li>'
          '<li IfModActive="mandrake.rsw.beta">WithBeta</li><li IfModNotActive="mandrake.rsw.beta">WithoutBeta</li></v1.6></loadFolders>')
    for d in ("WithOther", "WithBeta", "WithoutBeta"):
        write(os.path.join(a, d, "Defs", "x.xml"), "<Defs><ThingDef><defName>RSW_%s</defName></ThingDef></Defs>" % d)
    write(os.path.join(src, "RimStarWars", "Beta", "1.6", "Defs", "v.xml"), "<Defs><ThingDef><defName>RSW_V</defName></ThingDef></Defs>")
    out, why = build(src)
    check("it joins", why is None, why)
    if why:
        return
    for v in ("1.6", "1.7"):
        r = roots(out, v)
        check("a folder that needs another mod keeps its condition (%s)" % v,
              ("Parts/Alpha/WithOther", {"IfModActive": "other.mod"}) in r, r)
        check("a condition on a joined part names the joined mod (%s)" % v,
              ("Parts/Alpha/WithBeta", {"IfModActive": "mandrake.rsw.wars"}) in r, r)
        check("a stand-in for a joined part is left out (%s)" % v, not any("WithoutBeta" in t for t, _ in r), r)
        check("a version folder without a list is kept (%s)" % v, ("Parts/Beta/1.6", {}) in r, r)
    check("the parts keep their order", [t for t, _ in roots(out, "1.7")][:2] == ["/", "Parts/Alpha"], roots(out, "1.7"))
    write(os.path.join(a, "LoadFolders.xml"), '<loadFolders><v1.6><li>/</li><li IfNewRule="x">WithOther</li></v1.6></loadFolders>')
    why = build(src)[1] or ""
    check("a rule the tool does not know is refused by name", "Alpha" in why and "IfNewRule" in why, why)
    write(os.path.join(a, "LoadFolders.xml"), "<loadFolders><v1.6>")
    why = build(src)[1] or ""
    check("a list that does not parse is refused by name", "Alpha" in why and "LoadFolders.xml" in why, why)


def t_a_def_that_exists_twice_is_refused():
    src, _ = world("twice")
    b = os.path.join(src, "RimStarWars", "Beta", "Defs")
    write(os.path.join(b, "copy.xml"), "<Defs><Some.ThingDef_Sub><defName>RSW_Alpha</defName></Some.ThingDef_Sub></Defs>")
    why = build(src)[1] or ""
    check("one def in two parts is refused, with both parts", all(x in why for x in ("RSW_Alpha", "Alpha", "Beta")), why)
    write(os.path.join(b, "copy.xml"), '<Defs><ThingDef Abstract="True" Name="Base"/></Defs>')
    write(os.path.join(src, "RimStarWars", "Alpha", "Defs", "base.xml"), '<Defs><ThingDef Abstract="True" Name="Base"/></Defs>')
    why = build(src)[1] or ""
    check("one parent name in two parts is refused", "Base" in why, why)
    os.remove(os.path.join(b, "copy.xml"))
    write(os.path.join(b, "RSW_Alpha.xml"), "<Defs/>")
    why = build(src)[1] or ""
    check("one path in two parts is refused", "Defs/RSW_Alpha.xml" in why, why)
    os.remove(os.path.join(b, "RSW_Alpha.xml"))
    check("without the copies it joins", build(src)[1] is None, build(src)[1])


def t_a_settings_class_that_exists_twice_is_refused():
    src, _ = world("settings")
    for p in ("Alpha", "Beta"):
        write(os.path.join(src, "RimStarWars", p, "Source", "M.cs"), "public class RSW_Mod : Mod { }")
    why = build(src)[1] or ""
    check("two parts with one settings class would share one settings file: refused", "RSW_Mod" in why, why)


def t_the_joined_mod_states_one_seven():
    src, _ = world("version")
    out, why = build(src)
    if check("it joins", why is None, why) or why:
        return
    ab = ET.parse(os.path.join(out, "About", "About.xml")).getroot()
    check("About.xml states 1.6 and 1.7", [x.text for x in ab.findall("supportedVersions/li")] == ["1.6", "1.7"])
    check("LoadFolders.xml lists the same folders for both", roots(out, "1.6") == roots(out, "1.7") != [])
    import game_version
    for name, vs in (("big_mods.json", B.load(REAL)["supportedVersions"]),
                     ("Biomes.compose.json", BC.load_manifest(REAL)["about"]["supportedVersions"])):
        check("%s names the version the games run" % name, game_version.expected() in vs, vs)


def t_guards_in_other_mods_follow_a_joined_group():
    src, data = world("guards")
    check("before it is joined, no guard changes", "mandrake.rsw.alpha" not in BC.folded_ids(src), BC.folded_ids(src))
    check("in a run that joins it, its passed parts count as joined",
          BC.folded_ids(src, also="sw").get("mandrake.rsw.alpha") == "mandrake.rsw.wars"
          and "mandrake.rsw.gamma" not in BC.folded_ids(src, also="sw"), BC.folded_ids(src, also="sw"))
    data["groups"]["sw"]["joined"] = True
    save(src, data)
    ids = BC.folded_ids(src)
    check("joined: its parts and the biomes both count", (ids.get("mandrake.rsw.alpha"), ids.get("mandrake.rm.marsh"))
          == ("mandrake.rsw.wars", "mandrake.rm.biomes"), ids)
    saved, D.SRC_ROOT = D.SRC_ROOT, src
    try:
        dirs = D.mod_dirs()
        check("joined: a part is no longer deployed alone; one that has not passed still is",
              "Alpha" not in dirs and "Gamma" in dirs, sorted(dirs))
        try:
            D.folded_refusal(["Alpha"])
            check("the refusal names the group's own command", False, "no refusal")
        except SystemExit as e:
            check("the refusal names the group's own command", "--compose sw" in str(e), e)
        gone = os.path.join("Parts", "Alpha", "Defs", "HandEdit.xml")
        check("a stale file is asked of the part's own folder, in its own tier",
              D.composed_repo_deleted([gone], B.manifest(src, "sw")) == set())
    finally:
        D.SRC_ROOT = saved
    write(os.path.join(src, "RimMandrake", "Marsh", "About", "About.xml"), about("mandrake.rm.marsh", "Marsh", extra=(
        "<modDependencies><li><packageId>mandrake.rsw.alpha</packageId><displayName>Alpha</displayName></li></modDependencies>"
        "<loadAfter><li>mandrake.rsw.beta</li></loadAfter>")))
    out, why = build(src, "biomes")
    ab = ET.parse(os.path.join(out, "About", "About.xml")).getroot()
    check("a need for a part of another joined mod becomes a need for that mod",
          [(x.findtext("packageId"), x.findtext("displayName")) for x in ab.findall("modDependencies/li")]
          == [("mandrake.rsw.wars", "Fake Wars")] and [x.text for x in ab.findall("loadAfter/li")] == ["mandrake.rsw.wars"],
          why or ET.tostring(ab))


def main():
    tests = [t_every_shipped_folder_has_one_home, t_a_part_has_the_tier_of_its_big_mod, t_a_passed_walk_agrees_with_his_verdicts,
             t_the_biomes_join_list_agrees, t_the_list_order_follows_the_load_order, t_any_group_joins, t_only_a_passed_part_joins,
             t_the_biomes_join_as_before, t_a_part_keeps_its_own_load_folders, t_a_def_that_exists_twice_is_refused,
             t_a_settings_class_that_exists_twice_is_refused, t_the_joined_mod_states_one_seven,
             t_guards_in_other_mods_follow_a_joined_group]
    try:
        for t in tests:
            print("-- " + t.__name__)
            try:
                t()
            except Exception as e:  # noqa: BLE001  one broken promise must not hide the others
                check(t.__name__ + " ran to its end", False, "%s: %s" % (type(e).__name__, e))
    finally:
        shutil.rmtree(PRIV, ignore_errors=True)
    print("\nALL PASS" if not FAILS else "\nFAILED: %d" % len(FAILS))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
