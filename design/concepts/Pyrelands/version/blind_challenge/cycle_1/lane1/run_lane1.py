#!/usr/bin/env python3
"""Run blind lane 1 (Pyrelands 0.3.0, cycle 1) against the shipped kernels and the mod tree.
    python3 run_lane1.py [--mod-root <mod dir>] [--kernel <file.cs> ...] [--out <rows.jsonl>]
Stages BlindLane1.cs and the Verse-free kernels it tests (each --kernel replaces the staged kernel of the same file name) under
/mnt/d/ClaudeWork/rimmandrake/scratch/pyrelands_blind_c1_lane1 (dotnet.exe cannot build from a WSL path; LANE1_STAGE overrides),
builds and runs them with the Windows dotnet, adds blind_defs.py's rows (settings, defs, art, text) and the not_kernel rows of the
in-scope bars whose logic is game-side, writes one JSON row per line and prints the counts. Exit 0 = no FAIL row."""
import argparse, glob, json, os, shutil, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, *[".."] * 7))
MOD = os.path.join(REPO, "src/RimMandrake/Pyrelands")
sys.path.insert(0, os.path.join(REPO, "src/RimMandrake/Utils"))
KERNELS = ["Kernel/RM_FireEcoKernel.cs", "Kernel/RM_BurnKernel.cs", "Kernel/RM_FireHawkRewardsKernel.cs"]
CSPROJ = """<Project Sdk="Microsoft.NET.Sdk"><PropertyGroup><OutputType>Exe</OutputType><TargetFramework>net8.0</TargetFramework>
<LangVersion>latest</LangVersion><Nullable>disable</Nullable><ImplicitUsings>disable</ImplicitUsings></PropertyGroup></Project>"""

# In-scope bars whose logic is game-side (or Ignition's): one row each, UNSETTLED, owed to Stage 6.
NOT_KERNEL = [
    ("NK_POPULATIONS_MAP", ["populations_are_the_biomes_own"],
     "the live map census (no donor plant or animal, >= 2 fire-hawks and >= 8 ashwallows after the top-up, slow thirst, clean mapgen log) "
     "needs a generated map; settles with the quicktest census of a fresh Pyrelands map"),
    ("NK_WALK_SEASON", ["walk_season_on_the_pyre"],
     "two weeks of ordinary play with a mid-way reload: save/reload digest equality, second pass, switches off/on; settles only on the walk"),
    ("NK_RUINS_SCORCHED", ["inv_ruins_scorched"],
     "ruins blackened at mapgen through Ignition's ash and soot (GenStep code); settles with a fresh map's ruin footprint read"),
    ("NK_WEATHER_LIVE", ["inv_weather"],
     "the three skies' looks, cinderfall's lightning, black rain washing Ignition's ash, a game condition's forced weather never ordinary rain; "
     "settles with the live sky scene"),
    ("NK_FIRE_CATCHES", ["fire_catches_and_runs"],
     "a spark in standing grass becomes a downwind front the same day on Ignition's fire; Ignition's kernel and the live map, not a Pyrelands kernel"),
    ("NK_SMOKE_CHOKES", ["pyre_smoke_weather_chokes"],
     "visible smoke banks, one Ignition lung condition outdoors, spared in a closed clean room, a gas mask helps; settles in the live smoke scene"),
    ("NK_GRASS_UNDER_ASH", ["grass_still_seen_under_ash"],
     "standing grass drawn visible under fallen ash, bare ash only where no grass stands, low grass hidden but alive under very deep ash: a drawing "
     "question, settles with a capture and a state read"),
    ("NK_BURN_FROM_UPWIND", ["burn_comes_from_upwind"],
     "after 'The Burn is coming' the front enters through the grass from the upwind side; Ignition's edge choice reads the declared bearing; "
     "settles live (or on Ignition's kernel with Pyrelands' declaration as fixture)"),
    ("NK_ONE_ASH_ONE_LUNG", ["one_ash_one_smoke_harm"],
     "ash that falls, ash a fire leaves and ash that buries are one store drawn once, and smoke weather plus fire smoke give one lung condition; "
     "a doubled-effect census of a running map"),
    ("NK_HAWK_LETTER_LIVE", ["inv_firehawk_hunt_rewards"],
     "the letter names the hawk and jumps to it; butchering anything but a hunted fire-hawk never gives a crestfeather (the butcher hook's race check)"),
    ("NK_SETTINGS_ALL_OFF_RUNS", ["mechanics_switch_plain_no_biome", "inv_settings_gate"],
     "with every Pyrelands switch off the game still runs clean: a live run (or lane 2's read of each switch's read site)"),
    ("NK_ASH_FIELD_LIVE", ["inv_ash_field"],
     "ash that falls, blows and banks is Ignition's one store (saved Pyrelands ash moved once at load); shores ragged with a mud and rich-soil ring: "
     "game-side, settles live"),
    ("NK_BURN_CLOCK_DECLARED", ["inv_burn_line_fire_clock"],
     "the clock, bearing, standing-burn odds and opening front are declared to Ignition and fire-tick effects still seed scorch-fruit on Ignition's fire: "
     "the declaration's reader is game-side"),
]


