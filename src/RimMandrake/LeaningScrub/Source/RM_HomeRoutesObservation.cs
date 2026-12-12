// Native observation only. No clock, job, setting, RNG-state or decision write.
using System;
using System.Collections.Generic;
using System.Linq;
using System.Reflection;
using HarmonyLib;
using RimWorld;
using Verse;
using UnityEngine;
using Verse.AI;
using RimMandrake.EnvironmentalHazards;

namespace RimMandrake.LeaningScrub
{
 public sealed class RM_MapComponent_HomeRoutesObservation : MapComponent
 {
  public RM_EconomyCaptureKernel Core=new RM_EconomyCaptureKernel();
  public bool GeneratedStartValid;public IntVec3 GeneratedStart=IntVec3.Invalid;
  public RM_MapComponent_HomeRoutesObservation(Map map):base(map){}
  public Map ObservedMap=>map;
  public void Event(string kind,object value)
  {
   if(Core.Active&&Core.Failure==null)Core.Append(RM_StallFormsObservation.Json(new Dictionary<string,object>{{"sequence",Core.Events.Count+1},{"tick",Find.TickManager.TicksGame},{"kind",kind},{"data",value}}));
  }
  public string Begin(string request)
  {
   var p=(request??"").Split(';');var h=p[0].Split(',');
   if(p.Length!=2||h.Length!=3||!int.TryParse(h[1],out int events)||!int.TryParse(h[2],out int objects))return "FAIL capture,eventLimit,objectLimit;ThingID,...";
   if(RM_HomeRoutesObservation.Active?.Core.Active==true)return "FAIL capture already active";
   if(!Core.Begin(h[0],events,objects))return "FAIL invalid observation bounds";
   var all=map.listerThings.AllThings.ToDictionary(t=>t.ThingID);
   foreach(string id in p[1].Split(','))if(!string.IsNullOrEmpty(id)){if(!all.ContainsKey(id))Core.Failure="original actor absent: "+id;Core.Watch(id);}
   RM_HomeRoutesObservation.Active=this;RM_HomeRoutesObservation.StartDrawTap();return Read();
  }
  public string Read()
  {
   object frame=null;try{frame=RM_HomeRoutesObservation.Frame(map);}catch(Exception e){Core.Failure="native snapshot unread: "+e.Message;}
   string header=RM_StallFormsObservation.Json(new Dictionary<string,object>{{"schema",1},{"source","native_home_routes"},{"capture",Core.Id},{"active",Core.Active},
    {"complete",Core.Failure==null&&RM_HomeRoutesObservation.InstallErrors.Count==0},{"failure",Core.Failure},{"install_errors",RM_HomeRoutesObservation.InstallErrors},
    {"frame",frame}});
   return header.Substring(0,header.Length-1)+",\"events\":["+string.Join(",",Core.Events)+"]}";
  }
  public override void ExposeData()
  {
   Scribe_Values.Look(ref GeneratedStartValid,"rmHomeGeneratedStartValid");Scribe_Values.Look(ref GeneratedStart,"rmHomeGeneratedStart",IntVec3.Invalid);
   Scribe_Values.Look(ref Core.Active,"rmHomeObsActive");Scribe_Values.Look(ref Core.Id,"rmHomeObsId");Scribe_Values.Look(ref Core.Failure,"rmHomeObsFailure");
   Scribe_Values.Look(ref Core.EventLimit,"rmHomeObsEventLimit");Scribe_Values.Look(ref Core.ObjectLimit,"rmHomeObsObjectLimit");
   Scribe_Collections.Look(ref Core.Events,"rmHomeObsEvents",LookMode.Value);Scribe_Collections.Look(ref Core.Watched,"rmHomeObsWatched",LookMode.Value);
   if(Scribe.mode==LoadSaveMode.PostLoadInit){Core.Events=Core.Events??new List<string>();Core.Watched=Core.Watched??new List<string>();if(Core.Active){RM_HomeRoutesObservation.Active=this;RM_HomeRoutesObservation.StartDrawTap();}}
  }
  public override void MapRemoved(){if(RM_HomeRoutesObservation.Active==this){RM_HomeRoutesObservation.Active=null;RM_HomeRoutesObservation.StopDrawTap();}base.MapRemoved();}
 }

