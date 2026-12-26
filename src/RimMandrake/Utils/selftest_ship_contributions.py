#!/usr/bin/env python3
"""selftest_ship_contributions.py -- ship_contributions.py passes the real list and FAILS each kind of false claim.

A checker that only ever says PASS proves nothing (grader-validation). Each mutation below rewrites ONE row of the
real running list into a copy and must flip the verdict to exit 1 with the expected reason; the unmutated copy must
exit 0. Real defs are used as the bad examples, so the checker's view of the repo is exercised, not a fixture.
"""
import contextlib
import io
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
TOOL = ROOT / "src/RimMandrake/Utils/ship_contributions.py"
ITEM = ROOT / "infrastructure/state/items/closed/BIOME_SHIP_CONTRIBUTIONS_1.md"


def find_game_data(sc):
    for p in ([os.environ.get("RIMWORLD_DATA")] if os.environ.get("RIMWORLD_DATA") else []) + list(sc.DEFAULT_DATA):
        if p and Path(p).is_dir():
            return Path(p)
    return None


def run(text, data_dir=None, sc=None, ix=None):
    """The verdict on one list. With `ix` the tool judges in this process against that index: the repo does not
    change between two lists, and one index costs about 30 s to build. Without it the command line itself runs."""
    with tempfile.NamedTemporaryFile("w", suffix=".md", delete=False, encoding="utf-8") as f:
        f.write(text)
    try:
        argv = [sys.executable, str(TOOL), "--item", f.name]
        if data_dir is not None:
            argv += ["--data", str(data_dir)]
        if ix is not None:
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf):
                code = sc.main(argv[2:], ix)
            return code, buf.getvalue()
        p = subprocess.run(argv, capture_output=True, text=True, timeout=300)
    finally:
        Path(f.name).unlink()
    return p.returncode, p.stdout + p.stderr


def set_defs(text, biome, defs):
    pat = re.compile(r"^(\| %s \|[^|]*\|)[^|]*(\|.*)$" % re.escape(biome), re.M)
    out, n = pat.subn(lambda m: m.group(1) + " " + " ".join("`%s`" % d for d in defs) + " " + m.group(2), text)
    assert n == 1, "row %s not found" % biome
    return out


