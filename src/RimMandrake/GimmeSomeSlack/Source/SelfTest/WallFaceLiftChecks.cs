// Minimal game and Harmony fixtures for the shipped WallFaceLift adapter.
using System;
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
            var face = new V2(10.5, 45.5);
            SouthDrawsFrontSettings.southDrawsFront = true;
            float expected = SouthDrawsFrontKernel.BuildingAltitude(SouthDrawsFrontKernel.CommonLayer, 45, 250);
            Program.Check(WallFaceLift.RowTopAt(map, face) == expected, "wall face adapter reads the lifted row when enabled");
            SouthDrawsFrontSettings.southDrawsFront = false;
            Program.Check(WallFaceLift.RowTopAt(map, face) == null, "wall face adapter returns no lift when disabled");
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
        public Building this[IntVec3 cell] => cell.x == 10 && cell.z == 45 ? new Building() : null;
    }

    internal sealed class Building
    {
        public readonly ThingDef def = new ThingDef();
        public (int minX, int minZ) OccupiedRect() => (10, 45);
    }

    internal sealed class ThingDef
    {
        public readonly int altitudeLayer = SouthDrawsFrontKernel.BuildingMinLayer;
    }
}
