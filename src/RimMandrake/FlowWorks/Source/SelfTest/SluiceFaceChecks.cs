// water_reaches_shut_sluice_face (FlowWorks 0.2.0, offline decider T_SLUICE_FACE_OFFLINE, prefix SluiceFace):
// "Against a shut sluice the water reaches the gate's panel on the wet side; no bare dirt shows between the water and the gate."
//
// THE RANGE (what the game can vary for this bar), written before runtime wiring:
//   - Gate turns: rot 0 (North), 1 (East), 2 (South), 3 (West).
//   - Water notes: selfNote in {0, 1, 4, 8} x loNote in {0, 1, 4, 8} x hiNote in {0, 1, 4, 8}.
//   - Regimes: dry sluice (0,0,0 -> draws nothing); one side wet while self is 0 (must draw wet half up to panel 0.5,
//     dry half untouched); one side wet while self > 0 (must draw wet half); both sides wet (draws full cell).
// LEFT OUT, and why: on-screen capture of the shut sluice panel beside wet cells (live scene scene_wet_sluice_face).
using System;
using System.IO;

namespace RimMandrake.FlowWorks.SelfTest
{
    internal static class SluiceFaceChecks
    {
        private static void Assert(bool ok, string msg)
        {
            if (!ok) throw new Exception(msg);
        }

        private static void Report(string what, int worst, int limit, int count, string first)
        {
            Console.WriteLine("        " + what + ": worst " + worst + ", limit " + limit + ", cases " + count + (first == null ? "" : "; first: " + first));
            Assert(worst <= limit, what + ": worst " + worst + " over limit " + limit + " in " + count + " cases" + (first == null ? "" : "; first: " + first));
        }

        private static string Src(params string[] rel) => RiverSwitchFlipChecks.Src(Path.Combine(rel));

        public static void Run(Action<string, Action> Case)
        {
            Case("SluiceFace_wet_half_reaches_panel_all_turns_sweep", () =>
            {
                int bad = 0, n = 0;
                string first = null;
                int[] notes = { 0, 1, 4, 8 };
                for (int rot = 0; rot < 4; rot++)
                {
                    bool side = RM_SluiceFaceMath.IsSideView(rot);
                    foreach (int selfN in notes)
                    {
                        foreach (int loN in notes)
                        {
                            foreach (int hiN in notes)
                            {
                                n++;
                                bool draws = RM_SluiceFaceMath.SluiceWetReach(rot, selfN, loN, hiN,
                                    out int drawNote, out bool wetHalf, out float wx0, out float wx1, out float wz0, out float wz1);
                                bool anyWet = selfN > 0 || loN > 0 || hiN > 0;
                                if (draws != anyWet)
                                { bad++; first ??= $"rot={rot} ({selfN},{loN},{hiN}): draws={draws} want {anyWet}"; continue; }
                                if (!draws) continue;
                                int wantNote = selfN > 0 ? selfN : Math.Max(loN, hiN);
                                if (drawNote != wantNote)
                                { bad++; first ??= $"rot={rot} ({selfN},{loN},{hiN}): drawNote={drawNote} want {wantNote}"; }
                                // One side wet (the walk 5 case: self=0, north wet / south dry): MUST reach panel at 0.5 and keep dry half dry!
                                if ((loN > 0) != (hiN > 0))
                                {
                                    if (!wetHalf)
                                    { bad++; first ??= $"rot={rot} ({selfN},{loN},{hiN}): wetHalf=false"; }
                                    float a = side ? wx0 : wz0;
                                    float b = side ? wx1 : wz1;
                                    float expectA = loN > 0 ? 0f : 0.5f;
                                    float expectB = loN > 0 ? 0.5f : 1f;
                                    if (Math.Abs(a - expectA) > 1e-4f || Math.Abs(b - expectB) > 1e-4f)
                                    { bad++; first ??= $"rot={rot} ({selfN},{loN},{hiN}): span [{a},{b}] != [{expectA},{expectB}]"; }
                                }
                                else
                                {
                                    if (wx0 != 0f || wx1 != 1f || wz0 != 0f || wz1 != 1f)
                                    { bad++; first ??= $"rot={rot} ({selfN},{loN},{hiN}): symmetric sides not full cell"; }
                                }
                            }
                        }
                    }
                }
                Report("sluice wet-face reach across all 4 gate turns", bad, 0, n, first);
            });

            Case("SluiceFace_runtime_wiring", () =>
            {
                int bad = 0, n = 0;
                string first = null;
                void Need(bool ok, string why) { n++; if (!ok) { bad++; first ??= why; } }

                string walls = Src("Superdeep", "RM_ExcavationWalls.cs");
                Need(walls.Contains("RM_SluiceFaceMath.SluiceWetReach"), "RM_ExcavationWalls does not call RM_SluiceFaceMath.SluiceWetReach");
                Need(walls.Contains("ProofSluiceWetFace"), "RM_ExcavationWalls missing ProofSluiceWetFace");

                string csproj = Src("RimMandrake_FlowWorks.csproj");
                Need(csproj.Contains("RM_SluiceFaceMath.cs"), "RM_SluiceFaceMath.cs missing from mod csproj");

                Report("sluice wet-face runtime wiring", bad, 0, n, first);
            });
        }
    }
}
