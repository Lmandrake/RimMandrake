#!/usr/bin/env python3
"""T_SCENARIO_BURROWER_FLEES (support): pyre_burrower_flees caller & kernel check.

Exercises the real RM_FireEcoKernel.BurrowerFleeAnswer and BurrowMayStart over every state combination
(compiling the shipped C# kernel) and checks the caller wiring in RM_BurrowHeatReaction.cs and
RM_JobGiver_BurrowOnFire.cs:
  - A domed ashwallow (burrower=true, burrowed=true) stays domed (answer 1: flee suppressed);
  - A standing ashwallow in dive range (wouldDive=true) dives into RM_Burrow instead of fleeing (answer 2);
  - A standing ashwallow outside dive range (wouldDive=false) ignores fire flee and keeps grazing (answer 1);
  - Non-burrowers (burrower=false) or non-fire flee are left untouched by vanilla (answer 0);
  - Both callers gate on conditions (PyrelandsMechanicsGate.On && RM_PyrelandsSettings.burrowOnFireEnabled),
    never on the biome;
  - Every planted fault goes red while the clean copy passes.

Run: python3 src/RimMandrake/Pyrelands/selftest_pyrelands_scenario_burrower_flees.py
Exit 0 = PASS, 1 = FAIL, 2 = COULD NOT LOOK.
"""
from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
UTILS = HERE.parent / "Utils"
SRC = HERE / "Source"
KERNEL = SRC / "Kernel" / "RM_FireEcoKernel.cs"
REACTION = SRC / "RM_BurrowHeatReaction.cs"
GIVER = SRC / "RM_JobGiver_BurrowOnFire.cs"

CS_TOKEN = re.compile(
    r'''@"(?:""|[^"])*"|"(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*'|//[^\r\n]*|/\*.*?\*/''',
    re.DOTALL,
)


def strip_comments(text: str) -> str:
    return CS_TOKEN.sub(lambda m: " " if m[0].startswith("/") else m[0], text)


def find_dotnet() -> str | None:
    forced = os.environ.get("WINBUILD_DOTNET", "").strip()
    if forced and os.path.isfile(forced):
        return forced
    for cand in (
        shutil.which("dotnet"),
        "/opt/homebrew/bin/dotnet",
        "/usr/local/bin/dotnet",
        "/mnt/c/Users/Mandrake/.dotnet/dotnet.exe",
        "/mnt/c/Program Files/dotnet/dotnet.exe",
    ):
        if cand and os.path.isfile(cand):
            return cand
    return None


def wsl_to_win(p: Path) -> str:
    s = str(p.resolve())
    m = re.match(r"^/mnt/([a-zA-Z])/(.*)$", s)
    if m:
        return f"{m.group(1).upper()}:\\" + m.group(2).replace("/", "\\")
    return s


HARNESS = r"""
using System;
using RimMandrake.Pyrelands;

namespace BurrowerFleeHarness
{
    static class Program
    {
        static int Main()
        {
            int cases = 0;
            int fail = 0;
            Action<bool, string> check = (ok, msg) => { cases++; if (!ok) { fail++; Console.WriteLine("FAIL " + msg); } };

            // 1. Non-burrower: always vanilla (0)
            foreach (bool burrowed in new[] { false, true })
            foreach (bool fleeFire in new[] { false, true })
            foreach (bool wouldDive in new[] { false, true })
                check(RM_FireEcoKernel.BurrowerFleeAnswer(false, burrowed, fleeFire, wouldDive) == 0,
                      $"non-burrower ({burrowed},{fleeFire},{wouldDive}) != 0");

            // 2. Domed burrower: always suppress flee (1)
            foreach (bool fleeFire in new[] { false, true })
            foreach (bool wouldDive in new[] { false, true })
                check(RM_FireEcoKernel.BurrowerFleeAnswer(true, true, fleeFire, wouldDive) == 1,
                      $"domed burrower ({fleeFire},{wouldDive}) != 1");

            // 3. Standing burrower fleeing fire within dive range -> dive (2)
            check(RM_FireEcoKernel.BurrowerFleeAnswer(true, false, true, true) == 2,
                  "standing burrower in dive range fleeing fire != 2 (dive)");

            // 4. Standing burrower fleeing fire outside dive range -> suppress fire flee (1)
            check(RM_FireEcoKernel.BurrowerFleeAnswer(true, false, true, false) == 1,
                  "standing burrower outside dive range fleeing fire != 1 (keep grazing)");

            // 5. Standing burrower fleeing non-fire threat -> vanilla (0)
            foreach (bool wouldDive in new[] { false, true })
                check(RM_FireEcoKernel.BurrowerFleeAnswer(true, false, false, wouldDive) == 0,
                      $"standing burrower non-fire threat (wouldDive={wouldDive}) != 0");

            // 6. Timeout cooldown gate
            check(RM_FireEcoKernel.BurrowMayStart(10000, -1, 1500), "no prior timeout refused");
            check(!RM_FireEcoKernel.BurrowMayStart(10500, 10000, 1500), "within timeout cooldown allowed");
            check(RM_FireEcoKernel.BurrowMayStart(11500, 10000, 1500), "after timeout cooldown refused");

            Console.WriteLine($"KERNEL_CASES={cases} FAIL={fail}");
            return fail == 0 ? 0 : 1;
        }
    }
}
"""


