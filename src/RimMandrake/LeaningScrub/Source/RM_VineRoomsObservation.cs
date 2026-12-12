// Native observations only. The Python station owns every action and reading.
using System;
using System.Collections.Generic;
using System.Linq;
using HarmonyLib;
using RimWorld;
using Verse;
using RimMandrake.EnvironmentalHazards;

namespace RimMandrake.LeaningScrub
{
 public sealed class RM_MapComponent_VineRoomsObservation : MapComponent
 {
  public int SharedPasses,MarkedPasses;
  public RM_MapComponent_VineRoomsObservation(Map map):base(map){}
  public override void ExposeData()
  {
   Scribe_Values.Look(ref SharedPasses,"rmVineObsSharedPasses");
   Scribe_Values.Look(ref MarkedPasses,"rmVineObsMarkedPasses");
  }
 }

 [StaticConstructorOnStartup]
 public static class RM_VineRoomsObservation
 {
  private static readonly HashSet<string> Errors=new HashSet<string>();
  [ThreadStatic] private static int sharedDepth,markedDepth;
  static RM_VineRoomsObservation()
  {
   var h=new Harmony("mandrake.rm.leaningscrub.vine-observation");
   try
   {
    h.Patch(AccessTools.Method(typeof(MapComponent_ContactVenom),"MapComponentTick"),prefix:new HarmonyMethod(typeof(RM_VineRoomsObservation),nameof(SharedEnter)),finalizer:new HarmonyMethod(typeof(RM_VineRoomsObservation),nameof(SharedLeave)));
    h.Patch(AccessTools.Method(typeof(RM_MapComponent_VenomvineForms),"MapComponentTick"),prefix:new HarmonyMethod(typeof(RM_VineRoomsObservation),nameof(MarkedEnter)),finalizer:new HarmonyMethod(typeof(RM_VineRoomsObservation),nameof(MarkedLeave)));
    h.Patch(AccessTools.Method(typeof(MapComponent_ContactVenom),"Sample"),postfix:new HarmonyMethod(typeof(RM_VineRoomsObservation),nameof(SharedPass)));
    h.Patch(AccessTools.Method(typeof(RM_MapComponent_VenomvineForms),"SweepThorns"),postfix:new HarmonyMethod(typeof(RM_VineRoomsObservation),nameof(MarkedPass)));
   }
   catch(Exception e){Errors.Add(e.GetType().Name+": "+e.Message);}
  }
  public static void SharedEnter()=>sharedDepth++;
  public static Exception SharedLeave(Exception __exception){sharedDepth--;return __exception;}
  public static void MarkedEnter()=>markedDepth++;
  public static Exception MarkedLeave(Exception __exception){markedDepth--;return __exception;}
  public static void SharedPass(MapComponent_ContactVenom __instance,bool __runOriginal)
  {
   if(!__runOriginal){Errors.Add("native shared contact pass skipped");return;}
   if(sharedDepth>0)Of(__instance).GetComponent<RM_MapComponent_VineRoomsObservation>().SharedPasses++;
  }
  public static void MarkedPass(RM_MapComponent_VenomvineForms __instance,bool __runOriginal)
  {
   if(!__runOriginal){Errors.Add("native marked contact pass skipped");return;}
   if(markedDepth>0)Of(__instance).GetComponent<RM_MapComponent_VineRoomsObservation>().MarkedPasses++;
  }
  private static Map Of(MapComponent c)=>(Map)AccessTools.Field(typeof(MapComponent),"map").GetValue(c);
  private static object Read(object value,string name)
  {
   var f=AccessTools.Field(value.GetType(),name);
   if(f==null)throw new MissingFieldException(value.GetType().FullName,name);
   return f.GetValue(value);
  }
  public static string Begin(string request)
  {
   Map map=Find.CurrentMap;if(map==null)return "FAIL no current map";
   if(RM_StallFormsObservation.Active?.Core.Active==true)return "FAIL native recorder already active";
   string[] parts=(request??"").Split(';'),head=parts[0].Split(',');
   if(parts.Length!=2||head.Length!=3||!int.TryParse(head[1],out int events)||!int.TryParse(head[2],out int objects))return "FAIL capture,eventLimit,objectLimit;ThingID,...";
   var c=map.GetComponent<RM_MapComponent_StallFormsObservation>();
   if(!c.Core.Begin(head[0],events,objects))return "FAIL invalid native recorder bounds";
   c.Roles.Clear();c.Reloads=0;
   var present=c.Things();
   foreach(string id in parts[1].Split(','))
   {
    if(string.IsNullOrEmpty(id)||!present.ContainsKey(id)){c.Core.Failure="original contact identity absent: "+id;break;}
    c.Core.Watch(id);
   }
   RM_StallFormsObservation.Active=c;return Events();
  }
  public static string Events()
  {
   Map map=Find.CurrentMap;if(map==null)return "FAIL no current map";
   var c=map.GetComponent<RM_MapComponent_StallFormsObservation>();
   string header=RM_StallFormsObservation.Json(new Dictionary<string,object>{{"schema",1},{"source","native_vine_events"},{"capture",c.Core.Id},
    {"active",c.Core.Active},{"complete",c.Core.Failure==null&&Errors.Count==0&&RM_StallFormsObservation.InstallErrors.Count==0},
    {"failure",c.Core.Failure},{"errors",Errors.Concat(RM_StallFormsObservation.InstallErrors).ToArray()},{"tick",Find.TickManager.TicksGame},{"map",map.uniqueID}});
   return header.Substring(0,header.Length-1)+",\"events\":["+string.Join(",",c.Core.Events)+"]}";
  }
  public static string Stop()
  {
   if(Find.CurrentMap==null)return "FAIL no current map";
   var c=Find.CurrentMap.GetComponent<RM_MapComponent_StallFormsObservation>();c.Core.Stop();
   if(RM_StallFormsObservation.Active==c)RM_StallFormsObservation.Active=null;
   return Events();
  }
  public static object Plant(Plant plant)
  {
   var barrier=plant.TryGetComp<RM_CompBodySizeBarrier>();
   var contact=plant.TryGetComp<CompContactVenom>();
   var marked=plant.TryGetComp<RM_CompMarkedThorns>();
   var result=new Dictionary<string,object>{{"id",plant.ThingID},{"def",plant.def.defName},{"at",new[]{plant.Position.x,plant.Position.z}},
    {"growth",plant.Growth},{"hp",plant.HitPoints},{"description",plant.def.description},{"sown",plant.sown},
    {"properties",new Dictionary<string,object>{{"free",barrier?.Props.passFreelyBodySize},{"block",barrier?.Props.blockBodySize},
     {"min_growth",contact!=null?(object)contact.Props.minGrowth:marked!=null?marked.Props.minGrowth:null},
     {"damage",contact!=null?(object)contact.Props.damageAmount:marked!=null?marked.Props.damageAmount:null},
     {"path",contact!=null?"shared":marked!=null?"marked":"none"}}}};
   var lash=plant.TryGetComp<RM_CompLash>();
   if(lash!=null)result["lash"]=new Dictionary<string,object>{{"ready",Read(lash,"readyTick")},{"poised",lash.Poised},{"inspect",lash.CompInspectStringExtra()},
    {"recovery",lash.Props.recoveryTicks},{"min_growth",lash.Props.minGrowth},{"damage",lash.Props.damageAmount}};
   var rear=plant.TryGetComp<RM_CompRearing>();
   if(rear!=null)result["rear"]=new Dictionary<string,object>{{"until",Read(rear,"rearedUntilTick")},{"active",rear.Reared},{"min_body",rear.Props.minBodySize},{"min_growth",rear.Props.minGrowth}};
   var quench=plant.TryGetComp<RM_CompQuench>();
   if(quench!=null)result["quench"]=new Dictionary<string,object>{{"ready",quench.Ready},{"ready_tick",Read(quench,"readyTick")},{"trigger_radius",quench.Props.triggerRadius},{"burst_radius",quench.Props.burstRadius}};
   var hoard=plant.TryGetComp<RM_CompHoard>();
   if(hoard!=null)result["hoard"]=new Dictionary<string,object>{{"held",hoard.GetDirectlyHeldThings().Select(t=>(object)new Dictionary<string,object>{{"id",t.ThingID},{"def",t.def.defName},{"count",t.stackCount}}).ToArray()},
    {"capacity",hoard.Props.maxHeld}};
   var strangler=plant.TryGetComp<RM_CompStrangler>();
   if(strangler!=null)result["strangler"]=new Dictionary<string,object>{{"target",strangler.Target?.ThingID},{"wrap",strangler.Wrap},{"trim_called",Read(strangler,"trimCalled")},
    {"min_growth",strangler.Props.minGrowth},{"wrap_step",strangler.Props.wrapStep},{"full_damage",strangler.Props.fullDamage}};
   var weeper=plant.TryGetComp<RM_CompWeeper>();
   if(weeper!=null)result["weeper"]=new Dictionary<string,object>{{"polluted",Read(weeper,"polluted")},{"cap",weeper.Props.maxPollutedCells},{"radius",weeper.Props.radius},
    {"chance",weeper.Props.poolChancePerLongTick},{"pool_def",weeper.Props.poolDef?.defName},{"min_growth",weeper.Props.minGrowth}};
   var lure=plant.TryGetComp<RM_CompLure>();
   if(lure!=null)result["lure"]=new Dictionary<string,object>{{"fruit",lure.Props.fruitDef?.defName},{"cap",lure.Props.fruitCap},{"reach",lure.Props.reach},{"min_growth",lure.Props.minGrowth}};
   var saved=plant as RM_PlantSavedForm;
   if(saved!=null)result["active_pose"]=saved.ActiveState;
   return result;
  }
  public static string Snapshot()
  {
   Map map=Find.CurrentMap;if(map==null)return "FAIL no current map";
   try
   {
    var pawns=new List<object>();
    foreach(Pawn pawn in map.mapPawns.AllPawnsSpawned)
    {
     bool immune=pawn.def.HasModExtension<ContactVenomImmunity>()||pawn.kindDef.immuneToTraps;
     pawns.Add(new Dictionary<string,object>{{"id",pawn.ThingID},{"at",new[]{pawn.Position.x,pawn.Position.z}},{"body",pawn.BodySize},{"kind",pawn.kindDef.defName},
      {"grounded",!pawn.Flying},{"flight_capable",pawn.flight?.CanEverFly==true},{"immune",immune},{"dead",pawn.Dead},{"downed",pawn.Downed},
      {"injury",pawn.health.hediffSet.hediffs.OfType<Hediff_Injury>().Sum(h=>h.Severity)},
      {"venom",pawn.health.hediffSet.hediffs.Where(h=>h.def.defName=="RM_VenomvineVenom").Sum(h=>h.Severity)},
      {"job",pawn.CurJobDef?.defName},{"job_id",pawn.CurJob?.loadID},{"forced",pawn.CurJob?.playerForced??false}});
    }
    var clock=map.GetComponent<RM_MapComponent_VineRoomsObservation>();
    return RM_StallFormsObservation.Json(new Dictionary<string,object>{{"schema",1},{"source","native_vine_rooms"},{"map",map.uniqueID},{"tick",Find.TickManager.TicksGame},
     {"size",new[]{map.Size.x,map.Size.z}},{"errors",Errors},{"shared_passes",clock.SharedPasses},{"marked_passes",clock.MarkedPasses},
     {"plants",map.listerThings.ThingsInGroup(ThingRequestGroup.Plant).OfType<Plant>().Where(p=>p.TryGetComp<CompContactVenom>()!=null||p.def.defName.Contains("Venomvine")).Select(Plant).ToArray()},
     {"pawns",pawns},{"settings",new Dictionary<string,object>{{"contact",RM_EnvironmentalHazardsSettings.contactVenomEnabled},
      {"passability",RM_EnvironmentalHazardsSettings.bodySizeBarrierEnabled},{"lethal",RM_EnvironmentalHazardsSettings.contactVenomLethal},
      {"multiplier",RM_EnvironmentalHazardsSettings.contactVenomScratchMultiplier*RM_EnvironmentalHazardsSettings.hazardDamageMultiplier}}}});
   }
   catch(Exception e){return RM_StallFormsObservation.Json(new Dictionary<string,object>{{"error",e.ToString()}});}
  }
 }
}
