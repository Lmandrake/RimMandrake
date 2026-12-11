// Compile the shipping map adapter and prefix with recording doubles. The boundary is
// strip and plane submission. Harmony dispatch, Unity pixels and machine riser geometry
// belong to the game. The fixture supplies the machine riser decision.
using System;
using System.Collections.Generic;
using System.Linq;
using System.Reflection;
using UnityEngine;
using Verse;
using RimMandrake.FlowWorks.Machinery;

namespace RimMandrake.FlowWorks.SelfTest
{
    internal static class PipeAtPitPrintHarness
    {
        private static Map Crossing()
        {
            var map = new Map();
            for (int x = 0; x < 11; x++)
                map.Pipes.Add(new IntVec3(x, 0, 5), new Thing(map, new IntVec3(x, 0, 5)));
            for (int x = 4; x <= 6; x++)
                for (int z = 4; z <= 6; z++)
                    map.Excavation.Depth[x, z] = 2;
            map.Excavation.Depth[5, 5] = 4;
            Find.CurrentMap = map;
            return map;
        }

        private static bool Print(SectionLayer layer, Thing pipe)
        {
            var prefix = typeof(Patch_Pipe_FollowPit).GetMethod("Prefix", BindingFlags.Static | BindingFlags.NonPublic);
            return (bool)prefix.Invoke(null, new object[] { layer, pipe, 0f });
        }

        public static void PrintCrossing()
        {
            Map map = Crossing();
            foreach (int x in new[] { 4, 6 })
            {
                var layer = new SectionLayer();
                bool atlas = Print(layer, map.Pipes[new IntVec3(x, 0, 5)]);
                float floor = MathF.Round(RM_PipeAtPitMath.DarkenFactor(2) * 64f) / 64f;
                if (atlas || !layer.Strips.Contains(floor) || !layer.Strips.Any(s => s > floor && s < 1f)
                    || layer.Planes < 2)
                    throw new Exception($"Pit wall at x={x} did not submit a floor run, graded wall strokes and two fittings");
            }
        }

        public static void MachineRiserProof()
        {
            Map map = Crossing();
            Thing bank = map.Pipes[new IntVec3(3, 0, 5)];
            string before = RM_PipeAtPit.ProofPipeAtPit("3,5");
            if (!before.Contains("drawn=True") || before.Contains("strokes=0 "))
                throw new Exception("Bank fixture did not start with a pit picture: " + before);
            bank.ReplacedByRiser = true;
            if (!Print(new SectionLayer(), bank))
                throw new Exception("Pit prefix claimed the machine riser's pipe");
            string after = RM_PipeAtPit.ProofPipeAtPit("3,5");
            if (!after.Contains("drawn=False strokes=0 risers=0 elbows=0 runShade=1.00"))
                throw new Exception("Probe reported a pit picture on the machine riser's pipe: " + after);
        }
    }
}

namespace RimWorld { }

namespace RimMandrake.Shared
{
    internal sealed class PatchFeatureAttribute : Attribute
    {
        public PatchFeatureAttribute(string label, Type settings, string field) { }
    }
}

namespace HarmonyLib
{
    internal sealed class HarmonyPatch : Attribute
    {
        public HarmonyPatch(Type target, string method) { }
    }
    internal sealed class HarmonyPriority : Attribute
    {
        public HarmonyPriority(int priority) { }
    }
    internal static class Priority { public const int First = 800; }
}

namespace UnityEngine
{
    public record struct Vector2(float X, float Y);
    public record struct Vector3(float X, float Y, float Z);
    public record struct Color(float r, float g, float b, float a);
    public sealed class Material
    {
        public Color color;
        public Material(Material source) { color = source.color; }
        public Material() { color = new Color(1, 1, 1, 1); }
    }
    internal static class Mathf
    {
        public static int Clamp(int value, int min, int max) => Math.Clamp(value, min, max);
        public static int RoundToInt(float value) => (int)MathF.Round(value);
    }
}

