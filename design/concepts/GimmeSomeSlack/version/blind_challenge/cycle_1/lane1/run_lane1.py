#!/usr/bin/env python3
"""Run blind lane 1 (GimmeSomeSlack 0.4.0, cycle 1, judge-1796606538).
    python3 run_lane1.py [--mod-root <mod dir>] [--kernel <AerialMath.cs or another staged file> ...] [--out <rows.jsonl>]
Stages BlindLane1.cs, the kernel Source/Aerial/AerialMath.cs, the shipped fallen-wire polish Source/Aerial/FallenUnkink.cs and
every Verse-free file of Source/Core and src/RimMandrake/_Shared/SlackGeometry (so the fallen wire is the one the game draws)
under /mnt/d/ClaudeWork/rimmandrake/scratch/gimmesomeslack_blind_c1_lane1 (dotnet.exe cannot build from a WSL path;
LANE1_STAGE overrides). Each --kernel replaces the staged file of the same name. Builds and runs with the Windows dotnet, adds
blind_settings.py's rows and the not_kernel rows, writes one JSON row per line and prints the counts. Exit 0 = no FAIL row."""
import argparse, glob, json, os, shutil, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, *[".."] * 7))
MOD = os.path.join(REPO, "src/RimMandrake/GimmeSomeSlack")
SHARED = os.path.join(REPO, "src/RimMandrake/_Shared/SlackGeometry")
sys.path.insert(0, os.path.join(REPO, "src/RimMandrake/Utils"))
CSPROJ = """<Project Sdk="Microsoft.NET.Sdk"><PropertyGroup><OutputType>Exe</OutputType><TargetFramework>net8.0</TargetFramework>
<LangVersion>latest</LangVersion><Nullable>disable</Nullable><ImplicitUsings>disable</ImplicitUsings><NoWarn>CS0168;CS0219;CS8321</NoWarn></PropertyGroup></Project>"""
VERSE = ("using Verse", "using UnityEngine", "using RimWorld", "using HarmonyLib")

