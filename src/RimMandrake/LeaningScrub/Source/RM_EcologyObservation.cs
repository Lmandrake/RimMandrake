// Read-only addition to the shared native observer. No gameplay or RNG writes.
using System;
using System.Collections.Generic;
using System.Linq;
using HarmonyLib;
using RimWorld;
using Verse;
using Verse.AI;
using RimMandrake.CreatureBehaviors;

namespace RimMandrake.LeaningScrub
{
 [StaticConstructorOnStartup]
 public static class RM_EcologyObservation
 {
  public static readonly List<string> InstallErrors=new List<string>();
  [ThreadStatic] static int trafficDepth,denDepth,bloomDepth,swimDepth;
  [ThreadStatic] static DamageState damage;
  public sealed class DamageState
  {
   public Pawn Pawn;public DamageState Previous;public float Injury,Venom;public List<float> Armor=new List<float>();
  }
  static RM_MapComponent_StallFormsObservation Capture=>RM_StallFormsObservation.Active;
  static bool Watching(Thing t)=>Capture?.Watches(t)==true;
  static object Cell(IntVec3 c)=>c.IsValid?(object)new[]{c.x,c.z}:null;
  static float Injury(Pawn p)=>p.health.hediffSet.hediffs.OfType<Hediff_Injury>().Sum(h=>h.Severity);
  static float Venom(Pawn p)=>p.health.hediffSet.hediffs.Where(h=>h.def.defName=="RM_VenomvineVenom").Sum(h=>h.Severity);
  static object Parts(Pawn p)=>p.RaceProps.body.AllParts.Select((part,index)=>(object)new Dictionary<string,object>{{"index",index},{"def",part.def.defName},{"missing",p.health.hediffSet.PartIsMissing(part)}}).ToArray();
  static Dictionary<string,object> Detail(Thing t,Map map)
  {
   var r=new Dictionary<string,object>{{"id",t.ThingID},{"def",t.def.defName},{"cell",Cell(t.PositionHeld)},{"spawned",t.Spawned},{"count",t.stackCount}};
   if(t is Pawn p)
   {
    var bloom=map.GetComponent<RM_MapComponent_RunwayBloom>();var sway=(Dictionary<Pawn,int>)AccessTools.Field(typeof(RM_MapComponent_RunwayBloom),"swaying").GetValue(bloom);
    var jitter=AccessTools.Field(typeof(Pawn_DrawTracker),"jitterer").GetValue(p.Drawer) as JitterHandler;
    var ext=p.def.GetModExtension<RM_RunwayBloomExtension>();
    r["bloom"]=ext==null?null:new Dictionary<string,object>{{"response",ext.response.ToString()},{"shed_chance",ext.shedChance},{"delay",ext.delayTicks},
     {"sway_until",sway.TryGetValue(p,out int until)?until:-1},{"jitter",jitter==null?null:new[]{jitter.CurrentOffset.x,jitter.CurrentOffset.z}}};
    r["carried"]=p.carryTracker?.CarriedThing?.ThingID;r["hostile_targets"]=map.mapPawns.AllPawnsSpawned.Where(q=>q!=p&&p.HostileTo(q)).Select(q=>q.ThingID).ToArray();r["parts"]=Parts(p);r["terrain"]=p.Position.GetTerrain(map)?.defName;r["ripple_hidden"]=p.health.hediffSet.HasHediff(RM_LeaningScrubDefOf.RM_RippleHidden);
    var native=p.TryGetComp<RM_CompNativeEcology>();var tether=p.TryGetComp<RM_CompHomeTether>();
    r["home"]=tether==null?null:Cell(tether.Home);r["home_radius"]=tether?.Props.tetherRadius;r["job_target_cell"]=p.CurJob==null?null:Cell(p.CurJob.targetA.Cell);
    if(native!=null)
    {
     r["ecology"]=new Dictionary<string,object>{{"anchor",native.Anchor?.ThingID},{"hold",Cell(native.Hold)},
      {"hold_job",(AccessTools.Field(typeof(RM_CompNativeEcology),"holdJob").GetValue(native) as Job)?.loadID},
      {"edge",native.Props.edgeAmbush},{"wall",native.Props.wallAmbush},{"den",native.Props.denUser},{"finite",native.Props.finiteArms},
      {"shed_part",native.Props.shedPart?.defName},{"shed_def",native.Props.shedThing?.defName}};
     if(native.Props.denPlant!=null)r["den_candidates"]=map.listerThings.ThingsOfDef(native.Props.denPlant).Select(t=>(object)new Dictionary<string,object>{{"id",t.ThingID},{"cell",Cell(t.Position)},{"reachable",p.CanReach(t,PathEndMode.Touch,Danger.Some)}}).ToArray();
    }
    var swim=p.TryGetComp<RM_CompSandSwim>();
    if(swim!=null)r["swim"]=new Dictionary<string,object>{{"submerged",swim.Submerged},{"terrains",swim.Ext?.swimTerrains?.Select(d=>d.defName).ToArray()},
     {"surfaced_ticks",swim.Ext.surfacedTicks},{"surface_until",AccessTools.Field(typeof(RM_CompSandSwim),"surfacedUntilTick").GetValue(swim)}};
    var den=p.TryGetComp<RM_CompVineDen>();
    if(den!=null)
    {
     var candidates=new List<object>();
     foreach(ThingDef def in den.Props.denPlants)if(def!=null)foreach(Thing candidate in map.listerThings.ThingsOfDef(def))
      candidates.Add(new Dictionary<string,object>{{"id",candidate.ThingID},{"cell",Cell(candidate.Position)},{"distance_squared",(candidate.Position-p.Position).LengthHorizontalSquared},
       {"reachable",p.CanReach(candidate.Position,PathEndMode.OnCell,Danger.Deadly)}});
     r["vine_den"]=new Dictionary<string,object>{{"cell",Cell(den.Den)},{"search_radius",den.Props.searchRadius},{"stand_radius",den.Props.standRadius},
      {"candidates",candidates},{"inspect",den.CompInspectStringExtra()}};
    }
    var larder=p.TryGetComp<RM_CompCarrionLarder>();if(larder!=null)r["larder"]=new Dictionary<string,object>{{"cell",Cell(larder.Larder)},
     {"ball",(AccessTools.Field(typeof(RM_CompCarrionLarder),"ball").GetValue(larder) as Corpse)?.ThingID},{"bite_interval",larder.Props.biteIntervalTicks}};
    if(p.MentalState!=null)
    {
     r["mental_state"]=p.MentalState.def?.defName;
     r["mental_target"]=(AccessTools.Field(typeof(MentalState),"causedByPawn").GetValue(p.MentalState) as Pawn)?.ThingID;
    }
    r["inspect"]=p.GetInspectString();
   }
   if(t is Plant plant)
   {
    r["growth"]=plant.Growth;r["canopy"]=plant.def.HasModExtension<RM_RippleCoverExtension>();
    var ecology=plant.TryGetComp<RM_CompEcologyPlant>();if(ecology!=null)r["plant_ecology"]=new Dictionary<string,object>{{"wet",ecology.Wet},{"resource",ecology.Resource},
     {"condenses",ecology.Props.condenses},{"lichen",ecology.Props.lichen},{"interval",ecology.Props.interval},{"fog_weather",ecology.Props.fogWeather.Select(d=>d.defName).ToArray()}};
   }
   if(t is Corpse corpse)
   {
    Pawn inner=corpse.InnerPawn;r["inner"]=inner.ThingID;r["inner_parts"]=Parts(inner);r["inner_faction"]=inner.Faction?.def?.defName;
    r["bites"]=inner.health.hediffSet.hediffs.OfType<Hediff_MissingPart>().Count(h=>h.lastInjury==DamageDefOf.Bite.hediff);
    r["gear"]=(inner.apparel?.WornApparel.Cast<Thing>()??Enumerable.Empty<Thing>()).Concat(inner.equipment?.AllEquipmentListForReading.Cast<Thing>()??Enumerable.Empty<Thing>())
      .Select(g=>(object)new Dictionary<string,object>{{"id",g.ThingID},{"def",g.def.defName},{"count",g.stackCount}}).ToArray();
   }
   return r;
  }
  public static string Snapshot()
  {
   Map map=Find.CurrentMap;if(map==null)return "FAIL no map";
   var c=map.GetComponent<RM_MapComponent_StallFormsObservation>();var all=c.Things();var rows=new List<object>();
   foreach(string id in c.Core.Watched)rows.Add(all.TryGetValue(id,out Thing t)?Detail(t,map):(object)new Dictionary<string,object>{{"id",id},{"absent",true}});
   ThingDef arm=DefDatabase<ThingDef>.GetNamedSilentFail("RM_VisslerArm");var eaters=new List<object>();
   foreach(PawnKindDef kind in map.Biome.AllWildAnimals)
    if(kind?.race?.race?.Animal==true&&arm!=null&&kind.RaceProps.CanEverEat(arm)&&kind.race.GetStatValueAbstract(StatDefOf.MaxFlightTime)<=0)
     eaters.Add(new Dictionary<string,object>{{"kind",kind.defName},{"race",kind.race.defName}});
   return RM_StallFormsObservation.Json(new Dictionary<string,object>{{"schema",1},{"source","native_ecology"},{"map",map.uniqueID},{"tick",Find.TickManager.TicksGame},
    {"size",new[]{map.Size.x,map.Size.z}},{"biome",map.Biome.defName},{"base",c.Frame()},{"objects",rows},{"install_errors",InstallErrors},
    {"flight_capable",map.mapPawns.AllPawnsSpawned.Where(p=>p.Flying||p.flight?.CanEverFly==true).Select(p=>p.ThingID).ToArray()},
    {"ecology_settings",typeof(RM_LeaningScrubSettings).GetFields(System.Reflection.BindingFlags.Public|System.Reflection.BindingFlags.Static).Where(f=>f.FieldType.IsPrimitive||f.FieldType==typeof(string)).ToDictionary(f=>f.Name,f=>f.GetValue(null))},
    {"tangle_adapters",DefDatabase<ThingDef>.AllDefsListForReading.Where(d=>d.comps?.OfType<RM_CompProperties_NativeEcology>().Any(c=>c.denUser&&c.denPlant?.defName=="RM_Tanglefuzz")==true).Select(d=>d.defName).OrderBy(n=>n).ToArray()},
    {"arm_eaters",eaters},{"items",all.Values.Where(t=>t.def==arm).Select(t=>(object)new Dictionary<string,object>{{"id",t.ThingID},{"count",t.stackCount},{"cell",Cell(t.PositionHeld)}}).ToArray()},
    {"ground_items",all.Values.Where(t=>t.Spawned&&!(t is Pawn)).Select(t=>(object)new Dictionary<string,object>{{"id",t.ThingID},{"count",t.stackCount},{"def",t.def.defName},{"cell",Cell(t.Position)}}).ToArray()},
    {"holes",map.listerThings.AllThings.Where(t=>t.def.defName=="RM_Filth_SurrikExitHole").Select(t=>(object)new Dictionary<string,object>{{"id",t.ThingID},{"cell",Cell(t.Position)}}).ToArray()}});
  }
  public static string Cells(string request)
  {
   Map map=Find.CurrentMap;if(map==null)return "FAIL no map";var rows=new List<object>();
   foreach(string token in (request??"").Split(';'))
   {
    var fields=token.Split(',');if(fields.Length!=2||!int.TryParse(fields[0],out int x)||!int.TryParse(fields[1],out int z))return "FAIL x,z;x,z required";
    var cell=new IntVec3(x,0,z);if(!cell.InBounds(map))return "FAIL outside map";var plant=cell.GetPlant(map);var ecology=plant?.TryGetComp<RM_CompEcologyPlant>();
    rows.Add(new Dictionary<string,object>{{"cell",Cell(cell)},{"terrain",cell.GetTerrain(map)?.defName},{"roof",cell.Roofed(map)},{"standable",cell.Standable(map)},
     {"plant",plant?.ThingID},{"canopy",plant?.def.HasModExtension<RM_RippleCoverExtension>()==true},{"growth",plant?.Growth},{"wet",ecology?.Wet??false},{"resource",ecology?.Resource}});
   }
   return RM_StallFormsObservation.Json(rows);
  }
  static void Patch(Harmony h,Type type,string method,string before=null,string after=null,string final=null)
  {
   try{var target=AccessTools.Method(type,method);if(target==null)throw new MissingMethodException(type.FullName,method);
    h.Patch(target,before==null?null:new HarmonyMethod(typeof(RM_EcologyObservation),before),after==null?null:new HarmonyMethod(typeof(RM_EcologyObservation),after),
     finalizer:final==null?null:new HarmonyMethod(typeof(RM_EcologyObservation),final));
    h.Patch(target,postfix:new HarmonyMethod(typeof(RM_StallFormsObservation),nameof(RM_StallFormsObservation.Coverage)),finalizer:new HarmonyMethod(typeof(RM_StallFormsObservation),nameof(RM_StallFormsObservation.ObservedFault)));}
   catch(Exception e){InstallErrors.Add(type.Name+"."+method+": "+e.Message);}
  }
  static RM_EcologyObservation()
  {
   var h=new Harmony("mandrake.rm.leaningscrub.ecology-observation");
   Patch(h,typeof(RM_MapComponent_RunwayBloom),"MapComponentTick","BloomEnter",null,"BloomLeave");
   Patch(h,typeof(RM_MapComponent_RunwayBloom),"Bloom","BloomBefore");
   Patch(h,typeof(RM_MapComponent_RunwayBloom),"Answer","AnswerBefore","AnswerAfter");
   Patch(h,typeof(RM_CompSandSwim),"CompTick","SwimEnter",null,"SwimLeave");
   Patch(h,typeof(RM_CompSandSwim),"Surface","SwimBefore","SwimAfter");
   Patch(h,typeof(RM_CompSandSwim),"Submerge","SwimBefore","SwimAfter");
   Patch(h,typeof(RM_MapComponent_AmbushTraffic),"Moved","TrafficEnter",null,"TrafficLeave");
   Patch(h,typeof(RM_CompHomeTether),"CompTickInterval","HomeBefore","HomeAfter");
   Patch(h,typeof(RM_CompNativeEcology),"NotifyTraffic","TrafficBefore","TrafficAfter");
   Patch(h,typeof(RM_CompEcologyPlant),"Graze","GrazeBefore","GrazeAfter");
   Patch(h,typeof(RM_CompEcologyPlant),"CompTickLong","PlantBefore","PlantAfter");
   Patch(h,typeof(RM_CompVineDen),"PostPostApplyDamage","DenEnter",null,"DenLeave");
   Patch(h,typeof(RM_CompVineDen),"StartStand",null,"StandAfter");
   Patch(h,typeof(Thing),"TakeDamage","DamageBefore","DamageAfter","DamageFinally");
   Patch(h,typeof(ArmorUtility),"ApplyArmor","ArmorBefore");
  }
  public static void BloomEnter()=>bloomDepth++;
  public static Exception BloomLeave(Exception __exception){bloomDepth--;return __exception;}
  public static void BloomBefore(RM_MapComponent_RunwayBloom __instance,IntVec3 center,int now)
  {
   var map=(Map)AccessTools.Field(typeof(MapComponent),"map").GetValue(__instance);
   if(Capture?.ObservedMap==map&&Capture.Core.Active)Capture.Event("ecology_bloom","center",Cell(center),"native",bloomDepth>0,"due_tick",now);
  }
  static object Holes(Map map)=>map.listerThings.AllThings.Where(t=>t.def.defName=="RM_Filth_SurrikExitHole").Select(t=>(object)new Dictionary<string,object>{{"id",t.ThingID},{"cell",Cell(t.Position)}}).ToArray();
  public static void AnswerBefore(Pawn a,IntVec3 from,out object __state)=>__state=Watching(a)?(object)new Dictionary<string,object>{{"before",Detail(a,a.Map)},{"holes_before",Holes(a.Map)}}:null;
  public static void AnswerAfter(Pawn a,IntVec3 from,object __state)
  {
   if(__state!=null&&Watching(a))Capture.Event("ecology_bloom_answer","actor",a.ThingID,"from_cell",Cell(from),"native",bloomDepth>0,
    "prior",__state,"after",Detail(a,a.Map),"holes_after",Holes(a.Map));
  }
  public static void SwimEnter()=>swimDepth++;
  public static Exception SwimLeave(Exception __exception){swimDepth--;return __exception;}
  public static void SwimBefore(RM_CompSandSwim __instance,out bool? __state)=>__state=Watching(__instance.parent)?(bool?)__instance.Submerged:null;
  public static void SwimAfter(RM_CompSandSwim __instance,bool? __state)
  {
   if(!__state.HasValue||!Watching(__instance.parent)||__state.Value==__instance.Submerged)return;var p=(Pawn)__instance.parent;
   Capture.Event("ecology_swim","actor",p.ThingID,"before",__state.Value,"after",__instance.Submerged,"cell",Cell(p.Position),
    "origin",bloomDepth>0?"bloom":swimDepth>0?"swim_tick":damage!=null?"damage":"other","job",p.CurJobDef?.defName,"forced",p.CurJob?.playerForced??false);
  }
  public static void HomeBefore(RM_CompHomeTether __instance,out int? __state)=>__state=Watching(__instance.parent)?(__instance.parent as Pawn)?.CurJob?.loadID:null;
  public static void HomeAfter(RM_CompHomeTether __instance,int? __state)
  {
   if(!Watching(__instance.parent))return;var p=(Pawn)__instance.parent;
   if(p.CurJob?.loadID!=__state)Capture.Event("ecology_home_job","actor",p.ThingID,"home",Cell(__instance.Home),"target",p.CurJob==null?null:Cell(p.CurJob.targetA.Cell),"job",p.CurJobDef?.defName,"forced",p.CurJob?.playerForced??false);
  }
  public static void TrafficEnter()=>trafficDepth++;
  public static Exception TrafficLeave(Exception __exception){trafficDepth--;return __exception;}
  public static void TrafficBefore(RM_CompNativeEcology __instance,Pawn prey,IntVec3 was,out Dictionary<string,object> __state)
  {
   __state=null;if(!Watching(__instance.parent)||!Watching(prey))return;var p=(Pawn)__instance.parent;
   __state=new Dictionary<string,object>{{"actor",p.ThingID},{"prey",prey.ThingID},{"native",trafficDepth>0},{"caller","RM_MapComponent_AmbushTraffic.Moved"},{"giver","RM_CompNativeEcology.NotifyTraffic"},{"actor_cell",Cell(p.Position)},{"from_cell",Cell(was)},{"to",Cell(prey.Position)},
    {"hold",Cell(__instance.Hold)},{"before_job",p.CurJobDef?.defName},{"before_job_id",p.CurJob?.loadID},
    {"eligible",prey!=p&&!prey.Dead&&!prey.Downed&&prey.Faction==null&&prey.RaceProps.Animal&&prey.BodySize<=p.BodySize&&prey.def!=p.def&&FoodUtility.IsAcceptablePreyFor(p,prey)},
    {"visible",GenSight.LineOfSight(p.Position,prey.Position,p.Map)},{"reachable",p.CanReach(prey,PathEndMode.Touch,Danger.Deadly)}};
  }
  public static void TrafficAfter(RM_CompNativeEcology __instance,Dictionary<string,object> __state)
  {
   if(__state==null||Capture==null)return;var p=(Pawn)__instance.parent;
   __state["after_job"]=p.CurJobDef?.defName;__state["after_job_id"]=p.CurJob?.loadID;__state["target"]=p.CurJob?.targetA.Thing?.ThingID;__state["forced"]=p.CurJob?.playerForced??false;
   Capture.Event("ecology_traffic","data",__state);
  }
  public static void GrazeBefore(RM_CompEcologyPlant __instance,Pawn p,out Dictionary<string,object> __state)
  {
   __state=null;if(!Watching(p)||!Watching(__instance.parent))return;
   __state=new Dictionary<string,object>{{"actor",p.ThingID},{"plant",__instance.parent.ThingID},{"resource_before",__instance.Resource},
    {"food_before",p.needs.food.CurLevelPercentage},{"nutrition_before",p.needs.food.CurLevel},{"job",p.CurJobDef?.defName},{"forced",p.CurJob?.playerForced??false}};
  }
  public static void GrazeAfter(RM_CompEcologyPlant __instance,float __result,Dictionary<string,object> __state)
  {
   if(__state==null||Capture==null)return;__state["resource_after"]=__instance.Resource;__state["amount"]=__result;Capture.Event("ecology_graze","data",__state);
  }
  public static void PlantBefore(RM_CompEcologyPlant __instance,out object __state)=>__state=Watching(__instance.parent)?Detail(__instance.parent,__instance.parent.Map):null;
  public static void PlantAfter(RM_CompEcologyPlant __instance,object __state){if(__state!=null)Capture?.Event("ecology_plant_tick","before",__state,"after",Detail(__instance.parent,__instance.parent.Map));}
  public static void DenEnter()=>denDepth++;
  public static Exception DenLeave(Exception __exception){denDepth--;return __exception;}
  public static void StandAfter(RM_CompVineDen __instance,Pawn attacker,bool __result)
  {
   if(Watching(__instance.parent))Capture.Event("ecology_stand","actor",__instance.parent.ThingID,"attacker",attacker?.ThingID,"damage_hook",denDepth>0,"started",__result);
  }
  public static void DamageBefore(Thing __instance,DamageInfo dinfo,out DamageState __state)
  {
   __state=null;if(!Watching(__instance)||!(__instance is Pawn p))return;
   __state=new DamageState{Pawn=p,Injury=Injury(p),Venom=Venom(p),Previous=damage};damage=__state;
  }
  public static void ArmorBefore(float armorRating,Pawn pawn){if(damage?.Pawn==pawn)damage.Armor.Add(armorRating);}
  public static void DamageAfter(Thing __instance,DamageInfo dinfo,DamageWorker.DamageResult __result,DamageState __state)
  {
   if(__state==null||Capture==null)return;var p=__state.Pawn;var source=dinfo.Instigator as Pawn;
   Capture.Event("ecology_damage","target",p.ThingID,"source",source?.ThingID,"damage_def",dinfo.Def?.defName,"amount",__result?.totalDamageDealt??0,
    "tool",dinfo.Tool?.capacities?.Select(t=>t.defName).ToArray(),"armor",__state.Armor,"body_size",p.BodySize,
    "injury_before",__state.Injury,"injury_after",Injury(p),"venom_before",__state.Venom,"venom_after",Venom(p),
    "source_job",source?.CurJobDef?.defName,"source_forced",source?.CurJob?.playerForced??false,"external",dinfo.Def?.ExternalViolenceFor(p)??false,
    "swim_submerged",source?.TryGetComp<RM_CompSandSwim>()?.Submerged,"target_cell",Cell(p.Position),"source_cell",Cell(source?.Position??IntVec3.Invalid),"den_cell",Cell(p.TryGetComp<RM_CompVineDen>()?.Den??IntVec3.Invalid));
  }
  public static Exception DamageFinally(DamageState __state,Exception __exception){if(__state!=null)damage=__state.Previous;return __exception;}
 }
}