def unit_checks(sc, data_dir):
    """The source heuristic on real data: a costList-only mention is not a source, About.xml prose is not one,
    a mineable/butcher/trader mention is; an install-only def nothing hands out fails."""
    errs = []
    if sc.material_sources("RM_NoSuchMaterial"):
        errs.append("a nonexistent material has sources")
    if sc.material_sources("RM_ToxinSealant"):  # costLists + About.xml prose only; it is CRAFTED (recipeMaker)
        errs.append("RM_ToxinSealant: costList/About mentions counted as sources: %s"
                    % sc.material_sources("RM_ToxinSealant"))
    import xml.etree.ElementTree as ET   # third review: MultiDef trader lines and thingToSpawn are sources; Buy is not
    x = ET.fromstring('<Defs><TraderKindDef><stockGenerators><li Class="StockGenerator_MultiDef"><thingDefs>'
                      '<li>RM_X</li></thingDefs></li><li Class="StockGenerator_BuyMultiDef"><thingDefs><li>RM_Y</li>'
                      '</thingDefs></li></stockGenerators></TraderKindDef><ThingDef><comps>'
                      '<li Class="CompProperties_Spawner"><thingToSpawn>RM_Z</thingToSpawn></li></comps></ThingDef></Defs>')
    for item, want in (("RM_X", 1), ("RM_Y", 0), ("RM_Z", 1)):
        if len(list(sc._xml_source_hits(x, item))) != want:
            errs.append("synthetic source context %s: wanted %d hit(s)" % (item, want))
    # sixth review: the patch check must actually run (a prefilter once disabled it silently)
    real = sc.patches_touching("RM_SekkulaathTank")
    if len(real) < 3 or any(hot for _, hot in real):
        errs.append("patches_touching(RM_SekkulaathTank): wanted its 3 label/comp patches, none placement: %s" % real)
    saved = sc._PATCHES
    try:
        fake = sc.ROOT / "src/x/Patches/fake.xml"
        fake_rel = str(fake.relative_to(sc.ROOT))
        sc._PATCHES = [(fake,
                        '<Patch><Operation Class="PatchOperationAdd"><xpath>Defs/ThingDef[defName="RM_FossilCase"]'
                        '/placeWorkers</xpath><value><li>PlaceWorker_OnSteamGeyser</li></value></Operation></Patch>')]
        if sc.patches_touching("RM_FossilCase") != [(fake_rel, True)]:
            errs.append("a synthetic placeWorkers patch on RM_FossilCase was not flagged as placement-relevant")
        if sc.patches_touching("RM_PatternHull"):
            errs.append("a patch on RM_FossilCase was attributed to RM_PatternHull")
        for label, xml, want_hot in (
            ("starts-with remove",
             '<Patch><Operation Class="PatchOperationRemove"><xpath>Defs/ThingDef[starts-with(defName, "RM_Fossil")]'
             '</xpath></Operation></Patch>', True),
            ("compound-predicate remove",
             '<Patch><Operation Class="PatchOperationRemove"><xpath>Defs/ThingDef[defName="RM_FossilCase" or '
             'defName="RM_Other"]</xpath></Operation></Patch>', True),
            ("whole-def replace",
             '<Patch><Operation Class="PatchOperationReplace"><xpath>Defs/ThingDef[defName="RM_FossilCase"]</xpath>'
             '<value><ThingDef><defName>RM_FossilCase</defName><label>x</label></ThingDef></value></Operation></Patch>',
             True),
            ("non-placement child replace",
             '<Patch><Operation Class="PatchOperationReplace"><xpath>Defs/ThingDef[defName="RM_FossilCase"]/label'
             '</xpath><value><label>x</label></value></Operation></Patch>', False),
            ("non-placement child remove",
             '<Patch><Operation Class="PatchOperationRemove"><xpath>Defs/ThingDef[defName="RM_FossilCase"]/comps/'
             'li[@Class="CompProperties_Foo"]</xpath></Operation></Patch>', False),
        ):
            sc._PATCHES = [(fake, xml)]
            got = sc.patches_touching("RM_FossilCase")
            if got != [(fake_rel, want_hot)]:
                errs.append("synthetic %s: wanted [(%s, %s)], got %s" % (label, fake_rel, want_hot, got))
    finally:
        sc._PATCHES = saved
    if not any("RM_PyrelandsFauna" in h for h in sc.material_sources("RM_FurnaceHide")):
        errs.append("RM_FurnaceHide: the leatherDef source was not seen")
    # consumption-only and path-only mentions are not sources (code review 2026-11-11): RM_DeltaSilt's RM_MakeAttar
    # ingredient filter, RM_Vexxith's `<costList Inherit="False">` lines, an item's own texPath
    for item, notfrom in (("RM_DeltaSilt", "RM_MakeAttar"), ("RM_Vexxith", "RM_VentGasTap"),
                          ("RM_FossilSkeleton", "RM_Fossils.xml")):
        if any(notfrom in h for h in sc.material_sources(item)):
            errs.append("%s: %s counted as a source" % (item, notfrom))
    # second review: a C# lookup table that spawns nothing is not a source; a name-table spawner is
    if any("MetalNonFlammable" in h for h in sc.material_sources("RM_Vexxith")):
        errs.append("RM_Vexxith: the flammability table counted as a source")
    if not any("RM_SandSieve" in h for h in sc.material_sources("RM_GlassPearl")):
        errs.append("RM_GlassPearl: the sand sieve (name spawned from C#) was not seen")
    if any("RM_HullBolt" in h for h in sc.material_sources("RM_LivePatternMetal")):
        errs.append("RM_LivePatternMetal: the cathedral's witness list counted as a source")
    if any("affordances" in h or "RM_LanternstoneTerrain" in h for h in sc.material_sources("RM_Lanternstone")):
        errs.append("RM_Lanternstone: an affordance/tag of the same name counted as a source")
    if not any("RM_TwilightSea" in h for h in sc.material_sources("RM_PalluCatch")):
        errs.append("RM_PalluCatch: the Twilight Sea's fishTypes table was not seen")
    if not any("RM_HelixCurators" in h for h in sc.material_sources("RM_CloudRepulsorShip")):
        errs.append("RM_CloudRepulsorShip: the Helix trader stock line was not seen")
    if data_dir is not None:
        ix = sc.build_index(data_dir)
        if sc.obtainable(ix, "RM_ToxinSealant"):
            errs.append("RM_ToxinSealant: its machining-table recipe was not accepted: %s" % sc.obtainable(ix, "RM_ToxinSealant"))
        if sc.obtainable(ix, "RM_LivePatternMetal"):  # deepCommonality: the vanilla deep drill
            errs.append("RM_LivePatternMetal: deep-drill resource read as unobtainable")
        if not sc.obtainable(ix, "RM_NoSuchMaterial"):
            errs.append("a nonexistent material read as obtainable")
        orphan = "RM_SyntheticOrphanInstallOnly"
        ix.defs[("ThingDef", orphan)] = (
            ET.fromstring("<ThingDef><defName>%s</defName><minifiedDef>MinifiedThing</minifiedDef></ThingDef>" % orphan),
            "RimMandrake/Test",
        )
        try:
            if not sc.obtainable(ix, orphan):
                errs.append("an existing install-only def with no source read as obtainable")
            j = sc.judge(ix, "ThingDef", orphan, sc.substructure_affordances(ix))
            if j["deck"] or "install-only" not in j["why"]:
                errs.append("an install-only def with no source passed judge(): %s" % j)
        finally:
            ix.defs.pop(("ThingDef", orphan), None)
            sc._SOURCES.pop(orphan, None)
    return errs


