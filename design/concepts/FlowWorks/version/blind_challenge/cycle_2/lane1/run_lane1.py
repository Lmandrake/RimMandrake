#!/usr/bin/env python3
"""Run blind lane 1 (FlowWorks 0.2.0, cycle 2, judge-1796608921) against the shipped kernels, or planted copies.
    python3 run_lane1.py [--kernel <path/to/RM_X.cs>]... [--mod-root <dir>] [--out <rows.jsonl>]
Each --kernel replaces the shipped file of the same name. Two halves: BlindLane1.py (names, switches, pump defs) and
BlindLane1.cs (the Verse-free kernels), staged under /mnt/d/ClaudeWork/rimmandrake/scratch/flowworks_blind_c2_lane1/
(dotnet.exe cannot build from a WSL path). One JSON row per line; exit 0 = every decided row PASS."""
import argparse, glob, json, os, shutil, subprocess, sys
HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, *[".."] * 7))
MOD = os.path.join(REPO, "src/RimMandrake/FlowWorks")
STAGE = os.environ.get("FW_LANE1_STAGE", "/mnt/d/ClaudeWork/rimmandrake/scratch/flowworks_blind_c2_lane1")
KERNELS = ["Source/Machinery/RM_FountainLoopMath.cs", "Source/Machinery/RM_FountainLookMath.cs",
           "Source/Machinery/RM_LiquidPickerMath.cs", "Source/Sheet/RM_RainCollectMath.cs",
           "Source/Machinery/RM_PoolIntakeMath.cs", "Source/RM_PumpRate.cs", "Source/RM_PumpMath.cs", "Source/RM_Volume.cs", "Source/RM_StockMath.cs"]
CSPROJ = """<Project Sdk="Microsoft.NET.Sdk"><PropertyGroup><OutputType>Exe</OutputType><TargetFramework>net8.0</TargetFramework>
<LangVersion>latest</LangVersion><Nullable>disable</Nullable><ImplicitUsings>disable</ImplicitUsings></PropertyGroup></Project>"""

