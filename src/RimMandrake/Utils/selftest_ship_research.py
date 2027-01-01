#!/usr/bin/env python3
"""selftest_ship_research.py - the ship's own research in the Antiquities mod is the fast curve that the user ruled.

His ruling of 2027-01-01: "The fast variant" (S doubled, cap 1.5), so S after the five stages is 0.1, 0.3, 0.7, 1.3, 1.5 of two
Jawa's 280 points a day. The danger: a changed number in the stage defs, in the shipped settings or in the arithmetic moves the
day of every later stage of the campaign, and nothing in the game looks wrong.
The test reads the numbers that the mod ships and runs the mod's own arithmetic (Source/SelfTest) on them. A player with no
saved value gets the default of ExposeData, so that default must be the shipped one. The tooltip's count of Jawa must not move
with the difficulty setting, which slows or speeds a Jawa as much as the ship.
"""
import os
import re
import sys
import xml.etree.ElementTree as ET

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
REPO = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", ".."))
MOD = os.path.join(REPO, "src", "RimUtinni", "Antiquities")
RULED = [0.1, 0.3, 0.7, 1.3, 1.5]
TWO_JAWA = 280.0
DOTNET = ("/mnt/c/Users/Mandrake/.dotnet/dotnet.exe", "/mnt/c/Users/sjlewis/.dotnet/dotnet.exe",
          "/mnt/c/Program Files/dotnet/dotnet.exe")


def read(*p):
    with open(os.path.join(MOD, *p), encoding="utf-8-sig") as f:
        return f.read()


def base_shares():
    root = ET.fromstring(read("Defs", "ResearchProjectDefs", "RUT_Antiquities_Research.xml").encode("utf-8"))
    return [d.findtext(".//shipShare", "0") for d in root.findall("ResearchProjectDef")]


def shipped(name, settings):
    return re.search(r"public static float %s = ([\d.]+)f;" % name, settings).group(1)


def setting_faults(settings):
    """What a player with no saved value gets must be what the mod ships, and the ship ships switched on."""
    bad = []
    for name in ("shipResearchEnabled", "shipResearchSpeed", "shipResearchCap", "shipResearchPointsPerDay"):
        first = re.search(r"public static \w+ %s = ([^;]+);" % name, settings)
        saved = re.search(r'Scribe_Values\.Look\(ref %s, "%s", ([^)]+)\)' % (name, name), settings)
        if not saved:
            bad.append("the setting %s is not saved with a default" % name)
        elif not first or first.group(1) != saved.group(1):
            bad.append("%s ships as %s and loads as %s with no saved value"
                       % (name, first and first.group(1), saved.group(1)))
        if name == "shipResearchEnabled" and (not first or first.group(1) != "true"):
            bad.append("the ship's research does not ship switched on")
    return bad


def curve(args):
    """The mod's own arithmetic on these numbers. Only the Windows .NET SDK builds here, from a stage on D: (winbuild.py)."""
    dotnet = next((c for c in DOTNET if os.path.isfile(c)), None)
    if dotnet is None:
        raise SystemExit("COULD NOT LOOK: no dotnet.exe at %r" % (DOTNET,))
    import winbuild
    proj = os.path.join(MOD, "Source", "SelfTest", "ShipResearch.SelfTest.csproj")
    rc, rec = winbuild.stage_build(proj, stage_name="SelfTest_ship_research")
    if rc:
        raise SystemExit("COULD NOT LOOK: the self-test did not build (%s)" % rc)
    p = winbuild.run_interop_captured([dotnet, "run", "--project", winbuild.staged_win(rec, proj), "-c", "Release",
                                       "--no-build", "--"] + args, capture_output=True, text=True)
    if p.returncode:
        raise SystemExit("COULD NOT LOOK: dotnet ended %d\n%s%s" % (p.returncode, p.stdout[-1500:], p.stderr[-1500:]))
    lines = p.stdout.split()[-7:]
    return [float(x) for x in lines[:5]], lines[5:]


def main():
    settings, source = read("Source", "AntiquitiesMod.cs"), read("Source", "ShipResearch.cs")
    nums = [shipped(n, settings) for n in ("shipResearchSpeed", "shipResearchCap", "shipResearchPointsPerDay")]
    pulse = re.search(r"PulseTicks = (\d+);", source).group(1)
    got, why = curve(nums + [pulse] + base_shares())
    want = [s * TWO_JAWA for s in RULED]
    bad = [(g, w) for g, w in zip(got, want) if abs(g - w) > 0.01 * w]
    # Why: stages read, stages, points a day, Jawa. With every stage read: 1.5 of two Jawa is 3 Jawa at every difficulty.
    for line, per_day in zip(why, (420, 210)):
        want_why = "RUT_ShipResearch_Why|5|5|%d|3" % per_day
        if line != want_why:
            bad.append("the tooltip says %s, not %s" % (line, want_why))
    bad += setting_faults(settings)
    print("points a day after each stage:", got, "ruled:", want)
    print("FAIL " + repr(bad) if bad or len(got) != 5 else "PASS")
    return 1 if bad or len(got) != 5 else 0


if __name__ == "__main__":
    sys.exit(main())