def check_callers(reaction_src: str, giver_src: str) -> list[str]:
    faults: list[str] = []
    r = strip_comments(reaction_src)
    g = strip_comments(giver_src)

    # ActiveBurrower checks extension + gate + switch, never biome
    ab_m = re.search(r"ActiveBurrower\(Pawn pawn\)\s*\{([^}]*)\}", r)
    ab_body = ab_m.group(1) if ab_m else ""
    if "HasModExtension<RM_BurrowOnFireExtension>()" not in ab_body:
        faults.append("RM_BurrowHeatReaction.ActiveBurrower does not require RM_BurrowOnFireExtension")
    if "PyrelandsMechanicsGate.On" not in ab_body or "RM_PyrelandsSettings.burrowOnFireEnabled" not in ab_body:
        faults.append("RM_BurrowHeatReaction.ActiveBurrower does not consult gate and burrowOnFireEnabled")
    if "RM_FireEcoKernel.BurrowerFleeAnswer(burrower, burrowed, false, false) == 1" not in r:
        faults.append("Prefix_AnimalFlee does not consult BurrowerFleeAnswer for domed burrower")
    if "RM_FireEcoKernel.BurrowerFleeAnswer(true, false, true, RM_JobGiver_BurrowOnFire.WouldDive(pawn))" not in r:
        faults.append("Postfix_AnimalFlee does not pass RM_JobGiver_BurrowOnFire.WouldDive(pawn) to BurrowerFleeAnswer")
    if not re.search(r"case\s+2\s*:\s*__result\s*=\s*JobMaker\.MakeJob\(PyrelandsMechanicsDefOf\.RM_Burrow\)\s*;", r):
        faults.append("Postfix_AnimalFlee does not issue RM_Burrow on case 2")

    # WouldDive gates on conditions, not biome
    if "PyrelandsMechanicsGate.On" not in g or "RM_PyrelandsSettings.burrowOnFireEnabled" not in g:
        faults.append("RM_JobGiver_BurrowOnFire.WouldDive does not consult gate and burrowOnFireEnabled")
    if "if (!RM_FireEcoKernel.BurrowMayStart(" not in g:
        faults.append("RM_JobGiver_BurrowOnFire.WouldDive does not gate on !RM_FireEcoKernel.BurrowMayStart")
    if "FireIsNear(pawn, map, ext.detectionRadius)" not in g:
        faults.append("RM_JobGiver_BurrowOnFire.WouldDive does not check FireIsNear")

    for name, src in (("RM_BurrowHeatReaction.cs", r), ("RM_JobGiver_BurrowOnFire.cs", g)):
        if re.search(r"IsPyrelandsMap|Biome\??\.defName|\"RM_Pyrelands\"", src):
            faults.append(f"{name} gates on biome instead of conditions")

    return faults


