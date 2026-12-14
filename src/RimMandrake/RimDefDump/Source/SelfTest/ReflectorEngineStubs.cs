// Minimal engine types for compiling the production reflector in the offline selftest.
namespace UnityEngine
{
    internal sealed class Texture2D { }
}

namespace Verse
{
    public class Def
    {
        public string defName = "TestDef";
        public string label = "Test def";
        public ushort shortHash = 1;
        public ModContentPack modContentPack = null;
    }

    public class ModContentPack
    {
        public string Name => "";
        public string PackageId => "";
    }

    internal class Thing { public string ThingID => ""; }
    internal class Window { }
    internal class Map { }
    internal class ThingOwner { }
    internal class Game { }
}

namespace RimWorld
{
    internal class TerrainDef : Verse.Def { public bool isPaintable => false; }

    internal class ThingDef : Verse.Def
    {
        public bool IsWeapon => false;
        public bool IsMeleeWeapon => false;
        public bool IsRangedWeapon => false;
        public bool IsApparel => false;
        public bool IsMedicine => false;
        public bool IsDrug => false;
        public bool IsStuff => false;
        public bool IsIngestible => false;
        public bool IsCorpse => false;
        public bool IsBuildingArtificial => false;
        public bool IsPlant => false;
        public bool IsFrame => false;
        public bool IsBlueprint => false;
        public bool Minifiable => false;
        public bool EverHaulable => false;
        public BuildingProperties building => null;
        public RaceProperties race => null;
        public string category => "";
    }

    internal class BuildingProperties { public bool paintable => false; }

    internal class RaceProperties
    {
        public bool Animal => false;
        public bool Humanlike => false;
        public bool ToolUser => false;
        public bool IsMechanoid => false;
        public bool IsFlesh => false;
    }
}

namespace RimWorld.Planet
{
    internal class WorldObject { }
}
