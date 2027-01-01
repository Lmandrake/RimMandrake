#!/usr/bin/env python3
"""selftest_urn_supply.py - the world gives 70 to 90 pieces of the makers' art, and no place gives its pieces twice.

The danger: with 88 marked ruins and 6 vaults on the planet, a ruin that gives 1 to 3 pieces at every new map of it, or a count
that each source keeps for itself, hands out hundreds. Reading 48 then costs nothing, and the ship's research, whose pace the user
ruled, runs away. With too few, the vaults (which open at 33 pieces read) can never open.
The test plays worlds on the mod's own supply (Source/PieceSupply.cs) with the numbers that the mod ships. `pace` runs the
campaign model of src/RimUtinni/Antiquities/tools/urn_pace.py on the same supply and checks 0.15 to 0.25 pieces a day.
"""
import os
import random
import re
import sys
import tempfile
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
MOD = os.path.join(REPO, "src", "RimUtinni", "Antiquities")
DOTNET = ("/mnt/c/Users/Mandrake/.dotnet/dotnet.exe", "/mnt/c/Users/sjlewis/.dotnet/dotnet.exe", "/mnt/c/Program Files/dotnet/dotnet.exe")


def shipped_rules():
    d = ET.parse(os.path.join(MOD, "Defs", "AntiquitySites", "RUT_Antiquity_Sites.xml")).getroot()[0]
    with open(os.path.join(MOD, "Source", "AntiquitiesMod.cs"), encoding="utf-8-sig") as f:
        world = re.search(r"public static int worldPieces = (\d+);", f.read()).group(1)
    pair = lambda k: d.findtext(k).split("~")
    return [world] + pair("ruinPieces") + pair("vaultPieces") + [d.findtext("vaultsInWorld"), d.findtext("tradePiecesMax")]


class Supply:
    """The built self-test program: play(lines) -> one number for each line but `rules` and `world`."""
    def __init__(self):
        import winbuild
        self.dotnet = next((c for c in DOTNET if os.path.isfile(c)), None)
        if self.dotnet is None:
            raise SystemExit("COULD NOT LOOK: no dotnet.exe at %r" % (DOTNET,))
        proj = os.path.join(MOD, "Source", "SelfTest", "Supply", "UrnSupply.SelfTest.csproj")
        rc, rec = winbuild.stage_build(proj, stage_name="SelfTest_urn_supply")
        if rc:
            raise SystemExit("COULD NOT LOOK: the self-test did not build (%s)" % rc)
        self.run, self.proj = winbuild.run_interop_captured, winbuild.staged_win(rec, proj)
        self.rules = "rules " + " ".join(shipped_rules())
        from rmpaths import rm_str
        self.dir = rm_str("build")

    def play(self, lines):
        with tempfile.NamedTemporaryFile("w", dir=self.dir, suffix=".txt", delete=False) as f:
            f.write("\n".join([self.rules] + lines))
        try:
            win = f.name.replace("/mnt/d/", "D:\\", 1).replace("/", "\\")
            p = self.run([self.dotnet, "run", "--project", self.proj, "-c", "Release", "--no-build", "--", win],
                         capture_output=True, text=True)
        finally:
            os.unlink(f.name)
        if p.returncode:
            raise SystemExit("COULD NOT LOOK: dotnet ended %d\n%s%s" % (p.returncode, p.stdout[-1500:], p.stderr[-1500:]))
        got = [int(x) for x in p.stdout.split()]
        want = sum(1 for l in lines if l.split()[0] != "world")
        if len(got) != want:
            raise SystemExit("COULD NOT LOOK: %d answers to %d questions" % (len(got), want))
        return got