namespace Verse
{
    public record struct IntVec3(int x, int y, int z)
    {
        public static IntVec3 operator +(IntVec3 a, IntVec3 b) => new IntVec3(a.x + b.x, a.y + b.y, a.z + b.z);
        public bool InBounds(Map map) => x >= 0 && x < 11 && z >= 0 && z < 11;
        public Thing GetFirstThing(Map map, ThingDef def) =>
            map.Pipes.TryGetValue(this, out Thing pipe) && pipe.def == def ? pipe : null;
    }
    public sealed class ThingDef { public float Altitude; }
    internal static class DefDatabase<T> where T : new()
    {
        private static readonly T Def = new T();
        public static T GetNamedSilentFail(string name) => Def;
    }
    public sealed class Thing
    {
        public ThingDef def = RM_PipeAtPit.SurfacePipeDef;
        public bool Spawned => true;
        public Map Map { get; }
        public IntVec3 Position { get; }
        public bool ReplacedByRiser;
        public Thing(Map map, IntVec3 position) { Map = map; Position = position; }
    }
    public sealed class Map
    {
        public readonly Dictionary<IntVec3, Thing> Pipes = new();
        internal readonly RimMandrake.FlowWorks.RM_MapComponent_Excavation Excavation = new();
        internal readonly MapDrawer mapDrawer = new();
        public T GetComponent<T>() where T : class => Excavation as T;
    }
    internal sealed class MapDrawer
    {
        public void MapMeshDirty(IntVec3 cell, ulong flags) { }
        public void WholeMapChanged(ulong flags) { }
    }
    internal enum MapMeshFlagDefOf { Things = 1, Buildings = 2 }
    internal enum ProgramState { Playing }
    internal static class Current { public static ProgramState ProgramState => ProgramState.Playing; }
    internal static class Find
    {
        public static Map CurrentMap;
        public static List<Map> Maps => new() { CurrentMap };
    }
    internal static class GenAdj
    {
        public static readonly IntVec3[] CardinalDirections =
            { new(0, 0, 1), new(1, 0, 0), new(0, 0, -1), new(-1, 0, 0) };
    }
    internal sealed class Graphic_Linked { public void Print() { } }
    internal sealed class SectionLayer
    {
        public readonly List<float> Strips = new();
        public int Planes;
    }
    internal static class Printer_Plane
    {
        public static void PrintPlane(SectionLayer layer, Vector3 center, Vector2 size, Material mat,
            float rotation, bool flip, Vector2[] uvs) => layer.Planes++;
    }
}

namespace RimMandrake.FlowWorks
{
    internal sealed class RM_MapComponent_Excavation
    {
        internal readonly int[,] Depth = new int[11, 11];
        internal int ExcavatedDepthAt(IntVec3 cell) => Depth[cell.x, cell.z];
    }
}

namespace RimMandrake.FlowWorks.Machinery
{
    internal static class RM_MachinerySettings
    {
        public static bool pipeFollowsPitEnabled = true, pipeLinksIntoMachines = true, buriedPipeEnabled = true;
    }
    internal static class RM_BuriedPipe { public static readonly ThingDef Def = new(); }
    internal static class RM_LiquidJoins
    {
        public static Thing PartnerAt(IntVec3 cell, Map map) => null;
        public static bool RiserReplacesTile(Thing pipe) =>
            RM_MachinerySettings.pipeLinksIntoMachines && pipe != null && pipe.ReplacedByRiser;
    }
    internal static class SectionLayer_RM_PipeCentreStubs
    {
        private static readonly Material Straight = new();
        public static Material StraightMat(Thing pipe, bool eastWest) => Straight;
        public static int PrintStrip(SectionLayer layer, Material mat, List<double[]> path, float y)
        {
            layer.Strips.Add(mat.color.r);
            return 1;
        }
    }
}
