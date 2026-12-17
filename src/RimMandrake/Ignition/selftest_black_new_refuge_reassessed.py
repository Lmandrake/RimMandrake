#!/usr/bin/env python3
"""selftest_black_new_refuge_reassessed.py -- bar black: a pawn turned back from a refuge that went unsafe, and sent at once
to a second refuge, has that second refuge watched too.

The danger (quiet-file scan of Game/Black.cs, 2026-12-17): bar black reads "A fleeing pawn or animal can retreat into
cooled black ground when the route and air there are safe". ReassessFlees ends the flee of a pawn whose refuge stopped
qualifying. Ending the job starts the pawn's next job at once (Pawn_JobTracker.EndCurrentJob -> TryFindAndStartJob), so a
pawn still near the fire flees again through FleeUtility.FleeLargeFireJob, and the Black.cs postfix notes the new refuge
(NoteRefuge). Before the fix, ReassessFlees then removed that pawn from its table after the loop, so the second refuge was
never reassessed: when it in turn went smoky or a flame rose beside it, the pawn walked on into unsafe black.

The probe compiles the shipped ReassessFlees and NoteRefuge against small stand-ins for the game API (the way of
selftest_game_methods.py) and reads:
  kept      after a turn-back whose re-think picks refuge B, the table holds the pawn with B
  watched   when B then goes unsafe, the next air step turns the pawn back again
  others    a second pawn in the table is still reassessed in the same pass
  dropped   a pawn that no longer heads to its refuge leaves the table; one that arrived stays untouched
Exit 0 green, 1 red, 2 UNMEASURED (no dotnet SDK or the probe did not build).

    python3 src/RimMandrake/Ignition/selftest_black_new_refuge_reassessed.py [--root <tree>]
"""
from __future__ import annotations

import argparse
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import selftest_game_methods  # noqa: E402
from selftest_game_methods import method  # noqa: E402

