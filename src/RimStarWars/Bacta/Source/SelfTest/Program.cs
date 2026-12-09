// Bacta fluid-bar geometry selftest (RIMMANDRAKE_FIX_BACTA_FLUID_TURNS_WITH_TANK).
// Drives the production BactaFluidBarLayout.Compute directly against a verbatim model of
// Verse.GenDraw.DrawFillableBar (Assembly-CSharp 1.6.4871 & 1.7.5028, lines 613-647).
using System;
using System.Collections.Generic;
using System.Globalization;
using L = RimMandrake.StarWars.Bacta.BactaFluidBarLayout;

namespace RimMandrake.StarWars.Bacta.SelfTest
{
    internal static class Program
    {
        private const float Eps = 1e-4f;
        private static int cases;
        private static readonly List<string> fails = new List<string>();

        private readonly struct QuadBounds
        {
            public readonly float MinX, MaxX, MinZ, MaxZ;
            public float Width => MaxX - MinX;
            public float Height => MaxZ - MinZ;

            public QuadBounds(float cx, float cz, float w, float h)
            {
                MinX = cx - 0.5f * w;
                MaxX = cx + 0.5f * w;
                MinZ = cz - 0.5f * h;
                MaxZ = cz + 0.5f * h;
            }
        }

        private static void Check(bool ok, string msg)
        {
            cases++;
            if (!ok && fails.Count < 30)
            {
                fails.Add(msg);
            }
        }

        private static bool Near(float a, float b) => MathF.Abs(a - b) <= Eps;

        // Verbatim world-XZ projection of Verse.GenDraw.DrawFillableBar (margin = 0, preRotationOffset = 0):
        //   if (rot == South) rot = North;
        //   if (rot == West)  rot = East;
        //   Unfilled: TRS(center, rot.AsQuat, (size.x, 1, size.y)) on plane10 ([-0.5, 0.5]^2 in XZ).
        //   Filled:   TRS(pos,    rot.AsQuat, (size.x * pct, 1, size.y))
        //             if (!rot.IsHorizontal) pos.x += -0.5 * size.x + 0.5 * size.x * pct;
        //             else                   pos.z += -0.5 * size.x + 0.5 * size.x * pct;
        // Rot4.North.AsQuat = identity -> local X = world X, local Z = world Z.
        // Rot4.East.AsQuat  = LookRotation(right) -> local X = world -Z, local Z = world +X.
        private static (QuadBounds unfilled, QuadBounds filled) SimulateDrawFillableBar(
            float centerX, float centerZ, float sizeX, float sizeY, float fillPercent, int rotInt)
        {
            int rot = ((rotInt % 4) + 4) % 4;
            if (rot == L.RotSouth) rot = L.RotNorth;
            if (rot == L.RotWest) rot = L.RotEast;

            bool isHorizontal = (rot == L.RotEast);
            if (!isHorizontal)
            {
                var unfilled = new QuadBounds(centerX, centerZ, sizeX, sizeY);
                float posX = centerX - 0.5f * sizeX + 0.5f * sizeX * fillPercent;
                var filled = new QuadBounds(posX, centerZ, sizeX * fillPercent, sizeY);
                return (unfilled, filled);
            }
            else
            {
                var unfilled = new QuadBounds(centerX, centerZ, sizeY, sizeX);
                float posZ = centerZ - 0.5f * sizeX + 0.5f * sizeX * fillPercent;
                var filled = new QuadBounds(centerX, posZ, sizeY, sizeX * fillPercent);
                return (unfilled, filled);
            }
        }

        private static float ParseArg(string[] args, int index, float fallback)
        {
            if (args.Length > index && float.TryParse(args[index], NumberStyles.Float, CultureInfo.InvariantCulture, out float v))
            {
                return v;
            }
            return fallback;
        }

