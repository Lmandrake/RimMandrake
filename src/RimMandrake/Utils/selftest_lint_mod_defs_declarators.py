#!/usr/bin/env python3
"""Selftest: lint_mod_defs reads every name of a multi-name C# field declaration, and honours the standalone-source marker.

Danger guarded: a false ERROR turns a mod's defs lint red on correct code, so a real ERROR hides among false ones and the
builder learns to ignore the lint. Evidence: LeaningScrub 0.1.0 blind cycle 1 (2026-12-13), T_LINT_DEFS red with 10 ERRORs:
9 from `public bool edgeAmbush, wallAmbush, denUser, finiteArms;` (only the last name was read) and 1 from
Source/ObservationCheck/Program.cs, which carries the repo's "deliberately NOT in the ... csproj" marker that
effective_def_lint.py already demotes to a warning.

    python3 src/RimMandrake/Utils/selftest_lint_mod_defs_declarators.py      exit 0 = both promises hold
"""
import io, os, sys, tempfile, contextlib

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import lint_scarlands_defs  # noqa: E402
import lint_mod_defs  # noqa: E402

CS = """namespace RimMandrake.Probe
{
    public class RM_CompProperties_Probe : CompProperties
    {
        public bool edgeAmbush, wallAmbush, denUser, finiteArms;
        public ThingDef denPlant, shedThing;
        public Dictionary<int, int> map;
        public int interval = 2500;
        public List<WeatherDef> fog = new List<WeatherDef>();
        public int Count(int a, int b) { return a + b; }
    }
}
"""

MARKED = "// deliberately NOT in the shipping csproj; a selftest compiles this standalone program.\nclass P {}\n"
UNMARKED = "class Q {}\n"


def main():
    bad = []
    with tempfile.TemporaryDirectory() as tmp:
        src = os.path.join(tmp, "Source")
        os.makedirs(src)
        open(os.path.join(src, "Probe.cs"), "w").write(CS)
        got = lint_scarlands_defs.scan_csharp(src)["RM_CompProperties_Probe"].fields
        want = {"edgeAmbush", "wallAmbush", "denUser", "finiteArms", "denPlant", "shedThing", "map", "interval", "fog"}
        if got != want:
            bad.append("fields: missing %s, extra %s" % (sorted(want - got), sorted(got - want)))

        # compile-listed: a marked standalone source is a WARN, an unmarked unlisted source stays an ERROR
        mod = os.path.join(tmp, "ProbeMod")
        os.makedirs(os.path.join(mod, "Source", "Standalone"))
        os.makedirs(os.path.join(mod, "Source", "Loose"))
        os.makedirs(os.path.join(mod, "Defs"))
        open(os.path.join(mod, "Defs", "D.xml"), "w").write("<Defs></Defs>")
        open(os.path.join(mod, "Source", "Probe.cs"), "w").write(CS)
        open(os.path.join(mod, "Source", "Standalone", "Program.cs"), "w").write(MARKED)
        open(os.path.join(mod, "Source", "Loose", "Program.cs"), "w").write(UNMARKED)
        open(os.path.join(mod, "Source", "Probe.csproj"), "w").write(
            '<Project><PropertyGroup><EnableDefaultCompileItems>false</EnableDefaultCompileItems></PropertyGroup>'
            '<ItemGroup><Compile Include="Probe.cs" /></ItemGroup></Project>')
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            lint_mod_defs.run("ProbeMod", ["--mod-dir", mod], require_settings=False)
        lines = [l for l in out.getvalue().splitlines() if "compile-listed" in l]
        marked = [l for l in lines if "Standalone/Program.cs" in l]
        loose = [l for l in lines if "Loose/Program.cs" in l]
        if not marked or not marked[0].startswith("WARN"):
            bad.append("marked standalone source: %s (want one WARN)" % marked)
        if not loose or not loose[0].startswith("ERROR"):
            bad.append("unmarked unlisted source: %s (want one ERROR)" % loose)
    for b in bad:
        print("FAIL", b)
    print("lint_mod_defs declarators/marker:", "OK" if not bad else "FAIL (%d)" % len(bad))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