def ullai_off_row(mod_root):
    """Lane 2's read of the game-side top-up D_ROSTER_ULLAI_OFF named (GenStep_PyrelandsFireCast): Generate tops up the hawks and
    ashwallows, then BalanceGrazers adds ashwallow groups (wildGroupSize max) while grazers <= big predators, up to
    MaxBalanceGroups. Neither reads the Ullai switch. PASS when that loop is wired and its ceiling outruns a map whose whole
    vanilla animal budget (the step's own figure, area x density / 10000 = 13.1 on 250 x 250) came up big predators."""
    import re as _re
    src = open(os.path.join(mod_root, "Source", "GenStep_PyrelandsFireCast.cs"), encoding="utf-8").read()
    gen = _re.search(r"public override void Generate\(Map map, GenStepParams parms\)\s*\{(.*?)\n        \}", src, _re.S)
    body = gen.group(1) if gen else ""
    order = [body.find('TopUp(map, "RM_FireHawk"'), body.find('TopUp(map, "RM_Ashwallow"'), body.find("BalanceGrazers(map);")]
    loop = _re.search(r"for \(int g = 0; g < MaxBalanceGroups; g\+\+\)\s*\{\s*PyrelandsAnimalMix\.Census\(map, out grazers, out bigPredators\);"
                      r"\s*if \(grazers > bigPredators\) return;\s*if \(SpawnGroup\(map, kind, groupSize\) == 0\) break;", src)
    mg = _re.search(r"const int MaxBalanceGroups = (\d+);", src)
    ma = _re.search(r"const int MinAshwallows = (\d+);", src)
    groups = int(mg.group(1)) if mg else 0
    min_ash = int(ma.group(1)) if ma else 0
    ash_group = 3   # RM_Ashwallow wildGroupSize 1~3 (Defs), the loop spawns its max
    budget = 13.1
    reads_ullai = "ullaiEnabled" in src
    ok = all(i >= 0 for i in order) and order == sorted(order) and loop is not None and not reads_ullai and min_ash + groups * ash_group > budget
    return dict(id="D_ROSTER_ULLAI_OFF", bars=["populations_are_the_biomes_own"], kind="sweep", verdict="PASS" if ok else "FAIL", cases=1,
                detail="settled in lane 2 by the game-side top-up it named: Generate tops up hawks then ashwallows (>= %d) then BalanceGrazers, "
                       "which adds ashwallow groups of %d while grazers <= big predators, up to %d groups (wired: %s; reads the Ullai switch: %s); "
                       "with Ullai off a map whose whole budget (%.1f) came up big predators still ends with %d+ grazers. Left: the live census "
                       "(NK_POPULATIONS_MAP)" % (min_ash, ash_group, groups, loop is not None and order == sorted(order), reads_ullai, budget,
                                                 min_ash + groups * ash_group))


