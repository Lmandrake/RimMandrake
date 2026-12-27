#!/usr/bin/env python3
"""selftest_folded_deps_composed.py - modcheck maps folded packageIds to their composed target.

Page: design/specs/2026-12-25-modcheck-folded-deps/boundary.md
Item: HARNESS_REPAIR_CAUSE_42EFEB57

Tests every promise offline against the real src/ tree and temporary ModsConfig.xml files; never touches a real
game, live queue, or remote host. Exit 0 all pass, 1 on any failure.
"""
import os
import shutil
import sys
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path
from unittest.mock import patch

HERE = os.path.dirname(os.path.abspath(__file__))
UTILS = os.path.dirname(HERE)
sys.path.insert(0, HERE)
sys.path.insert(0, UTILS)

import biomes_compose as BC  # noqa: E402
import runner as R  # noqa: E402
import zoom_guard as ZG  # noqa: E402

REPO = R.ROOT
SRC = os.path.join(REPO, "src")
FAILS = []

# RimMandrake.Biomes's hard dependencies: (packageId, src folder)
BIOMES_DEPS = (("mandrake.rm.flowworks", "FlowWorks"), ("mandrake.rm.ignition", "Ignition"),
               ("mandrake.rm.proximityhatch", "ProximityHatch"), ("mandrake.rm.watchers", "Watchers"),
               ("mandrake.rm.luminouspigment", "LuminousPigment"), ("mandrake.rm.hugethings", "HugeThings"))


def check(ok, msg):
    print("%s  %s" % ("PASS" if ok else "FAIL", msg))
    if not ok:
        FAILS.append(msg)


def _all_mods():
    out = []
    for tier in ("RimMandrake", "RimStarWars", "RimUtinni"):
        d = os.path.join(SRC, tier)
        for n in sorted(os.listdir(d)) if os.path.isdir(d) else []:
            if os.path.isfile(os.path.join(d, n, "About", "About.xml")):
                out.append(n)
    return out


def _active(cfg):
    node = ET.parse(cfg).getroot().find("activeMods")
    return [(li.text or "").strip().lower() for li in node.findall("li") if (li.text or "").strip()]


def t_folded_deps_mapped_to_composed_target():
    """Promise: folded-deps-mapped-to-composed-target."""
    folded = {k.lower(): v.lower() for k, v in BC.folded_ids(SRC).items()}
    check("mandrake.rm.creaturebehaviors" in folded and folded["mandrake.rm.creaturebehaviors"] == "mandrake.rm.biomes",
          "folded_ids maps mandrake.rm.creaturebehaviors -> mandrake.rm.biomes")

    ls_composed = R.composed_ids("LeaningScrub")
    ls_test = R.test_list_ids([("LeaningScrub", None)], deploy=False)
    check(ls_composed == ls_test, "LeaningScrub composed_ids equals test_list_ids(deploy=False): %s" % (ls_test,))
    check("mandrake.rm.creaturebehaviors" not in ls_test and "mandrake.rm.environmentalhazards" not in ls_test,
          "LeaningScrub test_list_ids omits folded standalone ids: %s" % (ls_test,))
    check("mandrake.rm.biomes" in ls_test, "LeaningScrub test_list_ids includes mandrake.rm.biomes")

    # Biomes' hard dependencies appear before mandrake.rm.biomes; tier closure appears after it
    biomes_idx = ls_test.index("mandrake.rm.biomes") if "mandrake.rm.biomes" in ls_test else -1
    for dep, _folder in BIOMES_DEPS:
        check(dep in ls_test and ls_test.index(dep) < biomes_idx,
              "LeaningScrub places RimMandrake.Biomes dep %s before mandrake.rm.biomes" % dep)
    for cl in ("mandrake.rsw.swbestiary", "mandrake.rut.patches"):
        check(cl in ls_test and ls_test.index(cl) > biomes_idx,
              "LeaningScrub places tier closure %s after mandrake.rm.biomes" % cl)

    # Direct with_own_dependencies call with folded ids rewrites and deduplicates them
    direct = R.with_own_dependencies(["brrainz.harmony", "mandrake.rm.environmentalhazards",
                                      "mandrake.rm.creaturebehaviors", "mandrake.rm.biomes"])
    check(not [p for p in direct if p in folded] and direct.count("mandrake.rm.biomes") == 1,
          "with_own_dependencies rewrites folded ids to one mandrake.rm.biomes: %s" % (direct,))

    # Sweep every mod under src/: none may emit any folded standalone packageId
    offenders = {}
    mods = _all_mods()
    for mod in mods:
        c = R.composed_ids(mod)
        t = R.test_list_ids([(mod, None)], deploy=False)
        bad = sorted({p for p in c + t if p in folded})
        if bad:
            offenders[mod] = bad
    check(len(mods) >= 50, "swept src/ tree (%d mods)" % len(mods))
    check(not offenders, "no mod in src/ emits any folded standalone packageId: %s" % (offenders,))