MUTANTS = [
    ("domed burrower not protected in Prefix_AnimalFlee", "reaction",
     "RM_FireEcoKernel.BurrowerFleeAnswer(burrower, burrowed, false, false) == 1", "false"),
    ("standing burrower drops dive in Postfix_AnimalFlee", "reaction",
     "__result = JobMaker.MakeJob(PyrelandsMechanicsDefOf.RM_Burrow);", "__result = null;"),
    ("reaction drops burrowOnFireEnabled switch", "reaction",
     "&& RM_PyrelandsSettings.burrowOnFireEnabled", ""),
    ("reaction adds biome gate", "reaction",
     "ActiveBurrower(Pawn pawn)\n        {",
     "ActiveBurrower(Pawn pawn)\n        {\n            if (pawn?.Map?.Biome?.defName != \"RM_Pyrelands\") return false;"),
    ("giver drops timeout cooldown", "giver",
     "if (!RM_FireEcoKernel.BurrowMayStart(", "if (false && !RM_FireEcoKernel.BurrowMayStart("),
    ("giver adds IsPyrelandsMap gate", "giver",
     "return FireIsNear(pawn, map, ext.detectionRadius);",
     "if (!burnLine.IsPyrelandsMap) return false; return FireIsNear(pawn, map, ext.detectionRadius);"),
]


def run_kernel_harness() -> tuple[bool, str]:
    dotnet = find_dotnet()
    if not dotnet:
        return False, "COULD NOT LOOK: dotnet not found"
    stage = None
    if dotnet.endswith(".exe"):
        sys.path.insert(0, str(UTILS))
        from rmpaths import rm_str  # noqa: E402
        stage = Path(os.environ.get("WINBUILD_ROOT", rm_str("build")))
        stage.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="pyre-burrow-flee-", dir=stage) as tmp:
        d = Path(tmp)
        shutil.copyfile(KERNEL, d / "RM_FireEcoKernel.cs")
        (d / "Program.cs").write_text(HARNESS, encoding="utf-8")
        csproj = d / "BurrowerFleeHarness.csproj"
        csproj.write_text(
            '<Project Sdk="Microsoft.NET.Sdk"><PropertyGroup><OutputType>Exe</OutputType>'
            '<TargetFramework>net8.0</TargetFramework><LangVersion>latest</LangVersion>'
            '<ImplicitUsings>disable</ImplicitUsings><Nullable>disable</Nullable></PropertyGroup></Project>',
            encoding="utf-8",
        )
        proj_arg = wsl_to_win(csproj) if stage is not None else str(csproj)
        sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "Utils")) if "winbuild" not in sys.modules else None
        import winbuild  # noqa: E402   # a lost WSL launch of dotnet.exe is retried there
        p = winbuild.run_interop_captured([dotnet, "run", "--project", proj_arg], capture_output=True, text=True)
        return p.returncode == 0, ((p.stdout or "") + "\n" + (p.stderr or "")).strip()


def main() -> int:
    for p in (KERNEL, REACTION, GIVER):
        if not p.is_file():
            print(f"COULD NOT LOOK: missing {p}")
            return 2

    reaction_src = REACTION.read_text(encoding="utf-8-sig")
    giver_src = GIVER.read_text(encoding="utf-8-sig")

    faults = check_callers(reaction_src, giver_src)
    if faults:
        for f in faults:
            print("FAIL", f)
        return 1

    red = 0
    for label, which, old, new in MUTANTS:
        r_m, g_m = reaction_src, giver_src
        if which == "reaction":
            if old not in r_m:
                print(f"FAIL mutant {label!r}: anchor missing in RM_BurrowHeatReaction.cs")
                return 1
            r_m = r_m.replace(old, new, 1)
        else:
            if old not in g_m:
                print(f"FAIL mutant {label!r}: anchor missing in RM_JobGiver_BurrowOnFire.cs")
                return 1
            g_m = g_m.replace(old, new, 1)
        m_faults = check_callers(r_m, g_m)
        if not m_faults:
            print(f"FAIL mutant {label!r} stayed green")
            return 1
        red += 1

    ok, out = run_kernel_harness()
    print(out)
    if not ok:
        if "COULD NOT LOOK" in out:
            return 2
        print("T_SCENARIO_BURROWER_FLEES: FAIL (kernel harness failed)")
        return 1

    print(f"T_SCENARIO_BURROWER_FLEES: PASS (kernel + callers green, {red}/{len(MUTANTS)} mutants red)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
