// Read-only native observer. This file stays outside Source until its owning
// adapter unit is compiled. No job, setting, weather, health, def or clock write.
// API reads verified against the shipped product and native 1.7.5028 sources.
using System;
using System.Collections;
using System.Collections.Generic;
using System.Globalization;
using System.Linq;
using System.Reflection;
using HarmonyLib;
using RimWorld;
using RimMandrake.EnvironmentalHazards;
using Verse;
using Verse.AI;

namespace RimMandrake.LeaningScrub
{
 public sealed class RM_MapComponent_StallFormsObservation : MapComponent
 {
  public RM_EconomyCaptureKernel Core=new RM_EconomyCaptureKernel();
  public Dictionary<string,string> Roles=new Dictionary<string,string>();
  public int Reloads;
  public int HuntAttacks;
  public int HuntAttempts;
  public int HuntPasses;
  public int RipplePasses;
  public string HuntGuardFault
  {
   get
   {
    if(!Core.Active||Core.Failure!=null)return "native capture inactive or incomplete";
    var things=Things();
    if(!Roles.TryGetValue("actor",out string id)||!things.TryGetValue(id,out Thing thing)||!(thing is Pawn p))return "original hunter absent";
    if(p.Dead||p.Downed||p.InMentalState||!p.Awake()||p.Flying)return "hunter health, mental, posture or flight state changed";
    if(p.health.hediffSet.hediffs.Count!=0)return "hunter has an observed health condition";
    if(p.needs?.mood!=null)return "hunter has an uncontracted mood/mental-break channel";
    double aging=p.ageTracker.BiologicalTicksPerTick;
    long birthday=GenDate.TicksPerYear-(p.ageTracker.AgeBiologicalTicks%GenDate.TicksPerYear);
    if(double.IsNaN(aging)||double.IsInfinity(aging)||aging<0||birthday<=aging*(2*6000)+1)return "biological birthday can enter the two bounded phases";
    if(p.needs?.rest==null||p.needs.rest.CurCategory!=RestCategory.Rested)return "hunter is not rested";
    if(p.needs?.food==null||p.needs.food.CurCategory==HungerCategory.Starving)return "hunter is starving or food need unreadable";
    if(p.needs.food.CurCategory!=HungerCategory.Fed&&p.CurJobDef!=JobDefOf.Ingest)return "hungry hunter is outside the actual feeding job";
    if(p.CurJobDef==null||p.CurJobDef.tryStartFlying||p.CurJobDef.ifFlyingKeepFlying)return "current job is not a loaded grounded job";
    if(p.CurJobDef!=JobDefOf.Wait&&p.CurJobDef!=JobDefOf.Wait_Wander&&p.CurJobDef!=JobDefOf.PredatorHunt&&p.CurJobDef!=JobDefOf.Ingest)return "unexpected native interruption job";
    // Both supported native path followers can replace a blocked movement job
    // with AttackMelee (a flight-starting job). They expose one stalled end-tick
    // before their180-tick branch or their remembered-blocker branch can fire.
    // The driver stops on that first edge; it never keeps ticking a blocker.
    if(p.pather?.Moving==true&&p.pather.curPath!=null&&Find.TickManager.TicksGame>p.pather.LastMovedTick)return "native path stopped progressing";
    if(AccessTools.Field(typeof(Pawn_PathFollower),"lastBlocker").GetValue(p.pather)!=null)return "native path has a remembered pawn blocker";
    foreach(QueuedJob queued in p.jobs.jobQueue)
     if(queued.job?.def!=JobDefOf.Wait||!queued.job.playerForced||queued.job.def.tryStartFlying||queued.job.def.ifFlyingKeepFlying)return "queued handoff is not the actual grounded player Wait";
    return null;
   }
  }
  public bool HuntGuardOkay=>HuntGuardFault==null;
  public Map ObservedMap=>map;
  public RM_MapComponent_StallFormsObservation(Map map):base(map){}
  public Dictionary<string,Thing> Things()
  {
   var all=new List<Thing>();ThingOwnerUtility.GetAllThingsRecursively(map,ThingRequest.ForGroup(ThingRequestGroup.Everything),all);
   return all.Where(t=>t!=null&&!t.Destroyed).GroupBy(t=>t.ThingID).ToDictionary(g=>g.Key,g=>g.Single());
  }
  public string Begin(string request)
  {
   string[] parts=(request??"").Split(';'),head=parts[0].Split(',');
   if(parts.Length!=2||head.Length!=3||!int.TryParse(head[1],out int events)||!int.TryParse(head[2],out int objects))return "FAIL capture,eventLimit,objectLimit;role=ThingID,...";
   if(RM_StallFormsObservation.Live())return "FAIL observation already active";
   if(!Core.Begin(head[0],events,objects))return "FAIL invalid observation bounds";
   Roles.Clear();Reloads=0;HuntAttacks=0;HuntAttempts=0;HuntPasses=0;RipplePasses=0;
   foreach(string pair in parts[1].Split(','))
   {
    string[] p=pair.Split('=');
    if(p.Length!=2||string.IsNullOrEmpty(p[0])||string.IsNullOrEmpty(p[1])||Roles.ContainsKey(p[0])){Core.Failure="malformed role identity";break;}
    Roles.Add(p[0],p[1]);Core.Watch(p[1]);
   }
   var things=Things();foreach(string id in Roles.Values)if(!things.ContainsKey(id))Core.Failure="selected original object absent: "+id;
   RM_StallFormsObservation.Active=this;return Read();
  }
  public bool Watches(Thing t)=>t!=null&&Core.Active&&t.MapHeld==map&&Core.Watched.Contains(t.ThingID);
  public void Event(string kind,params object[] fields)
  {
   if(!Core.Active||Core.Failure!=null)return;
   var row=new Dictionary<string,object>{{"sequence",Core.Events.Count+1},{"tick",Find.TickManager.TicksGame},{"kind",kind}};
   for(int i=0;i<fields.Length;i+=2)row[(string)fields[i]]=fields[i+1];
   if(kind=="damage"&&Roles.TryGetValue("actor",out string actor)&&Roles.TryGetValue("prey",out string prey)&&
      row.TryGetValue("source",out object source)&&Equals(source,actor)&&row.TryGetValue("target",out object target)&&Equals(target,prey)&&
      row.TryGetValue("source_job",out object sourceJob)&&Equals(sourceJob,"PredatorHunt")&&
      row.TryGetValue("amount",out object amount)&&Convert.ToDouble(amount,CultureInfo.InvariantCulture)>0)HuntAttacks++;
   try{Core.Append(RM_StallFormsObservation.Json(row));}catch(Exception e){Core.Failure="event unreadable: "+e.Message;}
  }
  public Dictionary<string,object> Frame()
  {
   var things=Things();var objects=new List<object>();
   foreach(string id in Core.Watched)
   {
    if(!things.TryGetValue(id,out Thing t)){objects.Add(new Dictionary<string,object>{{"id",id},{"present",false}});continue;}
    var row=new Dictionary<string,object>{{"id",id},{"present",true},{"def",t.def.defName},{"x",t.PositionHeld.x},{"z",t.PositionHeld.z},{"count",t.stackCount}};
    if(t is Pawn p)
    {
     Job job=p.CurJob;JobDriver driver=p.jobs?.curDriver;int open=0,reachable=0;
     foreach(IntVec3 d in GenAdj.AdjacentCells){IntVec3 c=p.Position+d;if(c.InBounds(map)&&c.Standable(map)){open++;if(p.CanReach(c,PathEndMode.OnCell,Danger.Deadly))reachable++;}}
     row["pawn"]=true;row["dead"]=p.Dead;row["downed"]=p.Downed;row["wild"]=p.Faction==null;row["animal"]=p.RaceProps.Animal;
     row["grounded"]=!p.Flying;row["flight_capable"]=p.flight?.CanEverFly==true;row["body_size"]=p.BodySize;row["awake"]=p.Awake();row["mental"]=p.InMentalState;
     row["food"]=p.needs?.food?.CurLevelPercentage;row["rest"]=p.needs?.rest?.CurLevelPercentage;
     row["food_category"]=p.needs?.food?.CurCategory.ToString();row["rest_category"]=p.needs?.rest?.CurCategory.ToString();row["mood_need_present"]=p.needs?.mood!=null;
     row["biological_ticks"]=p.ageTracker.AgeBiologicalTicks;row["biological_rate"]=p.ageTracker.BiologicalTicksPerTick;
     row["stall_hunter"]=p.def.GetModExtension<RM_StallHunterExtension>()!=null;row["hunt_max_body_size"]=p.def.GetModExtension<RM_StallHunterExtension>()?.maxPreyBodySize;row["predator"]=p.RaceProps.predator;
     row["moving"]=p.pather?.Moving==true;row["hidden"]=p.IsPsychologicallyInvisible();row["cover"]=RM_MapComponent_Ripple.OnCover(p);
     row["path_has_path"]=p.pather?.curPath!=null;row["path_last_tick"]=p.pather?.LastMovedTick;
     row["path_blocker"]=(AccessTools.Field(typeof(Pawn_PathFollower),"lastBlocker").GetValue(p.pather) as Pawn)?.ThingID;
     row["lee"]=map.GetComponent<RM_MapComponent_Ripple>().InWindbreakLee(p.Position);row["open_neighbors"]=open;row["reachable_neighbors"]=reachable;
     row["job"]=job?.def?.defName;row["job_id"]=job?.loadID.ToString();row["forced"]=job?.playerForced??false;
     row["mind_idle"]=p.mindState.IsIdle;row["job_tag"]=p.mindState.lastJobTag.ToString();
     row["target"]=job?.targetA.Thing?.ThingID;row["job_start"]=job?.startTick;row["job_expiry"]=job?.expiryInterval;row["job_recipe"]=job?.bill?.recipe?.defName;
     row["job_flying"]=job?.flying;
     CellRect occupied=p.OccupiedRect();row["occupied"]=new[]{occupied.minX,occupied.minZ,occupied.Width,occupied.Height};
     row["job_try_start_flying"]=job?.def?.tryStartFlying;row["job_keep_flying"]=job?.def?.ifFlyingKeepFlying;
     row["queued"]=p.jobs?.jobQueue.Select(q=>(object)new Dictionary<string,object>{{"job",q.job?.def?.defName},{"job_id",q.job?.loadID.ToString()},
      {"forced",q.job?.playerForced},{"try_start_flying",q.job?.def?.tryStartFlying},{"keep_flying",q.job?.def?.ifFlyingKeepFlying}}).ToArray();
     row["toil_index"]=driver?.CurToilIndex;row["toil_left"]=driver?.ticksLeftThisToil;row["meat_def"]=p.RaceProps.meatDef?.defName;
     row["health"]=p.health.hediffSet.hediffs.Select(h=>(object)new Dictionary<string,object>{{"id",h.GetUniqueLoadID()},{"def",h.def.defName},{"severity",h.Severity},{"part",h.Part?.Index}}).ToArray();
    }
    if(t is Plant plant){row["growth"]=plant.Growth;row["harvestable"]=plant.HarvestableNow;row["harvest_def"]=plant.def.plant.harvestedThingDef?.defName;row["base_harvest_yield"]=plant.def.plant.harvestYield;row["can_yield"]=plant.CanYieldNow();}
    var sleeper=t.TryGetComp<RM_CompSleeper>();
    if(sleeper!=null)row["sleeper_properties"]=new Dictionary<string,object>{{"min_body_size",sleeper.Props.minBodySize},{"wake_radius",sleeper.Props.wakeRadius},{"wake_damage",sleeper.Props.wakeDamage}};
    var claim=t.TryGetComp<RM_CompSmotherable>();
    if(claim!=null)
    {
     row["claim"]=new Dictionary<string,object>{{"smothered",claim.Smothered},{"valid",claim.ValidClaim},{"duration",claim.FrozenDurationTicks},{"due",claim.FrozenDueTick},
      {"start",AccessTools.Field(typeof(RM_CompSmotherable),"smotherStartTick").GetValue(claim)},
      {"scheduled_duration",AccessTools.Field(typeof(RM_CompSmotherable),"smotherScheduledTicks").GetValue(claim)},
      {"inspect",claim.CompInspectStringExtra()}};
    }
    objects.Add(row);
   }
   var pairs=new List<object>();
   Roles.TryGetValue("actor",out string pairActor);
   foreach(Pawn actor in things.Values.OfType<Pawn>().Where(p=>Watches(p)&&p.ThingID==pairActor))foreach(Pawn prey in things.Values.OfType<Pawn>().Where(Watches))
    if(actor!=prey)pairs.Add(new Dictionary<string,object>{{"actor",actor.ThingID},{"prey",prey.ThingID},
     {"reachable",actor.CanReach(prey,PathEndMode.Touch,Danger.Deadly)},{"acceptable",FoodUtility.IsAcceptablePreyFor(actor,prey)}});
   var candidates=new List<object>();
   if(Roles.TryGetValue("actor",out string hunterId)&&things.TryGetValue(hunterId,out Thing hunterThing)&&hunterThing is Pawn hunter&&hunter.def.HasModExtension<RM_StallHunterExtension>())
    foreach(Pawn prey in map.mapPawns.AllPawnsSpawned)
    {
     if(prey==hunter)continue;
     candidates.Add(new Dictionary<string,object>{{"id",prey.ThingID},{"def",prey.def.defName},{"same_kind",prey.def==hunter.def},{"wild",prey.Faction==null},{"alive",!prey.Dead},{"downed",prey.Downed},
      {"animal",prey.RaceProps.Animal},{"acceptable",FoodUtility.IsAcceptablePreyFor(hunter,prey)},
      {"reachable",hunter.CanReach(prey,PathEndMode.Touch,Danger.Deadly)},{"visible",GenSight.LineOfSight(hunter.Position,prey.Position,map)},
      {"hidden",prey.IsPsychologicallyInvisible()},{"body_size",prey.BodySize},{"distance_squared",(hunter.Position-prey.Position).LengthHorizontalSquared},
      {"stall_hunter",prey.def.GetModExtension<RM_StallHunterExtension>()!=null},
      {"stall_prey",RM_StallHuntKernel.Prey(prey.Faction==null,prey.def.GetModExtension<RM_StallHunterExtension>()!=null,prey.Dead,prey.IsPsychologicallyInvisible(),prey.BodySize,hunter.def.GetModExtension<RM_StallHunterExtension>()?.maxPreyBodySize??0f)}});
    }
   var lean=RM_MapComponent_Lean.For(map);
   var recipe=DefDatabase<RecipeDef>.GetNamedSilentFail("RM_Make_SmotherBlanket");
   var ingredients=new List<object>();if(recipe!=null)foreach(var ingredient in recipe.ingredients)ingredients.Add(new Dictionary<string,object>{{"defs",ingredient.filter.AllowedThingDefs.Select(d=>d.defName).ToArray()},{"count",ingredient.GetBaseCount()}});
   var jobDefs=new List<object>();foreach(string name in new[]{"Wait","Wait_Wander","PredatorHunt","Ingest","Flee","FleeAndCower","LayDown","AttackMelee","GotoWander"})
   {
    JobDef def=DefDatabase<JobDef>.GetNamedSilentFail(name);
    jobDefs.Add(new Dictionary<string,object>{{"def",def?.defName},{"try_start_flying",def?.tryStartFlying},{"keep_flying",def?.ifFlyingKeepFlying},{"idle",def?.isIdle},{"driver",def?.driverClass?.FullName},{"never_flee",def?.neverFleeFromEnemies}});
   }
   return new Dictionary<string,object>{{"tick",Find.TickManager.TicksGame},{"map",map.uniqueID},{"weather",map.weatherManager.curWeather?.defName},
    {"assembly_mvid",typeof(RM_StallFormsObservation).Assembly.ManifestModule.ModuleVersionId.ToString()},
    {"game_version",VersionControl.CurrentVersionStringWithRev},{"game_assembly_mvid",typeof(Pawn).Assembly.ManifestModule.ModuleVersionId.ToString()},
    {"ticks_per_year",GenDate.TicksPerYear},
    {"job_defs",jobDefs},{"hunt_search_radius",RM_StallHuntKernel.SearchRadius},{"hunt_pass_interval",RM_StallHuntKernel.PassInterval},{"ripple_pass_interval",RM_RippleKernel.CheckInterval},
    {"resource_inputs",new Dictionary<string,object>{{"RM_FuzzFiber",things.Values.Where(t=>t.def.defName=="RM_FuzzFiber").Sum(t=>t.stackCount)},{"RM_SweetlineWool",things.Values.Where(t=>t.def.defName=="RM_SweetlineWool").Sum(t=>t.stackCount)}}},
    {"blanket_recipe",new Dictionary<string,object>{{"def",recipe?.defName},{"ingredients",ingredients}}},
    {"claim_policy",new Dictionary<string,object>{{"default_days",RM_SmotherClaim.DefaultDays},{"min_days",RM_SmotherClaim.MinimumDays},{"max_days",RM_SmotherClaim.MaximumDays},{"pass_interval",RM_SmotherKernel.CheckInterval}}},
    {"lean_applies",lean?.Applies==true},{"wind_x",lean?.Downwind.x},{"wind_z",lean?.Downwind.y},{"objects",objects},{"pairs",pairs},{"candidate_prey",candidates},
    {"settings",new Dictionary<string,object>{{"modEnabled",RM_LeaningScrubSettings.modEnabled},{"stallFreezeEnabled",RM_LeaningScrubSettings.stallFreezeEnabled},
     {"stallFreezeMaxBodySize",RM_LeaningScrubSettings.stallFreezeMaxBodySize},{"stallHuntEnabled",RM_LeaningScrubSettings.stallHuntEnabled},
     {"rippleEnabled",RM_LeaningScrubSettings.rippleEnabled},{"rippleMaxBodySize",RM_LeaningScrubSettings.rippleMaxBodySize},{"sleeperEnabled",RM_LeaningScrubSettings.sleeperEnabled},
     {"smotherCraftEnabled",RM_LeaningScrubSettings.smotherCraftEnabled},{"smotherDays",RM_LeaningScrubSettings.smotherDays},
     {"proofClockScale",RM_CompSmotherable.ProofClockScale},{"contactVenomEnabled",RM_EnvironmentalHazardsSettings.contactVenomEnabled},
     {"hazardDamageMultiplier",RM_EnvironmentalHazardsSettings.hazardDamageMultiplier},{"contactVenomScratchMultiplier",RM_EnvironmentalHazardsSettings.contactVenomScratchMultiplier}}}};
  }
  public string Read()
  {
   object frame=null;
   try{frame=Frame();}catch(Exception e){Core.Failure="native frame unreadable: "+e.Message;}
   return "{\"schema\":1,\"source\":\"native_stall_forms\",\"capture\":"+RM_EconomyCaptureKernel.Quote(Core.Id)+",\"active\":"+(Core.Active?"true":"false")+
    ",\"complete\":"+(Core.Failure==null&&RM_StallFormsObservation.InstallErrors.Count==0?"true":"false")+",\"failure\":"+RM_EconomyCaptureKernel.Quote(Core.Failure)+
    ",\"install_errors\":"+RM_StallFormsObservation.Json(RM_StallFormsObservation.InstallErrors)+",\"reloads\":"+Reloads+",\"hunt_attacks\":"+HuntAttacks+",\"hunt_attempts\":"+HuntAttempts+",\"hunt_passes\":"+HuntPasses+",\"ripple_passes\":"+RipplePasses+",\"hunt_guard_ok\":"+(HuntGuardOkay?"true":"false")+",\"hunt_guard_fault\":"+RM_EconomyCaptureKernel.Quote(HuntGuardFault)+",\"roles\":"+RM_StallFormsObservation.Json(Roles)+
    ",\"frame\":"+RM_StallFormsObservation.Json(frame)+",\"events\":["+string.Join(",",Core.Events)+"]}";
  }
  public override void ExposeData()
  {
   Scribe_Values.Look(ref Core.Active,"rmStallObsActive");Scribe_Values.Look(ref Core.Id,"rmStallObsId");Scribe_Values.Look(ref Core.Failure,"rmStallObsFailure");
   Scribe_Values.Look(ref Core.EventLimit,"rmStallObsEventLimit");Scribe_Values.Look(ref Core.ObjectLimit,"rmStallObsObjectLimit");Scribe_Values.Look(ref Reloads,"rmStallObsReloads");
   Scribe_Values.Look(ref HuntAttacks,"rmStallObsHuntAttacks");
   Scribe_Values.Look(ref HuntAttempts,"rmStallObsHuntAttempts");
   Scribe_Values.Look(ref HuntPasses,"rmStallObsHuntPasses");
   Scribe_Values.Look(ref RipplePasses,"rmStallObsRipplePasses");
   Scribe_Collections.Look(ref Core.Events,"rmStallObsEvents",LookMode.Value);Scribe_Collections.Look(ref Core.Watched,"rmStallObsObjects",LookMode.Value);
   Scribe_Collections.Look(ref Roles,"rmStallObsRoles",LookMode.Value,LookMode.Value);
   if(Scribe.mode==LoadSaveMode.PostLoadInit){Core.Events=Core.Events??new List<string>();Core.Watched=Core.Watched??new List<string>();Roles=Roles??new Dictionary<string,string>();if(Core.Active){Reloads++;RM_StallFormsObservation.Active=this;}}
  }
  public override void MapRemoved(){if(RM_StallFormsObservation.Active==this)RM_StallFormsObservation.Active=null;base.MapRemoved();}
 }

