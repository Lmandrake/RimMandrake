#!/usr/bin/env python3
"""selftest for big_mods.py and the group half of biomes_compose.py (design/specs/2026-12-23-join-any-big-mod/boundary.md).
One `t_` function for each promise of the page. Synthetic src trees in a private temp folder, and one read of the real
src/big_mods.json. No game, no network, no deploy.

    python3 src/RimMandrake/Utils/selftest_big_mods.py
"""
import contextlib
import copy
import io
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
    src, _ = world("tier_pid")
    write(os.path.join(src, "RimStarWars", "Gamma", "About", "About.xml"), about("mandrake.rm.gamma", "Gamma"))
    f = faults(src)
    check("a package id alone of another tier is a fault", "RimStarWars/Gamma" in f and "mandrake.rm.gamma" in f, f)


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
    data["groups"]["sw"]["parts"][1]["walk"]["build"] = "1.2.0"
    save(src, data)
    write(os.path.join(src, "RimStarWars", "Beta", "About", "About.xml"), about("mandrake.rsw.beta", "Beta", "1.10.0"))
    out, why = build(src)
    check("a folder newer than the build he walked joins (including multi-digit versions)",
          why is None and sorted(os.listdir(os.path.join(out, "Parts"))) == ["Alpha", "Beta"],
          why or os.listdir(os.path.join(out, "Parts")))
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
    check("the parts and their load folders keep their order",
          [t for t, _ in roots(out, "1.7")] == ["/", "Parts/Alpha", "Parts/Alpha/WithOther", "Parts/Alpha/WithBeta",
                                               "Parts/Beta", "Parts/Beta/1.6"], roots(out, "1.7"))
    write(os.path.join(a, "New17", "Defs", "n17.xml"), "<Defs><ThingDef><defName>RSW_New17</defName></ThingDef></Defs>")
    write(os.path.join(a, "LoadFolders.xml"),
          '<loadFolders><v1.6><li>/</li><li>WithOther</li></v1.6><v1.7><li>/</li><li>New17</li></v1.7></loadFolders>')
    out17, why = build(src)
    check("a non-empty v1.7 entry overrides v1.6 on 1.7",
          why is None
          and [t for t, _ in roots(out17, "1.7")] == ["/", "Parts/Alpha", "Parts/Alpha/New17", "Parts/Beta", "Parts/Beta/1.6"]
          and not any("WithOther" in t for t, _ in roots(out17, "1.7")), why or roots(out17, "1.7"))
    write(os.path.join(a, "LoadFolders.xml"),
          '<loadFolders><v1.6><li>/</li><li>WithOther</li></v1.6><v1.7/></loadFolders>')
    why = build(src)[1] or ""
    check("an empty entry for 1.7 is refused by name: the game takes it and loads nothing of the part", "Alpha" in why and "<v1.7>" in why, why)
    write(os.path.join(a, "LoadFolders.xml"), '<loadFolders><default/></loadFolders>')
    why = build(src)[1] or ""
    check("an empty default entry is refused the same way", "Alpha" in why and "<default>" in why, why)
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
    v16 = os.path.join(src, "RimStarWars", "Beta", "1.6", "Defs", "v16copy.xml")
    write(v16, "<Defs><ThingDef><defName>RSW_Alpha</defName></ThingDef></Defs>")
    why = build(src)[1] or ""
    check("one def in a part's 1.6/Defs load root is refused, with both parts",
          all(x in why for x in ("RSW_Alpha", "Alpha", "Beta")), why)
    os.remove(v16)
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
    check("before it is joined, no FindMod name changes", "alpha" not in BC.folded_names(src), BC.folded_names(src))
    check("in a run that joins it, its passed parts count as joined",
          BC.folded_ids(src, also="sw").get("mandrake.rsw.alpha") == "mandrake.rsw.wars"
          and "mandrake.rsw.gamma" not in BC.folded_ids(src, also="sw"), BC.folded_ids(src, also="sw"))
    check("in a run that joins it, its passed part names map to the big mod",
          BC.folded_names(src, also="sw").get("alpha") == "Fake Wars"
          and "gamma" not in BC.folded_names(src, also="sw"), BC.folded_names(src, also="sw"))
    data["groups"]["sw"]["joined"] = True
    save(src, data)
    ids = BC.folded_ids(src)
    check("joined: its parts and the biomes both count", (ids.get("mandrake.rsw.alpha"), ids.get("mandrake.rm.marsh"))
          == ("mandrake.rsw.wars", "mandrake.rm.biomes"), ids)
    nms = BC.folded_names(src)
    check("joined: FindMod names for its parts and the biomes both count",
          (nms.get("alpha"), nms.get("marsh")) == ("Fake Wars", "Fake Biomes"), nms)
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
    guard_xml = ('<Patch><Operation Class="PatchOperationFindMod"><mods><li>Alpha</li></mods>'
                 '<match MayRequire="mandrake.rsw.alpha"/></Operation></Patch>')
    write(os.path.join(src, "RimMandrake", "Marsh", "Patches", "p.xml"), guard_xml)
    write(os.path.join(src, "RimMandrake", "Solo", "Patches", "p.xml"), guard_xml)
    write(os.path.join(src, "RimMandrake", "Marsh", "About", "About.xml"), about("mandrake.rm.marsh", "Marsh", extra=(
        "<modDependencies><li><packageId>mandrake.rsw.alpha</packageId><displayName>Alpha</displayName></li></modDependencies>"
        "<loadAfter><li>mandrake.rsw.beta</li></loadAfter>")))
    out, why = build(src, "biomes")
    ab = ET.parse(os.path.join(out, "About", "About.xml")).getroot()
    check("a need for a part of another joined mod becomes a need for that mod",
          [(x.findtext("packageId"), x.findtext("displayName")) for x in ab.findall("modDependencies/li")]
          == [("mandrake.rsw.wars", "Fake Wars")] and [x.text for x in ab.findall("loadAfter/li")] == ["mandrake.rsw.wars"],
          why or ET.tostring(ab))
    marsh_p = open(os.path.join(out, "Biomes", "Marsh", "Patches", "p.xml"), encoding="utf-8").read()
    check("composed mod XML rewrites MayRequire and FindMod for another joined group",
          'MayRequire="mandrake.rsw.wars"' in marsh_p and "<li>Fake Wars</li>" in marsh_p, marsh_p)
    st = BC.stage_rewritten(os.path.join(src, "RimMandrake", "Solo"), BC.folded_ids(src), log=QUIET, names=BC.folded_names(src))
    solo_p = open(os.path.join(st, "Patches", "p.xml"), encoding="utf-8").read() if st else ""
    check("staged standalone mod XML rewrites MayRequire and FindMod for a joined group",
          'MayRequire="mandrake.rsw.wars"' in solo_p and "<li>Fake Wars</li>" in solo_p, solo_p)
    if st:
        shutil.rmtree(os.path.dirname(st), ignore_errors=True)
    write(os.path.join(src, "RimMandrake", "Solo", "Patches", "p.xml"),
          '<Patch><Operation Class="PatchOperationFindMod"><mods><li>Alpha</li></mods></Operation></Patch>')
    st2 = BC.stage_rewritten(os.path.join(src, "RimMandrake", "Solo"), BC.folded_ids(src), log=QUIET, names=BC.folded_names(src))
    solo_fm = open(os.path.join(st2, "Patches", "p.xml"), encoding="utf-8").read() if st2 else ""
    check("staged standalone mod with FindMod alone (no MayRequire) is staged and rewritten",
          st2 is not None and "<li>Fake Wars</li>" in solo_fm and "<li>Alpha</li>" not in solo_fm, (st2, solo_fm))
    if st2:
        shutil.rmtree(os.path.dirname(st2), ignore_errors=True)


