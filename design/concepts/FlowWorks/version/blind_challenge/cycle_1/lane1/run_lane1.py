#!/usr/bin/env python3
"""Run blind lane 1 (FlowWorks 0.2.0, cycle 1, judge-1796584913) against the 0.2.0 kernels and the mod tree.
    python3 run_lane1.py [--mod-root <mod dir>] [--kernel <file.cs> ...] [--out <rows.jsonl>]
Stages BlindLane1.cs, the Verse-free kernels it tests (each --kernel replaces the staged kernel of the same file name), and
stubs whose bodies are cut verbatim from the shipped sources (RM_PitReliefMath.SluiceHalf, the LineSurface enum, the dig and
pump constants), under /mnt/d/ClaudeWork/rimmandrake/scratch/flowworks_blind_c1_lane1 (dotnet.exe cannot build from a WSL
path; LANE1_STAGE overrides), builds and runs them with the Windows dotnet, adds blind_defs.py's rows, writes one JSON row per
line and prints the counts. Exit 0 = no FAIL row."""
import argparse, glob, json, os, re, shutil, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, *[".."] * 7))
MOD = os.path.join(REPO, "src/RimMandrake/FlowWorks")
sys.path.insert(0, os.path.join(REPO, "src/RimMandrake/Utils"))
KERNELS = ["Machinery/RM_PoolIntakeMath.cs", "RM_PumpRate.cs", "Machinery/RM_LiquidPickerMath.cs", "Machinery/RM_TankGaugeMath.cs",
           "Machinery/RM_FountainLoopMath.cs", "Machinery/RM_FountainLookMath.cs", "Sheet/RM_RainCollectMath.cs",
           "Machinery/RM_BuriedPipeMath.cs", "Swale/RM_SwaleFloorMath.cs", "RM_SluiceFaceMath.cs", "Superdeep/RM_UnderLiquidSignMath.cs",
           "Pits/Suspension/RM_RailingLayerMath.cs", "Machinery/RM_WorksFootprintMath.cs", "RM_Volume.cs"]
CSPROJ = """<Project Sdk="Microsoft.NET.Sdk"><PropertyGroup><OutputType>Exe</OutputType><TargetFramework>net8.0</TargetFramework>
<LangVersion>latest</LangVersion><Nullable>disable</Nullable><ImplicitUsings>disable</ImplicitUsings></PropertyGroup></Project>"""


def const(src, name):
    m = re.search(r"const\s+\w+\s+" + name + r"\s*=\s*([^;]+);", src)
    if not m:
        raise SystemExit("constant %s not found" % name)
    return m.group(1).strip()


def block(src, start_pat):
    """The text from the match of start_pat to its balanced closing brace."""
    m = re.search(start_pat, src)
    if not m:
        raise SystemExit("block %r not found" % start_pat)
    i = src.index("{", m.end() - 1 if src[m.end() - 1] == "{" else m.end())
    depth = 0
    for j in range(i, len(src)):
        depth += {"{": 1, "}": -1}.get(src[j], 0)
        if depth == 0:
            return src[m.start():j + 1]
    raise SystemExit("unbalanced %r" % start_pat)


def stubs(mod):
    S = lambda p: open(os.path.join(mod, "Source", p), encoding="utf-8").read()
    pm, dd, lc, pr = S("RM_PumpMath.cs"), S("RM_DigDepthMath.cs"), S("Machinery/RM_LineCrossingMath.cs"), S("RM_PitReliefMath.cs")
    return ("using System;\nnamespace RimMandrake.FlowWorks {\n"
            " public static class RM_PumpMath { public const int CycleTicks = %s; public const int TankUnitsPerLevel = RM_Volume.UnitsPerLevel; }\n"
            " public static class RM_DigDepthMath { public const int WorkPerNotch = %s; public const int MaxDigCeiling = %s; }\n"
            " public static class RM_StockMath { public const float MinPerCellVolume = 0f; }\n"
            " public static class RM_PitReliefMath {\n%s\n }\n}\n"
            "namespace RimMandrake.FlowWorks.Machinery {\n%s\n}\n") % (
        const(pm, "CycleTicks"), const(dd, "WorkPerNotch"), const(dd, "MaxDigCeiling"),
        block(pr, r"public static void SluiceHalf\("), block(lc, r"public enum LineSurface\b"))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--mod-root", default=MOD)
    ap.add_argument("--kernel", action="append", default=[])
    ap.add_argument("--out", default=os.path.join(HERE, "lane1_rows.jsonl"))
    a = ap.parse_args()
    stage = os.environ.get("LANE1_STAGE", "/mnt/d/ClaudeWork/rimmandrake/scratch/flowworks_blind_c1_lane1")
    os.makedirs(stage, exist_ok=True)
    for f in glob.glob(os.path.join(stage, "*.cs")):
        os.remove(f)
    over = {os.path.basename(k): k for k in a.kernel}
    for k in KERNELS:
        b = os.path.basename(k)
        shutil.copy(over.get(b, os.path.join(a.mod_root, "Source", k)), os.path.join(stage, b))
    shutil.copy(os.path.join(HERE, "BlindLane1.cs"), stage)
    open(os.path.join(stage, "Stubs.cs"), "w").write(stubs(a.mod_root))
    open(os.path.join(stage, "BlindLane1.csproj"), "w").write(CSPROJ)
    rows = []
    d = subprocess.run([sys.executable, os.path.join(HERE, "blind_defs.py"), "--mod-root", a.mod_root, "--data-cs", os.path.join(stage, "Lane1Data.cs")],
                       capture_output=True, text=True, timeout=400)
    rows += [json.loads(l) for l in d.stdout.splitlines() if l.startswith("{")]
    if not any(r["id"] == "L1_NAME_ABOUT" for r in rows):
        rows.append(dict(id="L1_DEFS_RUN", bars=["mod_named_earth_and_water"], kind="fixed", verdict="FAIL", cases=1, detail="blind_defs.py failed: " + d.stderr[-600:]))
    from winbuild import dotnet_exe
    dn = dotnet_exe()
    win = subprocess.run(["wslpath", "-w", stage], capture_output=True, text=True, check=True).stdout.strip()
    b = subprocess.run([dn, "build", win + "\\BlindLane1.csproj", "-c", "Release", "--nologo", "-v", "q"], capture_output=True, text=True, timeout=400)
    if b.returncode:
        rows.append(dict(id="L1_KERNEL_BUILD", bars=[], kind="fixed", verdict="FAIL", cases=1, detail="kernels + tests did not compile: " + (b.stdout[-900:] + b.stderr[-300:]).replace("\n", " ")))
    else:
        r = subprocess.run([dn, win + "\\bin\\Release\\net8.0\\BlindLane1.dll"], capture_output=True, text=True, timeout=400)
        got = [json.loads(l) for l in r.stdout.splitlines() if l.startswith("{")]
        rows += got
        if r.returncode not in (0, 1) or not got:
            rows.append(dict(id="L1_KERNEL_RUN", bars=[], kind="fixed", verdict="FAIL", cases=1, detail="run failed rc %s: %s" % (r.returncode, r.stderr[-600:])))
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    with open(a.out, "w") as f:
        for row in rows:
            f.write(json.dumps(row) + "\n")
    c = {}
    for row in rows:
        c[row["verdict"]] = c.get(row["verdict"], 0) + 1
    print("LANE1", json.dumps(c), "rows", len(rows), "->", a.out)
    for row in rows:
        if row["verdict"] in ("FAIL", "UNSETTLED"):
            print(row["verdict"], row["id"], row["detail"][:300])
    sys.exit(1 if c.get("FAIL") else 0)


main()
