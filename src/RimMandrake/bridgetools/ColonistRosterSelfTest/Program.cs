using System;
using System.Collections.Generic;
using System.Threading;
using System.Threading.Tasks;
using System.Text.Json;
using JawaBench.BridgeTools;
using RimBridgeServer.Sdk;
using RimWorld;
using Verse;

var colonist = new Pawn { ThingID = "Col2", Dead = true, Faction = Faction.OfPlayer };
var site = new Map { Index = 1, uniqueID = 23 };
site.Corpses.Add(new Corpse { InnerPawn = colonist });
site.Corpses.Add(new Corpse { InnerPawn = new Pawn { ThingID = "Visitor", Dead = true, Faction = new Faction() } });
Find.Maps.Add(new Map());
Find.Maps.Add(site);
var result = await JawaBenchTerrainTools.ColonistsEveryMap(new Context(), default);
var roster = JsonSerializer.SerializeToElement(result);
var rows = roster.GetProperty("colonists");
if (rows.GetArrayLength() != 1
    || rows[0].GetProperty("pawnId").GetString() != "Col2"
    || rows[0].GetProperty("mapUniqueId").GetInt32() != 23
    || !rows[0].GetProperty("dead").GetBoolean())
{
    Console.Error.WriteLine("Expected the player corpse on the second map: " + roster);
    return 1;
}
Console.WriteLine("PASS: player corpse on the second map is in the roster");
return 0;

namespace RimBridgeServer.Sdk
{
    public class ToolAttribute : Attribute
    {
        public ToolAttribute(string name) { }
        public string Description { get; set; }
        public string ResultDescription { get; set; }
    }
    public interface IRimBridgeContext { Dispatcher MainThread { get; } }
    public class Context : IRimBridgeContext { public Dispatcher MainThread { get; } = new(); }
    public class Dispatcher
    {
        public Task<T> InvokeAsync<T>(Func<T> call, CancellationToken cancellation) => Task.FromResult(call());
    }
}
namespace RimWorld
{
    public class Faction { public static Faction OfPlayer { get; } = new(); }
}
namespace Verse
{
    public static class Current { public static object Game { get; } = new(); }
    public static class Find
    {
        public static List<Map> Maps { get; } = new();
        public static object FactionManager { get; } = new();
    }
    public class Map
    {
        public MapPawns mapPawns = new();
        public int Index, uniqueID;
        public List<Corpse> Corpses = new();
    }
    public class MapPawns { public List<Pawn> PawnsInFaction(Faction faction) => new(); }
    public class Pawn
    {
        public string ThingID, LabelShortCap;
        public RaceProperties RaceProps = new();
        public Faction Faction;
        public bool Dead, IsColonist, IsSlave, Spawned;
    }
    public class RaceProperties { public bool Humanlike = true; }
    public class Corpse { public Pawn InnerPawn; }
    public enum ThingRequestGroup { Corpse }
    public class ThingRequest { public static ThingRequest ForGroup(ThingRequestGroup group) => new(); }
    public static class ThingOwnerUtility
    {
        public static void GetAllThingsRecursively(Map map, ThingRequest filter, List<Corpse> corpses, bool allowUnreal)
            => corpses.AddRange(map.Corpses);
    }
}
