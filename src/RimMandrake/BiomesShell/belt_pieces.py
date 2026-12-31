"""The pieces of the belt round the terminator, as RM_AsteroidBeltKernel.cs lays them out: the C# itself is compiled (dotnet.exe) and run with the numbers of
RM_AsteroidLine.xml. Used by selftest_asteroid_belt.py and bench_world_asteroids.py. Page: design/specs/2026-12-30-asteroid-line/belt.md."""
import hashlib, os, re, shutil, sys, tempfile, time, xml.etree.ElementTree as ET
HERE = os.path.dirname(os.path.abspath(__file__)); RM = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(RM, "Utils"))
import winbuild  # noqa: E402
from rmpaths import rm_str  # noqa: E402
KERNEL = os.path.join(HERE, "Source", "RM_AsteroidBeltKernel.cs")
DEF = os.path.join(RM, "TerminalBiomes", "Defs", "AsteroidLine", "RM_AsteroidLine.xml")
FIELDS = "x y z size turnX turnY turnZ shape light warm".split()
HARNESS = r'''
using System; using System.Globalization; using System.IO; using System.Linq; using RimMandrake.Biomes; using K = RimMandrake.Biomes.RM_AsteroidBeltKernel;
static class P {
  static double D(string s) => double.Parse(s, CultureInfo.InvariantCulture);
  static void Main(string[] a) {
    CultureInfo.CurrentCulture = CultureInfo.InvariantCulture;
    var o = new StreamWriter(a[1]); K k = null;
    foreach (string raw in File.ReadAllLines(a[0])) {
      string[] p = raw.Split(' ');
      if (p[0] == "belt") { k = new K(int.Parse(p[1]), D(p[2]), D(p[3]), D(p[4]), int.Parse(p[5]), int.Parse(p[6])); o.WriteLine("ring - " + string.Join(" ", Enumerable.Range(0, 1440).Select(k.Thickness))); }
      else if (p[0] == "order") { var q = k.Pieces(K.Kind.Rock, int.Parse(p[1]), D(p[2]), D(p[3]), D(p[4]), 8); o.WriteLine("order - " + string.Join(" ", K.FarFirst(q, D(p[5]), D(p[6]), D(p[7]), D(p[8])))); }
      else foreach (K.Piece q in k.Pieces((K.Kind)Enum.Parse(typeof(K.Kind), p[0]), int.Parse(p[2]), D(p[3]), D(p[4]), D(p[5]), int.Parse(p[6])))
        o.WriteLine(p[1] + " - " + string.Join(" ", q.x, q.y, q.z, q.size, q.turnX, q.turnY, q.turnZ, q.shape, q.light, q.warm));
    }
    o.Close();
  }
}
'''
CSPROJ = '''<Project Sdk="Microsoft.NET.Sdk"><PropertyGroup><OutputType>Exe</OutputType><TargetFramework>net8.0</TargetFramework><Nullable>disable</Nullable>
<EnableDefaultCompileItems>false</EnableDefaultCompileItems><ImplicitUsings>disable</ImplicitUsings></PropertyGroup>
<ItemGroup><Compile Include="Harness.cs" /><Compile Include="Kernel.cs" /></ItemGroup></Project>'''


def numbers(text=None):
    """The <belt> of the def as strings by name, with `shapes` and `stone` as lists."""
    b = ET.fromstring((text or open(DEF, encoding="utf-8").read()).encode()).find(".//belt")
    n = {e.tag: (e.text or "").strip() for e in b}
    n["shapes"] = [int(li.text) for li in b.findall("shapes/li")]; n["stone"] = [float(x) for x in re.findall(r"[\d.]+", n["stone"])]
    return n


def rows(n, density=1.0, order=None):
    """The questions for the harness: the belt, and its three kinds of pieces at a density."""
    out = ["belt %(seed)s %(middle)s %(wide)s %(high)s %(clumps)s %(gaps)s" % n]
    for kind, name, power in (("Rock", "rocks", n["rockPower"]), ("Gravel", "gravel", "2.2"), ("Dust", "dust", "1.0")):
        low = {"rocks": "rock"}.get(name, name)
        out.append("%s %s %d %s %s %s %d" % (kind, name, round(int(n[name]) * density), n[low + "Least"], n[low + "Most"], power, len(n["shapes"])))
    if order:
        out.append("order %s %s %s %s %s %s %s %s" % ((n["rocks"], n["rockLeast"], n["rockMost"], n["rockPower"]) + tuple(order)))
    return out


def run(questions, kernel=None):
    """-> {name: [[number...]...]}; "ring" and "order" are one row each. Raises when the C# does not compile. With no dotnet.exe it raises what winbuild.dotnet_exe raises."""
    dotnet = winbuild.dotnet_exe()
    text = kernel or open(KERNEL, encoding="utf-8").read()
    where = rm_str("build", "belt_pieces", hashlib.sha256((text + HARNESS).encode()).hexdigest()[:16]); os.makedirs(where, exist_ok=True)
    for old in os.scandir(os.path.dirname(where)):                       # each planted fault leaves a build of 0.4 MB here
        if old.name != os.path.basename(where) and time.time() - old.stat().st_mtime > 3 * 86400: shutil.rmtree(old.path, ignore_errors=True)
    dll = os.path.join(where, "bin", "Release", "net8.0", "Belt.dll")
    if not os.path.exists(dll):
        for name, t in (("Kernel.cs", text), ("Harness.cs", HARNESS), ("Belt.csproj", CSPROJ)):
            with open(os.path.join(where, name), "w") as h: h.write(t)
        r = winbuild.run_interop_captured([dotnet, "build", winbuild.win(os.path.join(where, "Belt.csproj")), "-c", "Release", "--nologo", "-v", "quiet"], cwd=where, capture_output=True, text=True, timeout=600)
        if r.returncode: raise RuntimeError("the kernel does not compile: " + (r.stdout + r.stderr)[-1500:])
    with tempfile.TemporaryDirectory(dir=where) as d:
        q, a = os.path.join(d, "in.txt"), os.path.join(d, "out.txt")
        with open(q, "w") as h: h.write("\n".join(questions))
        r = winbuild.run_interop_captured([dotnet, winbuild.win(dll), winbuild.win(q), winbuild.win(a)], cwd=where, capture_output=True, text=True, timeout=600)
        if r.returncode: raise RuntimeError("the kernel failed: " + (r.stdout + r.stderr)[-1500:])
        out = {}
        for line in open(a):
            name, _, *v = line.split(); out.setdefault(name, []).append([float(x) for x in v])
    return out
