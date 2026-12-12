// Read-only whole-loaded-world flight capability census; no staging or clock.
using System;
using System.Collections.Generic;
using System.Linq;
using Verse;
namespace RimMandrake.LeaningScrub
{
 public static class RM_LoadedMapFlights
 {
  public static string Read()
  {
   var maps=new List<object>();
   foreach(Map map in Find.Maps)
   {
    var pawns=new List<Pawn>(map.mapPawns.AllPawnsSpawned);
    // This native getter uses a shared scratch buffer: copy before the next map.
    pawns.AddRange(map.mapPawns.AllPawnsUnspawned.ToList());
    var alive=pawns.Where(p=>p!=null&&!p.Dead).GroupBy(p=>p.ThingID).Select(g=>g.Single());
    maps.Add(new Dictionary<string,object>{{"mapId",map.uniqueID},{"tile",map.Tile.tileId},{"size",new[]{map.Size.x,map.Size.z}},
     {"pawns",alive.Select(p=>(object)new Dictionary<string,object>{{"id",p.ThingID},{"def",p.def.defName},{"spawned",p.Spawned},{"flying",p.Flying},{"flight_capable",p.flight?.CanEverFly==true}}).ToArray()}});
   }
   return RM_StallFormsObservation.Json(new Dictionary<string,object>{{"schema",1},{"source","native_loaded_map_flights"},{"complete",true},
    {"tick",Find.TickManager.TicksGame},{"current_map",Find.CurrentMap?.uniqueID??-1},{"maps",maps}});
  }
 }
}