def t_standalone_mod_depending_on_folded_mod_composes_target():
    """Promise: standalone-mod-depending-on-folded-mod-composes-target."""
    # PyrelandsMechanics is standalone, and its About.xml hard-depends on folded mandrake.rm.pyrelands
    check(R.composed_into("PyrelandsMechanics") is None, "PyrelandsMechanics is not itself folded")
    pm_ids = R.composed_ids("PyrelandsMechanics")
    check("mandrake.rm.pyrelands" not in pm_ids,
          "PyrelandsMechanics omits folded mandrake.rm.pyrelands: %s" % (pm_ids,))
    check("mandrake.rm.biomes" in pm_ids and "mandrake.rut.pyrelandsmechanics" in pm_ids,
          "PyrelandsMechanics composes mandrake.rm.biomes and itself: %s" % (pm_ids,))
    if "mandrake.rm.biomes" in pm_ids and "mandrake.rut.pyrelandsmechanics" in pm_ids:
        bi = pm_ids.index("mandrake.rm.biomes")
        pi = pm_ids.index("mandrake.rut.pyrelandsmechanics")
        check(bi < pi, "mandrake.rm.biomes precedes mandrake.rut.pyrelandsmechanics")
    pm_test = R.test_list_ids([("PyrelandsMechanics", None)], deploy=False)
    for label, ids in (("composed_ids", pm_ids), ("test_list_ids", pm_test)):
        have = "mandrake.rm.biomes" in ids and "mandrake.rut.pyrelandsmechanics" in ids
        check(have and ids.index("mandrake.rm.biomes") < ids.index("mandrake.rut.pyrelandsmechanics"),
              "PyrelandsMechanics %s holds mandrake.rm.biomes before itself: %s" % (label, ids))
        for dep, _folder in BIOMES_DEPS:
            check(have and dep in ids and ids.index(dep) < ids.index("mandrake.rm.biomes"),
                  "PyrelandsMechanics %s places RimMandrake.Biomes dep %s before mandrake.rm.biomes" % (label, dep))
    pm_deploy = R.deploy_args_for("PyrelandsMechanics")
    with_folders = [b for a, b in zip(pm_deploy, pm_deploy[1:]) if a == "--with"]
    wanted = ["PyrelandsMechanics"] + [folder for _dep, folder in BIOMES_DEPS]
    check(pm_deploy[:2] == ["--compose", "biomes"] and not [f for f in wanted if f not in with_folders],
          "PyrelandsMechanics deploy_args_for deploys biomes, every hard dep, and PyrelandsMechanics: %s" % (pm_deploy,))

    # Stays green: ordinary mod with no folded dependency keeps its exact standalone list
    fw_ids = R.composed_ids("FlowWorks")
    check(fw_ids == ["brrainz.harmony", "mandrake.rm.flowworks"],
          "FlowWorks standalone composed_ids stays unchanged: %s" % (fw_ids,))
    check(R.deploy_args_for("FlowWorks") == ["--mod", "FlowWorks"],
          "FlowWorks deploy_args_for stays [--mod, FlowWorks]")


