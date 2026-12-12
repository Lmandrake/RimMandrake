// Read-only actual retained references, not a GC delta or a leak verdict.
using System;
using System.Collections.Generic;
using System.Linq;
using HarmonyLib;
using Verse;
namespace RimMandrake.LeaningScrub
{
 public static class RM_ProductionRetentionObservation
 {
  static object Reference(RM_CompSmotherable c)
  {
   Thing t=c?.parent;
   return new Dictionary<string,object>{{"id",t?.ThingID},{"null",t==null},{"destroyed",t?.Destroyed},{"spawned",t?.Spawned},{"map",t?.MapHeld?.uniqueID}};
  }
  public static string ReadRetention()
  {
   Map map=Find.CurrentMap;
   if(map==null)return "FAIL no current map";
   var claims=map.GetComponent<RM_MapComponent_SmotherClaims>();
   var held=(HashSet<RM_CompSmotherable>)AccessTools.Field(typeof(RM_MapComponent_SmotherClaims),"claims").GetValue(claims);
   var pending=(List<RM_CompSmotherable>)AccessTools.Field(typeof(RM_MapComponent_SmotherClaims),"tmpDue").GetValue(claims);
   var economy=map.GetComponent<RM_MapComponent_EconomyCapture>();
   var transient=(Dictionary<string,Thing>)AccessTools.Field(typeof(RM_MapComponent_EconomyCapture),"transient").GetValue(economy);
   var native=map.GetComponent<RM_MapComponent_StallFormsObservation>();
   return RM_StallFormsObservation.Json(new Dictionary<string,object>{
    {"schema",1},{"source","native_production_retention"},{"map",map.uniqueID},{"tick",Find.TickManager.TicksGame},
    {"claim_refs",held.Select(Reference).ToArray()},{"pending_refs",pending.Select(Reference).ToArray()},{"pending_capacity",pending.Capacity},
    {"claim_capacity",null},{"claim_capacity_note","HashSet capacity has no public getter on both supported native runtimes"},
    {"economy",new Dictionary<string,object>{{"active",economy.Core.Active},{"events",economy.Core.Events.Count},{"event_capacity",economy.Core.Events.Capacity},
     {"watched",economy.Core.Watched.Count},{"watched_capacity",economy.Core.Watched.Capacity},{"actors",economy.Actors.Count},{"actors_capacity",economy.Actors.Capacity},
     {"transient_refs",transient.Values.Select(t=>(object)new Dictionary<string,object>{{"id",t?.ThingID},{"null",t==null},{"destroyed",t?.Destroyed},{"spawned",t?.Spawned},{"map",t?.MapHeld?.uniqueID}}).ToArray()},
     {"is_static_active",ReferenceEquals(RM_EconomyCapture.Active,economy)}}},
    {"native",new Dictionary<string,object>{{"active",native.Core.Active},{"events",native.Core.Events.Count},{"event_capacity",native.Core.Events.Capacity},
     {"watched",native.Core.Watched.Count},{"watched_capacity",native.Core.Watched.Capacity},{"roles",native.Roles.Count},
     {"is_static_active",ReferenceEquals(RM_StallFormsObservation.Active,native)}}}
   });
  }
 }
}