        private static int Main(string[] args)
        {
            float sizeX = ParseArg(args, 0, 0.55f);
            float sizeY = ParseArg(args, 1, 1.45f);
            float offX = ParseArg(args, 2, 0f);
            float offY = ParseArg(args, 3, 0f);
            float tankFootW = ParseArg(args, 4, 1f);
            float tankFootH = ParseArg(args, 5, 2f);

            // 1. Control: confirm the simulator reproduces BOTH faults of the pre-fix code
            //    (rotation = Rot4.North, unswapped size = (0.55, 1.45)).
            var (oldUnfilledNS, oldFilledNS50) = SimulateDrawFillableBar(0f, 0f, sizeX, sizeY, 0.5f, L.RotNorth);
            Check(Near(oldFilledNS50.Width, sizeX * 0.5f) && Near(oldFilledNS50.Height, sizeY),
                $"control failed: old Rot4.North did not shrink sideways on N/S (got {oldFilledNS50.Width}x{oldFilledNS50.Height})");
            Check(oldUnfilledNS.Height > tankFootW,
                $"control failed: old unswapped height {oldUnfilledNS.Height} did not exceed horizontal tank height {tankFootW}");

            // 2. Production layout across all 4 rotations and 25% / 50% / 100% fills (plus edge fills).
            float drawX = 12.5f;
            float drawZ = 24.0f;
            float[] fills = { 0.25f, 0.50f, 1.00f };
            string[] rotNames = { "North", "East", "South", "West" };

            for (int rot = 0; rot < 4; rot++)
            {
                bool horiz = (rot == L.RotEast || rot == L.RotWest);
                float wantWorldW = horiz ? sizeY : sizeX;
                float wantWorldH = horiz ? sizeX : sizeY;
                float bodyW = horiz ? tankFootH : tankFootW;
                float bodyH = horiz ? tankFootW : tankFootH;

                L.Compute(drawX, drawZ, rot, sizeX, sizeY, offX, offY,
                    out float cx, out float cz, out float barSizeX, out float barSizeY, out int barRot);

                Check(barRot == L.RotEast,
                    $"{rotNames[rot]}: barRot={barRot}, expected RotEast({L.RotEast}) for bottom-up world-Z fill");

                float prevTopZ = float.NegativeInfinity;
                foreach (float pct in fills)
                {
                    var (unfilled, filled) = SimulateDrawFillableBar(cx, cz, barSizeX, barSizeY, pct, barRot);

                    Check(Near(unfilled.Width, wantWorldW) && Near(unfilled.Height, wantWorldH),
                        $"{rotNames[rot]} @{pct:P0}: unfilled world size ({unfilled.Width:F4}, {unfilled.Height:F4}) != want ({wantWorldW:F4}, {wantWorldH:F4})");

                    Check(unfilled.Width < bodyW && unfilled.Height < bodyH,
                        $"{rotNames[rot]} @{pct:P0}: unfilled ({unfilled.Width:F3}x{unfilled.Height:F3}) overflows {bodyW}x{bodyH} tank body");

                    // Width stays fixed; height scales with fillPercent; bottom stays pinned to glass floor.
                    Check(Near(filled.Width, wantWorldW),
                        $"{rotNames[rot]} @{pct:P0}: filled width {filled.Width:F4} drifted from {wantWorldW:F4} (sideways drain!)");
                    Check(Near(filled.Height, wantWorldH * pct),
                        $"{rotNames[rot]} @{pct:P0}: filled height {filled.Height:F4} != {wantWorldH * pct:F4}");
                    Check(Near(filled.MinZ, unfilled.MinZ),
                        $"{rotNames[rot]} @{pct:P0}: filled bottom {filled.MinZ:F4} != glass bottom {unfilled.MinZ:F4}");
                    Check(Near(filled.MaxZ, unfilled.MinZ + wantWorldH * pct),
                        $"{rotNames[rot]} @{pct:P0}: filled top {filled.MaxZ:F4} != {unfilled.MinZ + wantWorldH * pct:F4}");
                    Check(filled.MinX >= unfilled.MinX - Eps && filled.MaxX <= unfilled.MaxX + Eps
                       && filled.MinZ >= unfilled.MinZ - Eps && filled.MaxZ <= unfilled.MaxZ + Eps,
                        $"{rotNames[rot]} @{pct:P0}: filled quad escaped glass bounds");
                    Check(filled.MaxZ > prevTopZ + Eps,
                        $"{rotNames[rot]} @{pct:P0}: top {filled.MaxZ:F4} did not rise above previous {prevTopZ:F4}");
                    prevTopZ = filled.MaxZ;
                }
            }

            // 3. Non-zero fluidBarOffset rotates by parent.Rotation matching Verse.Vector3Utility.RotatedBy(Rot4):
            //    North (0): ( ox,  oy), East (1): ( oy, -ox), South (2): (-ox, -oy), West (3): (-oy,  ox).
            float ox = 0.12f, oy = -0.25f;
            (int rot, float wantDx, float wantDz)[] offsetCases =
            {
                (L.RotNorth,  ox,  oy),
                (L.RotEast,   oy, -ox),
                (L.RotSouth, -ox, -oy),
                (L.RotWest,  -oy,  ox),
                (4,           ox,  oy), // mod-4 wrap
                (-1,         -oy,  ox), // negative wrap -> West
            };
            foreach (var tc in offsetCases)
            {
                L.Compute(drawX, drawZ, tc.rot, sizeX, sizeY, ox, oy,
                    out float cx, out float cz, out _, out _, out _);
                Check(Near(cx - drawX, tc.wantDx) && Near(cz - drawZ, tc.wantDz),
                    $"offset rot={tc.rot}: got ({cx - drawX:F4}, {cz - drawZ:F4}), want ({tc.wantDx:F4}, {tc.wantDz:F4})");
            }

            foreach (string f in fails) Console.WriteLine("FAIL " + f);
            Console.WriteLine($"bacta fluid bar layout: {cases} checks, {fails.Count} failures -> {(fails.Count == 0 ? "OK" : "FAILED")}");
            return fails.Count == 0 && cases >= 80 ? 0 : 1;
        }
    }
}