def t_compose_test_list_drops_folded_members_beside_target():
    """Promise: compose-test-list-drops-folded-members-beside-target."""
    tmp = tempfile.mkdtemp(prefix="folded_compose_list_")
    try:
        bare = os.path.join(tmp, "bare_game")
        os.makedirs(os.path.join(bare, "Mods"), exist_ok=True)
        cfg = os.path.join(tmp, "ModsConfig.xml")

        # Case 1: pre-existing ModsConfig holds folded members, compose_test_list adds mandrake.rm.biomes
        with open(cfg, "w", encoding="utf-8") as fh:
            fh.write(
                "<ModsConfigData><activeMods>\n"
                "    <li>brrainz.harmony</li>\n"
                "    <li>ludeon.rimworld</li>\n"
                "    <li>%s</li>\n"
                "    <li>mandrake.rm.creaturebehaviors</li>\n"
                "    <li>mandrake.rm.environmentalhazards</li>\n"
                "  </activeMods></ModsConfigData>\n" % ZG.ZOOM
            )
        R.compose_test_list(["mandrake.rm.biomes", "mandrake.rut.patches"],
                            config_path=cfg, zoom_installed=False, install_dir=bare)
        got = _active(cfg)
        check("mandrake.rm.biomes" in got and "mandrake.rut.patches" in got,
              "compose_test_list adds mandrake.rm.biomes and mandrake.rut.patches: %s" % (got,))
        check("mandrake.rm.creaturebehaviors" not in got and "mandrake.rm.environmentalhazards" not in got,
              "compose_test_list strips pre-existing folded members when mandrake.rm.biomes is active: %s" % (got,))

        # Case 1b: the composed target and a stale member are both active already; package_ids names neither
        with open(cfg, "w", encoding="utf-8") as fh:
            fh.write(
                "<ModsConfigData><activeMods>\n"
                "    <li>brrainz.harmony</li>\n"
                "    <li>ludeon.rimworld</li>\n"
                "    <li>%s</li>\n"
                "    <li>mandrake.rm.biomes</li>\n"
                "    <li>mandrake.rm.creaturebehaviors</li>\n"
                "  </activeMods></ModsConfigData>\n" % ZG.ZOOM
            )
        R.compose_test_list(["mandrake.rut.patches"], config_path=cfg, zoom_installed=False, install_dir=bare)
        got = _active(cfg)
        check("mandrake.rm.creaturebehaviors" not in got and "mandrake.rm.biomes" in got
              and "mandrake.rut.patches" in got,
              "compose_test_list strips a folded member when only the live list holds the target: %s" % (got,))

        # Case 2: caller passes both folded member and composed target directly
        with open(cfg, "w", encoding="utf-8") as fh:
            fh.write(
                "<ModsConfigData><activeMods>\n"
                "    <li>brrainz.harmony</li>\n"
                "    <li>ludeon.rimworld</li>\n"
                "    <li>%s</li>\n"
                "  </activeMods></ModsConfigData>\n" % ZG.ZOOM
            )
        added = R.compose_test_list(["mandrake.rm.creaturebehaviors", "mandrake.rm.biomes"],
                                    config_path=cfg, zoom_installed=False, install_dir=bare)
        got = _active(cfg)
        check("mandrake.rm.creaturebehaviors" not in got and "mandrake.rm.creaturebehaviors" not in added
              and "mandrake.rm.biomes" in got,
              "compose_test_list omits folded member passed beside mandrake.rm.biomes: added=%s got=%s" % (added, got))

        # Case 3 (stays green): standalone list WITHOUT mandrake.rm.biomes keeps standalone id untouched
        with open(cfg, "w", encoding="utf-8") as fh:
            fh.write(
                "<ModsConfigData><activeMods>\n"
                "    <li>brrainz.harmony</li>\n"
                "    <li>ludeon.rimworld</li>\n"
                "    <li>%s</li>\n"
                "    <li>mandrake.rm.greentide</li>\n"
                "  </activeMods></ModsConfigData>\n" % ZG.ZOOM
            )
        added = R.compose_test_list(["mandrake.rm.greentide"],
                                    config_path=cfg, zoom_installed=False, install_dir=bare)
        got = _active(cfg)
        check("mandrake.rm.greentide" in got and added == [],
              "compose_test_list leaves standalone id untouched when composed target is absent: %s" % (got,))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def t_gate_hashes_the_list_that_the_run_composes():
    """The gate's ids and the run's ids are one list for every mod, so the code version that testq's filler asks for
    (gapprobe) is the one a run recorded. Seen 2026-12-25..27: 26 of 35 wired mods differed, no PASS ever settled, and
    the filler ran LeaningScrub `edge_fixes,patches` 101 times at unchanged code."""
    import gate as G
    differ = []
    for name in _all_mods():
        run = R.test_list_ids([(name, None)], deploy=False)
        if G.package_ids_for(name) != run:
            differ.append(name)
    check(not differ, "gate.package_ids_for is the list that the run composes, for every mod: %d differ %s" % (
        len(differ), differ[:5]))


