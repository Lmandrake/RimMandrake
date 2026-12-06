#!/usr/bin/env python3
"""replay_directsun.py: how many checks one typical fix of DirectSun 0.1.0 sends back, through the real
rerun_relation.relate (item RIMMANDRAKE_PREPARE_DIRECTSUN_BY_HAND_SO_THAT_IT_CAN_ADVANCE).

The planned test table: each of the 22 live scenes of design/concepts/DirectSun/scenes.json (exploration left out) and
the 8 offline checks of tree.json, each declaring in `reads` the whole files that read_keys_plan.md maps its words to
(KEYS below is that map). A throwaway git repository holds DirectSun's code_home files, Creature Behaviors' DLL and its
.srchash, code_home.json and the table; each fix is one commit on the base (the file edited inside its first type, the
DLL bytes and .srchash line moved with it, as a real build commits them), related against rows made on the base.

    python3 design/concepts/DirectSun/version/replay/replay_directsun.py [--json OUT]

Offline: no game, no model, no ledger. Prints one line per fix and the median."""
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import statistics
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", "..", "..", ".."))
sys.path.insert(0, os.path.join(REPO, "src", "RimMandrake", "rimflow"))
import rerun_relation as RR  # noqa: E402

CON = "design/concepts/DirectSun"
CB = "src/RimMandrake/CreatureBehaviors"
S = CB + "/Source/"
EH = "src/RimMandrake/EnvironmentalHazards"
SCRIPT = CB + "/live_direct_sun_scenes.py"      # the planned proof script (item RIMMANDRAKE_SCRIPT_DIRECT_SUN_SCENES_...)

# every scene reads the sun through shadegrid_read / SunOffsetFor: the grid, the sun math, the sun geometry and the
# settings that scale the felt heat (sunHeatStrength, directSunWeatherDims)
CORE = [S + "RM_MapComponent_ShadeGrid.cs", S + "RM_SunHeatMath.cs", S + "RM_SunHeatPatches.cs",
        S + "RM_PlanetSunGeometry.cs", S + "RM_SunHeatExtension.cs", S + "RM_CreatureBehaviorsMod.cs"]
KEYS = {
    r"mast|awning|caster": [S + "RM_Comp_ShadowCaster.cs", S + "RM_CompProperties_ShadowCaster.cs",
                            "src/RimMandrake/LongShade/Defs/ThingDefs_Buildings/RM_LongShadeMast.xml",
                            "src/RimMandrake/LongShade/Defs/ThingDefs_Buildings/RM_LureAwning.xml"],
    r"parasol|cover|tent": [S + "RM_ShadeGear.cs", S + "RM_ShadeClothExtension.cs",
                            EH + "/Defs/ThingDefs_Buildings/RM_ShadeGear.xml"],
    r"crown|tree|forest": [S + "RM_TreeCrownExtension.cs", S + "RM_TreeCrownPatches.cs",
                           CB + "/Patches/RM_TreeCrowns_Giants.xml"],
    r"creature|moving|giant": [S + "RM_MovingShadeLayer.cs", S + "RM_MovingShadeMath.cs", S + "RM_Comp_ShadowCaster.cs"],
    r"overlay|readout|inspect|cause": [S + "RM_ShadeOverlay.cs", S + "RM_Gizmo_SunLoad.cs"],
    r"panel|mirror": ["src/RimMandrake/SolarMirrors/Source/RM_InsolationPatch.cs",
                      "src/RimMandrake/SolarMirrors/Source/RM_MapComponent_MirrorLight.cs",
                      S + "RM_LightSharePatches.cs", S + "RM_MountainShadeMath.cs"],
    r"mountain|band|massif|ridge": [S + "RM_MountainShadeMath.cs", S + "RM_LightSharePatches.cs",
                                    S + "RM_ShadeOverlay.cs"],
    r"light.?share|crop|plant|diffuse|own crown": [S + "RM_MountainShadeMath.cs", S + "RM_LightSharePatches.cs"],
    r"dash": [S + "RM_ShadeHop.cs", S + "RM_ShadePatchGraph.cs", CB + "/Defs/ThinkTreeDefs/RM_ThinkTree_ShadeHop.xml",
              CB + "/Defs/JobDefs/RM_JobDefs.xml"],
    r"path|wander": [S + "RM_ShadePatchGraph.cs", S + "RM_JobGiver_WanderInShadeGrid.cs", S + "RM_JobGiver_SeekShade.cs"],
    r"glare": [S + "RM_GlareBlind.cs", CB + "/Defs/HediffDefs/RM_GlareBlind_Hediffs.xml"],
    r"air.?heat|thermometer": [S + "RM_AirHeat.cs", "src/RimMandrake/TheForge/Defs/GameConditionDefs/RM_ForgeAirHeat.xml",
                               "src/RimMandrake/TerminalBiomes/Defs/GameConditionDefs/RM_ScaldAirHeat.xml",
                               "src/RimMandrake/Greentide/Defs/GameConditionDefs/RM_GreentideAirHeat.xml"],
    r"stands still|world.?view|flare|glow|pinned": [S + "RM_TidalSunGlowPatch.cs", S + "RM_TidalSunGlowMath.cs",
                                                    S + "RM_WorldSunPatch.cs", S + "RM_SunFlareOcclusionPatch.cs",
                                                    S + "RM_MapComponent_PinnedSun.cs", S + "RM_PinnedSunPatches.cs"],
    r"haze|decoy|switch|settings": [S + "RM_ShadeHaze.cs", S + "RM_FalseShade.cs"],
}

