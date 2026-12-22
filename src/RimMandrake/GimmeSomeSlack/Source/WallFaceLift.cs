using System;
using System.Collections.Generic;
using System.Reflection;
using HarmonyLib;
using RimMandrake.GimmeSomeSlack.Core;
using RimMandrake.Shared.Slack;
using Verse;

namespace RimMandrake.GimmeSomeSlack
{
    /// <summary>
    /// Where a wall-face piece prints when the South Draws Front mod lifts the wall it sits on (Core/FaceAltitude.cs says why). Read by reflection from the
    /// South Draws Front mod's own public rule, so neither mod requires the other: the setting RimMandrake.SouthDrawsFront.SouthDrawsFrontSettings.southDrawsFront, and
    /// SouthDrawsFrontKernel.Orders / BuildingAltitude / LayerTie (the numbers its print patch adds to every quad of an ordered building). Without
    /// that mod, or with the setting off, every answer is null and the pieces print as they always did.
    /// </summary>
    internal static class WallFaceLift
    {
        private static bool resolved;
        private static FieldInfo setting;
        private static Func<bool, int, bool> orders;
        private static Func<int, int, int, float> buildingAltitude;
        public static float Tie = 0.00004f;
        /// <summary>State read: whether the South Draws Front mod's rule was found (null until the first ask).</summary>
        public static string Found = "not asked";

        private const int BuildingOnTop = 17;   // AltitudeLayer.BuildingOnTop: the row's common slot (SouthDrawsFrontKernel.CommonLayer)

        private static void Resolve()
        {
            if (resolved) return;
            resolved = true;
            try
            {
                setting = AccessTools.Field("RimMandrake.SouthDrawsFront.SouthDrawsFrontSettings:southDrawsFront");
                MethodInfo o = AccessTools.Method("RimMandrake.SouthDrawsFront.SouthDrawsFrontKernel:Orders", new[] { typeof(bool), typeof(int) });
                MethodInfo b = AccessTools.Method("RimMandrake.SouthDrawsFront.SouthDrawsFrontKernel:BuildingAltitude", new[] { typeof(int), typeof(int), typeof(int) });
                FieldInfo t = AccessTools.Field("RimMandrake.SouthDrawsFront.SouthDrawsFrontKernel:LayerTie");
                if (setting == null || setting.FieldType != typeof(bool) || !setting.IsStatic || o == null || b == null)
                {
                    setting = null;
                    Found = "no South Draws Front rule";
                    return;
                }
                orders = (Func<bool, int, bool>)Delegate.CreateDelegate(typeof(Func<bool, int, bool>), o);
                buildingAltitude = (Func<int, int, int, float>)Delegate.CreateDelegate(typeof(Func<int, int, int, float>), b);
                if (t != null && t.IsLiteral && t.GetRawConstantValue() is float tie && tie > 0f) Tie = tie;
                Found = "South Draws Front rule found";
            }
            catch (Exception e)
            {
                setting = null;
                Found = "South Draws Front rule unreadable: " + e.GetType().Name;
            }
        }

        private static bool On
        {
            get
            {
                Resolve();
                return setting != null && setting.GetValue(null) is bool b && b;
            }
        }

        /// <summary>The altitude South-draws-front gives a BuildingOnTop thing in the row of the wall (or rock) under <paramref name="pos"/>, or
        /// null when no such rule lifts it. The wall: the edifice in the cell holding the point, else the nearest of the four beside it whose
        /// cell lies within a quarter cell of the point (a plate on a face line).</summary>
        public static float? RowTopAt(Map map, V2 pos)
        {
            if (map == null || !On) return null;
            Building e = EdificeAt(map, pos);
            if (e == null || e.def == null || !orders(false, (int)e.def.altitudeLayer)) return null;
            return buildingAltitude(BuildingOnTop, e.OccupiedRect().minZ, map.Size.z);
        }

        /// <summary>The highest <see cref="RowTopAt"/> over the points of a strand that hangs over a wall face (null when none is lifted).</summary>
        public static float? RowTopAlong(Map map, List<V2> pts)
        {
            if (map == null || pts == null || !On) return null;
            float? best = null;
            foreach (V2 p in pts)
            {
                float? y = RowTopAt(map, p);
                if (y.HasValue && (!best.HasValue || y.Value > best.Value)) best = y;
            }
            return best;
        }

        private static readonly IntVec3[] Beside = { IntVec3.North, IntVec3.East, IntVec3.South, IntVec3.West };

        private static Building EdificeAt(Map map, V2 pos)
        {
            var c = new IntVec3((int)Math.Floor(pos.X), 0, (int)Math.Floor(pos.Z));
            if (c.InBounds(map) && map.edificeGrid[c] != null) return map.edificeGrid[c];
            Building best = null;
            double bestD = 0.25;
            foreach (IntVec3 d in Beside)
            {
                IntVec3 n = c + d;
                if (!n.InBounds(map) || map.edificeGrid[n] == null) continue;
                double dx = Math.Max(Math.Max(n.x - pos.X, pos.X - (n.x + 1)), 0), dz = Math.Max(Math.Max(n.z - pos.Z, pos.Z - (n.z + 1)), 0);
                double dist = Math.Sqrt(dx * dx + dz * dz);
                if (dist <= bestD) { bestD = dist; best = map.edificeGrid[n]; }
            }
            return best;
        }
    }
}
