// T_WALL_FACE_OVER_LIFTED_WALL_OFFLINE (RIMMANDRAKE_FIX_GIMMESOMESLACK_GROUND_CORDS_FLAT_ON_ONE_SEVEN, faults 2 and 3; owner, ArchBig, 2026-12-04: "The holes
// where the cables went into the walls are gone", "the plug on the wall is missing"). Reads the SHIPPED rules: GSS's Core/FaceAltitude.cs and the Patches
// mod's SouthDrawsFrontKernel.cs (MandrakePatches/Source/SouthDrawsFront, compiled in: pure, no game types), the numbers its print patch adds to every
// quad of a building on Building..BuildingOnTop (it prints flat: no north-edge tilt).
// The range: map depth 25, 50, 75, 100 .. 400 by 25, 500, 750, 1000; every row of each; the piece's steps 0 (a hanging tail), 0.002 (plate, outlet),
// 0.003 (the lead into the hole), 0.004 (a plug over a side outlet).
// Lifted (South-draws-front on): every piece over its wall (Building) and over the row's BuildingBelowTop slot, under the row's BuildingOnTop things
// (a wall lamp in the plate's cell), each by more than four steps of the depth buffer (65 / 2^24 = 3.9e-6, the kernel's own reading of
// CameraDriver's clip range); under every wall of the row south of it (south draws in front).
// Unlifted (vanilla, or the rule off or absent): the piece prints where it always did, BuildingOnTop - 0.02 + its step, over a Building wall with its
// 0.01 north-edge tilt and under BuildingOnTop.
// Plant(): the rule before the fix (the old altitude whatever the lift) must fail over a lifted wall.
using System;
using RimMandrake.GimmeSomeSlack.Core;
using K = RimMandrake.Patches.SouthDrawsFrontKernel;

namespace RimMandrake.GimmeSomeSlack.SelfTest
{
    internal static class FaceAltitudeChecks
    {
        private const float DepthStep = 65f / 16777216f;
        private const int Building = 15, BelowTop = 16, OnTop = 17;
        private static readonly float[] Steps = { 0f, 0.002f, 0.003f, 0.004f };

        private static int[] Depths()
        {
            var d = new System.Collections.Generic.List<int> { 25, 50, 75 };
            for (int h = 100; h <= 400; h += 25) d.Add(h);
            d.AddRange(new[] { 500, 750, 1000 });
            return d.ToArray();
        }

        /// <summary>The first fault of a face rule over every row and depth, or null.</summary>
        internal static string Faults(Func<float, float, float?, float, float> rule)
        {
            float onTop = K.LayerAltitude(OnTop);
            foreach (int h in Depths())
                for (int z = 0; z < h; z++)
                    foreach (float step in Steps)
                    {
                        float wall = K.BuildingAltitude(Building, z, h), below = K.BuildingAltitude(BelowTop, z, h), lamp = K.BuildingAltitude(OnTop, z, h);
                        float face = rule(onTop, step, lamp, K.LayerTie);
                        if (!float.IsFinite(face)) return "lifted: non-finite altitude at depth " + h + " row " + z;
                        if (face <= wall + 4 * DepthStep) return "depth " + h + " row " + z + " step " + step + ": the piece " + face + " is not over its wall " + wall;
                        if (face <= below + 4 * DepthStep) return "depth " + h + " row " + z + ": the piece " + face + " is not over the row's BuildingBelowTop " + below;
                        if (face >= lamp - 4 * DepthStep) return "depth " + h + " row " + z + ": the piece " + face + " is not under the row's wall lamp " + lamp;
                        if (z > 0)
                        {
                            float southWall = K.BuildingAltitude(Building, z - 1, h);
                            if (face >= southWall) return "depth " + h + " row " + z + ": the piece " + face + " draws over the wall south of it " + southWall;
                        }
                        float legacy = rule(onTop, step, null, K.LayerTie);
                        if (!float.IsFinite(legacy)) return "unlifted: non-finite altitude";
                        if (Math.Abs(legacy - (onTop - 0.02f + step)) > 1e-6f) return "unlifted: the piece moved to " + legacy;
                        if (legacy <= K.LayerAltitude(Building) + 0.01f || legacy >= onTop) return "unlifted: the piece " + legacy + " is not between a tilted Building wall and BuildingOnTop";
                    }
            return null;
        }

        internal static void Run()
        {
            WallFaceLiftChecks.Run();
            string f = Faults(FaceAltitude.Of);
            Program.Check(f == null, "T_WALL_FACE_OVER_LIFTED_WALL_OFFLINE: " + (f ?? "every row of every depth, every step"));
            Program.Check(Math.Abs(FaceAltitude.Lift - (-0.02f)) < 1e-9f, "T_WALL_FACE_OVER_LIFTED_WALL_OFFLINE: the unlifted lift is BuildingOnTop - 0.02 (" + FaceAltitude.Lift + ")");
        }

        internal static void Plant()
        {
            string nonFinite = Faults((onTop, step, rowTop, tie) =>
                rowTop.HasValue ? float.NaN : FaceAltitude.Of(onTop, step, rowTop, tie));
            Program.Check(nonFinite != null, "T_WALL_FACE_OVER_LIFTED_WALL_OFFLINE plant: a NaN altitude is refused");

            // the rule before the fix: the old altitude over every wall, lifted or not
            string f = Faults((onTop, step, rowTop, tie) => onTop + FaceAltitude.Lift + step);
            Program.Check(f != null && f.Contains("not over its wall"), "T_WALL_FACE_OVER_LIFTED_WALL_OFFLINE plant: the old rule is named (" + (f ?? "NOT CAUGHT") + ")");
        }
    }
}
