#!/usr/bin/env python3
"""Run blind lane 1 (UtilityCreatures 0.1.0, cycle 1) against the shipped kernels, or a substitute kernel file.
    python3 run_lane1.py [--kernel <path>]... [--src <UtilityCreatures dir>] [--out <rows.jsonl>]
--kernel replaces the shipped kernel file of the same base name (RM_UtilityTypes.cs, RM_OrderKernel.cs, RM_NatureKernel.cs,
RM_GizmoRuleKernel.cs); give it more than once to replace several. The shipped settings (field initialisers in
UtilityCreaturesMod.cs, read by regex) go to the C# test in UC_* variables. The def checks (species, trainables, the bare-handed
digger, no droid role) run here in Python and write their rows first. Stages BlindLane1.cs and the kernels under
$UC_LANE1_STAGE (default /mnt/d/ClaudeWork/rimmandrake/scratch/utilitycreatures_blind_c1_lane1; dotnet.exe cannot build from a WSL
path), builds with the per-user Windows dotnet and runs. Exit 0 = no FAIL row; 1 = a row FAILed; 2 = build or run failure."""
import argparse, glob, json, os, re, shutil, subprocess, sys
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, *[".."] * 7))
SRC = os.path.join(REPO, "src/RimMandrake/UtilityCreatures")
KERNELS = ("RM_UtilityTypes.cs", "RM_OrderKernel.cs", "RM_NatureKernel.cs", "RM_GizmoRuleKernel.cs")
CSPROJ = """<Project Sdk="Microsoft.NET.Sdk"><PropertyGroup><OutputType>Exe</OutputType><TargetFramework>net8.0</TargetFramework>
<LangVersion>latest</LangVersion><Nullable>disable</Nullable><ImplicitUsings>disable</ImplicitUsings><NoWarn>CS0162;CS0168;CS0219;CS8321</NoWarn></PropertyGroup></Project>"""
SETTINGS = ("commandsEnabled", "diggerNatureEnabled", "fellerNatureEnabled", "diggerNatureFrequency", "fellerNatureFrequency",
            "commandWorkSpeedMultiplier")


def row(id_, bars, kind, verdict, cases, detail):
    return {"id": id_, "bars": bars, "kind": kind, "verdict": verdict, "cases": cases, "detail": detail}


def settings_env(src):
    t = open(os.path.join(src, "Source", "UtilityCreaturesMod.cs"), encoding="utf-8").read()
    types = open(os.path.join(src, "Source", "Kernel", "RM_UtilityTypes.cs"), encoding="utf-8").read()
    consts = dict(re.findall(r"public const float (\w+) = ([0-9.]+)f;", types))
    env = {}
    for name in SETTINGS:
        m = re.search(r"public static (?:bool|float|int) %s = ([^;]+);" % name, t)
        v = m.group(1).strip() if m else "?"
        m2 = re.match(r"RM_UtilitySettingsSnapshot\.(\w+)$", v)
        if m2:
            v = consts.get(m2.group(1), "?")
        v = v.rstrip("fF")
        if re.match(r"^[0-9.]+$", v):
            v = ("%g" % float(v))
        env["UC_" + name] = v
    return env


