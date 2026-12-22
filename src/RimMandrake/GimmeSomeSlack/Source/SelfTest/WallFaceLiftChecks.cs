// Minimal game and Harmony fixtures for the shipped WallFaceLift adapter.
using System;
using System.Collections.Generic;
using System.Reflection;
using RimMandrake.Shared.Slack;
using RimMandrake.SouthDrawsFront;
using Verse;

namespace RimMandrake.GimmeSomeSlack.SelfTest
{
    internal static class WallFaceLiftChecks
    {
        internal static void Run()
        {
            var map = new Map();
            map.edificeGrid.Add(10, 45, SouthDrawsFrontKernel.BuildingMinLayer);
            map.edificeGrid.Add(15, 46, SouthDrawsFrontKernel.BuildingMinLayer);
            map.edificeGrid.Add(12, 45, 4);   // FloorEmplacement: outside Building..BuildingOnTop, not ordered

            var face = new V2(10.5, 45.5);
            SouthDrawsFrontSettings.southDrawsFront = true;
            float row45 = SouthDrawsFrontKernel.BuildingAltitude(SouthDrawsFrontKernel.CommonLayer, 45, 250);
            float row46 = SouthDrawsFrontKernel.BuildingAltitude(SouthDrawsFrontKernel.CommonLayer, 46, 250);
            Program.Check(WallFaceLift.RowTopAt(map, face) == row45, "wall face adapter reads the lifted row when enabled");
            Program.Check(WallFaceLift.RowTopAt(map, new V2(11.0, 45.5)) == row45, "wall face adapter finds the wall from its east face line");
            Program.Check(WallFaceLift.RowTopAt(map, new V2(10.5, 46.0)) == row45, "wall face adapter finds the wall from its north face line");
            Program.Check(WallFaceLift.RowTopAt(map, new V2(10.5, 44.95)) == row45, "wall face adapter finds the wall from within a quarter cell south");
            Program.Check(WallFaceLift.RowTopAt(map, new V2(11.3, 45.5)) == null, "wall face adapter returns no lift beyond a quarter cell of any wall");
            Program.Check(WallFaceLift.RowTopAt(map, new V2(12.5, 45.5)) == null, "wall face adapter returns no lift for an unordered edifice");
            Program.Check(row45 > row46, "wall face adapter fixture places row 45 in front of row 46");
            Program.Check(WallFaceLift.RowTopAlong(map, new List<V2> { new V2(15.5, 46.5), new V2(10.5, 45.5) }) == row45,
                "wall face adapter RowTopAlong picks the highest lifted row along a strand");
            Program.Check(WallFaceLift.RowTopAlong(map, new List<V2> { new V2(10.5, 45.5), new V2(15.5, 46.5) }) == row45,
                "wall face adapter RowTopAlong keeps the highest lifted row regardless of point order");
            Program.Check(WallFaceLift.RowTopAlong(map, new List<V2> { new V2(20.5, 20.5) }) == null,
                "wall face adapter RowTopAlong returns no lift when no point is near a wall");

            SouthDrawsFrontSettings.southDrawsFront = false;
            Program.Check(WallFaceLift.RowTopAt(map, face) == null, "wall face adapter returns no lift when disabled");
            Program.Check(WallFaceLift.RowTopAlong(map, new List<V2> { new V2(15.5, 46.5), new V2(10.5, 45.5) }) == null,
                "wall face adapter RowTopAlong returns no lift when disabled");
        }
    }
}

namespace RimMandrake.SouthDrawsFront
{
    internal static class SouthDrawsFrontSettings
    {
        public static bool southDrawsFront;
    }
}

namespace HarmonyLib
{
    internal static class AccessTools
    {
        private static Type TypeOf(string member) => typeof(AccessTools).Assembly.GetType(member.Split(':')[0]);
        public static FieldInfo Field(string member) => TypeOf(member)?.GetField(member.Split(':')[1]);
        public static MethodInfo Method(string member, Type[] parameters) => TypeOf(member)?.GetMethod(member.Split(':')[1], parameters);
    }
}

namespace Verse
{
    public struct IntVec3
    {
        public readonly int x, z;

        public IntVec3(int x, int y, int z)
        {
            this.x = x;
            this.z = z;
        }

        public static IntVec3 North => new IntVec3(0, 0, 1);
        public static IntVec3 East => new IntVec3(1, 0, 0);
        public static IntVec3 South => new IntVec3(0, 0, -1);
        public static IntVec3 West => new IntVec3(-1, 0, 0);
        public static IntVec3 operator +(IntVec3 a, IntVec3 b) => new IntVec3(a.x + b.x, 0, a.z + b.z);
        public bool InBounds(Map map) => x >= 0 && x < map.Size.x && z >= 0 && z < map.Size.z;
    }

    public sealed class Map
    {
        internal MapComponent Component;
        internal MapComponent GetComponent(Type type) => type.IsInstanceOfType(Component) ? Component : null;

        public IntVec3 Size => new IntVec3(250, 0, 250);
        internal readonly EdificeGrid edificeGrid = new EdificeGrid();
    }

    internal sealed class EdificeGrid
    {
        private readonly Dictionary<(int x, int z), Building> cells = new Dictionary<(int x, int z), Building>();

        public void Add(int x, int z, int altitudeLayer) => cells[(x, z)] = new Building(x, z, altitudeLayer);

        public Building this[IntVec3 cell] => cells.TryGetValue((cell.x, cell.z), out Building b) ? b : null;
    }

    internal sealed class Building
    {
        private readonly int minX, minZ;
        public readonly ThingDef def;

        public Building(int x, int z, int altitudeLayer)
        {
            minX = x;
            minZ = z;
            def = new ThingDef(altitudeLayer);
        }

        public (int minX, int minZ) OccupiedRect() => (minX, minZ);
    }

    internal sealed class ThingDef
    {
        public readonly int altitudeLayer;

        public ThingDef(int altitudeLayer) => this.altitudeLayer = altitudeLayer;
    }
}
