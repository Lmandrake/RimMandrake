#!/usr/bin/env python3
"""A ship may land on a tile of impassable mountains, offline. Page: design/specs/2026-12-31-land-on-peaks/boundary.md.

The game's own Assembly-CSharp.dll is read: RM_LandOnPeaks.cs is compiled and its transpiler runs over the real instructions of
TileFinder.IsValidTileForNewSettlement, and its rule answers for real Tile objects. Faults planted in the source must each turn a check red.

Exit 0 PASS, 1 FAIL, 2 UNMEASURED (no dotnet.exe or no RimWorld on this machine).
"""
import os
import re
import shutil
import subprocess
import sys
import tempfile
from xml.sax.saxutils import escape

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "Utils"))
import dll_source_stamp  # noqa: E402
import game_paths  # noqa: E402
import winbuild  # noqa: E402
from rmpaths import rm_str  # noqa: E402

SRC = os.path.join(HERE, "Source")
DLL = os.path.join(HERE, "Assemblies", "RimMandrake.Biomes.dll")
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
PATCH, MOD, PROJ = "RM_LandOnPeaks.cs", "RM_BiomesMod.cs", "RM_Biomes.csproj"
PROOF = "../prove_land_on_peaks_live.py"

HARNESS = r'''
using System; using System.Collections.Generic; using System.Linq; using System.Reflection; using System.Reflection.Emit; using System.Runtime.Serialization;
using HarmonyLib; using RimWorld.Planet;
static class P {
  static void Main(string[] a) {
    AppDomain.CurrentDomain.AssemblyResolve += (s, e) => {
      foreach (string d in a) { string f = System.IO.Path.Combine(d, new AssemblyName(e.Name).Name + ".dll"); if (System.IO.File.Exists(f)) return Assembly.LoadFrom(f); }
      return null; };
    for (int i = 0; ; i++) { Type t = typeof(P).Assembly.GetType("V" + i + ".RM_LandOnPeaks"); if (t == null) break; Console.WriteLine("variant " + i); Run(t); }
  }
  static void Run(Type t) {
    System.Runtime.CompilerServices.RuntimeHelpers.RunClassConstructor(t.TypeHandle);        // the mod's own patch of the game's own method
    MethodInfo m = AccessTools.Method(typeof(TileFinder), nameof(TileFinder.IsValidTileForNewSettlement));
    Console.WriteLine("patched " + (Harmony.GetPatchInfo(m)?.Transpilers.Count ?? 0) + " errors " + t.Assembly.GetType(t.Namespace + ".Log").GetField("said").GetValue(null));
    new Harmony("test").UnpatchAll();
    FieldInfo onOff = t.Assembly.GetType(t.Namespace + ".RM_BiomesSettings").GetField("landOnPeaks");
    MethodInfo swap = t.GetMethod("Swap", BindingFlags.NonPublic | BindingFlags.Static), rule = t.GetMethod("HillsFor");
    List<CodeInstruction> was = PatchProcessor.GetOriginalInstructions(m);
    int before = was.Count;
    FieldInfo hills = AccessTools.Field(typeof(Tile), "hilliness");
    Console.WriteLine("reads " + was.Count(c => Equals(c.operand, hills)));
    var now = ((IEnumerable<CodeInstruction>)swap.Invoke(null, new object[] { was })).ToList();
    int at = now.FindIndex(c => Equals(c.operand, rule));
    Console.WriteLine("left " + now.Count(c => Equals(c.operand, hills)) + " asks " + now.Count(c => Equals(c.operand, rule)) + " longer " + (now.Count - before));
    Console.WriteLine("argument " + (at < 1 ? "none" : now[at - 1].opcode == OpCodes.Ldarg_2 ? m.GetParameters()[2].Name : now[at - 1].ToString()));
    foreach (bool on in new[] { true, false }) foreach (bool ship in new[] { true, false }) {
      onOff.SetValue(null, on);
      var said = new List<string>();
      foreach (Hilliness h in Enum.GetValues(typeof(Hilliness))) {
        var tile = (Tile)FormatterServices.GetUninitializedObject(typeof(SurfaceTile)); tile.hilliness = h;
        said.Add(h + "=" + rule.Invoke(null, new object[] { tile, ship }) + (tile.hilliness == h ? "" : "!CHANGED"));
      }
      Console.WriteLine("rule " + on + " " + ship + " " + string.Join(" ", said));
    }
  }
}
'''


def read(p):
    with open(p, encoding="utf-8-sig") as f:
        return f.read()


def load():
    return {n: read(os.path.join(SRC, n)) for n in (PATCH, MOD, PROJ, PROOF)}


def inputs():
    """(folder of the reference game's DLLs, Harmony) as src/Directory.Build.props chooses them, or the words that say what is missing."""
    props = read(os.path.join(os.path.dirname(os.path.dirname(HERE)), "Directory.Build.props"))
    version = re.search(r"<RimWorldReferenceVersion>([^<]+)<", props).group(1)
    for folder in re.findall(r"<_RwInst[A-Z]>([^<]+)</", props):
        at = game_paths.win_to_wsl(folder)
        managed, said = os.path.join(at, "RimWorldWin64_Data", "Managed"), os.path.join(at, "Version.txt")
        if os.path.isfile(os.path.join(managed, "Assembly-CSharp.dll")) and os.path.isfile(said) and read(said).startswith(version + "."):
            break
    else:
        return "no RimWorld %s on this machine" % version
    harmony = os.path.join(game_paths.WORKSHOP, "2009463077", version, "Assemblies", "0Harmony.dll")
    return (managed, harmony) if os.path.isfile(harmony) else "no " + harmony