def def_rows(src):
    rows = []
    defs = {}
    for f in sorted(glob.glob(os.path.join(src, "Defs", "**", "*.xml"), recursive=True)):
        for el in ET.parse(f).getroot():
            dn = el.findtext("defName")
            if dn:
                defs[(el.tag, dn)] = el
    races = {dn: el for (tag, dn), el in defs.items() if tag == "ThingDef" and el.find("race") is not None}
    trainables = {dn: el for (tag, dn), el in defs.items() if tag == "TrainableDef"}
    roles = {}
    for dn, el in races.items():
        for li in el.findall("comps/li"):
            if "CompProperties_UtilityCreature" in (li.get("Class") or ""):
                roles[dn] = (li.findtext("role") or "").strip()
    # every def carrying the utility comp
    all_comp = sorted(dn for (tag, dn), el in defs.items() for li in el.findall("comps/li") if "CompProperties_UtilityCreature" in (li.get("Class") or ""))
    ok = sorted(roles.values()) == ["Digger", "Feller"] and all_comp == sorted(roles)
    rows.append(row("defs_two_species_roles", ["inv_two_new_species", "two_beasts"], "fixed", "PASS" if ok else "FAIL", len(races),
                    "race ThingDefs %s; utility roles %s; defs carrying the utility comp %s (want one Digger and one Feller race)" % (sorted(races), roles, all_comp)))
    # no droid, mech or humanlike race takes the comp (inv_droid_orders)
    droidish = [dn for dn in all_comp if re.search(r"droid|mech", dn, re.I) or (races.get(dn) is not None and (races[dn].findtext("race/intelligence") or "") in ("Humanlike", "ToolUser"))]
    rows.append(row("defs_no_droid_takes_orders", ["inv_droid_orders"], "fixed", "PASS" if not droidish and ok else "FAIL", len(all_comp),
                    "defs that can take a utility command: %s; none is a droid, mech or humanlike. The kernels' role enum holds Digger and Feller only, and role None is refused at the button and the drag (rows button_follows_trainable, refuse_ground_and_reach)" % all_comp))
    # trainables: one new trainable per species, after Obedience, no Odyssey Dig
    fails = []
    want_tr = {}
    for dn, el in races.items():
        sts = [li.text.strip() for li in el.findall("race/specialTrainables/li")]
        want_tr[dn] = sts
        if "Dig" in sts:
            fails.append(dn + " carries Odyssey's Dig (R_NO_VANILLA_DIG)")
        if len(sts) != 1 or sts[0] not in trainables:
            fails.append(dn + " special trainables " + repr(sts))
    for dn, el in trainables.items():
        pre = [li.text.strip() for li in el.findall("prerequisites/li")]
        lp = float(el.findtext("listPriority") or "0")
        if "Obedience" not in pre:
            fails.append(dn + " has no Obedience prerequisite")
        if not lp < 1000:  # vanilla Obedience listPriority (Core TrainableDefs) is 1000; a lower one sorts after it
            fails.append(dn + " listPriority %s not after Obedience (1000)" % lp)
        if (el.findtext("specialTrainable") or "").strip().lower() != "true":
            fails.append(dn + " is not specialTrainable (would show for every species)")
    if len({tuple(v) for v in want_tr.values()}) != len(want_tr):
        fails.append("the species share a trainable")
    rows.append(row("defs_trainable_per_species", ["trained_command", "inv_training_directs"], "fixed", "PASS" if not fails else "FAIL", len(trainables),
                    "; ".join(fails) or "each species lists one special trainable of its own (%s), each with Obedience as prerequisite and listPriority under Obedience's 1000; no race carries Odyssey's Dig" % want_tr))
    # the digger digs bare-handed (inv_shovel_for_animals); nothing of ours asks for a tool
    dig = [dn for dn, r in roles.items() if r == "Digger"]
    bare = all(any("RM_DigsBareHanded" in (li.get("Class") or "") for li in races[d].findall("modExtensions/li")) for d in dig) and bool(dig)
    fw = glob.glob(os.path.join(REPO, "src/RimMandrake/FlowWorks/Source/**/*.cs"), recursive=True)
    fw_has = any(re.search(r"class\s+RM_DigsBareHanded\b", open(p, encoding="utf-8", errors="replace").read()) for p in fw)
    shovel_words = []
    for f in glob.glob(os.path.join(src, "Defs", "**", "*.xml"), recursive=True):
        for i, line in enumerate(open(f, encoding="utf-8"), 1):
            if re.search(r"shovel", line, re.I) and not re.search(r"no shovel|never (?:requires|needs) a (?:FlowWorks )?shovel|without a shovel|<!--", line, re.I):
                shovel_words.append("%s:%d" % (os.path.basename(f), i))
    ok = bare and fw_has and not shovel_words
    rows.append(row("defs_digger_bare_handed", ["inv_shovel_for_animals"], "fixed", "PASS" if ok else "FAIL", len(dig),
                    "digger %s carries FlowWorks' RM_DigsBareHanded: %s; the class exists in FlowWorks source: %s; a shovel line in our defs: %s. Whether FlowWorks' dig step honours the extension is the game side's (lane 2)" % (dig, bare, fw_has, shovel_words or "none")))
    # work speed stat on each species
    ws = {dn: el.findtext("statBases/RM_UtilityWorkSpeed") for dn, el in races.items()}
    rows.append(row("defs_work_speed_stat", ["inv_exceptional_at_task"], "info", "INFO", len(ws),
                    "RM_UtilityWorkSpeed per species %s; the stat's default base value elsewhere is 1.0" % ws))
    # placeholder art and no roster patch: two_beasts cannot pass yet (expected: the species sitting is still with him)
    tex = sorted({t.text for t in ET.parse(glob.glob(os.path.join(src, "Defs", "ThingDefs_Races", "*.xml"))[0]).getroot().iter("texPath")})
    patches = glob.glob(os.path.join(src, "Patches", "**", "*.xml"), recursive=True)
    rows.append(row("defs_art_and_roster_state", ["two_beasts", "inv_two_new_species"], "info", "INFO", len(tex),
                    "textures %s; roster patches in the mod: %s. The sheet says the look, name and home biome wait for his species sittings and no bar passes on a placeholder: two_beasts is owed to Stage 6 after those sittings" % (tex, [os.path.relpath(p, src) for p in patches] or "none")))
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--kernel", action="append", default=[])
    ap.add_argument("--src", default=SRC)
    ap.add_argument("--out", default=os.path.join(HERE, "lane1_rows.jsonl"))
    a = ap.parse_args()
    stage = os.environ.get("UC_LANE1_STAGE", "/mnt/d/ClaudeWork/rimmandrake/scratch/utilitycreatures_blind_c1_lane1")
    os.makedirs(stage, exist_ok=True)
    for f in glob.glob(os.path.join(stage, "*.cs")):
        os.remove(f)
    subs = {os.path.basename(k): k for k in a.kernel}
    for k in KERNELS:
        shutil.copy(subs.get(k) or os.path.join(a.src, "Source", "Kernel", k), os.path.join(stage, k))
    shutil.copy(os.path.join(HERE, "BlindLane1.cs"), stage)
    open(os.path.join(stage, "BlindLane1.csproj"), "w").write(CSPROJ)
    rows = def_rows(a.src)
    dn = sorted(glob.glob("/mnt/c/Users/*/.dotnet/dotnet.exe"))[0]
    win = subprocess.run(["wslpath", "-w", stage], capture_output=True, text=True, check=True).stdout.strip()
    b = subprocess.run([dn, "build", win + "\\BlindLane1.csproj", "-c", "Release", "--nologo", "-v", "q"], capture_output=True, text=True,
                       encoding="utf-8", errors="replace", timeout=500)
    if b.returncode:
        print("BUILD FAILED\n" + b.stdout[-3000:] + b.stderr[-2000:])
        sys.exit(2)
    senv = settings_env(a.src)
    env = dict(os.environ, **senv)
    env["WSLENV"] = ":".join(filter(None, [os.environ.get("WSLENV", "")] + list(senv)))
    r = subprocess.run([dn, win + "\\bin\\Release\\net8.0\\BlindLane1.dll"], capture_output=True, text=True, encoding="utf-8",
                       errors="replace", env=env, timeout=500)
    crows = [json.loads(l) for l in r.stdout.splitlines() if l.startswith("{")]
    rows += crows
    with open(a.out, "w") as f:
        for x in rows:
            f.write(json.dumps(x) + "\n")
    c = {}
    for x in rows:
        c[x["verdict"]] = c.get(x["verdict"], 0) + 1
    print("LANE1", json.dumps(c), "rows", len(rows), "->", a.out)
    for x in rows:
        if x["verdict"] == "FAIL":
            print("FAIL", x["id"], x["detail"][:600])
    if r.returncode not in (0, 1) or not crows:
        print("RUN FAILED rc %s\n%s" % (r.returncode, r.stderr[-2000:]))
        sys.exit(2)
    sys.exit(1 if c.get("FAIL") else 0)


main()
