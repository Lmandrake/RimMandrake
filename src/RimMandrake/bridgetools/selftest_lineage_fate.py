#!/usr/bin/env python3
"""Offline checks for the `fate` of jawa/thing_lineage (JawaBenchLineageFateCore.cs). No game or bridge.

Danger guarded (bridge review 2026-12-13, lineage-fate-misreads-nested-destroy, MEASURED_NO_GAME.md): the engine
destroys a meal eaten whole inside Thing.Ingested and a stack merged whole inside Thing.TryAbsorbStack, so the destroy
is journalled first; a fate rule that wants the destroy after the ingest or absorb reads `destroyed:Vanish`, and a
caller that follows a meal or a merge loses it. The C# harness (LineageFateSelfTest/Program.cs) runs the production
rule on the engine's journal orders; the source check holds the tool and its postfixes to that rule.
RM_LINEAGE_SOURCE can point at a planted copy.
"""

import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "src/RimMandrake/Utils"))
import winbuild  # noqa: E402

SOURCE = Path(os.environ.get("RM_LINEAGE_SOURCE", ROOT))
BRIDGE = SOURCE / "src/RimMandrake/bridgetools/JawaBench.BridgeTools"
CORE = "JawaBenchLineageFateCore.cs"
TOOL = "JawaBenchSituationalTools.cs"
UNITS = ("meal_eaten_whole_engine_order", "stack_merged_whole_engine_order", "whole_meal_with_events_between",
         "whole_meal_destroy_not_journalled", "partial_ingest_then_destroyed_later", "partial_merge_then_burned",
         "partial_ingest_destroy_before_is_not_eaten", "partial_merge_then_whole_ingest", "plain_destroy", "detached_and_gone", "no_events")


def source_findings(bridge):
    """The tool reads its fate from the core, and both postfixes mark a whole consumption."""
    code = (bridge / TOOL).read_text(encoding="utf-8-sig")
    need = {
        "the ingest postfix marks a meal eaten whole": "whole: __instance.Destroyed)",
        "the absorb postfix marks a stack merged whole": "whole: other.Destroyed)",
        "a meal eaten whole counts its whole stack": "__instance.Destroyed ? __state.I0",
        "the event row carries whole": "e.whole",
    }
    findings = [why for why, text in need.items() if text not in code]
    if not re.search(
        r"if\s*\(t == null\)\s*\{\s*fate\s*=\s*JawaBenchLineageFateCore\.Fate\([^;]+\);\s*"
        r"results\.Add\(new\s*\{\s*id,\s*found\s*=\s*false,\s*fate\s*,",
        code,
    ):
        findings.append("the missing-item response uses the fate returned by JawaBenchLineageFateCore.Fate")
    return findings


def units(bridge):
    dotnet = shutil.which("dotnet")
    windows = not dotnet and shutil.which("wslpath")
    if windows:
        dotnet = winbuild.dotnet_exe()
    if not dotnet:
        raise RuntimeError("no .NET SDK could be located")

    def native(path):
        return subprocess.check_output(["wslpath", "-w", str(path)], text=True).strip() if windows else str(path)

    tmp_root = ROOT / ".git"
    if windows:      # a Windows SDK reading a \\wsl$ tree is slow (selftest_deviation_record.py): build on agent storage
        tmp_root = Path(subprocess.check_output(
            [sys.executable, str(Path.home() / "dev/Lodestar/bin/lib/agent_storage.py"), "rimmandrake"],
            text=True).strip()) / "scratch"
        tmp_root.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="lineagefate-", dir=tmp_root) as tmp:
        d = Path(tmp)
        shutil.copy2(HERE / "LineageFateSelfTest/Program.cs", d)
        shutil.copy2(bridge / CORE, d)
        (d / "Test.csproj").write_text(
            '<Project Sdk="Microsoft.NET.Sdk"><PropertyGroup><TargetFramework>net8.0</TargetFramework>'
            '<OutputType>Exe</OutputType><ImplicitUsings>disable</ImplicitUsings></PropertyGroup></Project>')
        env = dict(os.environ, DOTNET_CLI_TELEMETRY_OPTOUT="1")
        # Timeouts guard a hung dotnet.exe (a WSL interop launch that never returns); a cold build measured under 30 s.
        build = winbuild.run_interop_captured([dotnet, "build", native(d / "Test.csproj"), "--disable-build-servers", "-v:q"],
                                              cwd=d, env=env, capture_output=True, text=True, timeout=300)
        if build.returncode:
            raise RuntimeError(build.stdout + build.stderr)
        run = winbuild.run_interop_captured([dotnet, native(d / "bin/Debug/net8.0/Test.dll")],
                                            cwd=d, env=env, capture_output=True, text=True, timeout=120)
    return dict(line[2:].split(" ", 1) for line in run.stdout.splitlines() if line.startswith("U "))


def main():
    failed = 0
    bad = source_findings(BRIDGE)
    for line in bad:
        print("FAIL source:", line)
    failed += bool(bad)
    if not bad:
        print("PASS source: the tool and both postfixes use the core's rule and the whole mark")
    try:
        got = units(BRIDGE)
    except (OSError, RuntimeError, subprocess.TimeoutExpired) as exc:
        print(f"COULD NOT LOOK at the lineage fate core: {exc} - UNMEASURED, not a pass or a fail")
        return 1
    for name in UNITS:
        result = got.get(name)
        failed += result != "ok"
        print(f"{'PASS' if result == 'ok' else 'FAIL'} {name}: {result or 'the harness did not run the check'}")
    print(f"lineage fate: {len(UNITS) + 1 - failed} checks passed of {len(UNITS) + 1}")
    return int(failed > 0)


if __name__ == "__main__":
    sys.exit(main())