# Bars in this round's scope whose deciding logic is game-side: drawn looks, UI, jobs, terrain, maps, raids, saves.
NOT_KERNEL = [
    ("inv_dig_depth", "the dig job, designator and terrain change at D1-D4 in game; T_WALL_FACES changed, a drawn read"),
    ("inv_looks", "wall faces and water looks drawn at play zoom"),
    ("canal_reads_as_dug", "captures of the four depths and four directions, and the dig job's game hours"),
    ("walk_moat_season", "a reload from a mid-way save on the small list, the master switch toggled mid-game"),
    ("pipe_follows_pit_floor_and_wall", "pipe placement over a dug pit and its re-route after a dig or fill in game"),
    ("buried_pipe_shows_and_exposes", "the pipe overlay over a buried pipe and the cut exposing it, drawn"),
    ("tank_side_shows_fill_and_liquid", "the sight glass / inset window drawn per tank look as it fills"),
    ("canal_film_crops_drink", "the film's look by depth and crops drinking it on a live map"),
    ("pour_spreads_inspect_tells", "a pour's spread drawn over time and the inspect pane of a wet cell"),
    ("swale_soaks_and_enriches", "the swale floor's soak and the fertility change around it on a live map"),
    ("dig_fill_repair_in_one_place", "the dig control UI, its preview and the loose-ground refusal message"),
    ("pit_depth_reads_beside_pawn", "a pit drawn beside a pawn at several depths"),
    ("water_reaches_shut_sluice_face", "the water drawn against a shut sluice's panel"),
    ("hidden_body_shows_still_sign", "the sign drawn over a body or pawn under opaque liquid"),
    ("drawbridge_clean_shores_and_looks", "the drawbridge's drawn footing, look chooser and raised-span pathing"),
    ("steel_bridge_pawn_planted", "a pawn drawn on a steel bridge deck and the railing over its legs"),
    ("deployed_reel_hides_feed", "the reel drawn at an outlet with its feed pipe under its base"),
    ("works_on_approved_footprints", "the four works' footprints, rebuild on the same cells, ports through rotation in game"),
    ("feature_switches_plain_by_conditions", "with every switch off an old save loads and runs clean; mechanics act by their conditions on any map"),
    ("raiders_find_their_own_way", "a played raid (raid tests paused): UNRUN until raid_pause lifts"),
    ("fountain_runs_and_returns", "the fountain building feeding its loop from a real network, the ditch and intake in game"),
    ("fountain_liquid_reads_by_motion", "the motion and the ice drawn at play zoom"),
    ("set_liquid_per_tank_and_outlet", "the per-end chooser gizmos and the network's real flows"),
    ("monitor_opens_network_panel", "the panel window opened at the monitor and at a connected part"),
    ("pool_intake_feeds_pump", "an intake built in a deep pool, the pool drawn dropping"),
    ("bigger_pump_serves_more", "the station keeping a set of outlets fed in play"),
    ("rain_fills_open_moat_and_tank", "the weather on a live map filling an open moat and tank, a roof keeping it out"),
]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--kernel", action="append", default=[])
    ap.add_argument("--mod-root", default=MOD)
    ap.add_argument("--out", default=os.path.join(HERE, "lane1_rows.jsonl"))
    a = ap.parse_args()
    rows = []
    s = subprocess.run([sys.executable, os.path.join(HERE, "BlindLane1.py"), "--mod-root", a.mod_root], capture_output=True, text=True, timeout=300)
    rows += [json.loads(l) for l in s.stdout.splitlines() if l.startswith("{")]
    if not rows or s.returncode:
        rows.append({"id": "S_RUN", "bars": ["mod_named_earth_and_water"], "kind": "fixed", "verdict": "FAIL", "cases": 1,
                     "detail": "python half rc %s %s" % (s.returncode, s.stderr[-800:])})
    os.makedirs(STAGE, exist_ok=True)
    for f in glob.glob(os.path.join(STAGE, "*.cs")):
        os.remove(f)
    shutil.copy(os.path.join(HERE, "BlindLane1.cs"), STAGE)
    over = {os.path.basename(k): k for k in a.kernel}
    for k in KERNELS:
        b = os.path.basename(k)
        shutil.copy(over.get(b, os.path.join(a.mod_root, k)), os.path.join(STAGE, b))
    open(os.path.join(STAGE, "BlindLane1.csproj"), "w").write(CSPROJ)
    dn = sorted(glob.glob("/mnt/c/Users/*/.dotnet/dotnet.exe"))[0]
    win = subprocess.run(["wslpath", "-w", STAGE], capture_output=True, text=True, check=True).stdout.strip()
    b = subprocess.run([dn, "build", win + "\\BlindLane1.csproj", "-c", "Release", "--nologo", "-v", "q"], capture_output=True, text=True, timeout=400)
    if b.returncode:
        rows.append({"id": "K_BUILD", "bars": ["fountain_runs_and_returns"], "kind": "fixed", "verdict": "FAIL", "cases": 1, "detail": "kernel build failed: " + (b.stdout[-900:] + b.stderr[-300:])})
    else:
        r = subprocess.run([dn, win + "\\bin\\Release\\net8.0\\BlindLane1.dll"], capture_output=True, text=True, timeout=400)
        k = [json.loads(l) for l in r.stdout.splitlines() if l.startswith("{")]
        if not k or r.returncode:
            k.append({"id": "K_RUN", "bars": ["fountain_runs_and_returns"], "kind": "fixed", "verdict": "FAIL", "cases": 1, "detail": "kernel run rc %s %s" % (r.returncode, r.stderr[-800:])})
        rows += k
    for bar, why in NOT_KERNEL:
        rows.append({"id": "NK_" + bar.upper(), "bars": [bar], "kind": "not_kernel", "verdict": "UNSETTLED", "cases": 0,
                     "detail": "game-side, not decidable from a Verse-free kernel offline (Stage 6): " + why})
    with open(a.out, "w") as f:
        for row in rows:
            f.write(json.dumps(row) + "\n")
    c = {}
    for row in rows:
        c[row["verdict"]] = c.get(row["verdict"], 0) + 1
    print("LANE1", json.dumps(c), "rows", len(rows), "->", a.out)
    for row in rows:
        if row["verdict"] in ("FAIL", "INFO"):
            print(row["verdict"], row["id"], row["detail"][:600])
    sys.exit(1 if c.get("FAIL") else 0)


main()