def run(sources, dotnet, managed, harmony, where):
    """The answers of each source, in order. One build holds them all, each in its own namespace."""
    refs = [os.path.join(managed, n + ".dll") for n in ("Assembly-CSharp", "UnityEngine", "UnityEngine.CoreModule")] + [harmony]
    items = "".join('<Reference Include="%s"><HintPath>%s</HintPath><Private>false</Private></Reference>'
                    % (escape(os.path.basename(r)[:-4]), escape(winbuild.win(r))) for r in refs)
    proj = ('<Project Sdk="Microsoft.NET.Sdk"><PropertyGroup><OutputType>Exe</OutputType><TargetFramework>net472</TargetFramework><LangVersion>latest</LangVersion>'
            '<AssemblySearchPaths>$(AssemblySearchPaths);%s</AssemblySearchPaths></PropertyGroup><ItemGroup>%s<PackageReference '
            'Include="Microsoft.NETFramework.ReferenceAssemblies" Version="1.0.3" PrivateAssets="all"/></ItemGroup></Project>') % (escape(winbuild.win(managed)), items)
    files = {"Harness.cs": HARNESS, "Peaks.csproj": proj}
    for i, source in enumerate(sources):
        files["V%d.cs" % i] = source.replace("namespace RimMandrake.Biomes", "namespace V%d" % i)
        files["S%d.cs" % i] = ('namespace V%d { public class RM_BiomesSettings { public static bool landOnPeaks = true; } '
                               'public class RM_BiomesMod { public const string LogPrefix = ""; } '
                               'public static class Log { public static int said; public static void Error(string s) { said++; } } }' % i)
    for name, text in files.items():
        with open(os.path.join(where, name), "w") as h:
            h.write(text)
    exe = os.path.join(where, "bin", "Release", "net472", "Peaks.exe")
    for cmd in ([dotnet, "build", winbuild.win(os.path.join(where, "Peaks.csproj")), "-c", "Release", "--nologo", "-v", "quiet"],
                [exe, winbuild.win(managed), winbuild.win(os.path.dirname(harmony))]):
        r = winbuild.run_interop_captured(cmd, cwd=where, capture_output=True, text=True, timeout=600)
        if r.returncode:
            raise SystemExit("FAIL the patch does not build or run: " + (r.stdout + r.stderr)[-1500:])
    out = []
    for line in r.stdout.splitlines():
        w = line.split()
        if w[0] == "variant":
            out.append({"rule": {}})
        elif w[0] == "rule":
            out[-1]["rule"][w[1] == "True", w[2] == "True"] = dict(p.split("=") for p in w[3:])
        else:
            out[-1][w[0]] = w[1:]
    return out


# ---- the checks: each gives None or the fault
def t_one_read_is_swapped(f, o):
    if o["patched"] != ["1", "errors", "0"]:
        return "the patch of the game's method: %s" % " ".join(o["patched"])
    if o["reads"] != ["1"]:
        return "the game's method reads the hills %s times, not once" % o["reads"]
    if o["left"] != ["0", "asks", "1", "longer", "1"]:
        return "the swap leaves %s" % " ".join(o["left"])
    if o["argument"] != ["forGravship"]:
        return "the rule is asked with %s and not with forGravship" % o["argument"]


def t_a_ship_may_land(f, o):
    if o["rule"][True, True].get("Impassable") != "Mountainous":
        return "a ship that asks for impassable mountains reads %s" % o["rule"][True, True].get("Impassable")


def t_nobody_else_may(f, o):
    for key in ((True, False), (False, True), (False, False)):
        if o["rule"][key].get("Impassable") != "Impassable":
            return "with switch=%s ship=%s impassable mountains read %s" % (*key, o["rule"][key].get("Impassable"))


def t_other_hills_stay(f, o):
    for key, said in o["rule"].items():
        wrong = {k: v for k, v in said.items() if k != "Impassable" and k != v}
        if wrong:
            return "with switch=%s ship=%s other hills change: %s" % (*key, wrong)


def t_switch_is_kept(f, o):
    m = f[MOD]
    if not re.search(r"public static bool landOnPeaks = true;", m) or 'Scribe_Values.Look(ref landOnPeaks, "landOnPeaks", true);' not in m:
        return "the switch is not on by default, or it is not saved"
    if not re.search(r'CheckboxLabeled\([^;]*ref RM_BiomesSettings\.landOnPeaks', m) or "() => RM_BiomesSettings.landOnPeaks = true" not in m:
        return "the settings page has no switch or no reset"