PROBE = r"""
using System;
using System.Collections.Generic;
using RimMandrake.Ignition;

int fails = 0;
var map = new Map();
var comp = new Component(map);
var a = new IntVec3(3, 3); var b = new IntVec3(7, 7); var far = new IntVec3(9, 1);
comp.blackSafe[comp.Idx(a)] = true; comp.blackSafe[comp.Idx(b)] = true; comp.blackSafe[comp.Idx(far)] = true;

// pawn 1 flees to A; when turned back it thinks again and flees to B (the vanilla flee + the Black.cs postfix)
var p1 = new Pawn(map, new IntVec3(0, 0));
p1.Flee(a); comp.NoteRefuge(p1, a);
p1.jobs.OnEnd = () => { p1.Flee(b); comp.NoteRefuge(p1, b); };
// pawn 2 flees to FAR, which also goes unsafe in the same step
var p2 = new Pawn(map, new IntVec3(1, 0));
p2.Flee(far); comp.NoteRefuge(p2, far);

comp.blackSafe[comp.Idx(a)] = false;
comp.blackSafe[comp.Idx(far)] = false;
comp.ReassessFlees();
Expect(1, p1.jobs.Ended, "the pawn heading to a refuge that went unsafe is turned back");
Expect(true, comp.refugeOf.TryGetValue(p1, out var now) && now == b, "kept: the second refuge the re-think chose is in the table");
Expect(1, p2.jobs.Ended, "others: a second pawn is reassessed in the same pass");
Expect(false, comp.refugeOf.ContainsKey(p2), "others: the second pawn, turned back with no new refuge, leaves the table");

p1.jobs.OnEnd = null;
comp.blackSafe[comp.Idx(b)] = false;
comp.ReassessFlees();
Expect(2, p1.jobs.Ended, "watched: the second refuge going unsafe turns the pawn back again");

// a pawn that arrived stays; a pawn that stopped heading there leaves the table, its job untouched
var p3 = new Pawn(map, a); p3.Flee(a); comp.NoteRefuge(p3, a);
var p4 = new Pawn(map, new IntVec3(2, 2)); p4.Flee(b); comp.NoteRefuge(p4, b); p4.CurJob = null;
comp.ReassessFlees();
Expect(0, p3.jobs.Ended, "dropped: a pawn standing on its refuge is left to the breathing retreat");
Expect(true, comp.refugeOf.ContainsKey(p3), "dropped: the arrived pawn stays in the table");
Expect(false, comp.refugeOf.ContainsKey(p4), "dropped: a pawn no longer heading there leaves the table");
Expect(0, p4.jobs.Ended, "dropped: its job is not touched");
return fails == 0 ? 0 : 1;

void Expect<T>(T expected, T actual, string reading)
{
    bool pass = EqualityComparer<T>.Default.Equals(expected, actual);
    Console.WriteLine($"{(pass ? "PASS" : "FAIL")} {reading}: expected {expected}, got {actual}");
    if (!pass) fails++;
}

namespace RimMandrake.Ignition
{
    public record struct IntVec3(int x, int z)
    {
        public IntVec3 Cell => this;
        public bool InBounds(Map map) => x >= 0 && z >= 0 && x < Map.Size && z < Map.Size;
    }
    public class Map { public const int Size = 10; }
    public class JobDef { }
    public static class JobDefOf { public static readonly JobDef Flee = new JobDef(); }
    public class Job { public JobDef def; public IntVec3 targetA; }
    public enum JobCondition { InterruptForced }
    public class JobTracker
    {
        public int Ended;
        public Action OnEnd;
        private readonly Pawn pawn;
        public JobTracker(Pawn p) { pawn = p; }
        public void EndCurrentJob(JobCondition c) { Ended++; pawn.CurJob = null; OnEnd?.Invoke(); }
    }
    public class Pawn
    {
        public bool Spawned = true, Dead = false;
        public Map Map; public IntVec3 Position; public Job CurJob; public JobTracker jobs;
        public Pawn(Map m, IntVec3 at) { Map = m; Position = at; jobs = new JobTracker(this); }
        public void Flee(IntVec3 to) { CurJob = new Job { def = JobDefOf.Flee, targetA = to }; }
    }
    public static class RM_BlackSafetyKernel
    {
        REASSESS_RULE
    }
    public partial class Component
    {
        public readonly Map map;
        public readonly bool[] blackSafe = new bool[Map.Size * Map.Size];
        public Component(Map m) { map = m; }
        public int Idx(IntVec3 c) => c.z * Map.Size + c.x;
        private bool FlameNear(IntVec3 c) => false;
        private bool WalkedRouteAirSafe(Pawn p, IntVec3 to) => true;
        public readonly Dictionary<Pawn, IntVec3> refugeOf = new Dictionary<Pawn, IntVec3>();
        NOTE_REFUGE
        REASSESS_FLEES
    }
}
"""


def probe_source(black: str, kernel: str) -> str:
    rule = next(line.strip() for line in kernel.splitlines() if "public static bool Reassess(" in line)
    rule_body = kernel[kernel.index(rule):]
    rule = rule_body[:rule_body.index(";") + 1]
    note = next(line.strip() for line in black.splitlines() if "public void NoteRefuge(" in line)
    reassess = method(black, "private void ReassessFlees()").replace("private void ReassessFlees()", "public void ReassessFlees()")
    return PROBE.replace("REASSESS_RULE", rule).replace("NOTE_REFUGE", note).replace("REASSESS_FLEES", reassess)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=os.path.join(HERE, "..", "..", ".."))
    root = os.path.abspath(ap.parse_args().root)
    mod = os.path.join(root, "src", "RimMandrake", "Ignition", "Source")
    black = open(os.path.join(mod, "Game", "Black.cs"), encoding="utf-8").read()
    kernel = open(os.path.join(mod, "Kernel", "RM_IgnitionContractsKernel.cs"), encoding="utf-8").read()
    if selftest_game_methods.find_dotnet() is None:
        print("UNMEASURED: dotnet SDK required to compile ReassessFlees")
        return 2
    ok = selftest_game_methods.run(probe_source(black, kernel))
    print("GREEN" if ok else "RED (a FAIL line above, or the probe did not build: read its compiler output)")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