def t_absent_list_exits_two():
    empty = os.path.join(PRIV, "no_list", "src")
    os.makedirs(empty, exist_ok=True)
    check("exceptions() on an absent list returns []", B.exceptions(empty) == [], B.exceptions(empty))
    try:
        B.show(empty)
        check("show() on an absent list raises ListError", False, "returned")
    except B.ListError as e:
        check("show() on an absent list raises ListError", "COULD NOT LOOK" in str(e), e)
    saved_src, saved_argv = B.SRC, sys.argv
    B.SRC = empty
    try:
        for cmd in ("check", "show"):
            sys.argv = ["big_mods.py", cmd]
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf):
                rc = B.main()
            check("big_mods.py %s exits 2 when src/big_mods.json is absent" % cmd,
                  rc == 2 and "COULD NOT LOOK" in buf.getvalue(), (rc, buf.getvalue()))
    finally:
        B.SRC, sys.argv = saved_src, saved_argv


def t_prove_reads_load_roots_and_folded_mayrequire():
    import biomes_compose_prove as P
    src, _ = world("prove")
    a = os.path.join(src, "RimStarWars", "Alpha")
    write(os.path.join(a, "LoadFolders.xml"),
          '<loadFolders><v1.6><li>/</li><li>Common</li><li>1.6</li>'
          '<li IfModActive="mandrake.rsw.beta">WithBeta</li>'
          '<li IfModNotActive="mandrake.rsw.beta">WithoutBeta</li>'
          '<li IfModActive="other.absent">WithAbsent</li></v1.6></loadFolders>')
    write(os.path.join(a, "Common", "Defs", "c.xml"), "<Defs><ThingDef><defName>RSW_Common</defName></ThingDef></Defs>")
    write(os.path.join(a, "1.6", "Defs", "v.xml"), "<Defs><ThingDef><defName>RSW_V16</defName></ThingDef></Defs>")
    write(os.path.join(a, "WithBeta", "Defs", "wb.xml"), "<Defs><ThingDef><defName>RSW_WithBeta</defName></ThingDef></Defs>")
    write(os.path.join(a, "WithoutBeta", "Defs", "wob.xml"), "<Defs><ThingDef><defName>RSW_WithoutBeta</defName></ThingDef></Defs>")
    write(os.path.join(a, "WithAbsent", "Defs", "wa.xml"), "<Defs><ThingDef><defName>RSW_WithAbsent</defName></ThingDef></Defs>")
    write(os.path.join(a, "Defs", "mr.xml"),
          '<Defs><ThingDef MayRequire="mandrake.rsw.beta"><defName>RSW_NeedsBeta</defName></ThingDef>'
          '<ThingDef MayRequire="other.absent"><defName>RSW_NeedsAbsent</defName></ThingDef></Defs>')
    m = B.manifest(src, "sw")
    fmap = BC.folded_ids(src, also="sw")
    tid = m["about"]["packageId"].lower()
    active = {tid}
    saved = P.SRC
    P.SRC = src
    try:
        pairs, _, skipped_mr = P.expected(m["entries"][0], [], active, version="1.7", fmap=fmap, tid=tid)
    finally:
        P.SRC = saved
    names = {dn for _, dn in pairs}
    check("prove finds defs in root, Common, 1.6, active conditional root, and folded-id MayRequire",
          {"RSW_Alpha", "RSW_Common", "RSW_V16", "RSW_WithBeta", "RSW_NeedsBeta"} <= names, names)
    check("prove excludes inactive conditional roots and unsatisfied MayRequire",
          not ({"RSW_WithoutBeta", "RSW_WithAbsent", "RSW_NeedsAbsent"} & names) and skipped_mr == 1, (names, skipped_mr))


