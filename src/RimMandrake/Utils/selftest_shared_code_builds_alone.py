#!/usr/bin/env python3
"""The shared biome code builds outside Baroque Biomes, and the shipped DLLs still use the real shell and growth engine.

    python3 src/RimMandrake/Utils/selftest_shared_code_builds_alone.py

The danger it guards: ExplosiveGrowth, EnvironmentalHazards and Wreckage are also exported one biome at a time
(export_biome_source.sh). On 2026-12-22 main's copies compiled only beside BiomesShell and ExplosiveGrowth, so five of
ten exported mods could not build, and nineteen runs had each repaired their own copy in a different way.

  - Three real builds side by side, each project in a folder that lacks what an export lacks: ExplosiveGrowth without
    BiomesShell, EnvironmentalHazards without ExplosiveGrowth and BiomesShell, Wreckage without both.
  - The committed ExplosiveGrowth DLL was compiled with the real shell, never with the stand-in (its .srchash says so):
    with the stand-in, the player's switch for plant growth would do nothing. The stamp guard (dll_source_stamp.py) agrees:
    it expects the stand-in only where the shell's DLL is not committed.
  - RM_GrowthSoft finds the growth engine by name, so each name it asks for still exists there: a rename would switch the
    growth suppression off with no error.
  - A def of one biome that Hazards or Wreckage names carries a guard that lets it load alone and in Baroque Biomes.
"""
import glob
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import dll_source_stamp  # noqa: E402
from unmeasured_exit import UNMEASURED_PHRASE, UNMEASURED_RC  # noqa: E402

RM = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.dirname(RM)
DOTNET = os.path.expanduser("~/.dotnet/dotnet")
HARMONY = ["/mnt/d/SteamLibrary/steamapps/workshop/content/294100/2009463077/1.6/Assemblies/0Harmony.dll",
           "/mnt/c/Program Files (x86)/Steam/steamapps/workshop/content/294100/2009463077/1.6/Assemblies/0Harmony.dll"]
MANAGED = "/mnt/d/ClaudeWork/backups/rimworld-1.6*/RimWorld/RimWorldWin64_Data/Managed"
STUB = "BiomesShellStub/RM_BiomesSettingsStub.cs"
# project -> the mods whose committed DLL lies beside it in every export that holds it
BUILDS = {"ExplosiveGrowth": [], "EnvironmentalHazards": ["CreatureBehaviors"],
          "Wreckage": ["CreatureBehaviors", "EnvironmentalHazards"]}
COMPOSED = "mandrake.rm.biomes"


def read(path):
    with open(path, encoding="utf-8-sig", errors="replace") as f:
        return f.read()