def switches_off_row(mod_root):
    """Lane 2's read of each switch's read site (the instrument NK_SETTINGS_ALL_OFF_RUNS named): the builder's
    T_SETTINGS_SWEEP_OFFLINE facts read (every setting has a reader), gated (every switch under "Mod enabled" is read only where
    the gate is consulted), entry_gated (each Harmony entry point consults the gate in its own body) and job_ends_off (a job a
    switch starts ends once it goes off), each shown red on a planted fault in this cycle (PF_GATE_IGNORES_MASTER) or by the
    test's own mutants. The in-game half ("the game still runs clean") stays with the walk's gate-off read (sc_walk)."""
    sweep = os.path.join(mod_root, "selftest_pyrelands_settings_sweep.py")
    p = subprocess.run([sys.executable, sweep], capture_output=True, text=True, timeout=400)
    want = ("read", "gated", "entry_gated", "job_ends_off")
    got = {l.split()[0]: l.split()[1] for l in p.stdout.splitlines() if l.split() and l.split()[0] in want and len(l.split()) > 1}
    ok = p.returncode == 0 and all(got.get(w) == "ok" for w in want)
    return dict(id="NK_SETTINGS_ALL_OFF_RUNS", bars=["mechanics_switch_plain_no_biome", "inv_settings_gate"], kind="fixed",
                verdict="PASS" if ok else "FAIL", cases=len(want),
                detail="settled in lane 2 by the static read of every switch's read site (T_SETTINGS_SWEEP_OFFLINE facts %s, rc %d); "
                       "the in-game 'runs clean' read stays with sc_walk's gate-off step" % (got, p.returncode))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--mod-root", default=MOD)
    ap.add_argument("--kernel", action="append", default=[])
    ap.add_argument("--out", default=os.path.join(HERE, "lane1_rows.jsonl"))
    ap.add_argument("--lane2", action="store_true", help="after the blind record: settle NK_SETTINGS_ALL_OFF_RUNS by the read of each switch's read site")
    a = ap.parse_args()
    stage = os.environ.get("LANE1_STAGE", "/mnt/d/ClaudeWork/rimmandrake/scratch/pyrelands_blind_c1_lane1")
    os.makedirs(stage, exist_ok=True)
    for f in glob.glob(os.path.join(stage, "*.cs")):
        os.remove(f)
    over = {os.path.basename(k): k for k in a.kernel}
    for k in KERNELS:
        b = os.path.basename(k)
        shutil.copy(over.get(b, os.path.join(a.mod_root, "Source", k)), os.path.join(stage, b))
    shutil.copy(os.path.join(HERE, "BlindLane1.cs"), stage)
    open(os.path.join(stage, "BlindLane1.csproj"), "w").write(CSPROJ)
    rows = []
    d = subprocess.run([sys.executable, os.path.join(HERE, "blind_defs.py"), "--mod-root", a.mod_root], capture_output=True, text=True, timeout=400)
    rows += [json.loads(l) for l in d.stdout.splitlines() if l.startswith("{")]
    if a.lane2:
        rows = [ullai_off_row(a.mod_root) if r["id"] == "D_ROSTER_ULLAI_OFF" else r for r in rows]
    if d.returncode or not rows:
        rows.append(dict(id="L1_DEFS_RUN", bars=["inv_settings_gate"], kind="fixed", verdict="FAIL", cases=1, detail="blind_defs.py failed: " + d.stderr[-600:]))
    from winbuild import dotnet_exe
    dn = dotnet_exe()
    win = subprocess.run(["wslpath", "-w", stage], capture_output=True, text=True, check=True).stdout.strip()
    b = subprocess.run([dn, "build", win + "\\BlindLane1.csproj", "-c", "Release", "--nologo", "-v", "q"], capture_output=True, text=True, timeout=400)
    if b.returncode:
        rows.append(dict(id="L1_KERNEL_BUILD", bars=[], kind="fixed", verdict="FAIL", cases=1,
                         detail="kernels + tests did not compile: " + (b.stdout[-900:] + b.stderr[-300:]).replace("\n", " ")))
    else:
        r = subprocess.run([dn, win + "\\bin\\Release\\net8.0\\BlindLane1.dll"], capture_output=True, text=True, timeout=400)
        got = [json.loads(l) for l in r.stdout.splitlines() if l.startswith("{")]
        rows += got
        if r.returncode not in (0, 1) or not got:
            rows.append(dict(id="L1_KERNEL_RUN", bars=[], kind="fixed", verdict="FAIL", cases=1, detail="run failed rc %s: %s" % (r.returncode, r.stderr[-600:])))
    for id_, bars, why in NOT_KERNEL:
        if a.lane2 and id_ == "NK_SETTINGS_ALL_OFF_RUNS":
            rows.append(switches_off_row(a.mod_root))
            continue
        rows.append(dict(id=id_, bars=bars, kind="not_kernel", verdict="UNSETTLED", cases=0, detail=why))
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    with open(a.out, "w") as f:
        for row in rows:
            f.write(json.dumps(row) + "\n")
    c = {}
    for row in rows:
        c[row["verdict"]] = c.get(row["verdict"], 0) + 1
    print("LANE1", json.dumps(c), "rows", len(rows), "->", a.out)
    for row in rows:
        if row["verdict"] in ("FAIL",) or (row["verdict"] == "UNSETTLED" and row["kind"] != "not_kernel"):
            print(row["verdict"], row["id"], row["detail"][:300])
    sys.exit(1 if c.get("FAIL") else 0)


main()