def t_a_folded_dependency_still_moves_the_version():
    """A kit that a mod depends on is hashed under its own id although the composed list names only its composed mod."""
    import gate as G
    d = R.find_mod_dir("LeaningScrub")
    creature_behaviors = "mandrake.rm.creaturebehaviors"
    kits = {"mandrake.rm.environmentalhazards", creature_behaviors}

    class Suite:
        chains, chain_inputs = [("edge_fixes", None)], {}

    listed = G.package_ids_for("LeaningScrub")
    chain_code = {"code": "chain", "version_code": "chain", "unresolved": [], "reads": [], "files": []}
    # Keep the chain code and harness fixed. Only the folded kit's runtime data changes.
    with tempfile.TemporaryDirectory(prefix="folded_kit_") as tmp:
        defs = Path(tmp) / "Defs"
        defs.mkdir()
        fixture = defs / "Kit.xml"
        repo = dict(G.repo_mods(), **{creature_behaviors: tmp})
        with patch.object(G, "repo_mods", return_value=repo), patch.object(G, "_hash_files", return_value="harness"), \
                patch.object(G, "code_slice", return_value=chain_code):
            fixture.write_text("<Defs/>", encoding="utf-8")
            before = G.Gate(Suite(), "LeaningScrub", d, listed, {}, environ={}, index=[])
            version_before = before.versions()["edge_fixes"]
            fixture.write_text("<Defs><!-- revised kit data --></Defs>", encoding="utf-8")
            after = G.Gate(Suite(), "LeaningScrub", d, listed, {}, environ={}, index=[])
            version_after = after.versions()["edge_fixes"]

    hashed = before.profile["repo_runtime"]
    check(not kits & set(listed) and kits <= set(hashed),
          "LeaningScrub's version hashes its folded kits %s: hashed %s" % (sorted(kits), sorted(hashed)))
    check(version_before is not None and version_after is not None and version_before != version_after,
          "editing CreatureBehaviors runtime data changes LeaningScrub's edge_fixes code version")


def main():
    t_gate_hashes_the_list_that_the_run_composes()
    t_a_folded_dependency_still_moves_the_version()
    t_folded_deps_mapped_to_composed_target()
    t_standalone_mod_depending_on_folded_mod_composes_target()
    t_compose_test_list_drops_folded_members_beside_target()
    print("ALL PASS" if not FAILS else "%d FAILED" % len(FAILS))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
