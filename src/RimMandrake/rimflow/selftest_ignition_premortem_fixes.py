#!/usr/bin/env python3
"""Regression selftests for Ignition 0.1.0 premortem pipeline fixes.

Covers three concrete faults found by exercising pipeline exit readers against
Ignition's real files under design/concepts/Ignition/:
1. walk_stage.load_config("Ignition") and maturation.walk_stage_why() must accept
   design/concepts/Ignition/version/walk_stage.json (requires rebuild.save_as).
2. maturation.round_scope() must treat seeded.from_version == "UNMEASURED" as a
   first version (first=True, previous=None, tag=None, could_not_look=None)
   instead of failing `git show mod/Ignition/vUNMEASURED:...`.
3. build_match.list_repo_mods() and list_builds() must resolve a composed Biomes
   member named via small_list.json `also` (e.g. mandrake.rm.movingdunes) to its
   composed target (`mandrake.rm.biomes`, target `Biomes`, dest `Biomes/MovingDunes`)
   so list_builds() locates its deployed .srchash inside Biomes instead of reporting
   `no deployed folder of mandrake.rm.movingdunes`.
"""
import json
import os
import shutil
import sys
import tempfile
from unittest.mock import patch

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
UTILS = os.path.join(REPO, "src", "RimMandrake", "Utils")
for p in (HERE, UTILS):
    if p not in sys.path:
        sys.path.insert(0, p)

import build_match as BM  # noqa: E402
import maturation as M  # noqa: E402
import walk_stage as WS  # noqa: E402


def check_ignition_walk_stage_config():
    cfg = WS.load_config("Ignition", root=REPO)
    assert cfg["rebuild"]["save_as"].strip(), cfg["rebuild"]
    why = M.walk_stage_why(REPO, "Ignition")
    assert why is None, f"expected None from walk_stage_why, got: {why!r}"
    brief = M.render_walk_brief(REPO, "Ignition")
    assert "could not be read" not in brief, brief[:400]
    assert "Open save `%s`." % cfg["save"] in brief, brief[:400]
    return cfg


def t_ignition_walk_stage_config_loads():
    cfg = check_ignition_walk_stage_config()
    renamed = dict(cfg, save="IGNITION_0.2.0_WALK_LABELLED")
    load = WS.load_config
    with tempfile.TemporaryDirectory(prefix="ignition_walk_config_") as tmp:
        spec = os.path.join(tmp, "walk_stage.json")
        with open(spec, "w", encoding="utf-8") as f:
            json.dump(renamed, f)
        with patch.object(WS, "load_config", side_effect=lambda mod, **kw: load(mod, **dict(kw, path=spec))):
            check_ignition_walk_stage_config()
    print("PASS  t_ignition_walk_stage_config_loads")


def t_round_scope_unmeasured_from_version_is_first():
    # The record shape that Ignition's maturation record held (seeded.from_version UNMEASURED), given explicitly so
    # that the case does not move when Ignition's own bars or version move.
    tt = {"bars": [{"id": "B1"}, {"id": "B2"}], "tests": {}}
    rec = {"version": "0.1.0", "seeded": {"from_version": M.UNM}}
    rs = M.round_scope(REPO, "Ignition", tt=tt, rec=rec)
    assert rs["first"] is True, rs
    assert rs["previous"] is None, rs
    assert rs["tag"] is None, rs
    assert rs["could_not_look"] is None, rs
    assert rs["in"] == ["B1", "B2"] and rs["out"] == [], rs
    print("PASS  t_round_scope_unmeasured_from_version_is_first")


def t_build_match_composed_also_member_resolves_to_biomes():
    mods = BM.list_repo_mods(REPO, "Ignition")
    md = next((m for m in mods if m["mod"] == "MovingDunes"), None)
    assert md is not None, mods
    assert md["composed"] is True, md
    assert md["pid"] == "mandrake.rm.biomes", md
    assert md.get("target") == "RimMandrake.Biomes", md
    assert md.get("dest") == "Biomes/MovingDunes", md

    # Exercise list_builds against a fake deployed Mods/ dir containing RimMandrake.Biomes + GimmeSomeSlack
    tmp = tempfile.mkdtemp(prefix="bm_composed_also_")
    try:
        # Deploy Biomes shell with MovingDunes under Biomes/MovingDunes matching repo Assemblies
        biomes_dir = os.path.join(tmp, "RimMandrake.Biomes")
        os.makedirs(os.path.join(biomes_dir, "About"), exist_ok=True)
        with open(os.path.join(biomes_dir, "About", "About.xml"), "w", encoding="utf-8") as fh:
            fh.write("<ModMetaData><packageId>mandrake.rm.biomes</packageId></ModMetaData>\n")
        md_src = os.path.join(REPO, "src", "RimMandrake", "MovingDunes", "Assemblies")
        md_dep = os.path.join(biomes_dir, "Biomes", "MovingDunes", "Assemblies")
        if os.path.isdir(md_src):
            shutil.copytree(md_src, md_dep)
        else:
            os.makedirs(md_dep, exist_ok=True)

        gss_dir = os.path.join(tmp, "GimmeSomeSlack")
        os.makedirs(os.path.join(gss_dir, "About"), exist_ok=True)
        with open(os.path.join(gss_dir, "About", "About.xml"), "w", encoding="utf-8") as fh:
            fh.write("<ModMetaData><packageId>mandrake.rm.gimmesomeslack</packageId></ModMetaData>\n")
        gss_src = os.path.join(REPO, "src", "RimMandrake", "GimmeSomeSlack", "Assemblies")
        if os.path.isdir(gss_src):
            shutil.copytree(gss_src, os.path.join(gss_dir, "Assemblies"))

        builds, err = BM.list_builds(REPO, "Ignition", tmp)
        assert err is None, err
        assert "MovingDunes" in builds, builds
        assert builds["MovingDunes"]["current"] is True, builds["MovingDunes"]
        assert builds["MovingDunes"]["deployed_folder"].endswith(
            os.path.join("RimMandrake.Biomes", "Biomes", "MovingDunes")
        ), builds["MovingDunes"]
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    print("PASS  t_build_match_composed_also_member_resolves_to_biomes")


def main():
    failed = 0
    for fn in (
        t_ignition_walk_stage_config_loads,
        t_round_scope_unmeasured_from_version_is_first,
        t_build_match_composed_also_member_resolves_to_biomes,
    ):
        try:
            fn()
        except Exception as e:  # noqa: BLE001
            failed += 1
            print(f"FAIL  {fn.__name__}: {type(e).__name__}: {e}")
    print(f"SUMMARY: {3 - failed} passed, {failed} failed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
