using System.Collections.Generic;
using System.Linq;
using RimWorld;
using RimWorld.Planet;
using Verse;

namespace RimMandrake.Utinni.Antiquities
{
    /// <summary>Where the pieces come from (Defs/AntiquitySites/RUT_Antiquity_Sites.xml, which explains each field).</summary>
    public class AntiquitySitesDef : Def
    {
        public List<string> ruinLayoutPrefixes = new List<string>(), ruinMarks = new List<string>(), vaultSiteTags = new List<string>();
        public IntRange ruinPieces = new IntRange(1, 3), vaultPieces = new IntRange(8, 15);
        public int vaultsInWorld = 6, tradePiecesMax = 6;
        public List<ThingDefCountClass> ruinKinds = new List<ThingDefCountClass>(), vaultKinds = new List<ThingDefCountClass>();
        public ThingDef shards;
        public IntRange shardHeaps = new IntRange(1, 3);
        public List<string> neverSell = new List<string>(), finders = new List<string>();
        public float finderFactor = 3f, townFactor = 2f;

        public static AntiquitySitesDef Current => DefDatabase<AntiquitySitesDef>.GetNamed("RUT_AntiquitySites");

        /// <param name="add">False: the place keeps what its own maker laid, and gets nothing more.</param>
        public SupplyRules Rules(bool add = true)
        {
            return new SupplyRules
            {
                world = AntiquitiesSettings.worldPieces,
                ruinMin = add ? ruinPieces.min : 0, ruinMax = add ? ruinPieces.max : 0,
                vaultMin = add ? vaultPieces.min : 0, vaultMax = add ? vaultPieces.max : 0,
                vaultsInWorld = AntiquitiesSettings.vaultsHoldPieces ? vaultsInWorld : 0, tradeMax = tradePiecesMax,
            };
        }

        public ThingDef RandomPiece(SiteKind kind)
        {
            return (kind == SiteKind.Vault ? vaultKinds : ruinKinds).RandomElementByWeight(k => k.count).thingDef;
        }

        /// <summary>What the map is, and the cells of each room in which its pieces may lie. Space and pocket maps are nothing.</summary>
        public SiteKind Read(Map map, out List<List<IntVec3>> rooms)
        {
            rooms = new List<List<IntVec3>>();
            if (map.IsPocketMap || map.Tile.LayerDef.isSpace) return SiteKind.None;
            if (map.Parent is Site site && site.parts.Any(p => p.def.tags != null && p.def.tags.Any(vaultSiteTags.Contains)))
            {
                rooms.AddRange(map.regionGrid.AllRooms.Where(BuiltRoom).Select(r => r.Cells.ToList()));
                if (rooms.Count > 0) return SiteKind.Vault;
            }
            foreach (LayoutStructureSketch s in map.layoutStructureSketches)
            {
                if (s.layoutDef == null || s.structureLayout == null || !ruinLayoutPrefixes.Any(s.layoutDef.defName.StartsWith)) continue;
                rooms.AddRange(s.structureLayout.Rooms.Where(r => !r.rects.NullOrEmpty()).Select(r => r.Cells.Distinct().ToList()));
            }
            var seen = new HashSet<Room>();
            foreach (string mark in ruinMarks)
            {
                ThingDef def = DefDatabase<ThingDef>.GetNamedSilentFail(mark);
                if (def == null) continue;
                foreach (Thing t in map.listerThings.ThingsOfDef(def))
                    foreach (IntVec3 c in GenAdj.CellsAdjacentCardinal(t))
                    {
                        Room room = c.InBounds(map) ? c.GetRoom(map) : null;
                        if (room != null && !room.TouchesMapEdge && !room.IsDoorway && seen.Add(room)) rooms.Add(room.Cells.ToList());
                    }
            }
            return rooms.Count > 0 ? SiteKind.Ruin : SiteKind.None;
        }

        // A closed room with a laid floor; a cave behind the vault, or a hall of more than 900 cells, is no place for a shelf.
        private static bool BuiltRoom(Room r)
        {
            return !r.TouchesMapEdge && !r.IsDoorway && r.CellCount >= 12 && r.CellCount <= 900
                && r.Cells.Count(c => !c.GetTerrain(r.Map).natural) * 2 > r.CellCount;
        }
    }

    /// <summary>The world's one count of the pieces, in the save (PieceSupply.cs holds the rule).</summary>
    public class AntiquityLedger : WorldComponent
    {
        public PieceSupply supply = new PieceSupply();
        /// <summary>Each place: how many pieces the game laid there, and then "def,x,z" for each one that the crew left unread.</summary>
        public Dictionary<string, string> scenes = new Dictionary<string, string>();

        public AntiquityLedger(World world) : base(world) { }

        public static AntiquityLedger Current => Find.World?.GetComponent<AntiquityLedger>();

        public override void ExposeData()
        {
            Scribe_Values.Look(ref supply.ruins, "ruins");
            Scribe_Values.Look(ref supply.vaults, "vaults");
            Scribe_Values.Look(ref supply.trade, "trade");
            Scribe_Values.Look(ref supply.other, "other");
            Scribe_Values.Look(ref supply.vaultSites, "vaultSites");
            Scribe_Collections.Look(ref supply.left, "left", LookMode.Value, LookMode.Value);
            Scribe_Collections.Look(ref scenes, "scenes", LookMode.Value, LookMode.Value);
            if (supply.left == null) supply.left = new Dictionary<string, int>();
            if (scenes == null) scenes = new Dictionary<string, string>();
        }

        /// <summary>One line for the settings window and for a live test.</summary>
        public static string Line()
        {
            PieceSupply s = Current?.supply;
            return s == null ? "" : "RUT_Antiquity_SoFar".Translate(s.Given, s.ruins, s.vaults, s.trade, s.other, s.left.Count).ToString();
        }
    }
}
