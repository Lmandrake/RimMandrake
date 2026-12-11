#!/usr/bin/env python3
"""Planted-defect selftest for lint_pyrelands_defs.py: clean on the real mod, then one planted defect at a time is caught.
(The companion mandrake.rut.pyrelandsmechanics is read from the repo, not from the copy, so its own defects are covered by the
parser sanity checks in the lint rather than by planting.)

    python3 src/RimMandrake/Pyrelands/selftest_pyrelands_lint.py
"""
import os as _os, sys as _sys; _sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.dirname(_os.path.abspath(__file__))), "Utils"))  # the shared helpers stay in src/RimMandrake/Utils
import os
import sys
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import modpack_lint_harness as H  # noqa: E402
import lint_pyrelands_defs as lint  # noqa: E402

B = "Defs/BiomeDefs/Pyrelands.xml"
U = "Source/PyrelandsTuning.cs"
PLANTS = [
    ("malformed rainfall range", B, "<rainfall>550~1000</rainfall>", "<rainfall>550~</rainfall>", "pyrelands-biome"),
    ("raid threshold above the arson-debt cap", U, "ArsonDebtRaidThreshold = 400f", "ArsonDebtRaidThreshold = 4000f", "pyrelands-tuning"),
    ("fire-front days reversed", U, "FireFrontMinDays = 2f", "FireFrontMinDays = 9f", "pyrelands-tuning"),
    ("charge hysteresis crossed", U, "FurnaceChargeSeekBelow = 0.75f", "FurnaceChargeSeekBelow = 0.99f", "pyrelands-tuning"),
    ("no dead band between bleed and charge", U, "FurnaceBleedAmbientC = 5f", "FurnaceBleedAmbientC = 50f", "pyrelands-tuning"),
    ("reseed retry longer than the quiet time", U, "StandingBurnRetryTicks = 2500", "StandingBurnRetryTicks = 999999", "pyrelands-tuning"),
    ("class typo in a think tree", "Defs/ThinkTreeDefs/RM_BurrowOnFireThinkTree.xml", 'Class="RimMandrake.Pyrelands.RM_JobGiver_BurrowOnFire"', 'Class="RimMandrake.Pyrelands.RM_JobGiver_BurrowOnFir"', "class-resolves"),
    ("biome worker class typo", B, "RimMandrake.Pyrelands.BiomeWorker_Pyrelands</workerClass>", "RimMandrake.Pyrelands.BiomeWorker_Pyrelandz</workerClass>", "pyrelands-biome"),
    ("rock-margin gravel back on", B, "<gravelTerrain>RM_FE_Ash_Deep</gravelTerrain>", "<gravelTerrain>RM_FE_Ground_Gravel</gravelTerrain>", "pyrelands-ground"),
    ("wide gravel fertility rung back", B, "<max>0.02</max>", "<max>0.10</max>", "pyrelands-ground"),
    ("rainfall band reversed", B, "<rainfall>550~1000</rainfall>", "<rainfall>1000~550</rainfall>", "pyrelands-biome"),
    ("score never beats arid shrubland", B, "<baseScore>30</baseScore>", "<baseScore>1</baseScore>", "pyrelands-biome"),
    ("plant density differs from the enforcer", B, "<plantDensity>16</plantDensity>", "<plantDensity>3</plantDensity>", "pyrelands-biome"),
    ("regrow days differ from the enforcer", B, "<wildPlantRegrowDays>5</wildPlantRegrowDays>", "<wildPlantRegrowDays>20</wildPlantRegrowDays>", "pyrelands-biome"),
    ("wild plant row not on the allowlist", B, "<RM_FE_Plant_Quickgrass>3.8</RM_FE_Plant_Quickgrass>", "<RM_FE_Plant_Quickgrass>3.8</RM_FE_Plant_Quickgrass><RM_FE_Plant_Other>1</RM_FE_Plant_Other>", "pyrelands-biome"),
    ("allowlisted plant undefined", "Source/WildPlantAllowlist.cs", '"RM_FE_Plant_Quickgrass",', '"RM_FE_Plant_Quickgras",', "pyrelands-biome"),
    ("settings key differs from field", "Source/RM_PyrelandsMod.cs", 'Scribe_Values.Look(ref sandShovelYieldMultiplier, "sandShovelYieldMultiplier", 1f);', 'Scribe_Values.Look(ref sandShovelYieldMultiplier, "shovelYield", 1f);', "settings-scribed"),
    ("settings default differs from initialiser", "Source/RM_PyrelandsMod.cs", '"sandShovelYieldMultiplier", 1f)', '"sandShovelYieldMultiplier", 2f)', "settings-scribed"),
    ("slider range excludes the default", "Source/RM_PyrelandsMod.cs", "list.Slider(sandShovelYieldMultiplier, 0.25f, 3f)", "list.Slider(sandShovelYieldMultiplier, 1.5f, 3f)", "settings-range"),
    ("a kernel file missing from the mod csproj", "Source/FireEcologyHook.csproj", '<Compile Include="Kernel\\RM_BurnKernel.cs" />', "", "compile-listed"),
    ("a kernel file missing from the fuzz project", "Source/SelfTest/Fuzz/RimMandrakePyrelands.Fuzz.csproj", '<Compile Include="..\\..\\Kernel\\RM_FireEcoKernel.cs" />', "", "pyrelands-kernel"),
    ("FurnaceWarmthMath missing from the fuzz project", "Source/SelfTest/Fuzz/RimMandrakePyrelands.Fuzz.csproj", '<Compile Include="..\\..\\FurnaceWarmthMath.cs" />', "", "pyrelands-kernel"),
    ("an engine reference inside a kernel", "Source/Kernel/RM_FireEcoKernel.cs", "using System;\n", "using System;\nusing Verse;\n", "pyrelands-kernel"),
    ("the Barbslinger's tail gun names no def", "Defs/ThingDefs_Races/RM_PyrelandsPortedFauna.xml", "<turretDef>RM_BarbslingerTailGun</turretDef>", "<turretDef>RM_BarbslingerTailGunX</turretDef>", "pyrelands-turret"),
    ("deep ash without the Medium affordance", "Defs/TerrainDefs/AshField.xml", "<li>Medium</li>", "", "pyrelands-affordance"),
    ("scorchable sand without Medium (Inherit=False list)", "Defs/TerrainDefs/ScorchableGround.xml", "<li>Heavy</li>\n      <li>Diggable</li>\n    </affordances>\n    <fertility>0.05</fertility>", "<li>Heavy</li>\n    </affordances>\n    <fertility>0.05</fertility>", "pyrelands-affordance"),
    ("the ember sortie job loses tryStartFlying", "Defs/JobDefs/RM_PyrelandsJobs.xml", "<tryStartFlying>true</tryStartFlying>", "", "pyrelands-flight"),
    ("burn-history constant changed under the fuzz", "Source/MapComponent_BurnLine.cs", "BurnHistoryIntervalTicks = 2500", "BurnHistoryIntervalTicks = 3000", "pyrelands-kernel"),
]

def companion_slider_plant():
    source = Path(lint.UTINNI, "Source", "PyrelandsMechanicsMod.cs").read_text(encoding="utf-8-sig")
    old = "Mathf.RoundToInt(list.Slider(flameHarvestMinFires, 1f, 50f))"
    new = "(int)list.Slider(flameHarvestMinFires, 0f, 50f)"
    clean, planted = [], []
    lint.check_flame_harvest_slider(source, lambda code, msg: clean.append((code, msg)))
    lint.check_flame_harvest_slider(source.replace(old, new, 1), lambda code, msg: planted.append((code, msg)))
    caught = old in source and not clean and any(
        code == "pyrelands-slider" and "can reach 0" in msg for code, msg in planted
    )
    print(("ok   " if caught else "FAIL ") + "companion cast slider allows zero fires")
    return caught


if __name__ == "__main__":
    companion_ok = companion_slider_plant()
    sys.exit(H.run("Pyrelands", "lint_pyrelands_defs.py", PLANTS) or int(not companion_ok))