def worlds(supply, n=200):
    """Each world: all 88 ruins and 6 vaults in any order, half of them seen twice, traders between them."""
    rng, lines, asked, bad = random.Random(7), [], [], []
    for w in range(n):
        lines.append("world %d" % w)
        places = [("ruin", "r%d" % i, 0) for i in range(88)] + [("vault", "v%d" % i, 8 if i < 5 else 0) for i in range(6)]
        rng.shuffle(places)
        made = 0
        for kind, key, own in places:
            lines.append("%s %s %d" % (kind, key, own)); asked.append((w, kind, key, own))
            lines.append("trader"); asked.append((w, "trader"))
            if made < 4 and rng.random() < .1:   # a kiln or a quest of another mod makes one
                made += 1
                lines.append("came 0"); asked.append((w, "came"))
            if rng.random() < .5:
                keep = rng.randint(0, 1)
                lines += ["leave %s %d" % (key, keep), "%s %s 0" % (kind, key), "leave %s 0" % key, "%s %s 0" % (kind, key)]
                asked += [(w, "leave"), (w, "again", key, keep), (w, "leave"), (w, "again", key, 0)]
        lines.append("given"); asked.append((w, "given"))
    got = supply.play(lines)
    totals, first = [], {}
    for a, g in zip(asked, got):
        if a[1] == "given":
            totals.append(g)
        elif a[1] == "vault" and not 8 <= g + a[3] <= 15:
            bad.append("world %d: vault %s holds %d pieces" % (a[0], a[2], g + a[3]))
        elif a[1] == "ruin" and not 0 <= g <= 3:
            bad.append("world %d: ruin %s holds %d pieces" % (a[0], a[2], g))
        elif a[1] == "again" and g != a[3]:
            bad.append("world %d: %s gives %d pieces on a later visit, and %d were left there" % (a[0], a[2], g, a[3]))
        if a[1] == "ruin" and a[0] not in first:
            first[a[0]] = g
    if not all(70 <= t <= 90 for t in totals):
        bad.append("the world gives %d to %d pieces, not 70 to 90" % (min(totals), max(totals)))
    if {first[w] for w in first} != {1, 2, 3}:
        bad.append("the first ruin of a world gives %r, not 1, 2 or 3" % sorted({first[w] for w in first}))
    print("pieces that a whole world gives: %d to %d in %d worlds" % (min(totals), max(totals), n))
    return bad


def traders(supply):
    """A trader may hold a piece until the clan has bought `tradePiecesMax`, and never when only the unopened vaults' share is left."""
    world, vaults, least, most = int(supply.rules.split()[1]), int(supply.rules.split()[6]), int(supply.rules.split()[4]), int(supply.rules.split()[7])
    got = supply.play(["world 1", "trader"] + ["came 1", "trader"] * most)[0::2]
    bad = [] if got == [1] * most + [0] else ["a trader's answers after 0 to %d bought pieces are %r" % (most, got)]
    free = world - vaults * least
    got = supply.play(["world 1"] + ["came 0"] * (free - 1) + ["trader", "came 0", "trader"])
    if (got[free - 1], got[-1]) != (1, 0):
        bad.append("with one free piece a trader answers %d, and with none %d" % (got[free - 1], got[-1]))
    return bad


def placer(supply):
    """MapGoes ignores pocket/space maps, and a sarcophagus holding a grave-good draws closed."""
    import winbuild
    proj = os.path.join(MOD, "Source", "SelfTest", "Placer", "AntiquityPlacer.SelfTest.csproj")
    rc, rec = winbuild.stage_build(proj, stage_name="SelfTest_antiquity_placer")
    if rc:
        raise SystemExit("COULD NOT LOOK: the placer self-test did not build (%s)" % rc)
    p = supply.run([supply.dotnet, "run", "--project", winbuild.staged_win(rec, proj), "-c", "Release", "--no-build"],
                   capture_output=True, text=True)
    if p.returncode == 0:
        return []
    lines = [l[5:].strip() for l in p.stdout.splitlines() if l.startswith("FAIL ")]
    if lines:
        return lines
    raise SystemExit("COULD NOT LOOK: placer self-test ended %d\n%s%s" % (p.returncode, p.stdout[-1500:], p.stderr[-1500:]))


def main():
    supply = Supply()
    bad = worlds(supply) + traders(supply) + placer(supply)
    sys.path.insert(0, os.path.join(MOD, "tools"))
    import urn_pace
    bad += urn_pace.check(supply)
    for b in bad[:12]:
        print("FAIL", b)
    print("FAILED: %d" % len(bad) if bad else "PASS")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