FIXES = [   # (name, the file a typical fix of the bundle or the plan edits)
    ("decoy tarp off (settings row)", S + "RM_CreatureBehaviorsMod.cs"),
    ("smoke haze off (settings row)", S + "RM_CreatureBehaviorsMod.cs"),
    ("recompute spread over its interval", S + "RM_MapComponent_ShadeGrid.cs"),
    ("mountain layer joins the grid", S + "RM_MapComponent_ShadeGrid.cs"),
    ("light share math", S + "RM_SunHeatMath.cs"),
    ("sun dash reads the weather", S + "RM_ShadeHop.cs"),
    ("readout names mountain shade", S + "RM_ShadeOverlay.cs"),
    ("crown disc fix", S + "RM_TreeCrownPatches.cs"),
    ("glare fix", S + "RM_GlareBlind.cs"),
    ("panel light share", "src/RimMandrake/SolarMirrors/Source/RM_InsolationPatch.cs"),
    ("Forge air heat def", "src/RimMandrake/TheForge/Defs/GameConditionDefs/RM_ForgeAirHeat.xml"),
]


def table():
    scenes = json.load(open(os.path.join(REPO, CON, "scenes.json")))["scenes"]
    tree = json.load(open(os.path.join(REPO, CON, "tree.json")))
    tests = {}
    for sc in scenes:
        if sc.get("kind") == "exploration":
            continue
        text = json.dumps(sc).lower()
        reads = list(CORE)
        for rx, files in KEYS.items():
            if re.search(rx, text):
                reads += [f for f in files if f not in reads]
        tests[sc["id"]] = {"id": sc["id"], "kind": "live_minimal", "stage": "6", "tier": "t", "file": SCRIPT,
                           "reads": reads}
    for c in tree["checks"]:
        text = (c.get("what") or "").lower()
        reads = list(CORE) + [S + "SelfTest"]
        for rx, files in KEYS.items():
            if re.search(rx, text):
                reads += [f for f in files if f not in reads]
        tests[c["id"]] = {"id": c["id"], "kind": "offline", "stage": "2", "file": S + "SelfTest", "reads": reads}
    return tests


def git(root, *a):
    return subprocess.run(["git", "-C", root] + list(a), capture_output=True, text=True, check=True, timeout=600).stdout