 [StaticConstructorOnStartup]
 public static class RM_StallFormsObservation
 {
  public static RM_MapComponent_StallFormsObservation Active;
  public static readonly List<string> InstallErrors=new List<string>();
  [ThreadStatic] private static int huntDepth,sleeperDepth,pawnDepth,scratchDepth,smotherDepth;
  public static string Begin(string request)=>Find.CurrentMap==null?"FAIL no current map":Find.CurrentMap.GetComponent<RM_MapComponent_StallFormsObservation>().Begin(request);
  public static string Read()=>Find.CurrentMap==null?"FAIL no current map":Find.CurrentMap.GetComponent<RM_MapComponent_StallFormsObservation>().Read();
  // An observation of a map that is not in this game cannot be active. A load while a capture ran (a baseline
  // restore, a stopped run) leaves the static on the discarded game's component, which no Stop of a current map
  // reaches; without this every later Begin of the game process refused (Steve3 2026-12-15, runway after sweetline).
  public static bool Live(){if(Active==null)return false;if(Find.Maps==null||!Find.Maps.Contains(Active.ObservedMap)){Active=null;return false;}return Active.Core.Active;}
  public static string Stop(){if(Find.CurrentMap==null)return "FAIL no current map";var c=Find.CurrentMap.GetComponent<RM_MapComponent_StallFormsObservation>();c.Core.Stop();if(Active==c)Active=null;Live();return c.Read();}
  public static string Json(object value)
  {
   return RM_ObservationJsonKernel.Json(value);
  }
  static RM_StallFormsObservation()
  {
   var h=new Harmony("mandrake.rm.leaningscrub.native-stall-forms");
   Patch(h,AccessTools.Method(typeof(RM_MapComponent_StallHunt),"MapComponentTick"),"HuntEnter",null,"HuntLeave");
   Patch(h,AccessTools.Method(typeof(RM_MapComponent_SleeperWatch),"MapComponentTick"),"SleeperEnter",null,"SleeperLeave");
   var pawnTicks=AccessTools.GetDeclaredMethods(typeof(Pawn_JobTracker)).Where(m=>m.Name=="JobTrackerTick"||m.Name=="JobTrackerTickInterval").ToList();
   if(pawnTicks.Count==0)InstallErrors.Add("native pawn job tick not found");
   foreach(var tick in pawnTicks)Patch(h,tick,"PawnEnter",null,"PawnLeave");
   Patch(h,AccessTools.Method(typeof(Pawn_JobTracker),"DetermineNextJob"),"PawnEnter",null,"PawnLeave");
   Patch(h,AccessTools.Method(typeof(RM_MapComponent_Ripple),"MapComponentTick"),null,"RippleAfter",null);
   Patch(h,AccessTools.Method(typeof(RM_MapComponent_SmotherClaims),"MapComponentTick"),"SmotherEnter",null,"SmotherLeave");
   Patch(h,AccessTools.Method(typeof(MapComponent_ContactVenom),"ApplyScratch",new[]{typeof(Pawn),typeof(Thing),typeof(DamageDef),typeof(float),typeof(float),typeof(BodyPartHeight)}),"ScratchEnter",null,"ScratchLeave");
   Patch(h,AccessTools.Method(typeof(Pawn_JobTracker),"StartJob"),"JobStarting","JobStarted",null);
   Patch(h,AccessTools.Method(typeof(JobDriver),"Cleanup"),"JobEnded",null,null);
   Patch(h,AccessTools.Method(typeof(RM_WindCalendarPatches),"Wander_Prefix"),null,"WanderDecision",null);
   Patch(h,AccessTools.Method(typeof(RM_CompSleeper),"Wake"),"WakeBefore","WakeAfter",null);
   Patch(h,AccessTools.Method(typeof(Thing),"TakeDamage",new[]{typeof(DamageInfo)}),"DamageBefore","DamageAfter",null);
   Patch(h,AccessTools.Method(typeof(RM_MapComponent_SmotherClaims),"Mature"),"PayoutBefore","PayoutAfter",null);
   Patch(h,AccessTools.Method(typeof(RM_CompSmotherable),"StartSmotherAt"),null,"ClaimStarted",null);
   Patch(h,AccessTools.Method(typeof(Plant),"PlantCollected"),"PlantHarvested",null,null);
   Patch(h,AccessTools.Method(typeof(Thing),"Notify_RecipeProduced"),null,"RecipeProduced",null);
   Patch(h,AccessTools.Method(typeof(Pawn_FlightTracker),"StartFlyingInternal"),"FlightStarted",null,null);
  }
  private static void Patch(Harmony h,MethodInfo method,string pre,string post,string final)
  {
   try
   {
    if(method==null)throw new MissingMethodException(pre??post??final);
    h.Patch(method,pre==null?null:new HarmonyMethod(typeof(RM_StallFormsObservation),pre),post==null?null:new HarmonyMethod(typeof(RM_StallFormsObservation),post),finalizer:final==null?null:new HarmonyMethod(typeof(RM_StallFormsObservation),final));
    h.Patch(method,postfix:new HarmonyMethod(typeof(RM_StallFormsObservation),nameof(Coverage)),finalizer:new HarmonyMethod(typeof(RM_StallFormsObservation),nameof(ObservedFault)));
   }
   catch(Exception e){InstallErrors.Add((pre??post??final)+": "+e.Message);}
  }
  public static void Coverage(bool __runOriginal){if(Active?.Core.Active==true&&!__runOriginal)Active.Core.Failure="native observation target original was skipped";}
  public static Exception ObservedFault(Exception __exception){if(Active?.Core.Active==true&&__exception!=null)Active.Core.Failure="native observation target threw: "+__exception.GetType().Name;return __exception;}
  public static void HuntEnter(RM_MapComponent_StallHunt __instance,out bool __state)
  {
   __state=Active?.Core.Active==true&&Active.ObservedMap==__instance.map;if(!__state)return;huntDepth++;
   if(Find.TickManager.TicksGame%RM_StallHuntKernel.PassInterval!=0)return;
   var c=Active;c.HuntPasses++;Pawn pawn=null;
   if(c.Roles.TryGetValue("actor",out string id)&&c.Things().TryGetValue(id,out Thing thing))pawn=thing as Pawn;
   c.Event("native_hunt_tick","map",__instance.map.uniqueID,"actor",pawn?.ThingID,"job",pawn?.CurJobDef?.defName,"job_id",pawn?.CurJob?.loadID.ToString(),
    "weather",__instance.map.weatherManager.curWeather?.defName,"enabled",RM_LeaningScrubSettings.stallHuntEnabled,"master",RM_LeaningScrubSettings.modEnabled);
  }
  public static Exception HuntLeave(Exception __exception,bool __state){if(__state)huntDepth--;return __exception;}
  public static void SleeperEnter(RM_MapComponent_SleeperWatch __instance,out bool __state)
  {
   __state=Active?.Core.Active==true&&Active.ObservedMap==__instance.map;if(!__state)return;sleeperDepth++;
   try
   {
    int interval=(int)AccessTools.Field(typeof(RM_MapComponent_SleeperWatch),"Interval").GetRawConstantValue();if(Find.TickManager.TicksGame%interval!=0)return;
    var c=Active;var things=c.Things();c.Roles.TryGetValue("actor",out string a);c.Roles.TryGetValue("stand",out string s);
    if(a!=null&&s!=null&&things.TryGetValue(a,out Thing actor)&&things.TryGetValue(s,out Thing stand)&&actor is Pawn p&&stand.TryGetComp<RM_CompSleeper>() is RM_CompSleeper sleeper)
     c.Event("native_sleeper_tick","map",__instance.map.uniqueID,"actor",a,"stand",s,"in_radius",(p.Position-stand.Position).LengthHorizontalSquared<=sleeper.Props.wakeRadius*sleeper.Props.wakeRadius);
    else c.Event("native_sleeper_tick","map",__instance.map.uniqueID,"actor",a,"stand",s);
   }
   catch(Exception e){Active.Core.Failure="native sleeper clock unreadable: "+e.Message;}
  }
  public static Exception SleeperLeave(Exception __exception,bool __state){if(__state)sleeperDepth--;return __exception;}
  public static void PawnEnter(Pawn ___pawn,out bool __state)
  {
   __state=Active?.Watches(___pawn)==true;if(!__state)return;pawnDepth++;
   if(Find.TickManager.TicksGame%60==0)Active.Event("native_job_tick","actor",___pawn.ThingID,"job",___pawn.CurJobDef?.defName,"job_id",___pawn.CurJob?.loadID.ToString());
  }
  public static Exception PawnLeave(Exception __exception,bool __state){if(__state)pawnDepth--;return __exception;}
  public static void ScratchEnter(out bool __state){__state=Active?.Core.Active==true;if(__state)scratchDepth++;}
  public static Exception ScratchLeave(Exception __exception,bool __state){if(__state)scratchDepth--;return __exception;}
  public static void SmotherEnter(RM_MapComponent_SmotherClaims __instance,out bool __state)
  {
   __state=Active?.Core.Active==true&&Active.ObservedMap==__instance.map;if(!__state)return;smotherDepth++;
   if(Find.TickManager.TicksGame%RM_SmotherKernel.CheckInterval!=0&&Find.TickManager.TicksGame!=int.MaxValue)return;
   var c=Active;c.Roles.TryGetValue("actor",out string actor);c.Roles.TryGetValue("stand",out string stand);
   c.Event("native_smother_tick","actor",actor,"stand",stand,"enabled",RM_LeaningScrubSettings.smotherCraftEnabled,"master",RM_LeaningScrubSettings.modEnabled);
  }
  public static void RippleAfter(RM_MapComponent_Ripple __instance)
  {
   var c=Active;if(c?.Core.Active!=true||c.ObservedMap!=__instance.map||Find.TickManager.TicksGame%RM_RippleKernel.CheckInterval!=0)return;
   if(!c.Roles.TryGetValue("actor",out string actor)||!c.Roles.TryGetValue("prey",out string prey)||!c.Things().TryGetValue(prey,out Thing t)||!(t is Pawn p))return;
   c.RipplePasses++;c.Event("native_ripple_tick","actor",actor,"prey",prey,"weather",__instance.map.weatherManager.curWeather?.defName,
    "moving",p.pather?.Moving==true,"cover",RM_MapComponent_Ripple.OnCover(p),"lee",__instance.InWindbreakLee(p.Position),"hidden",p.IsPsychologicallyInvisible(),
    "ripple",RM_LeaningScrubSettings.rippleEnabled,"lean",RM_MapComponent_Lean.For(__instance.map)?.Applies==true,"windbreak",RM_LeaningScrubSettings.leanWakesEnabled,"body_size",p.BodySize);
  }
  public static Exception SmotherLeave(Exception __exception,bool __state){if(__state)smotherDepth--;return __exception;}
  public static void JobStarting(Pawn ___pawn,Job newJob)
  {
   var c=Active;if(c?.Watches(___pawn)!=true||newJob==null)return;
   if(huntDepth>0&&newJob.def==JobDefOf.PredatorHunt)c.HuntAttempts++;
   c.Event("job_attempt","actor",___pawn.ThingID,"job",newJob.def.defName,"job_id",newJob.loadID.ToString(),"target",newJob.targetA.Thing?.ThingID,
    "natural",huntDepth>0||pawnDepth>0,"source",huntDepth>0?"RM_MapComponent_StallHunt":newJob.jobGiver?.GetType().Name,
    "try_start_flying",newJob.def.tryStartFlying,"keep_flying",newJob.def.ifFlyingKeepFlying);
  }
  public static void JobStarted(Pawn ___pawn,Job newJob)
  {
   var c=Active;if(newJob==null||c?.Watches(___pawn)!=true||___pawn.CurJob!=newJob)return;
   c.Event("job_start","actor",___pawn.ThingID,"job",newJob.def.defName,"job_id",newJob.loadID.ToString(),"target",newJob.targetA.Thing?.ThingID,
    "recipe",newJob.bill?.recipe?.defName,"forced",newJob.playerForced,"try_start_flying",newJob.def.tryStartFlying,"keep_flying",newJob.def.ifFlyingKeepFlying,"flying",newJob.flying,
    "natural",huntDepth>0||pawnDepth>0,"source",huntDepth>0?"RM_MapComponent_StallHunt":newJob.jobGiver?.GetType().Name);
   if(newJob.def==JobDefOf.PredatorHunt&&newJob.targetA.Thing is Pawn prey)
    c.Event("hunt_selection","actor",___pawn.ThingID,"prey",prey.ThingID,"x",prey.Position.x,"z",prey.Position.z,"moving",prey.pather?.Moving==true,
     "hidden",prey.IsPsychologicallyInvisible(),"cover",RM_MapComponent_Ripple.OnCover(prey),"lee",prey.Map.GetComponent<RM_MapComponent_Ripple>().InWindbreakLee(prey.Position),"natural",huntDepth>0);
  }
  public static void JobEnded(JobDriver __instance,JobCondition condition)
  {
   var c=Active;Pawn p=__instance.pawn;if(c?.Watches(p)!=true||__instance.job==null)return;
   c.Event("job_end","actor",p.ThingID,"job",__instance.job.def.defName,"job_id",__instance.job.loadID.ToString(),"condition",condition.ToString());
  }
  public static void WanderDecision(bool __result,object[] __args)
  {
   Pawn pawn=__args[0] as Pawn;Job job=__args[1] as Job;var c=Active;if(c?.Watches(pawn)!=true)return;
   c.Event("wander_decision","actor",pawn.ThingID,"overridden",!__result,"job",job?.def?.defName,"job_id",job?.loadID.ToString(),"natural",pawnDepth>0);
  }
  public sealed class WakeState{public string Old,Disturber;public Map Map;public IntVec3 Cell;public ThingDef Awake;public float Growth;public object Victims;public bool Natural;}
  public static void WakeBefore(RM_CompSleeper __instance,Pawn disturber,out WakeState __state)
  {
   __state=null;var c=Active;Thing t=__instance.parent;if(c?.Watches(t)!=true)return;
   var victims=new List<object>();foreach(Pawn p in t.Map.mapPawns.AllPawnsSpawned)
   {
    bool inside=(p.Position-t.Position).LengthHorizontalSquared<=__instance.Props.wakeRadius*__instance.Props.wakeRadius;
    if(inside)c.Core.Watch(p.ThingID);
    if(inside||c.Watches(p))victims.Add(new Dictionary<string,object>{{"id",p.ThingID},{"grounded",!p.Flying},{"in_radius",inside},{"dead",p.Dead}});
   }
   __state=new WakeState{Old=t.ThingID,Disturber=disturber?.ThingID,Map=t.Map,Cell=t.Position,Awake=__instance.Props.awakeDef,Growth=(t as Plant)?.Growth??1f,Victims=victims,Natural=sleeperDepth>0};
  }
  public static void WakeAfter(WakeState __state)
  {
   if(__state==null||Active?.Core.Active!=true)return;
   var awake=__state.Cell.GetThingList(__state.Map).Where(t=>t.def==__state.Awake).ToList();
   foreach(Thing t in awake)Active.Core.Watch(t.ThingID);
   Active.Event("wake","old_stand",__state.Old,"disturber",__state.Disturber,"awake_stands",awake.Select(t=>t.ThingID).ToArray(),"growth_before",__state.Growth,
    "growth_after",awake.Select(t=>(t as Plant)?.Growth).ToArray(),"victims",__state.Victims,"natural",__state.Natural);
  }
  public static void DamageBefore(Thing __instance,out RM_DamageObservationState __state)
  {
   var c=Active;__state=RM_DamageObservationKernel.Before(c,c?.Core.Id,__instance?.ThingID,c?.Watches(__instance)==true);
  }
  public static void DamageAfter(Thing __instance,DamageInfo dinfo,DamageWorker.DamageResult __result,RM_DamageObservationState __state)
  {
   var c=__state?.Capture as RM_MapComponent_StallFormsObservation;
   if(!RM_DamageObservationKernel.Retains(__state,Active,c?.Core.Active==true,c?.Core.Id))return;
   Pawn source=dinfo.Instigator as Pawn;
   c.Event("damage","target",__state.Target,"source",dinfo.Instigator?.ThingID,"amount",__result?.totalDamageDealt??0,
    "requested",dinfo.Amount,"damage_def",dinfo.Def?.defName,"shared",scratchDepth>0,"wake_scope",sleeperDepth>0,
    "source_job",source?.CurJobDef?.defName,"source_job_id",source?.CurJob?.loadID.ToString());
  }
  public static void PayoutBefore(RM_CompSmotherable comp,out string __state){__state=Active?.Watches(comp.parent)==true?comp.parent.ThingID:null;}
  public static void PayoutAfter(string __state){if(__state!=null)Active?.Event("claim_payout","stand",__state,"natural",smotherDepth>0);}
  public static void ClaimStarted(RM_CompSmotherable __instance,bool __result)
  {
   if(__result&&Active?.Watches(__instance.parent)==true)Active.Event("claim_start","stand",__instance.parent.ThingID,"duration",__instance.FrozenDurationTicks,
    "due",__instance.FrozenDueTick,"valid",__instance.ValidClaim,"production_job",pawnDepth>0);
  }
  public static void PlantHarvested(Plant __instance,Pawn by,PlantDestructionMode plantDestructionMode)
  {
   if(Active?.Watches(by)!=true||!Active.Watches(__instance))return;
   Active.Event("plant_collected","actor",by.ThingID,"plant",__instance.ThingID,"def",__instance.def.defName,"mode",plantDestructionMode.ToString(),
    "harvest_def",__instance.def.plant.harvestedThingDef?.defName,"job",by.CurJobDef?.defName,"job_id",by.CurJob?.loadID.ToString());
  }
  public static void RecipeProduced(Thing __instance,Pawn pawn)
  {
   if(Active?.Watches(pawn)!=true)return;
   Active.Core.Watch(__instance.ThingID);
   Active.Event("recipe_product","actor",pawn.ThingID,"product",__instance.ThingID,"def",__instance.def.defName,"count",__instance.stackCount,
    "recipe",pawn.CurJob?.bill?.recipe?.defName,"job",pawn.CurJobDef?.defName,"job_id",pawn.CurJob?.loadID.ToString());
  }
  public static void FlightStarted(Pawn ___pawn)
  {
   var c=Active;if(c?.Watches(___pawn)!=true||!c.Roles.TryGetValue("actor",out string id)||id!=___pawn.ThingID)return;
   c.Event("flight_start","actor",id,"job",___pawn.CurJobDef?.defName);
   // Observation only: never suppress, redirect or alter native flight. The
   // independently checked grounded bound must make this edge unreachable;
   // if it is ever reached the instrument explicitly refuses its evidence.
   c.Core.Failure="forbidden native flight-start edge observed";
  }
 }
}
