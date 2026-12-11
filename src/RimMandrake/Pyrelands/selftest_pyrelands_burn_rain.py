#!/usr/bin/env python3
"""Run the production Burn rain prefix, kernel and biome accessor with small game stubs.

Each planted fault must compile, then fail its corresponding assertion.
"""
import os
from pathlib import Path
import sys
import tempfile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "Utils"))
import winbuild  # noqa: E402

SOURCE = HERE / "Source"
PROJECT = """<Project Sdk="Microsoft.NET.Sdk">
  <PropertyGroup><OutputType>Exe</OutputType><TargetFramework>net8.0</TargetFramework></PropertyGroup>
</Project>
"""
STUBS = """
namespace RimWorld
{
    public class BiomeDef
    {
        public Verse.DefModExtension Extension;
        public T GetModExtension<T>() where T : Verse.DefModExtension => Extension as T;
    }
    public class WeatherDef { public float rainRate; }
    public class WeatherDecider { public WeatherDef ForcedWeather; }
}
namespace Verse
{
    using RimWorld;
    public class DefModExtension { }
    public class WeatherManager { public WeatherDef curWeather; public int curWeatherAge; }
    public class FireWatcher { public bool LargeFireDangerPresent; }
    public class Map
    {
        public BiomeDef Biome;
        public WeatherManager weatherManager = new WeatherManager();
        public FireWatcher fireWatcher = new FireWatcher();
    }
    public static class Log
    {
        public static void WarningOnce(string message, int key) => throw new System.Exception(message);
    }
}

"""

CASES = {
    "prefix": """
        var rain = new WeatherDef { rainRate = 1.1f };
        var map = new Map { Biome = new BiomeDef {
            Extension = new RM_PyrelandsBiomeTraits { burnMakesRain = true }
        } };
        map.fireWatcher.LargeFireDangerPresent = true;
        map.weatherManager.curWeather = rain;
        map.weatherManager.curWeatherAge = 1250;
        var decider = new WeatherDecider();
        Check(!Patch_RainOutlastsBurn.Prefix(decider, map, 4000), "young rain was cut short");
        map.weatherManager.curWeatherAge = 4001;
        Check(Patch_RainOutlastsBurn.Prefix(decider, map, 4000), "expired rain blocked vanilla");
        map.weatherManager.curWeatherAge = 1250;
        decider.ForcedWeather = new WeatherDef();
        Check(Patch_RainOutlastsBurn.Prefix(decider, map, 4000), "forced weather blocked vanilla");
    """,
    "kernel": """
        int forced = RM_FireEcoKernel.BurnDryTicks(true, true, true, true, false, true, 7250, 250);
        int unforced = RM_FireEcoKernel.BurnDryTicks(true, true, true, true, false, false, 7250, 250);
        Check(forced == 0, "forced weather did not reset the dry clock");
        Check(unforced == 7500, "unforced weather did not advance the dry clock");
    """,
    "trait": """
        Check(!RM_PyrelandsBiomeTraits.BurnMakesRain(new BiomeDef()), "unextended biome opted in");
        Check(!RM_PyrelandsBiomeTraits.BurnMakesRain(new BiomeDef { Extension = new RM_PyrelandsBiomeTraits() }),
              "default extension opted in");
        Check(RM_PyrelandsBiomeTraits.BurnMakesRain(new BiomeDef {
            Extension = new RM_PyrelandsBiomeTraits { burnMakesRain = true }
        }), "explicit opt-in was ignored");
    """,
}
MUTANTS = {
    "prefix": ("return !RM_FireEcoKernel.RainOutlastsBurn(", "return true || !RM_FireEcoKernel.RainOutlastsBurn(",
               "young rain was cut short"),
    "kernel": ("|| skyWet || weatherForced", "|| skyWet", "forced weather did not reset the dry clock"),
    "trait": ("Of(biome)?.burnMakesRain ?? false", "Of(biome)?.burnMakesRain ?? true", "unextended biome opted in"),
}