def build_repo(tests):
    root = tempfile.mkdtemp(prefix="replay_directsun_")
    git(root, "init", "-q", "-b", "main")
    git(root, "config", "user.email", "replay@example.invalid")
    git(root, "config", "user.name", "replay")
    home = json.load(open(os.path.join(REPO, CON, "code_home.json")))
    files = {CON + "/code_home.json", CB + "/Assemblies/RimMandrake.CreatureBehaviors.dll.srchash"}
    for h in home["homes"]:
        files.add(h["folder"] + "/About/About.xml")
        for p in h["only"]:
            full = os.path.join(REPO, p)
            if os.path.isdir(full):
                for dp, _ds, fs in os.walk(full):
                    files.update(os.path.relpath(os.path.join(dp, f), REPO) for f in fs)
            else:
                files.add(p)
    for rel in sorted(files):
        os.makedirs(os.path.dirname(os.path.join(root, rel)), exist_ok=True)
        shutil.copyfile(os.path.join(REPO, rel), os.path.join(root, rel))
    with open(os.path.join(root, CB + "/Assemblies/RimMandrake.CreatureBehaviors.dll"), "w") as f:
        f.write("dll base\n")
    with open(os.path.join(root, SCRIPT), "w") as f:
        f.write("".join("def scene_%s(rows):\n    return 1\n\n\n" % t[3:] for t in tests if t.startswith("sc_")))
    os.makedirs(os.path.join(root, CON, "version"), exist_ok=True)
    with open(os.path.join(root, CON, "version", "test_table.json"), "w") as f:
        json.dump({"mod": "DirectSun", "tests": tests}, f, indent=1)
    git(root, "add", "-A", ".")
    git(root, "commit", "-q", "-m", "base")
    return root, git(root, "rev-parse", "HEAD").strip()


def edit(root, rel, n):
    p = os.path.join(root, rel)
    text = open(p, encoding="utf-8").read()
    if rel.endswith(".cs"):
        m = re.search(r"\b(class|struct)\s+\w+[^{]*\{", text)
        text = text[:m.end()] + "\n        private static int replayFix%d = %d;" % (n, n) + text[m.end():]
    else:
        text = text.replace("</Defs>", "<!-- replay fix %d -->\n</Defs>" % n, 1)
    open(p, "w", encoding="utf-8").write(text)
    dll = Path(root, CB, "Assemblies", "RimMandrake.CreatureBehaviors.dll")
    with dll.open("a") as f:
        f.write("fix %d\n" % n)
    stamp = dll.with_suffix(".dll.srchash")
    with stamp.open(encoding="utf-8") as f:
        project, _, *sources = f.read().splitlines()
        newline = f.newlines
    if rel.startswith(S) and rel.endswith(".cs"):
        source = rel[len(S):]
        source_hash = hashlib.sha256(Path(p).read_bytes()).hexdigest()
        sources = [line for line in sources if line.partition(" ")[2] != source]
        sources.append(f"{source_hash} {source}")
    dll_hash = hashlib.sha256(dll.read_bytes()).hexdigest()
    with stamp.open("w", encoding="utf-8", newline=newline) as f:
        f.write("\n".join([project, f"# dll: {dll_hash}", *sorted(sources)]) + "\n")


def main():
    tests = table()
    root, base = build_repo(tests)
    out = []
    try:
        for n, (name, rel) in enumerate(FIXES, 1):
            git(root, "checkout", "-q", "--detach", base)
            edit(root, rel, n)
            git(root, "commit", "-q", "-am", name)
            RR._HOMES.clear()
            res = RR.relate(root, "DirectSun", tests, {t: {"mod_sha": base} for t in tests})
            live = sorted(t for t in res["touched"] if t.startswith("sc_"))
            off = sorted(t for t in res["touched"] if not t.startswith("sc_"))
            out.append({"fix": name, "file": rel, "touched": len(res["touched"]), "live": len(live), "offline": len(off),
                        "unreadable": len(res["unreadable"]), "of": len(tests)})
            print("%-38s %-55s touched %2d of %d (live %2d, offline %d, unreadable %d)" % (
                name, rel.split("/")[-1], len(res["touched"]), len(tests), len(live), len(off), len(res["unreadable"])))
    finally:
        shutil.rmtree(root, ignore_errors=True)
    med = statistics.median(o["touched"] for o in out)
    print("median: %s of %d checks (%d live scenes, %d offline)" % (med, len(tests), sum(t.startswith("sc_") for t in tests),
                                                                 sum(not t.startswith("sc_") for t in tests)))
    if "--json" in sys.argv:
        json.dump({"fixes": out, "median": med, "checks": len(tests)}, open(sys.argv[sys.argv.index("--json") + 1], "w"),
                  indent=1)
    return 0


if __name__ == "__main__":
    sys.exit(main())