 [StaticConstructorOnStartup]
 public static class RM_HomeRoutesObservation
 {
  public static RM_MapComponent_HomeRoutesObservation Active;
  public static readonly List<string> InstallErrors=new List<string>();
  private const string HarmonyId="mandrake.rm.leaningscrub.home-observation";
  private static readonly Harmony Hooks=new Harmony(HarmonyId);
  private static bool drawTap;
  [ThreadStatic] private static int tickDepth,creepDepth;
  [ThreadStatic] private static WalkState walking;
  public sealed class WalkState
  {
   public Map Map;public bool Natural,WasGale;public object Before;public KernelState Kernel;public List<object> Cane=new List<object>();
  }
  public sealed class EntryState
  {
   public Pawn Pawn;public IntVec3 Before,Target;public string Job;public bool Forced;public List<object> Hazards=new List<object>();
  }
  public sealed class KernelState
  {
   public int[] X,Z;public float[] Growth;public string[] Ids;public bool[] Smothered;public int Cap;
   public float WindX,WindZ;public List<object> Chances=new List<object>(),Destinations=new List<object>(),Ranges=new List<object>();
   public RM_FormsKernel.WalkResult Result;public Action<RM_HomeChanceObservation> Previous;
  }
  public static string Begin(string request)=>Find.CurrentMap==null?"FAIL no current map":Find.CurrentMap.GetComponent<RM_MapComponent_HomeRoutesObservation>().Begin(request);
  public static string Read()=>Find.CurrentMap==null?"FAIL no current map":Find.CurrentMap.GetComponent<RM_MapComponent_HomeRoutesObservation>().Read();
  public static string Stop()
  {
   var map=Find.CurrentMap;if(map==null)return "FAIL no current map";
   if(Active?.Core.Active==true&&Active.ObservedMap!=map)return "FAIL active capture belongs to another map";
   var c=map.GetComponent<RM_MapComponent_HomeRoutesObservation>();c.Core.Stop();
   if(Active==c){Active=null;StopDrawTap();}
   return c.Read();
  }
  public static string Snapshot()=>Find.CurrentMap==null?"FAIL no current map":RM_StallFormsObservation.Json(Frame(Find.CurrentMap));
  public static string Cells(string request)
  {
   Map map=Find.CurrentMap;if(map==null)return "FAIL no current map";var rows=new List<object>();
   foreach(string token in (request??"").Split(';'))
   {
    var parts=token.Split(',');if(parts.Length!=2||!int.TryParse(parts[0],out int x)||!int.TryParse(parts[1],out int z))return "FAIL use x,z;x,z";
    var c=new IntVec3(x,0,z);if(!c.InBounds(map))return "FAIL requested cell outside map";
    var plant=c.GetPlant(map);var building=c.GetFirstBuilding(map);var terrain=c.GetTerrain(map);
    rows.Add(new Dictionary<string,object>{{"at",Cell(c)},{"roof",c.Roofed(map)},{"zone",c.GetZone(map)!=null},{"building",building?.ThingID},
     {"terrain",terrain?.defName},{"floor",terrain?.BuildableByPlayer??false},{"under",map.terrainGrid.UnderTerrainAt(c)?.defName},
     {"plant",plant?.ThingID},{"plant_def",plant?.def.defName},{"sown",plant?.sown??false}});
   }
   return RM_StallFormsObservation.Json(rows);
  }
  private static Map Of(MapComponent c)=>(Map)AccessTools.Field(typeof(MapComponent),"map").GetValue(c);
  private static bool Watches(Map map)=>Active!=null&&Active.ObservedMap==map&&Active.Core.Active&&Active.Core.Failure==null;
  public static object Cell(IntVec3 c)=>new[]{c.x,c.z};
  public static Dictionary<string,object> PlantFact(Plant p)
  {
   var c=p.Position;var claim=p.TryGetComp<RM_CompSmotherable>();
   return new Dictionary<string,object>{{"id",p.ThingID},{"def",p.def.defName},{"at",Cell(c)},{"growth",p.Growth},{"sown",p.sown},
    {"smothered",claim?.Smothered??false},{"roof",c.Roofed(p.Map)},{"zone",c.GetZone(p.Map)!=null},{"building",c.GetFirstBuilding(p.Map)!=null},
    {"terrain",c.GetTerrain(p.Map)?.defName},{"floor",c.GetTerrain(p.Map)?.BuildableByPlayer??false},{"under",p.Map.terrainGrid.UnderTerrainAt(c)?.defName}};
  }
  public static object Frame(Map map)
  {
   var ext=RM_VenomvineIslandsUtil.For(map);var counted=RM_VenomvineIslandsUtil.Counted(ext);var plants=new List<object>();
   foreach(Plant p in map.listerThings.ThingsInGroup(ThingRequestGroup.Plant).OfType<Plant>())if(counted.Contains(p.def))plants.Add(PlantFact(p));
   var original=new List<object>();var selected=map.GetComponent<RM_MapComponent_HomeRoutesObservation>().Core.Watched;
   var things=new List<Thing>();ThingOwnerUtility.GetAllThingsRecursively(map,ThingRequest.ForGroup(ThingRequestGroup.Everything),things);
   foreach(Thing t in things.Where(t=>selected.Contains(t.ThingID)))
   {
    var r=new Dictionary<string,object>{{"id",t.ThingID},{"def",t.def.defName},{"at",Cell(t.PositionHeld)},{"count",t.stackCount},{"spawned",t.Spawned}};
    if(t is Pawn p){r["pawn"]=true;r["dead"]=p.Dead;r["downed"]=p.Downed;r["food"]=p.needs?.food?.CurLevelPercentage;r["rest"]=p.needs?.rest?.CurLevelPercentage;
     r["job"]=p.CurJob?.def?.defName;r["job_id"]=p.CurJob?.loadID;r["forced"]=p.CurJob?.playerForced??false;r["carried"]=p.carryTracker?.CarriedThing?.ThingID;
     r["health"]=p.health.hediffSet.hediffs.Select(h=>(object)new Dictionary<string,object>{{"id",h.GetUniqueLoadID()},{"def",h.def.defName},{"severity",h.Severity},{"part",h.Part?.Index}}).ToArray();}
    original.Add(r);
   }
   var state=map.GetComponent<RM_MapComponent_HomeRoutesObservation>();var lean=RM_MapComponent_Lean.For(map);
   var creep=map.GetComponent<RM_MapComponent_VenomvineCreep>();
   return new Dictionary<string,object>{{"schema",1},{"source","native_home_routes"},{"map",map.uniqueID},{"tile",map.Tile.tileId},{"tick",Find.TickManager.TicksGame},
    {"size",new[]{map.Size.x,map.Size.z}},{"biome",map.Biome?.defName},{"start_valid",state.GeneratedStartValid},{"start",Cell(state.GeneratedStart)},
    {"wind",lean==null?null:new[]{lean.Downwind.x,lean.Downwind.y}},{"weather",map.weatherManager.curWeather?.defName},{"plants",plants},{"originals",original},
    {"items",map.listerThings.AllThings.Where(t=>t.def.defName=="RM_DeadVenomvine").Select(t=>(object)new Dictionary<string,object>{{"id",t.ThingID},{"def",t.def.defName},{"at",Cell(t.Position)},{"count",t.stackCount}}).ToArray()},{"open",RM_VenomvineIslandsUtil.CountOpen(map)},{"creep_open",creep.OpenCells},{"creep_vines",creep.VineCells},
    {"settings",new Dictionary<string,object>{{"mod",RM_LeaningScrubSettings.modEnabled},{"creep",RM_LeaningScrubSettings.venomvineCreepEnabled},
     {"days",RM_LeaningScrubSettings.venomvineCreepDays},{"creep_cap",RM_LeaningScrubSettings.venomvineCreepCap},{"walking",RM_LeaningScrubSettings.walkingEnabled},
     {"walking_cap",RM_LeaningScrubSettings.walkingMaxCellsPerMap},{"islands",RM_LeaningScrubSettings.venomvineIslandsEnabled},{"island_share",RM_LeaningScrubSettings.venomvineIslandShare},
     {"clearance",RM_LeaningScrubSettings.venomvineStartClearance}}}};
  }
  static RM_HomeRoutesObservation()
  {
   var h=Hooks;
   try
   {
    if(AccessTools.PropertyGetter(typeof(Rand),"Value")==null)throw new MissingMethodException("native Rand.Value getter absent");
    h.Patch(AccessTools.Method(typeof(Pawn_PathFollower),"TryEnterNextPathCell"),prefix:new HarmonyMethod(typeof(RM_HomeRoutesObservation),nameof(EntryBefore)),postfix:new HarmonyMethod(typeof(RM_HomeRoutesObservation),nameof(EntryAfter)));
    h.Patch(AccessTools.Method(typeof(RM_FormsKernel),nameof(RM_FormsKernel.Walk)),prefix:new HarmonyMethod(typeof(RM_HomeRoutesObservation),nameof(KernelBefore)),
     postfix:new HarmonyMethod(typeof(RM_HomeRoutesObservation),nameof(KernelAfter)),transpiler:new HarmonyMethod(typeof(RM_HomeWalkTap),nameof(RM_HomeWalkTap.Rewrite)),finalizer:new HarmonyMethod(typeof(RM_HomeRoutesObservation),nameof(KernelFinally)));
    h.Patch(AccessTools.Method(typeof(RM_MapComponent_VenomvineForms),"MapComponentTick"),prefix:new HarmonyMethod(typeof(RM_HomeRoutesObservation),nameof(TickEnter)),postfix:new HarmonyMethod(typeof(RM_HomeRoutesObservation),nameof(TickAfter)),finalizer:new HarmonyMethod(typeof(RM_HomeRoutesObservation),nameof(TickLeave)));
    h.Patch(AccessTools.Method(typeof(RM_MapComponent_VenomvineForms),"Walk"),prefix:new HarmonyMethod(typeof(RM_HomeRoutesObservation),nameof(WalkBefore)),postfix:new HarmonyMethod(typeof(RM_HomeRoutesObservation),nameof(WalkAfter)),finalizer:new HarmonyMethod(typeof(RM_HomeRoutesObservation),nameof(WalkFinally)));
    h.Patch(AccessTools.Method(typeof(RM_MapComponent_VenomvineCreep),"MapComponentTick"),prefix:new HarmonyMethod(typeof(RM_HomeRoutesObservation),nameof(CreepEnter)),finalizer:new HarmonyMethod(typeof(RM_HomeRoutesObservation),nameof(CreepLeave)));
    h.Patch(AccessTools.Method(typeof(RM_MapComponent_VenomvineCreep),"TickSweep"),prefix:new HarmonyMethod(typeof(RM_HomeRoutesObservation),nameof(CreepBefore)),postfix:new HarmonyMethod(typeof(RM_HomeRoutesObservation),nameof(CreepAfter)));
    var place=typeof(GenPlace).GetMethods().Single(m=>m.Name=="TryPlaceThing"&&m.GetParameters().Length==8);
    h.Patch(place,prefix:new HarmonyMethod(typeof(RM_HomeRoutesObservation),nameof(CaneBefore)),postfix:new HarmonyMethod(typeof(RM_HomeRoutesObservation),nameof(CaneAfter)));
    h.Patch(AccessTools.Method(typeof(RM_VenomvineIslandsUtil),"Place"),postfix:new HarmonyMethod(typeof(RM_HomeRoutesObservation),nameof(Placed)));
    h.Patch(AccessTools.Method(typeof(RM_GenStep_VenomvineIslands),"Generate"),prefix:new HarmonyMethod(typeof(RM_HomeRoutesObservation),nameof(GenerationStart)));
   }
   catch(Exception e){InstallErrors.Add(e.GetType().Name+": "+e.Message);}
  }
  public static void EntryBefore(Pawn_PathFollower __instance,out EntryState __state)
  {
   __state=null;Pawn pawn=(Pawn)AccessTools.Field(typeof(Pawn_PathFollower),"pawn").GetValue(__instance);
   if(pawn?.Map==null||!Watches(pawn.Map)||!Active.Core.Watched.Contains(pawn.ThingID))return;
   var target=__instance.nextCell;if(!target.InBounds(pawn.Map))return;
   __state=new EntryState{Pawn=pawn,Before=pawn.Position,Target=target,Job=pawn.CurJob?.def?.defName,Forced=pawn.CurJob?.playerForced??false};
   foreach(Thing thing in target.GetThingList(pawn.Map))
   {
    float growth=thing is Plant plant?plant.Growth:1f;
    var contact=thing.TryGetComp<CompContactVenom>();
    if(contact!=null)__state.Hazards.Add(new Dictionary<string,object>{{"id",thing.ThingID},{"growth",growth},{"min_growth",contact.Props.minGrowth},
     {"damage",contact.Props.damageAmount*RM_EnvironmentalHazardsSettings.contactVenomScratchMultiplier*RM_EnvironmentalHazardsSettings.hazardDamageMultiplier},
     {"spared",false},{"enabled",RM_EnvironmentalHazardsSettings.contactVenomEnabled&&RM_LeaningScrubSettings.modEnabled}});
    var thorns=thing.TryGetComp<RM_CompMarkedThorns>();
    if(thorns!=null)__state.Hazards.Add(new Dictionary<string,object>{{"id",thing.ThingID},{"growth",growth},{"min_growth",thorns.Props.minGrowth},
     {"damage",thorns.Props.damageAmount*RM_EnvironmentalHazardsSettings.contactVenomScratchMultiplier*RM_EnvironmentalHazardsSettings.hazardDamageMultiplier},
     {"spared",thorns.Props.sparingHediff!=null&&pawn.health.hediffSet.HasHediff(thorns.Props.sparingHediff)},
     {"enabled",RM_LeaningScrubSettings.modEnabled&&RM_EnvironmentalHazardsSettings.contactVenomEnabled}});
   }
  }
  public static void EntryAfter(EntryState __state)
  {
   if(__state==null||Active==null)return;
   Active.Event("pawn_entry",new Dictionary<string,object>{{"pawn",__state.Pawn.ThingID},{"before",Cell(__state.Before)},{"after",Cell(__state.Pawn.Position)},
    {"target",Cell(__state.Target)},{"job",__state.Job},{"forced",__state.Forced},{"hazards",__state.Hazards}});
  }
  public static void StartDrawTap()
  {
   if(drawTap)return;
   try{Hooks.Patch(AccessTools.Method(typeof(Rand),"Chance",new[]{typeof(float)}),transpiler:new HarmonyMethod(typeof(RM_HomeWalkTap),nameof(RM_HomeWalkTap.RewriteNativeChance)));drawTap=true;}
   catch(Exception e){InstallErrors.Add("native draw tap: "+e.Message);}
  }
  public static void StopDrawTap()
  {
   if(!drawTap)return;
   try{Hooks.Unpatch(AccessTools.Method(typeof(Rand),"Chance",new[]{typeof(float)}),HarmonyPatchType.Transpiler,HarmonyId);drawTap=false;}
   catch(Exception e){InstallErrors.Add("native draw tap restoration: "+e.Message);}
  }
  public static void RandomValue(float __result)=>RM_HomeWalkTap.NativeDraw(__result);
  public static void TickEnter(RM_MapComponent_VenomvineForms __instance,out bool? __state)
  {
   tickDepth++;__state=null;if(Active!=null&&Watches(Of(__instance)))__state=(bool)AccessTools.Field(typeof(RM_MapComponent_VenomvineForms),"wasGale").GetValue(__instance);
  }
  public static void TickAfter(RM_MapComponent_VenomvineForms __instance,bool? __state)
  {
   if(!__state.HasValue||Active==null)return;
   bool after=(bool)AccessTools.Field(typeof(RM_MapComponent_VenomvineForms),"wasGale").GetValue(__instance);
   if(after!=__state.Value)Active.Event("gale_latch",new Dictionary<string,object>{{"before",__state.Value},{"after",after},{"weather",Of(__instance).weatherManager.curWeather?.defName}});
  }
  public static Exception TickLeave(Exception __exception){tickDepth--;return __exception;}
  public static void CreepEnter()=>creepDepth++;
  public static Exception CreepLeave(Exception __exception){creepDepth--;return __exception;}
  public static void GenerationStart(Map map)
  {
   var c=map.GetComponent<RM_MapComponent_HomeRoutesObservation>();c.GeneratedStartValid=MapGenerator.PlayerStartSpotValid;
   c.GeneratedStart=c.GeneratedStartValid?MapGenerator.PlayerStartSpot:IntVec3.Invalid;
  }
  public static void WalkBefore(RM_MapComponent_VenomvineForms __instance,out WalkState __state)
  {
   Map map=Of(__instance);__state=null;if(!Watches(map))return;
   __state=new WalkState{Map=map,Natural=tickDepth>0,WasGale=(bool)AccessTools.Field(typeof(RM_MapComponent_VenomvineForms),"wasGale").GetValue(__instance),Before=Frame(map)};walking=__state;
  }
  public static void KernelBefore(int n,int[] xs,int[] zs,float[] growth,bool[] smothered,float dirX,float dirZ,int cap,
   ref Func<int,int,int,bool> destOk,ref Func<int,int,int> rangeIncl,RM_FormsKernel.WalkResult res,out KernelState __state)
  {
   __state=null;if(walking==null||!Watches(walking.Map))return;
   var s=new KernelState{X=(int[])xs.Clone(),Z=(int[])zs.Clone(),Growth=(float[])growth.Clone(),Smothered=(bool[])smothered.Clone(),
    Cap=cap,WindX=dirX,WindZ=dirZ,Ids=new string[n],Result=res,Previous=RM_HomeWalkTap.Sink};
   for(int i=0;i<n;i++)s.Ids[i]=new IntVec3(xs[i],0,zs[i]).GetPlant(walking.Map)?.ThingID;
   var originalDest=destOk;destOk=(from,x,z)=>{bool ok=originalDest(from,x,z);s.Destinations.Add(new Dictionary<string,object>{{"from",from},{"at",new[]{x,z}},{"allowed",ok}});return ok;};
   var originalRange=rangeIncl;rangeIncl=(lo,hi)=>{int value=originalRange(lo,hi);s.Ranges.Add(new Dictionary<string,object>{{"lo",lo},{"hi",hi},{"value",value}});return value;};
   RM_HomeWalkTap.Failure=null;RM_HomeWalkTap.Sink=o=>s.Chances.Add(new Dictionary<string,object>{{"index",o.Index},{"stand",o.Stand},{"probability",o.Probability},{"result",o.Result},{"draws",o.Draws}});
   __state=s;walking.Kernel=s;
  }
  public static void KernelAfter(KernelState __state)
  {
   if(__state!=null&&RM_HomeWalkTap.Failure!=null&&Active!=null)Active.Core.Failure=RM_HomeWalkTap.Failure;
  }
  public static Exception KernelFinally(KernelState __state,Exception __exception)
  {
   if(__state!=null)RM_HomeWalkTap.Sink=__state.Previous;
   if(__exception!=null&&Active!=null)Active.Core.Failure="native Walking threw: "+__exception.Message;return __exception;
  }
  public static void WalkAfter(WalkState __state)
  {
   if(__state==null||!Watches(__state.Map))return;var s=__state.Kernel;
   if(s==null){Active.Event("walking_no_kernel",new Dictionary<string,object>{{"natural",__state.Natural},{"was_gale",__state.WasGale},{"before",__state.Before},{"after",Frame(__state.Map)}});return;}
   Active.Event("walking",new Dictionary<string,object>{{"natural",__state.Natural},{"was_gale",__state.WasGale},{"cane",__state.Cane},{"before",__state.Before},{"after",Frame(__state.Map)},
    {"ids",s.Ids},{"x",s.X},{"z",s.Z},{"growth",s.Growth},{"smothered",s.Smothered},{"cap",s.Cap},{"wind",new[]{s.WindX,s.WindZ}},
    {"chances",s.Chances},{"destinations",s.Destinations},{"ranges",s.Ranges},{"spawn_from",s.Result.SpawnFrom},{"spawn_x",s.Result.SpawnX},
    {"spawn_z",s.Result.SpawnZ},{"spawn_k",s.Result.SpawnK},{"kills",s.Result.Kills}});
  }
  public static Exception WalkFinally(Exception __exception){walking=null;return __exception;}
  public static void CreepBefore(RM_MapComponent_VenomvineCreep __instance,out object __state)
  {
   var map=Of(__instance);__state=Watches(map)?Frame(map):null;
  }
  public static void CreepAfter(RM_MapComponent_VenomvineCreep __instance,int __result,object __state)
  {
   var map=Of(__instance);if(__state!=null&&Watches(map))Active.Event("creep_sweep",new Dictionary<string,object>{{"natural",creepDepth>0},{"before",__state},{"after",Frame(map)},{"laid",__result}});
  }
  public static void CaneBefore(Thing thing,IntVec3 center,Map map,out Dictionary<string,object> __state)
  {
   __state=null;if(walking?.Kernel==null||walking.Map!=map||!Watches(map)||thing.def.defName!="RM_DeadVenomvine")return;
   var k=walking.Kernel;var sources=k.Result.Kills.Where(i=>k.X[i]==center.x&&k.Z[i]==center.z).ToArray();
   if(sources.Length!=1){Active.Core.Failure="native tail material source is ambiguous";return;}
   __state=new Dictionary<string,object>{{"source",k.Ids[sources[0]]},{"item",thing.ThingID},{"at",Cell(center)},{"count",thing.stackCount}};
  }
  public static void CaneAfter(bool __result,Dictionary<string,object> __state)
  {
   if(__state!=null&&walking!=null){__state["placed"]=__result;walking.Cane.Add(__state);}
  }
  public static void Placed(Map map,IntVec3 c,Plant __result)
  {
   if(__result!=null&&Watches(map))Active.Event("plant_placed",new Dictionary<string,object>{{"natural_creep",creepDepth>0},{"plant",PlantFact(__result)}});
  }
 }
}