def t_sweeps_load_roots_and_mod_class_probe():
    import biomes_compose_sweeps as SW
    src, _ = world("sweeps")
    # populate outside probes (>50 .cs, FindMod, MayRequire, Verse.Mod) while sw has NO Mod/ModSettings classes
    solo = os.path.join(src, "RimMandrake", "Solo")
    write(os.path.join(solo, "Patches", "p.xml"),
          '<Patch><Operation Class="PatchOperationFindMod"><mods><li>Core</li></mods></Operation>'
          '<Operation MayRequire="ludeon.rimworld.royalty"/></Patch>')
    write(os.path.join(solo, "Languages", "English", "Keyed", "k.xml"), "<LanguageData><RM_K>v</RM_K></LanguageData>")
    for i in range(51):
        write(os.path.join(solo, "Source", "S%d.cs" % i),
              "public class SoloMod : Verse.Mod { }" if i == 0 else "class Stub%d { }" % i)
    # Alpha puts defs ONLY under 1.6/Defs/Shared.xml; Beta has Defs/Shared.xml with same defName RSW_Dup
    os.remove(os.path.join(src, "RimStarWars", "Alpha", "Defs", "RSW_Alpha.xml"))
    write(os.path.join(src, "RimStarWars", "Alpha", "1.6", "Defs", "Shared.xml"),
          "<Defs><ThingDef><defName>RSW_Dup</defName></ThingDef></Defs>")
    write(os.path.join(src, "RimStarWars", "Beta", "Defs", "Shared.xml"),
          "<Defs><ThingDef><defName>RSW_Dup</defName></ThingDef></Defs>")

    def run_sweep(group):
        saved_sw, saved_tier, saved_d, saved_argv = SW.SRC, SW.TIER, D.SRC_ROOT, sys.argv
        SW.SRC, SW.TIER, D.SRC_ROOT = src, os.path.join(src, "RimMandrake"), src
        SW.findings, SW.probe_fail = 0, 0
        sys.argv = ["biomes_compose_sweeps.py", "--group", group]
        buf = io.StringIO()
        try:
            with contextlib.redirect_stdout(buf):
                rc = SW.main()
            return rc, buf.getvalue()
        finally:
            SW.SRC, SW.TIER, D.SRC_ROOT, sys.argv = saved_sw, saved_tier, saved_d, saved_argv

    rc, out = run_sweep("sw")
    check("sweeps: no probe fails when group has no Mod/ModSettings classes (outside Verse.Mod satisfies probe)",
          rc == 1 and "FAILED (sweep is blind)" not in out, (rc, out))
    check("sweeps: Sweep 0 catches 1.6/Defs/Shared.xml vs Defs/Shared.xml path shadowing",
          "Defs/Shared.xml <- ['Alpha', 'Beta']" in out, out)
    check("sweeps: Sweep 1 catches defName collision across 1.6/Defs and Defs",
          "defName ThingDef/RSW_Dup in ['Alpha', 'Beta']" in out, out)
    # Verse.Mod duplicate inside sw is caught by Sweep 7
    for p in ("Alpha", "Beta"):
        write(os.path.join(src, "RimStarWars", p, "Source", "M.cs"), "public class DupMod : Verse.Mod { }")
    rc2, out2 = run_sweep("sw")
    check("sweeps: Sweep 7 catches duplicate Verse.Mod class",
          "class DupMod in ['RimStarWars/Alpha', 'RimStarWars/Beta']" in out2, (rc2, out2))
    # non-biome group with zero concrete defs still passes Sweep 1 probe (via outside defs)
    os.remove(os.path.join(src, "RimMandrake", "Wind", "Defs", "RM_Wind.xml"))
    write(os.path.join(src, "RimMandrake", "Wind", "Patches", "p.xml"), "<Patch><Operation><xpath>Defs</xpath></Operation></Patch>")
    rc3, out3 = run_sweep("sky")
    check("sweeps: non-biome group with no concrete defs passes Sweep 1 and Sweep 7 probes",
          rc3 == 0 and "FAILED (sweep is blind)" not in out3, (rc3, out3))


def main():
    tests = [t_every_shipped_folder_has_one_home, t_a_part_has_the_tier_of_its_big_mod, t_a_passed_walk_agrees_with_his_verdicts,
             t_the_biomes_join_list_agrees, t_the_list_order_follows_the_load_order, t_any_group_joins, t_only_a_passed_part_joins,
             t_the_biomes_join_as_before, t_a_part_keeps_its_own_load_folders, t_a_def_that_exists_twice_is_refused,
             t_a_settings_class_that_exists_twice_is_refused, t_the_joined_mod_states_one_seven,
             t_guards_in_other_mods_follow_a_joined_group, t_absent_list_exits_two,
             t_prove_reads_load_roots_and_folded_mayrequire, t_sweeps_load_roots_and_mod_class_probe]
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
