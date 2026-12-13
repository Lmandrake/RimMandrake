#!/usr/bin/env python3
"""Run blind lane 1 (LeaningScrub 0.1.0, cycle 1) against the shipped kernels.
    python3 run_lane1.py [--mod-root <LeaningScrub dir>] [--kernel <file.cs> ...] [--out <rows.jsonl>]
Runs blind_observers.py (the three offline instrument bars) against --mod-root, stages BlindLane1.cs with the Verse-free
kernels it tests (each --kernel replaces the staged kernel of the same file name) under
/mnt/d/ClaudeWork/rimmandrake/scratch/leaningscrub_blind_c1_lane1 (dotnet.exe cannot build from a WSL path; LANE1_STAGE
overrides), builds and runs them with the Windows dotnet, and adds one not_kernel UNSETTLED row for each in-scope bar
whose logic is game-side. Exit 0 = no FAIL row."""
import argparse, glob, json, os, shutil, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, *[".."] * 7))
MOD = os.path.join(REPO, "src/RimMandrake/LeaningScrub")
sys.path.insert(0, os.path.join(REPO, "src/RimMandrake/Utils"))
KERNELS = ["RM_SmotherKernel.cs", "RM_FuelKernel.cs", "RM_CoatKernel.cs", "RM_BlazeKernel.cs", "RM_HealingKernel.cs",
           "RM_LeanKernel.cs", "RM_IslandKernel.cs", "RM_GlideKernel.cs", "RM_CrownMobKernel.cs", "RM_StallHuntKernel.cs"]
CSPROJ = """<Project Sdk="Microsoft.NET.Sdk"><PropertyGroup><OutputType>Exe</OutputType><TargetFramework>net8.0</TargetFramework>
<LangVersion>latest</LangVersion><Nullable>disable</Nullable><ImplicitUsings>disable</ImplicitUsings></PropertyGroup></Project>"""