def main():
    rain = (SOURCE / "PyrelandsBurnRain.cs").read_text(encoding="utf-8-sig")
    # Run the prefix itself without its Harmony startup registration.
    prefix = rain[rain.index("        public static bool Prefix("):rain.rindex("\n    }")]
    production = {
        "prefix": ("using System; using RimWorld; using Verse;\n"
                   "namespace RimMandrake.Pyrelands { public static class Patch_RainOutlastsBurn {\n"
                   + prefix + "\n} }\n"),
        "kernel": (SOURCE / "Kernel" / "RM_FireEcoKernel.cs").read_text(encoding="utf-8-sig"),
        "trait": (SOURCE / "PyrelandsMechanicsGate.cs").read_text(encoding="utf-8-sig"),
    }
    variants = {}
    for name, (old, new, failure) in MUTANTS.items():
        if production[name].count(old) != 1:
            raise SystemExit("FAIL: mutant anchor must occur once for " + name)
        variants[name] = production[name].replace(old, new)

    os.makedirs(winbuild.BUILD_ROOT, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="PyrelandsBurnRain_", dir=winbuild.BUILD_ROOT) as tmp:
        work = Path(tmp)
        (work / "BurnRain.csproj").write_text(PROJECT, encoding="utf-8")
        (work / "Stubs.cs").write_text(STUBS, encoding="utf-8")
        # Keep each mutant independent. Use separate namespaces so one build can test all variants.
        program = ["using System; using RimWorld; using Verse;"]
        for name in ("prefix", "kernel", "trait", "real"):
            namespace = "BurnRain_" + name
            for part, real in production.items():
                code = variants[name] if name == part else real
                (work / f"{namespace}_{part}.cs").write_text(
                    code.replace("namespace RimMandrake.Pyrelands", "namespace " + namespace, 1), encoding="utf-8"
                )
            (work / f"{namespace}_Settings.cs").write_text(f"""
namespace {namespace}
{{
    static class RM_PyrelandsSettings {{ public static bool pyrelandsEnabled = true; }}
    static class MapComponent_PyrelandsBurnRain {{ public static bool Enabled => true; }}
}}
""", encoding="utf-8")
            cases = "".join(CASES.values()) if name == "real" else CASES[name]
            program.append(f"""
namespace {namespace}
{{
    static class Tests
    {{
        static void Check(bool ok, string message)
        {{
            if (!ok) throw new InvalidOperationException(message);
        }}
        public static void Run()
        {{
            {cases}
        }}
    }}
}}
""")
        program.append("static class Program { static int Main(string[] args) { try { switch (args[0]) {")
        for name in (*MUTANTS, "real"):
            program.append(f'case "{name}": BurnRain_{name}.Tests.Run(); break;')
        program.append("} return 0; } catch (Exception e) { Console.WriteLine(e.Message); return 1; } } }")
        (work / "Program.cs").write_text("\n".join(program), encoding="utf-8")
        win = winbuild.win(tmp)
        dotnet = winbuild.dotnet_exe()
        build = winbuild.run_interop_captured(
            [dotnet, "build", win + "\\BurnRain.csproj", "-c", "Release", "--nologo"],
            cwd=tmp, capture_output=True, text=True, timeout=300,
        )
        if build.returncode:
            print(build.stdout + build.stderr)
            return 1
        for name in (*MUTANTS, "real"):
            run = winbuild.run_interop_captured(
                [dotnet, win + "\\bin\\Release\\net8.0\\BurnRain.dll", name],
                cwd=tmp, capture_output=True, text=True, timeout=120,
            )
            if name == "real":
                ok = run.returncode == 0
            else:
                ok = run.returncode == 1 and run.stdout.strip() == MUTANTS[name][2]
            print(f"{name}: {'PASS' if ok else 'FAIL'} {run.stdout.strip()}")
            if not ok:
                print(run.stderr)
                return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