def build(top, mod, managed, harmony):
    """-> the compiler's errors for `mod` in an export's layout ([] = built)."""
    root = os.path.join(top, mod, "mod")
    os.makedirs(root)
    for f in ("Directory.Build.props", "Directory.Build.targets"):
        shutil.copy(os.path.join(SRC, f), root)
    skip = shutil.ignore_patterns("obj", "bin", "SelfTest", "*.png")
    shutil.copytree(os.path.join(RM, "_Shared"), os.path.join(root, "_Shared"), ignore=skip)
    shutil.copytree(os.path.join(RM, mod, "Source"), os.path.join(root, mod, "Source"), ignore=skip)
    for dep in BUILDS[mod]:
        shutil.copytree(os.path.join(RM, dep, "Assemblies"), os.path.join(root, dep, "Assemblies"))
    source = os.path.join(root, mod, "Source")
    env = dict(os.environ, DOTNET_CLI_TELEMETRY_OPTOUT="1", DOTNET_SYSTEM_GLOBALIZATION_INVARIANT="1",
               MSBUILDDISABLENODEREUSE="1", DOTNET_CLI_USE_MSBUILD_SERVER="0")
    fw = os.path.join(RM, "FlowWorks", "Assemblies", "RimMandrakeFlowWorks.dll")
    r = subprocess.run([DOTNET, "build", os.path.basename(glob.glob(source + "/*.csproj")[0]), "-c", "Release",
                        "--nologo", "-v", "minimal", "-p:UseSharedCompilation=false", "-p:RimWorldManaged=" + managed,
                        "-p:HarmonyDll=" + harmony, "-p:FlowWorksDll=" + fw], cwd=source, env=env,
                       stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    made = glob.glob(os.path.join(root, mod, "Assemblies", "*.dll"))
    if r.returncode == 0 and made:
        return []
    errors = sorted({re.sub(r"\s*\[/.*", "", x).split("/Source/")[-1].strip() for x in r.stdout.splitlines() if "error" in x})
    return errors[:6] or ["exit %d and no DLL: %s" % (r.returncode, r.stdout[-300:])]


def shell_faults(srchash):
    return ["the committed ExplosiveGrowth DLL was compiled with the stand-in %s" % STUB] if STUB in srchash.replace("\\", "/") else []


def guard_reading_faults():
    """The stamp guard's own reading of the growth engine's project, with the shell's DLL committed and without it."""
    folder = "src/RimMandrake/ExplosiveGrowth/Source"
    project = read(os.path.join(RM, "ExplosiveGrowth", "Source", "RM_ExplosiveGrowth.csproj")).encode()
    out = []
    for shell in (True, False):
        tree = {"r:%s/x.csproj" % folder: project}
        if shell:
            tree["r:src/RimMandrake/BiomesShell/Assemblies/RimMandrake.Biomes.dll"] = b"dll"
        paths, _ = dll_source_stamp.expected_compile_set(tree, "r", folder + "/x.csproj", None)
        if any(p.endswith(STUB) for p in paths) == shell or "ExplosiveGrowthMod.cs" not in paths:
            out.append("with the shell %s, dll_source_stamp.py expects: %s" % ("committed" if shell else "absent", paths))
    return out


def name_faults(soft, api, settings):
    """Each name RM_GrowthSoft asks for by reflection, against the growth engine's own source."""
    want = [('"RimMandrake.ExplosiveGrowth.ExplosiveGrowthSettings"', settings, r"class ExplosiveGrowthSettings\b"),
            ('"RimMandrake.ExplosiveGrowth.ExplosiveGrowthAPI"', api, r"class ExplosiveGrowthAPI\b"),
            ('GetProperty("On"', settings, r"public static bool On\s*(=>|\{)"),
            ('GetField("suppressionEnabled"', settings, r"public static bool suppressionEnabled\s*[=;]"),
            ('GetMethod("Suppress", new[] { typeof(Map), typeof(IntVec3), typeof(int), typeof(int) }', api,
             r"public static void Suppress\(Map \w+, IntVec3 \w+, int \w+, int \w+\)")]
    out = []
    for asked, text, pattern in want:
        if asked not in soft:
            out.append("RM_GrowthSoft.cs no longer asks for %s; bring this check level with it" % asked)
        elif not re.search(pattern, text):
            out.append("RM_GrowthSoft asks for %s, and ExplosiveGrowth no longer has it" % asked)
    return out


def guard_faults(tree, owners, where):
    """A node that names a def of one biome, with no guard for that biome alone AND for Baroque Biomes."""
    out = []

    def _ids(raw):
        return {s for s in re.split(r"\s*,\s*", (raw or "").strip().lower()) if s}

    def walk(node, req_all, allowed):
        # An expansion of the game is always there (CLAUDE.md, Every DLC is assumed), so it narrows no guard.
        cur_all = req_all | {i for i in _ids(node.get("MayRequire")) if not i.startswith("ludeon.rimworld")}
        raw_any = node.get("MayRequireAnyOf")
        if raw_any is None:
            cur_any = allowed
        else:
            ids_any = _ids(raw_any)
            cur_any = ids_any if allowed is None else (allowed & ids_any)
        refs = []
        for candidate in ((node.text or "").strip(), node.tag, (node.get("ParentName") or "").strip()):
            if candidate in owners and candidate not in refs:
                refs.append(candidate)
        for name in refs:
            want = {owners[name], COMPOSED}
            if cur_all or cur_any != want:
                out.append("%s: <%s>%s needs exact MayRequireAnyOf=\"%s,%s\" (no ancestor MayRequire)" % (
                    where, node.tag, name, owners[name], COMPOSED))
        for child in node:
            if isinstance(child.tag, str):
                walk(child, cur_all, cur_any)
    walk(tree, set(), None)
    return out


def biome_defs():
    """-> {defName: packageId} of every def that one biome mod of Baroque Biomes owns."""
    owners = {}
    for e in json.loads(read(os.path.join(RM, "Biomes.compose.json")))["entries"]:
        if e.get("group") != "biome":
            continue
        folder = os.path.join(RM, e["source"])
        package = re.search(r"<packageId>\s*([\w.]+)", read(os.path.join(folder, "About", "About.xml"))).group(1).lower()
        for p in glob.glob(folder + "/Defs/**/*.xml", recursive=True):
            for name in re.findall(r"<defName>\s*(\w+)\s*</defName>", read(p)):
                owners[name] = package
    return owners


def main():
    fails = []

    def check(name, faults):
        print("%s %s%s" % ("FAIL" if faults else "ok  ", name, "".join("\n       " + f for f in faults)), flush=True)
        fails.extend(faults)

    # each reader below can see its fault
    api, settings = (read(os.path.join(RM, "ExplosiveGrowth", "Source", f)) for f in ("ExplosiveGrowthAPI.cs", "ExplosiveGrowthMod.cs"))
    soft = read(os.path.join(RM, "EnvironmentalHazards", "Source", "RM_GrowthSoft.cs"))
    bad = ET.fromstring(
        '<Defs><a>'
        '<li>X_Def</li>'
        '<li MayRequireAnyOf="m.one">X_Def</li>'
        '<li MayRequireAnyOf="m.one,m.other,%(c)s">X_Def</li>'
        '<b MayRequire="m.one"><li MayRequireAnyOf="m.one,%(c)s">X_Def</li></b>'
        '<b MayRequireAnyOf="m.one"><li MayRequireAnyOf="m.one,%(c)s">X_Def</li></b>'
        '<costList><X_Def>5</X_Def></costList>'
        '<ThingDef ParentName="X_Def" />'
        '<li MayRequireAnyOf="m.one,%(c)s">X_Def</li>'
        '<b MayRequire="Ludeon.RimWorld.Anomaly"><li MayRequireAnyOf="m.one,%(c)s">X_Def</li></b>'
        '<b MayRequireAnyOf="m.one,m.other,%(c)s"><li MayRequireAnyOf="m.one,%(c)s">X_Def</li></b>'
        '<costList><X_Def MayRequireAnyOf="m.one,%(c)s">5</X_Def></costList>'
        '<ThingDef ParentName="X_Def" MayRequireAnyOf="m.one,%(c)s" />'
        '</a></Defs>' % {"c": COMPOSED})
    check("the readers see a planted fault", [n for n, seen in [
        ("a stand-in in the stamp", shell_faults("ab12 ../../_Shared/" + STUB)),
        ("a backslash stand-in in the stamp", shell_faults("ab12 ..\\..\\_Shared\\" + STUB.replace("/", "\\"))),
        ("a renamed method", name_faults(soft, api.replace("void Suppress(", "void Hold("), settings)),
        ("seven bad guards caught and five exact guards allowed", len(guard_faults(bad, {"X_Def": "m.one"}, "t")) == 7)] if not seen])

    check("the shipped growth engine reads the real shell", shell_faults(
        read(os.path.join(RM, "ExplosiveGrowth", "Assemblies", "RimMandrake.ExplosiveGrowth.dll.srchash"))))
    check("the stamp guard expects the stand-in only without the shell", guard_reading_faults())
    check("the growth engine has every name RM_GrowthSoft asks for", name_faults(soft, api, settings))
    owners, faults = biome_defs(), []
    if len(owners) < 500:
        faults.append("read only %d defs of the biomes: the reader is broken" % len(owners))
    for mod in ("EnvironmentalHazards", "Wreckage"):
        for p in sorted(glob.glob(os.path.join(RM, mod, "Defs", "**", "*.xml"), recursive=True)):
            if p.endswith("_Aliases.xml"):        # RM_DefAlias holds plain strings, not references to defs
                continue
            faults += guard_faults(ET.parse(p).getroot(), owners, os.path.relpath(p, RM))
    check("a shared def that names one biome's def is guarded", faults)

    managed, harmony = sorted(glob.glob(MANAGED)), [h for h in HARMONY if os.path.isfile(h)]
    if not (os.path.isfile(DOTNET) and managed and harmony):
        print("%s: the three builds need %s, %s and 0Harmony.dll of 1.6" % (UNMEASURED_PHRASE, DOTNET, MANAGED))
        return 1 if fails else UNMEASURED_RC
    with tempfile.TemporaryDirectory(prefix="shared_alone_") as top, ThreadPoolExecutor(len(BUILDS)) as pool:
        for mod, errors in zip(BUILDS, pool.map(lambda m: build(top, m, managed[0], harmony[0]), BUILDS)):
            check("%s builds outside Baroque Biomes" % mod, errors)
    print("FAIL: %d fault(s)" % len(fails) if fails else "PASS")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
