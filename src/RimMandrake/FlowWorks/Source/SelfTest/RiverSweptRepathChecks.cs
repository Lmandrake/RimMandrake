// RIMMANDRAKE_RESUME_SWEPT_PAWN_STUCK_MID_RIVER (umbrella RIMMANDRAKE_FINISH_FLOWWORKS_RIVERS_PLACERS_EIGHT_OLD_TICKETS):
// the current's shove (RM_MapComponent_RiverCurrent.Move) called pather.StopDead and Notify_Teleported(false). That clears
// the pawn's path and keeps its job, so a goto toil that waits for PatherArrival never completes: live 2026-11-12, a
// colonist ordered west went 58 cells south and stood frozen until drafted. The rule (RM_RiverMath.RepathAfterShove): a
// pawn that was walking somewhere when the current took it walks on to the same destination from its new square, after
// every shove; a pawn that stood still is left as it was. These cases read the rule and the wiring in the shipped source.
// NOT proven here: the path itself on a live river (live northstar/live_swept_pawn_repaths.py).
using System;
using System.IO;
using RimMandrake.FlowWorks.Rivers;

namespace RimMandrake.FlowWorks.SelfTest
{
    internal static class RiverSweptRepathChecks
    {
        private static void Assert(bool ok, string msg)
        {
            if (!ok) throw new Exception(msg);
        }

        private static string Src(params string[] rel) => RiverSwitchFlipChecks.Src(Path.Combine(rel));

        private static string Between(string src, string start, string end)
        {
            int i = src.IndexOf(start, StringComparison.Ordinal);
            Assert(i >= 0, "marker present: " + start);
            int j = src.IndexOf(end, i + start.Length, StringComparison.Ordinal);
            Assert(j >= 0, "end marker present: " + end);
            return src.Substring(i, j - i);
        }

        private static int At(string src, string what)
        {
            int i = src.IndexOf(what, StringComparison.Ordinal);
            Assert(i >= 0, "present: " + what);
            return i;
        }

        public static void Run(Action<string, Action> Case)
        {
            Case("RiverCurrent_swept_walker_repaths_rule", () =>
            {
                // the whole input space of the rule: 2^4 cases
                int n = 0, yes = 0;
                foreach (bool moving in new[] { false, true })
                    foreach (bool dest in new[] { false, true })
                        foreach (bool dead in new[] { false, true })
                            foreach (bool downed in new[] { false, true })
                            {
                                bool want = moving && dest && !dead && !downed;
                                bool got = RM_RiverMath.RepathAfterShove(moving, dest, dead, downed);
                                Assert(got == want, $"moving={moving} dest={dest} dead={dead} downed={downed}: got {got}, want {want}");
                                n++;
                                if (got) yes++;
                            }
                Assert(n == 16 && yes == 1, $"cases read {n}, re-path in {yes} (want 16 and 1)");
            });
            Case("RiverCurrent_swept_walker_repaths_wiring", () =>
            {
                string s = Src("Rivers", "RM_MapComponent_RiverCurrent.cs");
                string move = Between(s, "private static void Move(Thing t, IntVec3 next)", "private static void ApplyHazards(");
                // the walk is read BEFORE the stop clears it, and restarted AFTER the teleport resets the pather
                Assert(At(move, "pawn.pather.Moving") < At(move, "pawn.pather?.StopDead()"), "the walk is read before StopDead");
                Assert(At(move, "pawn.pather.Destination") < At(move, "pawn.pather?.StopDead()"), "the destination is read before StopDead");
                Assert(At(move, "RM_RiverMath.RepathAfterShove(") > At(move, "pawn.Notify_Teleported(false)"),
                    "the rule is asked after the teleport");
                Assert(At(move, "pawn.pather.StartPath(dest, peMode)") > At(move, "pawn.Notify_Teleported(false)"),
                    "can-fail: the walk restarts to the same destination after the teleport (the pre-fix code never restarted it)");
                Assert(move.Contains("PatherPeMode(pawn.pather)"), "the path end mode is the one the walk had");
                Assert(!move.Contains("Notify_Teleported(true)") && !move.Contains("EndCurrentJob"),
                    "the job is kept: a drafted order or a haul is not thrown away by a shove");
            });
        }
    }
}