def main():
    sys.path.insert(0, str(TOOL.parent))
    import ship_contributions as sc
    data_dir = find_game_data(sc)
    errs = unit_checks(sc, data_dir)
    if errs:
        print("FAIL\n" + "\n".join(errs))
        return 1
    if data_dir is None:
        print("UNMEASURED, not a pass or a fail: no RimWorld Data dir on this machine (pure-repo unit checks passed)")
        return 0
    real = ITEM.read_text(encoding="utf-8")
    code, out = run(real, data_dir)
    assert code == 0, "the real list should pass:\n" + out[-2000:]
    cases = [
        ("bridge affordance", set_defs(real, "Fever Wood", ["RM_StiltPlatform"]), "needs affordance Bridgeable"),
        ("vent-bound placeWorker", set_defs(real, "The Cauldron", ["RM_VentGasTap"]), "needs a Cauldron vent"),
        ("geyser-bound", set_defs(real, "Pyrelands", ["RM_MagmaThermalGenerator"]), "steam geyser"),
        ("a plant", set_defs(real, "The Abyss", ["RM_Wickwood"]), "a plant"),
        ("no such def", set_defs(real, "Webwork", ["RM_NoSuchShipThing"]), "is not a ThingDef/TerrainDef"),
        ("not the biome's own", set_defs(real, "Webwork", ["RM_FoldLamp"]), "own: no named"),
        ("missing row", re.sub(r"^\| Webwork \|.*\n", "", real, flags=re.M), "coverage: no row"),
        ("exempt without ruling", set_defs(real, "Webwork", []).replace(
            "| Webwork | **the traction lance**", "| Webwork | EXEMPT for now", 1), "cites no owner ruling"),
        ("exempt with a bare quote mark", set_defs(real, "Webwork", []).replace(
            "| Webwork | **the traction lance**", '| Webwork | EXEMPT: no "ship" part yet', 1), "cites no owner ruling"),
        ("exempt borrowing the gift's owner date", real.replace(
            "| The Contagion | **the ship-mounted cloud repulsor**", "| The Contagion | EXEMPT for now, no ship part yet", 1),
            "cites no owner ruling"),
        ("joined rows", real.replace("|\n| The Forge", "|| The Forge", 1), "malformed table line"),
    ]
    bad = []
    ix = sc.build_index(data_dir)
    for name, text, want in cases:
        code, out = run(text, data_dir, sc, ix)
        if code != 1 or want not in out:
            bad.append("%s: exit %s, wanted '%s'\n%s" % (name, code, want, out[-800:]))
    if bad:
        print("FAIL\n" + "\n".join(bad))
        return 1
    print("PASS: real list passes; %d false claims each fail with their reason" % len(cases))
    return 0


if __name__ == "__main__":
    sys.exit(main())
