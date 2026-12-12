// Native observation only: no game decisions, resource, health, clock or RNG writes.
using System;
using System.Collections.Generic;
using System.Linq;
using HarmonyLib;
using RimWorld;
using Verse;
using Verse.AI;

namespace RimMandrake.LeaningScrub
{
 public sealed class RM_MapComponent_SweetlineObservation:MapComponent
 {
  public int GenerationSeed;public List<string> Generation=new List<string>();
  public RM_MapComponent_SweetlineObservation(Map map):base(map){}
  public override void ExposeData(){base.ExposeData();Scribe_Values.Look(ref GenerationSeed,"rmSweetObsSeed");Scribe_Collections.Look(ref Generation,"rmSweetObsGeneration",LookMode.Value);if(Scribe.mode==LoadSaveMode.PostLoadInit)Generation=Generation??new List<string>();}
 }
 [StaticConstructorOnStartup]
 public static class RM_SweetlineObservation
 {
  public static readonly List<string> InstallErrors=new List<string>();
  [ThreadStatic] static GenerationState generation;
  [ThreadStatic] static HealingState healing;
  [ThreadStatic] static int rubDepth;
  [ThreadStatic] static RubState rubbing;
  [ThreadStatic] static HarvestState harvesting;
  [ThreadStatic] static PayoutState paying;
  public sealed class PayoutState {public PayoutState Previous;public Thing Tree;public bool Native;}
  public sealed class HarvestState {public HarvestState Previous;public Pawn Pawn;public Plant Plant;public int RawRoll;public bool AwaitBase;}
  public sealed class RubState {public RubState Previous;public object Before,Split;}
  public sealed class GenerationState
  {
   public Map Map;public bool Native;public HashSet<string> Before;public int Fits,Accepted;
   public Dictionary<string,object> Settings;
  }
  public sealed class HealingState
  {
   public HealingState Previous;public RM_HediffSweetlineHealing Hediff;public Pawn Pawn;
   public Dictionary<string,Dictionary<string,object>> Before;public int Count,Remaining,Carry;
  }
  static RM_MapComponent_StallFormsObservation Capture=>RM_StallFormsObservation.Active;
  static bool Watching(Thing t)=>Capture?.Watches(t)==true;
  static object Field(object thing,string name)=>AccessTools.Field(thing.GetType(),name).GetValue(thing);
  static object Cell(IntVec3 c)=>c.IsValid?(object)new[]{c.x,c.z}:null;
  static Dictionary<string,object> Settings()=>typeof(RM_LeaningScrubSettings).GetFields(System.Reflection.BindingFlags.Public|System.Reflection.BindingFlags.Static)
    .Where(f=>f.FieldType.IsPrimitive||f.FieldType==typeof(string)).ToDictionary(f=>f.Name,f=>f.GetValue(null));
  static Dictionary<string,object> Disease(Hediff d)=>new Dictionary<string,object>{{"id",d.GetUniqueLoadID()},{"def",d.def.defName},{"severity",d.Severity},{"minimum",d.def.minSeverity},
    {"family",RM_SweetlineHealing.Family(d.def)},{"immunity",d.pawn.health.immunity.GetImmunity(d.def)},{"part",d.Part?.Index}};
  static Dictionary<string,Dictionary<string,object>> Diseases(Pawn p)=>p.health.hediffSet.hediffs.Where(h=>RM_SweetlineHealing.Family(h.def)!=null).ToDictionary(h=>h.GetUniqueLoadID(),Disease);
  static Dictionary<string,object> Tree(Thing t)
  {
   var station=t.TryGetComp<RM_CompSweetlineStation>();if(station==null)return null;var plant=t as Plant;
   var canopy=t.def.modExtensions?.FirstOrDefault(e=>e.GetType().FullName=="RimMandrake.Biomes.RM_CanopyExtension");
   var graphics=new Dictionary<string,object>();
   if(canopy!=null)foreach(string name in new[]{"Trunk","Canopy"})
   {
    Graphic graphic=(Graphic)AccessTools.Method(canopy.GetType(),name).Invoke(canopy,new object[]{t.def});
    graphics[name.ToLowerInvariant()]=(graphic is Graphic_Random random?random.SubGraphicFor(t):graphic)?.path;
   }
   return new Dictionary<string,object>{{"id",t.ThingID},{"cell",Cell(t.Position)},{"def",t.def.defName},{"label",t.LabelShort},{"name",station.TreeName},
    {"growth",plant?.Growth},{"age_ticks",plant?.Age},{"harvestable",plant?.HarvestableNow},{"base_yield",t.def.plant?.harvestYield},
    {"ever_mature",Field(station,"everMature")},{"next_wool",Field(station,"nextWoolTick")},{"next_visit",Field(station,"nextVisitTick")},
    {"history",((List<string>)Field(station,"history")).ToArray()},{"camps",Field(station,"campCount")},{"pilgrims",Field(station,"pilgrimCount")},
    {"bank",station.FeltStore},{"wool_def",station.Props.woolThing?.defName},{"wool_count",station.Props.woolCount},{"wool_days",station.Props.woolIntervalDays},
    {"token_def",station.Props.tokenThing?.defName},{"token_cap",station.Props.maxTokensNear},{"pilgrim_chance",station.Props.pilgrimChance},
    {"per_coat",station.Props.feltPerCoatUnit},{"cap",station.Props.feltCap},{"max_history",station.Props.maxHistory},
    {"gizmos",station.CompGetGizmosExtra().OfType<Command>().Select(g=>g.defaultLabel).ToArray()},{"graphics",graphics},
    {"history_windows",Find.WindowStack.Windows.OfType<Dialog_MessageBox>().Select(w=>w.text.ToString()).Where(s=>!string.IsNullOrEmpty(station.TreeName)&&s.StartsWith(station.TreeName)).ToArray()}};
  }
  static Dictionary<string,object> Detail(Thing t,Dictionary<string,Thing> all=null)
  {
   var tree=Tree(t);if(tree!=null)return tree;
   var row=new Dictionary<string,object>{{"id",t.ThingID},{"def",t.def.defName},{"cell",Cell(t.PositionHeld)},{"spawned",t.Spawned},{"count",t.stackCount}};
   if(t is Pawn p)
   {
    var coat=p.TryGetComp<CompShearable>();
    row["coat"]=coat==null?null:new Dictionary<string,object>{{"fullness",coat.Fullness},{"days",coat.Props.shearIntervalDays},{"amount",coat.Props.woolAmount},
     {"wool_def",coat.Props.woolDef?.defName},{"growth_speed",PawnUtility.BodyResourceGrowthSpeed(p)},{"shearable_stage",p.ageTracker.CurLifeStage.shearable}};
    row["adult_age"]=p.RaceProps.lifeStageAges.Last().minAge;row["roped"]=p.roping?.IsRoped==true;row["roped_to_spot"]=p.roping?.IsRopedToSpot==true;row["hitching_spot"]=p.roping?.RopedToHitchingSpot?.ThingID;
    var pen=AnimalPenUtility.GetCurrentPenOf(p,false);row["pen"]=pen==null?null:new Dictionary<string,object>{{"id",pen.parent.ThingID},{"enclosed",pen.PenState.Enclosed}};
    var access=new List<object>();if(all==null)all=Capture.Things();
    var selected=Capture?.Roles??p.Map.GetComponent<RM_MapComponent_StallFormsObservation>().Roles;
    foreach(string role in new[]{"tree_for_"+p.ThingID,"tree"})if(selected.TryGetValue(role,out string id)&&all.TryGetValue(id,out Thing candidate)&&candidate.TryGetComp<RM_CompSweetlineStation>()!=null)
     access.Add(new Dictionary<string,object>{{"tree",id},{"reachable",p.CanReach(candidate,PathEndMode.Touch,Danger.Some)},{"allowed",candidate.Position.InAllowedArea(p)}});
    row["tree_access"]=access.ToArray();
    var diseases=Diseases(p);row["diseases"]=diseases.Values.ToArray();var names=new HashSet<string>(diseases.Values.Select(d=>(string)d["def"]));
    string conditionPrefix="disease_for_"+p.ThingID+"_";foreach(string role in selected.Keys)if(role.StartsWith(conditionPrefix))names.Add(role.Substring(conditionPrefix.Length));
    row["immunity"]=names.ToDictionary(name=>name,name=>p.health.immunity.GetImmunity(DefDatabase<HediffDef>.GetNamed(name)));row["parts"]=p.RaceProps.body.AllParts.Select(part=>(object)new Dictionary<string,object>{{"index",part.Index},{"def",part.def.defName},{"depth",part.depth.ToString()},{"missing",p.health.hediffSet.PartIsMissing(part)}}).ToArray();
    row["health"]=p.health.hediffSet.hediffs.Select(h=>(object)new Dictionary<string,object>{{"id",h.GetUniqueLoadID()},{"def",h.def.defName},{"severity",h.Severity},{"age",h.ageTicks},{"part",h.Part?.Index},
      {"permanent",h is Hediff_Injury injury&&injury.IsPermanent()},{"healing",h is RM_HediffSweetlineHealing?new Dictionary<string,object>{{"remaining",Field(h,"remaining")},{"carry",Field(h,"pulseRemainder")},{"label",h.LabelInBrackets}}:null}}).ToArray();
    row["apparel"]=p.apparel?.WornApparel.Select(a=>(object)new Dictionary<string,object>{{"id",a.ThingID},{"def",a.def.defName},{"stuff",a.Stuff?.defName}}).ToArray();
   }
   return row;
  }
  public static string Read()
  {
   Map map=Find.CurrentMap;if(map==null)return "FAIL no current map";var c=map.GetComponent<RM_MapComponent_StallFormsObservation>();var all=c.Things();var observed=map.GetComponent<RM_MapComponent_SweetlineObservation>();
   var manifest=DefDatabase<HediffDef>.AllDefsListForReading.Where(d=>RM_SweetlineHealing.Family(d)!=null).OrderBy(d=>d.defName).Select(d=>(object)new Dictionary<string,object>{{"def_name",d.defName},{"family",RM_SweetlineHealing.Family(d)},
    {"adapter","severity_then_explicit_remove"},{"minimum",d.minSeverity},{"initial",d.initialSeverity},{"lethal",d.lethalSeverity},{"class",d.hediffClass.FullName}}).ToArray();
   return RM_StallFormsObservation.Json(new Dictionary<string,object>{{"schema",1},{"source","native_sweetline"},{"map",map.uniqueID},{"tile",map.Tile.tileId},{"size",new[]{map.Size.x,map.Size.z}},{"biome",map.Biome.defName},
    {"tick",Find.TickManager.TicksGame},{"home",map.IsPlayerHome},{"base",c.Frame()},{"settings",Settings()},{"objects",c.Core.Watched.Select(id=>all.TryGetValue(id,out Thing t)?(object)Detail(t,all):new Dictionary<string,object>{{"id",id},{"absent",true}}).ToArray()},
    {"trees",all.Values.Where(t=>t.TryGetComp<RM_CompSweetlineStation>()!=null).Select(Tree).ToArray()},{"ground",all.Values.Where(t=>t.Spawned&&!(t is Pawn)).Select(t=>(object)new Dictionary<string,object>{{"id",t.ThingID},{"def",t.def.defName},{"count",t.stackCount},{"thickness",t is Filth filth?(object)filth.thickness:null},{"cell",Cell(t.Position)}}).ToArray()},
    {"pawns",map.mapPawns.AllPawnsSpawned.Select(p=>p.ThingID).ToArray()},{"manifest",manifest},{"generation_seed",observed.GenerationSeed},{"generation",observed.Generation.ToArray()},
    {"install_errors",InstallErrors},{"flight_capable",map.mapPawns.AllPawnsSpawned.Where(p=>p.Flying||p.flight?.CanEverFly==true).Select(p=>p.ThingID).ToArray()}});
  }
  static void Patch(Harmony h,Type type,string method,string before=null,string after=null,string final=null,Type[] types=null)
  {
   try{var target=AccessTools.Method(type,method,types);if(target==null)throw new MissingMethodException(type.FullName,method);
    h.Patch(target,before==null?null:new HarmonyMethod(typeof(RM_SweetlineObservation),before),after==null?null:new HarmonyMethod(typeof(RM_SweetlineObservation),after),finalizer:final==null?null:new HarmonyMethod(typeof(RM_SweetlineObservation),final));
    h.Patch(target,postfix:new HarmonyMethod(typeof(RM_StallFormsObservation),nameof(RM_StallFormsObservation.Coverage)),finalizer:new HarmonyMethod(typeof(RM_StallFormsObservation),nameof(RM_StallFormsObservation.ObservedFault)));}
   catch(Exception error){InstallErrors.Add(type.FullName+"."+method+": "+error.Message);}
  }
  static RM_SweetlineObservation()
  {
   var h=new Harmony("mandrake.rm.leaningscrub.sweetline-observation");
   Patch(h,typeof(MapGenerator),"GenerateContentsIntoMap","SeedBefore");
   Patch(h,typeof(RM_GenStep_SweetlineTrees),"Generate","GenerationBefore","GenerationAfter","GenerationFinally");
   Patch(h,typeof(RM_GenStep_SweetlineTrees),"Fits",null,"FitsAfter");
   Patch(h,typeof(RM_CompSweetlineStation),"CompTickLong","StationBefore","StationAfter");
   Patch(h,typeof(RM_JobDriver_ScratchOnSweetline),"MakeNewToils",null,"ScratchToils");
   Patch(h,typeof(RM_SweetlineScratching),"Rub","RubBefore","RubAfter","RubFinally");
   Patch(h,typeof(RM_CoatKernel),"Rub",null,"SplitAfter");
   Patch(h,typeof(JobDriver),"DriverTick","HarvestEnter",null,"HarvestLeave");
   Patch(h,typeof(JobDriver),"DriverTickInterval","HarvestEnter",null,"HarvestLeave");
   Patch(h,typeof(Plant),"YieldNow",null,"YieldObserved");
   Patch(h,typeof(GenPlace),"TryPlaceThing","BasePlaceBefore",types:new[]{typeof(Thing),typeof(IntVec3),typeof(Map),typeof(ThingPlaceMode),typeof(Action<Thing,int>),typeof(Predicate<IntVec3>),typeof(Rot4?),typeof(int)});
   Patch(h,typeof(RM_CompSweetlineStation),"GetAdditionalHarvestYield","PayoutEnter",null,"PayoutLeave");
   Patch(h,typeof(RM_CoatKernel),"Payout",null,"PayoutObserved");
   Patch(h,typeof(RM_HediffSweetlineHealing),"Refresh","RefreshBefore","RefreshAfter");
   Patch(h,typeof(RM_HediffSweetlineHealing),"TickInterval","HealingBefore","HealingAfter","HealingFinally");
   Patch(h,typeof(RM_HealingKernel),"Advance",null,"AdvanceAfter");
  }
  public static void SeedBefore(Map map,int seed)=>map.GetComponent<RM_MapComponent_SweetlineObservation>().GenerationSeed=seed;
  public static void GenerationBefore(Map map,out GenerationState __state)
  {
   __state=new GenerationState{Map=map,Native=MapGenerator.mapBeingGenerated==map,Before=new HashSet<string>(map.listerThings.AllThings.Select(t=>t.ThingID)),Settings=Settings()};generation=__state;
  }
  public static void FitsAfter(bool __result){if(generation!=null){generation.Fits++;if(__result)generation.Accepted++;}}
  public static void GenerationAfter(GenerationState __state)
  {
   if(__state==null)return;var state=__state;var record=new Dictionary<string,object>{{"native",state.Native},{"map",state.Map.uniqueID},{"tile",state.Map.Tile.tileId},
    {"tick",Find.TickManager.TicksGame},{"settings",state.Settings},{"fits_tested",state.Fits},{"fits_accepted",state.Accepted},
    {"preexisting",state.Map.listerThings.AllThings.Where(t=>state.Before.Contains(t.ThingID)&&t.TryGetComp<RM_CompSweetlineStation>()!=null).Select(t=>t.ThingID).ToArray()},
    {"trees",state.Map.listerThings.AllThings.Where(t=>!state.Before.Contains(t.ThingID)&&t.TryGetComp<RM_CompSweetlineStation>()!=null).Select(Tree).ToArray()}};
   state.Map.GetComponent<RM_MapComponent_SweetlineObservation>().Generation.Add(RM_StallFormsObservation.Json(record));
  }
  public static Exception GenerationFinally(Exception __exception){generation=null;return __exception;}
  public static void StationBefore(RM_CompSweetlineStation __instance,out object __state)=>__state=Watching(__instance.parent)?Tree(__instance.parent):null;
  public static void StationAfter(RM_CompSweetlineStation __instance,object __state){if(__state!=null)Capture?.Event("sweetline_station_tick","tree",__instance.parent.ThingID,"before",__state,"after",Tree(__instance.parent));}
  public static void HarvestEnter(JobDriver __instance,out HarvestState __state)
  {
   __state=null;Pawn p=__instance.pawn;
   if(!(__instance is JobDriver_PlantWork)||!Watching(p)||p.CurJobDef!=JobDefOf.Harvest||!(p.CurJob.targetA.Thing is Plant plant)||!Watching(plant))return;
   __state=new HarvestState{Previous=harvesting,Pawn=p,Plant=plant};harvesting=__state;
  }
  public static Exception HarvestLeave(HarvestState __state,Exception __exception){if(__state!=null)harvesting=__state.Previous;return __exception;}
  public static void YieldObserved(Plant __instance,int __result)
  {
   if(harvesting?.Plant==__instance)
   {
    harvesting.RawRoll=__result;harvesting.AwaitBase=true;
    Capture?.Event("sweetline_base_yield","tree",__instance.ThingID,"worker",harvesting.Pawn.ThingID,"amount",__result,"native",true,
     "job",harvesting.Pawn.CurJobDef?.defName,"job_id",harvesting.Pawn.CurJob?.loadID.ToString());
   }
  }
  public static void BasePlaceBefore(Thing thing,Map map)
  {
   var state=harvesting;if(state==null||!state.AwaitBase||state.Pawn.Map!=map||thing.def!=state.Plant.def.plant.harvestedThingDef)return;
   state.AwaitBase=false;
   Capture?.Event("sweetline_base_placement","tree",state.Plant.ThingID,"worker",state.Pawn.ThingID,"amount",thing.stackCount,"raw_roll",state.RawRoll,"native",true,
    "thing",thing.ThingID,"job",state.Pawn.CurJobDef?.defName,"job_id",state.Pawn.CurJob?.loadID.ToString());
  }
  public static void PayoutEnter(RM_CompSweetlineStation __instance,out PayoutState __state)
  {
   __state=null;if(!Watching(__instance.parent))return;
   if(harvesting?.Plant==__instance.parent)harvesting.AwaitBase=false;
   __state=new PayoutState{Previous=paying,Tree=__instance.parent,Native=harvesting?.Plant==__instance.parent};paying=__state;
  }
  public static Exception PayoutLeave(PayoutState __state,Exception __exception){if(__state!=null)paying=__state.Previous;return __exception;}
  public static void PayoutObserved(float store,bool enabled,bool hasWoolThing,int __result)
  {
   if(paying!=null)Capture?.Event("sweetline_bank_payout","tree",paying.Tree.ThingID,"store",store,"enabled",enabled,"has_wool",hasWoolThing,"amount",__result,"native",paying.Native);
  }
  public static void ScratchToils(ref IEnumerable<Toil> __result)=>__result=ObservedToils(__result);
  static IEnumerable<Toil> ObservedToils(IEnumerable<Toil> original)
  {
   foreach(Toil toil in original)
   {
    if(toil.debugName=="RM_ScratchOnSweetline_Done")
    {
     Action action=toil.initAction;
     toil.initAction=()=>{rubDepth++;try{action?.Invoke();}finally{rubDepth--;}};
    }
    yield return toil;
   }
  }
  public static void RubBefore(Pawn pawn,Thing tree,out RubState __state)
  {
   __state=null;if(!Watching(pawn))return;
   __state=new RubState{Previous=rubbing,Before=new Dictionary<string,object>{{"actor",Detail(pawn)},{"tree",Tree(tree)},{"job",pawn.CurJobDef?.defName},{"forced",pawn.CurJob?.playerForced??false},{"native",rubDepth>0&&pawn.jobs?.curDriver is RM_JobDriver_ScratchOnSweetline}}};rubbing=__state;
  }
  public static void SplitAfter(int woolAmount,float fullness,float feltShareSetting,float roll1,float roll2,int stackLimit,int amount,int ground,float felted,List<int> stacks)
  {
   if(rubbing!=null)rubbing.Split=new Dictionary<string,object>{{"wool_amount",woolAmount},{"fullness",fullness},{"share",feltShareSetting},{"roll1",roll1},{"roll2",roll2},{"stack_limit",stackLimit},{"amount",amount},{"ground",ground},{"felted",felted},{"stacks",stacks.ToArray()}};
  }
  public static void RubAfter(Pawn pawn,Thing tree,RubState __state){if(__state!=null)Capture?.Event("sweetline_rub","actor",pawn.ThingID,"tree",tree.ThingID,"before",__state.Before,"split",__state.Split,"after",Detail(pawn),"after_tree",Tree(tree));}
  public static Exception RubFinally(RubState __state,Exception __exception){if(__state!=null)rubbing=__state.Previous;return __exception;}
  public static void RefreshBefore(RM_HediffSweetlineHealing __instance,out object __state)=>__state=Watching(__instance.pawn)?(object)new Dictionary<string,object>{{"remaining",Field(__instance,"remaining")},{"attached",__instance.pawn.health.hediffSet.hediffs.Contains(__instance)}}:null;
  public static void RefreshAfter(RM_HediffSweetlineHealing __instance,int duration,object __state)
  {
   if(__state!=null)Capture?.Event("sweetline_healing_refresh","actor",__instance.pawn.ThingID,"healing",__instance.GetUniqueLoadID(),"native",rubDepth>0,
    "before",__state,"duration",duration,"remaining",Field(__instance,"remaining"),"age",__instance.ageTicks,
    "count",__instance.pawn.health.hediffSet.hediffs.Count(h=>h.def==__instance.def),"rate",RM_LeaningScrubSettings.sweetlineHealingRate);
  }
  public static void HealingBefore(RM_HediffSweetlineHealing __instance,out HealingState __state)
  {
   __state=null;if(!Watching(__instance.pawn))return;
   __state=new HealingState{Previous=healing,Hediff=__instance,Pawn=__instance.pawn,Before=Diseases(__instance.pawn),Remaining=(int)Field(__instance,"remaining"),Carry=(int)Field(__instance,"pulseRemainder")};healing=__state;
  }
  public static void AdvanceAfter(int __result){if(healing!=null)healing.Count+=__result;}
  public static void HealingAfter(HealingState __state)
  {
   if(__state==null||Capture==null||__state.Count==0)return;var state=__state;var after=Diseases(state.Pawn);var observed=new List<object>();
   foreach(var before in state.Before)
   {
    Dictionary<string,object> row;
    if(after.TryGetValue(before.Key,out var present)){row=new Dictionary<string,object>(present);row["present"]=true;}
    else row=new Dictionary<string,object>{{"id",before.Key},{"def",before.Value["def"]},{"severity",0f},{"present",false},
      {"immunity",state.Pawn.health.immunity.GetImmunity(DefDatabase<HediffDef>.GetNamed((string)before.Value["def"]))}};
    observed.Add(row);
   }
   Capture.Event("sweetline_healing_pulse","actor",state.Pawn.ThingID,"healing",state.Hediff.GetUniqueLoadID(),"native",true,"source","RM_HediffSweetlineHealing.TickInterval",
    "count",state.Count,"rate",RM_LeaningScrubSettings.sweetlineHealingRate,"remaining_before",state.Remaining,"remaining_after",Field(state.Hediff,"remaining"),"carry_before",state.Carry,"carry_after",Field(state.Hediff,"pulseRemainder"),
    "before",state.Before.Values.ToArray(),"after",observed.ToArray());
  }
  public static Exception HealingFinally(HealingState __state,Exception __exception){if(__state!=null)healing=__state.Previous;return __exception;}
 }
}