class Checkout:
    """The files that dll_source_stamp reads, from this checkout. A text that a planted fault changed stands in for its file."""
    def __init__(self, f):
        paths = {n: os.path.normpath(os.path.join(SRC, n)) for n in f}
        self.changed = {p: f[n].encode() for n, p in paths.items() if f[n] != read(p)}

    def get(self, spec):
        path = os.path.normpath(os.path.join(ROOT, spec.split(":", 1)[1]))
        if path in self.changed or not os.path.isfile(path):
            return self.changed.get(path)
        with open(path, "rb") as h:
            return h.read()


def t_shipped(f, o):
    if '<Compile Include="RM_LandOnPeaks.cs" />' not in f[PROJ]:
        return "the project does not compile the patch"
    with open(DLL, "rb") as h:
        if b"RM_LandOnPeaks" not in h.read():
            return "the committed DLL does not hold the patch"
    stamp = dll_source_stamp.recompute_stamp(Checkout(f), "", os.path.relpath(DLL + ".srchash", ROOT), ROOT)
    if stamp.status != "MATCH":
        return "the DLL was not built from these sources (%s): %s" % (stamp.status, "; ".join(stamp.detail))


def t_proof_refuses_an_unknown_place(f, o):
    """A misspelt --only flies nowhere: the proof must stop on its arguments, before it asks for a game."""
    child = "import sys; __file__ = sys.argv.pop(1); exec(compile(sys.stdin.read(), __file__, 'exec'))"
    r = subprocess.run([sys.executable, "-c", child, os.path.join(HERE, "prove_land_on_peaks_live.py"), "--game", "no-such-game",
                        "--only", "forge_mountain"], input=f[PROOF], capture_output=True, text=True, timeout=600)
    if r.returncode != 2 or "invalid choice" not in r.stderr:
        return "--only forge_mountain is taken: %s" % (r.stderr.strip().splitlines() or ["exit %d" % r.returncode])[-1]


# (the check that must go red, the file, what stands there, the fault)
FAULTS = [
    (t_one_read_is_swapped, PATCH, "OpCodes.Ldarg_2", "OpCodes.Ldc_I4_1"),
    (t_one_read_is_swapped, PATCH, "Equals(c.operand, hills)", "false"),
    (t_a_ship_may_land, PATCH, "? Hilliness.Mountainous :", "? Hilliness.Impassable :"),
    (t_nobody_else_may, PATCH, "forGravship && ", ""),
    (t_nobody_else_may, PATCH, "RM_BiomesSettings.landOnPeaks && ", ""),
    (t_other_hills_stay, PATCH, "tile.hilliness == Hilliness.Impassable", "tile.hilliness != Hilliness.Undefined"),
    (t_switch_is_kept, MOD, "static bool landOnPeaks = true", "static bool landOnPeaks = false"),
    (t_switch_is_kept, MOD, '"landOnPeaks", true', '"landOnPeaks", false'),
    (t_shipped, PROJ, '<Compile Include="RM_LandOnPeaks.cs" />', ""),
    (t_shipped, PATCH, "? Hilliness.Mountainous :", "?  Hilliness.Mountainous :"),     # a source changed with no rebuild
    (t_proof_refuses_an_unknown_place, PROOF, "choices=[n for n, _ in PLACES], ", ""),
]


def main():
    checks = [t_one_read_is_swapped, t_a_ship_may_land, t_nobody_else_may, t_other_hills_stay, t_switch_is_kept, t_shipped,
              t_proof_refuses_an_unknown_place]
    got = inputs()
    if isinstance(got, str):
        print("UNMEASURED: " + got)
        return 2
    try:
        dotnet = winbuild.dotnet_exe()
    except SystemExit as e:
        print("UNMEASURED: no dotnet.exe: %s" % e)
        return 2
    if not os.path.isfile(os.path.join(SRC, PATCH)):
        print("FAIL there is no %s: the game refuses a ship on impassable mountains" % PATCH)
        return 1
    f, bad = load(), 0
    planted = []
    for c, name, old, new in FAULTS:
        if f[name].count(old) != 1:
            print("FAIL the fault '%s' has %d places in %s, not one" % (old, f[name].count(old), name))
            bad += 1
        else:
            planted.append((c, old, new, dict(f, **{name: f[name].replace(old, new)})))
    sources = list(dict.fromkeys([f[PATCH]] + [g[PATCH] for _, _, _, g in planted]))
    root = rm_str("scratch")
    os.makedirs(root, exist_ok=True)
    where = tempfile.mkdtemp(prefix="land-on-peaks-", dir=root)
    try:
        answers = dict(zip(sources, run(sources, dotnet, *got, where)))
    finally:
        shutil.rmtree(where, ignore_errors=True)
    for c in checks:
        why = c(f, answers[f[PATCH]])
        bad += bool(why)
        print("%s %s%s" % ("FAIL" if why else "PASS", c.__name__[2:], ": " + why if why else ""))
    for c, old, new, g in planted:
        if not c(g, answers[g[PATCH]]):
            print("FAIL %s does not see '%s' -> '%s'" % (c.__name__[2:], old, new))
            bad += 1
    print("%s: %d checks, %d planted faults" % ("FAIL" if bad else "PASS", len(checks), len(FAULTS)))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