# Bars whose logic is game-side (no kernel decides them): one not_kernel row each, owed to Stage 6.
NOT_KERNEL = [
    ("cords_join_stubs_on_position_and_slope", "stub positions and directions per art piece (StubArt in Core/StubJoinAudit.cs) and the drawn cords of every look and rotation; no AerialMath kernel. Settles: the mod's StubJoinAudit over every art piece x look x rotation, plus a live capture of a junction box, switch, plug, strip, wall plate, rock hole and outlet with cords attached, and of a whipping live end."),
    ("launch_names_wires_that_snap", "the real launch confirm dialog and which anchors Gravship.AddThing puts aboard; the kernel part is lane-1 PASS (L1_LAUNCH_*). Settles: the dialog scene (cancelled launch, no flight) reading the dialog text."),
    ("launch_warning_forgets_unlinked_wire", "the live order cancel -> unlink -> launch again, through the real dialog patch and (with wire jobs on) the colonist's unlink job. Settles: the dialog scene run twice around an unlink."),
    ("fallen_wire_curves_onto_ground", "the drawn cable at play zoom and the live shock contacts; the kernel geometry is lane-1 rows L1_FALLEN_*. Settles: one look at a fallen wire and the contact read beside it."),
    ("retract_broken_wires_job", "the colonist walks, works and reels the wires; the game removes every fallen cord and cut span (including the half lying at the far pole) and the exemption is applied to the right pawn. Settles: a live pole with a dead, a distant and a flown-away partner, the job run and a ground read after."),
    ("link_is_colonist_job", "the planned wire drawing, the job giver and the cancel gizmo. Settles: live link with wire jobs on, power read before and after the job, cancel before the job."),
    ("unlink_is_colonist_job", "the job giver, the wire staying drawn and powered, the cancel gizmo. Settles: live unlink with power read before and after the job."),
    ("shock_floor_laid_like_floor", "placement on a powered grid cell by cell, the style of its run, the live/dead art switch on power. No kernel. Settles: live build of a patch on each look, power cut by a switch."),
    ("shock_floor_zaps_crossers", "contact detection on a live/dead floor for hostiles and animals. No kernel. Settles: a live animal walked across a live and a dead patch (no raid)."),
    ("zap_reads_the_body", "the zap outcome table (knockout, throw, stagger, EMP stun, heart attack) lives outside AerialMath (only ShockTakes is here). Settles: the mod's zap table code against a person, a person-size animal, a very large animal, a mechanoid and a weak heart, on two maps and factions."),
    ("zap_tells_the_player", "spark, sound and message text. No kernel. Settles: a live zap of a colonist and of a colony animal, message text read."),
    ("live_wire_electrifies_liquid", "the liquid reach fill over terrain and the remote zap. No kernel in lane-1 inputs. Settles: the fill code over a pond grid offline, and a live pawn some cells out in a pond with a live wire end."),
    ("electrified_liquid_shown_and_cut", "crackle over the reach, the inspect line naming the wire, and the stop on power cut. No kernel. Settles: a live pond read before and after the switch is flipped."),
    ("liquid_conducts_by_its_nature", "reach per conductivity class (Strong > Water, None = 0) lives outside AerialMath; the sea patch is lane-1 L1_DEFS_SEA_CONDUCTS_STRONG. Settles: the reach fill over a salt and a fresh pond of the same shape, and spilled fuel."),
    ("wires_lean_with_ignition_wind", "reading Ignition's wind vector at the span and the normal the drawer uses; the kernel lean is lane-1 L1_WIND_*. Settles: the drawer's caller (which normal 'lat' is drawn along) and a live look with Ignition wind."),
    ("new_switches_plain_default_on", "each switch acting on the current map (floors go dead, liquid stops, wire work instant). Defaults and labels are lane-1 L1_SETTING_*. Settles: live flips of each switch on a running map."),
]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--mod-root", default=MOD)
    ap.add_argument("--kernel", action="append", default=[])
    ap.add_argument("--out", default=os.path.join(HERE, "lane1_rows.jsonl"))
    a = ap.parse_args()
    stage = os.environ.get("LANE1_STAGE", "/mnt/d/ClaudeWork/rimmandrake/scratch/gimmesomeslack_blind_c1_lane1/build")
    if os.path.isdir(stage):
        shutil.rmtree(stage)
    os.makedirs(stage)
    files = [os.path.join(a.mod_root, "Source/Aerial/AerialMath.cs"), os.path.join(a.mod_root, "Source/Aerial/FallenUnkink.cs")]
    for f in sorted(glob.glob(os.path.join(a.mod_root, "Source/Core/*.cs"))) + sorted(glob.glob(os.path.join(SHARED, "*.cs"))):
        if not any(v in open(f, encoding="utf-8").read() for v in VERSE):
            files.append(f)
    over = {os.path.basename(k): k for k in a.kernel}
    for f in files:
        b = os.path.basename(f)
        shutil.copy(over.get(b, f), os.path.join(stage, b))
    shutil.copy(os.path.join(HERE, "BlindLane1.cs"), stage)
    open(os.path.join(stage, "BlindLane1.csproj"), "w").write(CSPROJ)
    rows = []
    d = subprocess.run([sys.executable, os.path.join(HERE, "blind_settings.py"), "--mod-root", a.mod_root], capture_output=True, text=True, timeout=400)
    rows += [json.loads(l) for l in d.stdout.splitlines() if l.startswith("{")]
    if d.returncode or not rows:
        rows.append(dict(id="L1_SETTINGS_RUN", bars=[], kind="fixed", verdict="FAIL", cases=1, detail="blind_settings.py failed: " + d.stderr[-600:]))
    from winbuild import dotnet_exe
    dn = dotnet_exe()
    win = subprocess.run(["wslpath", "-w", stage], capture_output=True, text=True, check=True).stdout.strip()
    b = subprocess.run([dn, "build", win + "\\BlindLane1.csproj", "-c", "Release", "--nologo", "-v", "q"], capture_output=True, text=True, timeout=500)
    if b.returncode:
        rows.append(dict(id="L1_KERNEL_BUILD", bars=[], kind="fixed", verdict="FAIL", cases=1,
                         detail="kernel + tests did not compile: " + (b.stdout[-900:] + b.stderr[-300:]).replace("\n", " ")))
    else:
        r = subprocess.run([dn, win + "\\bin\\Release\\net8.0\\BlindLane1.dll"], capture_output=True, text=True, timeout=500)
        got = [json.loads(l) for l in r.stdout.splitlines() if l.startswith("{")]
        rows += got
        if r.returncode not in (0, 1) or not got:
            rows.append(dict(id="L1_KERNEL_RUN", bars=[], kind="fixed", verdict="FAIL", cases=1, detail="run failed rc %s: %s" % (r.returncode, r.stderr[-600:])))
    for bar, why in NOT_KERNEL:
        rows.append(dict(id="L1_NOT_KERNEL_" + bar.upper(), bars=[bar], kind="not_kernel", verdict="UNSETTLED", cases=0, detail=why))
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    with open(a.out, "w") as f:
        for row in rows:
            f.write(json.dumps(row) + "\n")
    c = {}
    for row in rows:
        c[row["verdict"]] = c.get(row["verdict"], 0) + 1
    print("LANE1", json.dumps(c), "rows", len(rows), "->", a.out)
    for row in rows:
        if row["verdict"] in ("FAIL",):
            print(row["verdict"], row["id"], row["detail"][:400])
    sys.exit(1 if c.get("FAIL") else 0)


main()