# The 123 in-scope bars (brief: first version, every bar new).
IN_SCOPE = """biome_cast weather_calendar wind_sound lean_heading plant_lean gale_dust stall_freeze gale_exposure gale_turbines
gale_raid_weight upwind_scent downwind_fire ripple windbreak_lee stall_hunter vine_islands vine_creep vine_growth_exemption
vine_hazard dripping_harvest twitcher hollow_passage crown_mob rearing walking hoard quench sworn shedding strangler weeper
sleeper lure smother_craft dead_cane_fuel sweetline_landmark sweetline_canopy sweetline_shed sweetline_scratching
sweetline_felt_bank felt_comfort sweetline_visits runway_bloom vissler_arm_food thornhold_quills thornhold_den_stand
surrik_crustswim ribbonwhip_wind_concealment shirrel_glide shirrel_flight_art rollbug_carrion ruin_injections wind_vaporator
scavenger_camps fire_stamping calling_pyre save_aliases acoustic_payload proximity_hatch settings dependable_home_routes
ordered_crossing_policy fire_maker_witness_trail premium_dead_cane shokka_ambush fuzzviper_ambush ribbonwhip_canopy_route
pillowmoss_wet_spot tanglefuzz_den_ecology cruststar_grazing_ecology vissler_finite_arm_regrowth bark_wardens_removed
farmer_camps_removed sweetline_scratching_healing route_observer witness_observer economy_observer wind_plain gale_drawing
wind_audio working_wind raid_weight scent fire_bias stall_wait concealment lee_reveal stall_predation island_land creep
home_routes ordered_travel vine_contact dripping hollow crown smother_claim cane_fuel tree_landmark tree_shed tree_scratch
tree_healing tree_bank tree_traces native_cast bloom arm_regrowth arm_food thornhold_quill thornhold_den surrik shokka
fuzzviper ribbon_route pillowmoss tanglefuzz cruststar shirrel_flight rollbug stamping maker cuts colony_walk""".split()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--mod-root", default=MOD)
    ap.add_argument("--kernel", action="append", default=[])
    ap.add_argument("--out", default=os.path.join(HERE, "lane1_rows.jsonl"))
    ap.add_argument("--lane2", action="store_true", help="after the blind record: settle the economy accountant row in lane 2")
    a = ap.parse_args()
    rows = []
    p = subprocess.run([sys.executable, os.path.join(HERE, "blind_observers.py"), "--mod-root", a.mod_root] + (["--lane2"] if a.lane2 else []),
                       capture_output=True, text=True, timeout=400)
    got = [json.loads(l) for l in p.stdout.splitlines() if l.startswith("{")]
    rows += got
    if p.returncode or not got:
        rows.append(dict(id="L1_OBSERVERS_RUN", bars=["route_observer", "witness_observer", "economy_observer"], kind="fixed",
                         verdict="FAIL", cases=0, detail="blind_observers.py failed rc %s: %s" % (p.returncode, p.stderr[-600:])))
    stage = os.environ.get("LANE1_STAGE", "/mnt/d/ClaudeWork/rimmandrake/scratch/leaningscrub_blind_c1_lane1")
    os.makedirs(stage, exist_ok=True)
    for f in glob.glob(os.path.join(stage, "*.cs")):
        os.remove(f)
    over = {os.path.basename(k): k for k in a.kernel}
    for k in KERNELS:
        shutil.copy(over.get(k, os.path.join(a.mod_root, "Source", "Kernel", k)), os.path.join(stage, k))
    shutil.copy(os.path.join(HERE, "BlindLane1.cs"), stage)
    open(os.path.join(stage, "BlindLane1.csproj"), "w").write(CSPROJ)
    from winbuild import dotnet_exe
    dn = dotnet_exe()
    win = subprocess.run(["wslpath", "-w", stage], capture_output=True, text=True, check=True).stdout.strip()
    b = subprocess.run([dn, "build", win + "\\BlindLane1.csproj", "-c", "Release", "--nologo", "-v", "q"],
                       capture_output=True, text=True, timeout=500)
    if b.returncode:
        rows.append(dict(id="L1_KERNEL_BUILD", bars=[], kind="fixed", verdict="FAIL", cases=1,
                         detail="kernels + tests did not compile: " + (b.stdout[-900:] + b.stderr[-300:]).replace("\n", " ")))
    else:
        r = subprocess.run([dn, win + "\\bin\\Release\\net8.0\\BlindLane1.dll"], capture_output=True, text=True, timeout=400)
        got = [json.loads(l) for l in r.stdout.splitlines() if l.startswith("{")]
        rows += got
        if r.returncode not in (0, 1) or not got:
            rows.append(dict(id="L1_KERNEL_RUN", bars=[], kind="fixed", verdict="FAIL", cases=1,
                             detail="run failed rc %s: %s" % (r.returncode, r.stderr[-600:])))
    covered = {bar for row in rows for bar in row["bars"]}
    for bar in IN_SCOPE:
        if bar not in covered:
            rows.append(dict(id="NK_" + bar.upper(), bars=[bar], kind="not_kernel", verdict="UNSETTLED", cases=0,
                             detail="the bar's logic is game-side (defs, Harmony patches, jobs, map components, art or a live "
                                    "observation); no Verse-free kernel holds it. Settles at Stage 6 by its live scene "
                                    "(scenes.json sc_ entry for this bar)."))
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    with open(a.out, "w") as f:
        for row in rows:
            f.write(json.dumps(row) + "\n")
    c = {}
    for row in rows:
        c[row["verdict"]] = c.get(row["verdict"], 0) + 1
    print("LANE1", json.dumps(c), "rows", len(rows), "->", a.out)
    for row in rows:
        if row["verdict"] == "FAIL" or (row["verdict"] == "UNSETTLED" and row["kind"] != "not_kernel"):
            print(row["verdict"], row["id"], row["detail"][:300])
    sys.exit(1 if c.get("FAIL") else 0)


main()
