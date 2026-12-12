// Read-only production observations for saved vine-form interactions.
// Records actual calls and original native objects; starts no job or effect.
using System;
using System.Collections;
using System.Collections.Generic;
using System.Linq;
using System.Reflection;
using HarmonyLib;
using RimWorld;
using Verse;
using UnityEngine;
using Verse.AI;
namespace RimMandrake.LeaningScrub
{
 public sealed class RM_MapComponent_VineFormsObservation : MapComponent
 {
  public int Lashes,Rears,Quenches,Longs,Strangles,Weeps,Lures,Sheds,Hoards,Releases,Cleans,Eats,CompletedEats,Harvests,Sows,Bills,Uses,CrownSends,Hauls;
  public string LureCapture;public List<string> LureJobs=new List<string>();
  public RM_MapComponent_VineFormsObservation(Map map):base(map){}
  public override void ExposeData()
  {
   Scribe_Values.Look(ref Lashes,"rmVineFormsObsLashes");Scribe_Values.Look(ref Rears,"rmVineFormsObsRears");
   Scribe_Values.Look(ref Quenches,"rmVineFormsObsQuenches");Scribe_Values.Look(ref Longs,"rmVineFormsObsLongs");
   Scribe_Values.Look(ref Strangles,"rmVineFormsObsStrangles");Scribe_Values.Look(ref Weeps,"rmVineFormsObsWeeps");
   Scribe_Values.Look(ref Hoards,"rmVineFormsObsHoards");Scribe_Values.Look(ref Lures,"rmVineFormsObsLures");Scribe_Values.Look(ref Sheds,"rmVineFormsObsSheds");
   Scribe_Values.Look(ref Releases,"rmVineFormsObsReleases");
   Scribe_Values.Look(ref Cleans,"rmVineFormsObsCleans");
   Scribe_Values.Look(ref Eats,"rmVineFormsObsEats");
   Scribe_Values.Look(ref CompletedEats,"rmVineFormsObsCompletedEats");Scribe_Values.Look(ref LureCapture,"rmVineFormsObsLureCapture");
   Scribe_Values.Look(ref Harvests,"rmVineFormsObsHarvests");
   Scribe_Values.Look(ref Sows,"rmVineFormsObsSows");Scribe_Values.Look(ref Bills,"rmVineFormsObsBills");Scribe_Values.Look(ref Uses,"rmVineFormsObsUses");
   Scribe_Values.Look(ref CrownSends,"rmVineFormsObsCrownSends");Scribe_Values.Look(ref Hauls,"rmVineFormsObsHauls");
   Scribe_Collections.Look(ref LureJobs,"rmVineFormsObsLureJobs",LookMode.Value);if(LureJobs==null)LureJobs=new List<string>();
  }
 }
 [StaticConstructorOnStartup]
 public static class RM_VineFormsObservation
 {
  static readonly List<string> errors=new List<string>();
  [ThreadStatic] static int tickDepth,formsDepth,lashDepth,longDepth,rearDepth,shedDepth,crownDepth;
  [ThreadStatic] static string shedRoot;
  [ThreadStatic] static Pawn worker;
  [ThreadStatic] static ThingComp longComp;
  static RM_MapComponent_StallFormsObservation C=>RM_StallFormsObservation.Active?.Core.Active==true&&RM_StallFormsObservation.Active.Core.Failure==null?RM_StallFormsObservation.Active:null;
  static RM_MapComponent_VineFormsObservation Clock=>Find.CurrentMap?.GetComponent<RM_MapComponent_VineFormsObservation>();
  public static int LashCount=>Clock?.Lashes??0;
  public static int RearCount=>Clock?.Rears??0;
  public static int QuenchCount=>Clock?.Quenches??0;
  public static int LongCount=>Clock?.Longs??0;
  public static int StrangleCount=>Clock?.Strangles??0;
  public static int HoardCount=>Clock?.Hoards??0;
  public static int ReleaseCount=>Clock?.Releases??0;
  public static int CleanCount=>Clock?.Cleans??0;
  public static int FireCount=>Find.CurrentMap?.listerThings.ThingsOfDef(ThingDefOf.Fire).Count??0;
  public static int LureEatCount=>Clock?.Eats??0;
  public static int LureCompletedCount=>Clock?.CompletedEats??0;
  public static int HarvestCount=>Clock?.Harvests??0;
  public static int HaulCount=>Clock?.Hauls??0;
  public static int SowCount=>Clock?.Sows??0;
  public static int BillCount=>Clock?.Bills??0;
  public static int UseCount=>Clock?.Uses??0;
  public static int CrownSendCount=>Clock?.CrownSends??0;
  public static float SwornResearchProgress=>Find.ResearchManager.GetProgress(DefDatabase<ResearchProjectDef>.GetNamed("RM_SwornHedgecraft"));
  public static int SwornMarkCount=>C?.Things().Values.OfType<Pawn>().Where(p=>Watched(p)).Sum(p=>p.health.hediffSet.hediffs.Count(h=>h.def.defName=="RM_SwornSapMarked"))??0;
  public static int WeepCount=>Clock?.Weeps??0;
  public static int LureCount=>Clock?.Lures??0;
  public static int ShedCount=>Clock?.Sheds??0;
  static bool Watched(Thing t)=>C?.Watches(t)==true;
  static object Read(object value,string name)=>AccessTools.Field(value.GetType(),name).GetValue(value);
  static bool Natural=>tickDepth>0;
  static bool OurMap(MapComponent c)=>C!=null&&ReferenceEquals(AccessTools.Field(typeof(MapComponent),"map").GetValue(c),C.ObservedMap);
  static RM_VineFormsObservation()
  {
   var h=new Harmony("mandrake.rm.leaningscrub.vine-form-observation");
   Patch(h,AccessTools.Method(typeof(TickManager),"DoSingleTick"),"TickEnter",null,"TickLeave");
   Patch(h,AccessTools.Method(typeof(RM_MapComponent_VenomvineForms),"MapComponentTick"),"FormsEnter","FormsTick","FormsLeave");
   Patch(h,AccessTools.Method(typeof(RM_MapComponent_TwitcherLash),"MapComponentTick"),"LashEnter","LashTick","LashLeave");
   Patch(h,AccessTools.Method(typeof(Plant),"TickLong"),"PlantLongEnter","PlantLongAfter","PlantLongLeave");
   Patch(h,AccessTools.Method(typeof(Plant),"PlantCollected"),"HarvestBefore","HarvestAfter",null);
   Patch(h,AccessTools.Method(typeof(RM_CompLash),"TryStrike"),"LashBefore","LashAfter",null);
   Patch(h,AccessTools.Method(typeof(RM_CompRearing),"Rear"),"RearBefore","RearAfter",null);
   Patch(h,AccessTools.Method(typeof(RM_MapComponent_VenomvineForms),"SweepRearing"),"RearingEnter",null,"RearingLeave");
   Patch(h,AccessTools.Method(typeof(HediffComp_Invisibility),"BecomeVisible"),"RevealBefore","RevealAfter",null);
   Patch(h,AccessTools.Method(typeof(Messages),"Message",new[]{typeof(Message),typeof(bool)}),null,"MessageAfter",null);
   Patch(h,AccessTools.Method(typeof(RM_CompQuench),"Burst"),"QuenchBefore","QuenchAfter",null);
   Patch(h,AccessTools.Method(typeof(RM_CompHoard),"Sweep"),"HoardBefore","HoardAfter",null);
   Patch(h,AccessTools.Method(typeof(RM_CompHoard),"PostDeSpawn"),"ReleaseBefore","ReleaseAfter",null);
   foreach(Type type in new[]{typeof(RM_CompStrangler),typeof(RM_CompWeeper),typeof(RM_CompLure)})
    Patch(h,AccessTools.Method(type,"CompTickLong"),"CompBefore","CompAfter","CompLeave");
   Patch(h,AccessTools.Method(typeof(RM_FourFormsKernel),"WeepsNow"),null,"WeepDecision",null);
   Patch(h,AccessTools.Method(typeof(FilthMaker),"TryMakeFilth",new[]{typeof(IntVec3),typeof(Map),typeof(ThingDef),typeof(int),typeof(FilthSourceFlags),typeof(bool)}),null,"PoolAttempt",null);
   Patch(h,AccessTools.Method(typeof(RM_FourFormsKernel),"DropsFruit"),null,"FruitDecision",null);
   Patch(h,AccessTools.Method(typeof(RM_MapComponent_VenomvineForms),"Shed"),"ShedBefore","ShedAfter","ShedLeave");
   Patch(h,AccessTools.Method(typeof(RM_LeanKernel),"ShedCells"),null,"ShedCellsAfter",null);
   foreach(MethodInfo method in AccessTools.GetDeclaredMethods(typeof(Pawn_JobTracker)).Where(m=>m.Name=="JobTrackerTick"||m.Name=="JobTrackerTickInterval"))
    Patch(h,method,"WorkerEnter",null,"WorkerLeave");
   Patch(h,AccessTools.Method(typeof(Pawn_JobTracker),"StartJob"),"WorkerEnter",null,"WorkerLeave");
   Patch(h,AccessTools.Method(typeof(JobDriver),"Cleanup"),null,"WorkEnded",null);
   Patch(h,AccessTools.Method(typeof(Filth),"ThinFilth"),"ThinBefore","ThinAfter",null);
   Patch(h,AccessTools.Method(typeof(Thing),"SpawnSetup"),null,"Spawned",null);
   Patch(h,AccessTools.Method(typeof(Thing),"Ingested"),"IngestBefore","IngestAfter",null);
   Patch(h,AccessTools.Method(typeof(ResearchManager),"ResearchPerformed"),"ResearchBefore","ResearchAfter",null);
   Patch(h,AccessTools.Method(typeof(CompUsable),"UsedBy"),"UseBefore","UseAfter",null);
   Patch(h,AccessTools.Method(typeof(RM_MapComponent_CrownMob),"MapComponentTick"),"CrownEnter",null,"CrownLeave");
   Patch(h,AccessTools.Method(typeof(RM_MapComponent_CrownMob),"TrySendToStand"),"CrownBefore","CrownAfter",null);
  }
  static void Patch(Harmony h,MethodInfo method,string pre,string post,string final)
  {
   try
   {
    if(method==null)throw new MissingMethodException(pre??post??final);
    h.Patch(method,pre==null?null:new HarmonyMethod(typeof(RM_VineFormsObservation),pre),post==null?null:new HarmonyMethod(typeof(RM_VineFormsObservation),post),finalizer:final==null?null:new HarmonyMethod(typeof(RM_VineFormsObservation),final));
    h.Patch(method,postfix:new HarmonyMethod(typeof(RM_VineFormsObservation),nameof(Coverage)),finalizer:new HarmonyMethod(typeof(RM_VineFormsObservation),nameof(Fault)));
   }
   catch(Exception e){errors.Add((pre??post??final)+": "+e.Message);}
  }
  static void RecordFault(Exception error)
  {
   // A recorder failure invalidates evidence and cannot abort the native call.
   string why="native vine observer read failed: "+error.GetType().Name;
   var capture=RM_StallFormsObservation.Active;
   if(capture?.Core.Active==true){if(capture.Core.Failure==null)capture.Core.Failure=why;}
   else if(!errors.Contains(why))errors.Add(why);
  }
  public static void Coverage(bool __runOriginal){try{if(C!=null&&!__runOriginal)C.Core.Failure="native vine form observation target skipped";}catch(Exception observationError){RecordFault(observationError);}}
  public static Exception Fault(Exception __exception){if(C!=null&&__exception!=null)C.Core.Failure="native vine form target threw "+__exception.GetType().Name;return __exception;}
  public static void TickEnter(){try{tickDepth++;}catch(Exception observationError){RecordFault(observationError);}}
  public static Exception TickLeave(Exception __exception){tickDepth--;return __exception;}
  public static void FormsEnter(RM_MapComponent_VenomvineForms __instance,out bool __state){__state=default(bool);try{__state=OurMap(__instance);if(__state)formsDepth++;}catch(Exception observationError){RecordFault(observationError);}}
  public static Exception FormsLeave(Exception __exception,bool __state){if(__state)formsDepth--;return __exception;}
  public static void LashEnter(RM_MapComponent_TwitcherLash __instance,out bool __state){__state=default(bool);try{__state=OurMap(__instance);if(__state)lashDepth++;}catch(Exception observationError){RecordFault(observationError);}}
  public static Exception LashLeave(Exception __exception,bool __state){if(__state)lashDepth--;return __exception;}
  public static void FormsTick(RM_MapComponent_VenomvineForms __instance)
  {try{if(OurMap(__instance)&&Natural&&Find.TickManager.TicksGame%15==0)C.Event("native_vine_forms_tick","map",Find.CurrentMap.uniqueID,"master",RM_LeaningScrubSettings.modEnabled);}catch(Exception observationError){RecordFault(observationError);}}
  public static void LashTick(RM_MapComponent_TwitcherLash __instance)
  {try{if(OurMap(__instance)&&Natural&&Find.TickManager.TicksGame%30==0)C.Event("native_lash_tick","map",Find.CurrentMap.uniqueID,"enabled",RM_LeaningScrubSettings.twitcherLashEnabled,"master",RM_LeaningScrubSettings.modEnabled);}catch(Exception observationError){RecordFault(observationError);}}
  public sealed class Before
  {public object Value,Pollution;public int Ready;public string Id,Target,Capture;public bool Natural,Entered;public Pawn Worker;public ThingComp Previous;public Dictionary<string,object> Things;}
  public static void PlantLongEnter(Plant __instance,out Before __state)
  {__state=default(Before);try{
   if(C==null)return;__state=new Before();longDepth++;__state.Entered=true;if(!Watched(__instance))return;
   __state.Id=__instance.ThingID;__state.Value=RM_VineRoomsObservation.Plant(__instance);__state.Natural=Natural;
  }catch(Exception observationError){RecordFault(observationError);}}
  public static void PlantLongAfter(Plant __instance,Before __state)
  {try{
   if(__state?.Id==null||C==null)return;if(__state.Natural)Clock.Longs++;
   C.Event("native_plant_long","plant",__state.Id,"natural",__state.Natural,"before",__state.Value,"after",__instance.Destroyed?null:RM_VineRoomsObservation.Plant(__instance));
  }catch(Exception observationError){RecordFault(observationError);}}
  public static Exception PlantLongLeave(Exception __exception,Before __state){if(__state?.Entered==true)longDepth--;return __exception;}
  public static void LashBefore(RM_CompLash __instance,out Before __state)
  {__state=default(Before);try{__state=Watched(__instance.parent)?new Before{Id=__instance.parent.ThingID,Ready=(int)Read(__instance,"readyTick"),Natural=Natural&&lashDepth>0}:null;}catch(Exception observationError){RecordFault(observationError);}}
  public static void LashAfter(RM_CompLash __instance,Pawn victim,bool __result,Before __state)
  {try{
   if(__state==null||C==null)return;if(__result&&__state.Natural)Clock.Lashes++;
   C.Event("native_lash","plant",__state.Id,"victim",victim?.ThingID,"natural",__state.Natural,"struck",__result,"ready_before",__state.Ready,"ready_after",Read(__instance,"readyTick"));
  }catch(Exception observationError){RecordFault(observationError);}}
  public static void RearBefore(RM_CompRearing __instance,out Before __state)
  {__state=default(Before);try{__state=Watched(__instance.parent)?new Before{Id=__instance.parent.ThingID,Ready=(int)Read(__instance,"rearedUntilTick"),Natural=Natural&&formsDepth>0}:null;}catch(Exception observationError){RecordFault(observationError);}}
  public static void RearAfter(RM_CompRearing __instance,int ticks,bool __result,Before __state)
  {try{
   if(__state==null||C==null)return;if(__state.Natural&&__result)Clock.Rears++;
   C.Event("native_rear","plant",__state.Id,"natural",__state.Natural,"accepted",__result,"ticks",ticks,"until_before",__state.Ready,"until_after",Read(__instance,"rearedUntilTick"));
  }catch(Exception observationError){RecordFault(observationError);}}
  public static void RearingEnter(RM_MapComponent_VenomvineForms __instance,out bool __state)
  {__state=default(bool);try{__state=OurMap(__instance)&&Natural&&formsDepth>0;if(__state)rearDepth++;}catch(Exception observationError){RecordFault(observationError);}}
  public static Exception RearingLeave(Exception __exception,bool __state){if(__state)rearDepth--;return __exception;}
  public static void RevealBefore(HediffComp_Invisibility __instance,out Before __state)
  {__state=default(Before);try{
   Pawn pawn=__instance.parent.pawn;Plant plant=pawn.Spawned?pawn.Position.GetPlant(pawn.Map):null;
   __state=rearDepth>0&&Watched(pawn)&&plant?.TryGetComp<RM_CompRearing>()!=null?new Before{Id=pawn.ThingID,Target=plant.ThingID,Value=pawn.IsPsychologicallyInvisible(),Ready=pawn.mindState.lastBecameVisibleTick,Natural=Natural}:null;
  }catch(Exception observationError){RecordFault(observationError);}}
  public static void RevealAfter(HediffComp_Invisibility __instance,Before __state)
  {try{if(__state!=null&&C!=null)C.Event("native_rearing_reveal","plant",__state.Target,"actor",__state.Id,"natural",__state.Natural,"hidden_before",__state.Value,"visible_before",__state.Ready,"visible_after",__instance.parent.pawn.mindState.lastBecameVisibleTick,"hidden_after",__instance.parent.pawn.IsPsychologicallyInvisible());}catch(Exception observationError){RecordFault(observationError);}}
  public static void MessageAfter(Message msg)
  {try{if(C!=null&&Natural&&rearDepth>0&&msg!=null)C.Event("native_rearing_message","text",msg.text,"message_def",msg.def?.defName,"accepted",Messages.IsLive(msg),"natural",true);}catch(Exception observationError){RecordFault(observationError);}}
  static object Fires(Map map)=>map.listerThings.ThingsOfDef(ThingDefOf.Fire).OfType<Fire>().Select(f=>(object)new Dictionary<string,object>{{"id",f.ThingID},{"at",new[]{f.Position.x,f.Position.z}},{"size",f.fireSize}}).ToArray();
  public static void QuenchBefore(RM_CompQuench __instance,Map map,out Before __state)
  {__state=default(Before);try{__state=Watched(__instance.parent)?new Before{Id=__instance.parent.ThingID,Ready=(int)Read(__instance,"readyTick"),Value=Fires(map),Natural=Natural&&formsDepth>0}:null;}catch(Exception observationError){RecordFault(observationError);}}
  public static void QuenchAfter(RM_CompQuench __instance,Map map,bool __result,Before __state)
  {try{
   if(__state==null||C==null)return;if(__state.Natural&&__result)Clock.Quenches++;
   C.Event("native_quench","plant",__state.Id,"natural",__state.Natural,"accepted",__result,"ready_before",__state.Ready,"ready_after",Read(__instance,"readyTick"),"fires_before",__state.Value,"fires_after",Fires(map));
  }catch(Exception observationError){RecordFault(observationError);}}
  static object Hoard(RM_CompHoard h)
  {
   var seen=(IDictionary)Read(h,"firstSeen");var clocks=new List<object>();foreach(DictionaryEntry p in seen)if(p.Key is Thing t)clocks.Add(new Dictionary<string,object>{{"id",t.ThingID},{"first_seen",p.Value}});
   return new Dictionary<string,object>{{"plant",h.parent.ThingID},{"held",h.GetDirectlyHeldThings().Select(t=>(object)ThingFact(t)).ToArray()},{"clocks",clocks},{"capacity",h.Props.maxHeld}};
  }
  public static void HoardBefore(RM_CompHoard __instance,out Before __state)
  {__state=default(Before);try{__state=Watched(__instance.parent)?new Before{Id=__instance.parent.ThingID,Value=Hoard(__instance),Natural=Natural&&formsDepth>0}:null;}catch(Exception observationError){RecordFault(observationError);}}
  public static void HoardAfter(RM_CompHoard __instance,int now,int growInTicks,bool keepDeadGear,Before __state)
  {try{if(__state!=null&&C!=null){if(__state.Natural)Clock.Hoards++;C.Event("native_hoard","plant",__state.Id,"natural",__state.Natural,"now",now,"grow_in",growInTicks,"keep_gear",keepDeadGear,"before",__state.Value,"after",Hoard(__instance));}}catch(Exception observationError){RecordFault(observationError);}}
  public static void ReleaseBefore(RM_CompHoard __instance,Map map,out Before __state)
  {__state=default(Before);try{__state=C!=null&&ReferenceEquals(C.ObservedMap,map)&&C.Core.Watched.Contains(__instance.parent.ThingID)?new Before{Id=__instance.parent.ThingID,Value=Hoard(__instance),Natural=Natural}:null;}catch(Exception observationError){RecordFault(observationError);}}
  public static void ReleaseAfter(RM_CompHoard __instance,Before __state)
  {try{if(__state!=null&&C!=null){if(__state.Natural)Clock.Releases++;C.Event("native_hoard_release","plant",__state.Id,"natural",__state.Natural,"before",__state.Value,"after",Hoard(__instance));}}catch(Exception observationError){RecordFault(observationError);}}
  public static void CompBefore(ThingComp __instance,out Before __state)
  {__state=default(Before);try{
   __state=new Before{Previous=longComp};longComp=__instance;if(!Watched(__instance.parent))return;
   __state.Id=__instance.parent.ThingID;__state.Natural=Natural&&longDepth>0;__state.Value=RM_VineRoomsObservation.Plant((Plant)__instance.parent);
   if(__instance is RM_CompWeeper weeper)
   {__state.Things=(weeper.Props.poolDef==null?Enumerable.Empty<Thing>():weeper.parent.Map.listerThings.ThingsOfDef(weeper.Props.poolDef)).ToDictionary(t=>t.ThingID,t=>(object)ThingFact(t));__state.Pollution=Pollution(weeper);}
   if(__instance is RM_CompStrangler)foreach(IntVec3 cell in GenAdj.CellsAdjacent8Way(__instance.parent))if(cell.InBounds(__instance.parent.Map))foreach(Thing thing in cell.GetThingList(__instance.parent.Map))if(RM_CompStrangler.IsWrappable(thing))C.Core.Watch(thing.ThingID);
  }catch(Exception observationError){RecordFault(observationError);}}
  public static void CompAfter(ThingComp __instance,Before __state)
  {try{
   if(__state.Id==null||C==null)return;
   string kind=__instance is RM_CompStrangler?"strangler":__instance is RM_CompWeeper?"weeper":"lure";
   if(__state.Natural){if(kind=="strangler")Clock.Strangles++;else if(kind=="weeper")Clock.Weeps++;else Clock.Lures++;}
   C.Event("native_"+kind+"_long","plant",__state.Id,"natural",__state.Natural,"before",__state.Value,"after",RM_VineRoomsObservation.Plant((Plant)__instance.parent));
   int longSequence=C.Core.Events.Count;
   if(__instance is RM_CompWeeper weeper)
   {
    var added=(weeper.Props.poolDef==null?Enumerable.Empty<Thing>():weeper.parent.Map.listerThings.ThingsOfDef(weeper.Props.poolDef)).Where(t=>!__state.Things.ContainsKey(t.ThingID)).ToList();
    foreach(Thing pool in added)C.Core.Watch(pool.ThingID);
    C.Event("native_weeper_effect","plant",__state.Id,"natural",__state.Natural,"long_sequence",longSequence,"pools_before",__state.Things.Values.ToArray(),"pools",added.Select(t=>(object)ThingFact(t)).ToArray(),"pollution_before",__state.Pollution,"pollution_after",Pollution(weeper));
   }
  }catch(Exception observationError){RecordFault(observationError);}}
  public static Exception CompLeave(Exception __exception,Before __state){if(__state!=null)longComp=__state.Previous;return __exception;}
  public static void WeepDecision(bool on,float growth,float minGrowth,double roll,float chance,bool __result)
  {try{if(longComp is RM_CompWeeper comp&&Watched(comp.parent))C.Event("native_weeper_decision","plant",comp.parent.ThingID,"natural",Natural&&longDepth>0,"on",on,"growth",growth,"min_growth",minGrowth,"roll",roll,"chance",chance,"result",__result);}catch(Exception observationError){RecordFault(observationError);}}
  public static void PoolAttempt(IntVec3 c,Map map,ThingDef filthDef,bool __result)
  {try{if(longComp is RM_CompWeeper comp&&Watched(comp.parent)&&filthDef==comp.Props.poolDef)C.Event("native_weeper_pool_attempt","plant",comp.parent.ThingID,"natural",Natural&&longDepth>0,"at",new[]{c.x,c.z},"def",filthDef?.defName,"accepted",__result);if(C!=null&&shedDepth>0)C.Event("native_shed_attempt","plant",shedRoot,"natural",Natural,"accepted",__result,"def",filthDef?.defName,"at",new[]{c.x,c.z});}catch(Exception observationError){RecordFault(observationError);}}
  public static void FruitDecision(bool on,float growth,float minGrowth,int fruitNearby,int cap,bool __result)
  {try{if(longComp is RM_CompLure comp&&Watched(comp.parent))C.Event("native_lure_decision","plant",comp.parent.ThingID,"natural",Natural&&longDepth>0,"on",on,"growth",growth,"min_growth",minGrowth,"nearby",fruitNearby,"cap",cap,"result",__result);}catch(Exception observationError){RecordFault(observationError);}}
  public static void ShedBefore(Vector2 dir,out Before __state)
  {__state=default(Before);try{if(C==null)return;__state=new Before{Entered=true,Natural=Natural&&formsDepth>0};shedDepth++;shedRoot=null;__state.Value=new Dictionary<string,object>{{"direction",new[]{dir.x,dir.y}},{"sources",C.Things().Values.OfType<Plant>().Where(p=>p.TryGetComp<RM_CompShedding>()!=null).Select(p=>(object)PlantFact(p,Find.CurrentMap)).ToArray()}};__state.Things=C.Things().Values.OfType<Filth>().ToDictionary(t=>t.ThingID,t=>(object)ThingFact(t));}catch(Exception observationError){RecordFault(observationError);}}
  public static Exception ShedLeave(Exception __exception,Before __state){if(__state?.Entered==true){shedDepth--;shedRoot=null;}return __exception;}
  public static void ShedCellsAfter(int rootX,int rootZ,float dirX,float dirZ,int length,float cellChance,List<int> outX,List<int> outZ)
  {try{if(C==null||shedDepth<=0)return;var sources=C.Things().Values.OfType<Plant>().Where(p=>p.Position.x==rootX&&p.Position.z==rootZ&&p.TryGetComp<RM_CompShedding>()!=null).ToList();if(sources.Count!=1)throw new InvalidOperationException("native Shedding root ambiguous");shedRoot=sources[0].ThingID;C.Event("native_shed_cells","plant",shedRoot,"natural",Natural,"root",new[]{rootX,rootZ},"direction",new[]{dirX,dirZ},"length",length,"chance",cellChance,"cells",outX.Select((x,i)=>(object)new[]{x,outZ[i]}).ToArray());}catch(Exception observationError){RecordFault(observationError);}}
  public static void ShedAfter(Before __state)
  {try{
   if(__state==null||C==null)return;if(__state.Natural)Clock.Sheds++;
   var after=C.Things().Values.OfType<Filth>().ToList();foreach(var t in after)if(!__state.Things.ContainsKey(t.ThingID))C.Core.Watch(t.ThingID);
   C.Event("native_shedding","natural",__state.Natural,"weather",Find.CurrentMap.weatherManager.curWeather.defName,"input",__state.Value,"before",__state.Things.Values.ToArray(),"after",after.Select(t=>(object)ThingFact(t)).ToArray());
  }catch(Exception observationError){RecordFault(observationError);}}
  public static void WorkerEnter(Pawn ___pawn,out Pawn __state){__state=default(Pawn);try{__state=worker;worker=Watched(___pawn)?___pawn:null;}catch(Exception observationError){RecordFault(observationError);}}
  public static Exception WorkerLeave(Exception __exception,Pawn __state){worker=__state;return __exception;}
  public static void Spawned(Thing __instance,bool respawningAfterLoad)
  {try{
   var c=C;if(c==null||respawningAfterLoad)return;
   if(worker!=null&&(worker.CurJobDef==JobDefOf.Sow||worker.CurJobDef==JobDefOf.Harvest||worker.CurJobDef==JobDefOf.DoBill))
   {
    c.Core.Watch(__instance.ThingID);c.Event("native_work_spawn","actor",worker.ThingID,"job",worker.CurJobDef.defName,"job_id",worker.CurJob.loadID.ToString(),"recipe",worker.CurJob.bill?.recipe?.defName,"thing",ThingFact(__instance));
   }
   if(Natural&&longComp is RM_CompLure lure&&Watched(lure.parent)&&__instance.def==lure.Props.fruitDef)
   {c.Core.Watch(__instance.ThingID);c.Event("native_lure_fruit","plant",lure.parent.ThingID,"natural",longDepth>0,"thing",ThingFact(__instance));}
  }catch(Exception observationError){RecordFault(observationError);}}
  public static void IngestBefore(Thing __instance,Pawn ingester,out Before __state)
  {__state=default(Before);try{__state=Watched(ingester)?new Before{Id=__instance.ThingID,Value=ThingFact(__instance),Natural=Natural}:null;}catch(Exception observationError){RecordFault(observationError);}}
  public static void IngestAfter(Thing __instance,Pawn ingester,float __result,Before __state)
  {try{
   if(__state==null||C==null)return;
   if(__state.Natural&&__result>0&&ingester.CurJobDef==JobDefOf.Ingest&&ingester.CurJob?.playerForced==false&&C.Things().Values.OfType<Plant>().Any(p=>Watched(p)&&p.TryGetComp<RM_CompLure>()?.Props.fruitDef==__instance.def))
   {
    var clock=Clock;if(clock.LureCapture!=C.Core.Id){clock.LureCapture=C.Core.Id;clock.LureJobs.Clear();}
    string job=ingester.CurJob.loadID.ToString();if(!clock.LureJobs.Contains(job))
    {if(clock.LureJobs.Count>=C.Core.EventLimit)C.Core.Failure="native ingestion job observation overflow";else clock.LureJobs.Add(job);}
    clock.Eats++;
   }
   C.Event("native_ingested","actor",ingester.ThingID,"item",__state.Id,"natural",__state.Natural,"nutrition",__result,"before",__state.Value,"job",ingester.CurJobDef?.defName,"job_id",ingester.CurJob?.loadID.ToString(),"forced",ingester.CurJob?.playerForced??false);
  }catch(Exception observationError){RecordFault(observationError);}}
  public static void WorkEnded(JobDriver __instance,JobCondition condition)
  {try{
   if(C==null||!Natural||!Watched(__instance.pawn)||condition!=JobCondition.Succeeded)return;
   if(__instance.job?.def==JobDefOf.Clean)Clock.Cleans++;
   if(__instance.job?.def==JobDefOf.Harvest)Clock.Harvests++;
   if(__instance.job?.def==JobDefOf.HaulToCell)Clock.Hauls++;
   if(__instance.job?.def==JobDefOf.Sow)Clock.Sows++;
   if(__instance.job?.def==JobDefOf.DoBill)Clock.Bills++;
   if(__instance.job?.def?.defName=="UseItem")Clock.Uses++;
   if(__instance.job?.def==JobDefOf.Ingest&&Clock.LureCapture==C.Core.Id&&Clock.LureJobs.Remove(__instance.job.loadID.ToString()))Clock.CompletedEats++;
  }catch(Exception observationError){RecordFault(observationError);}}
  public static void ThinBefore(Filth __instance,out Before __state)
  {__state=default(Before);try{__state=Watched(__instance)&&worker?.CurJobDef==JobDefOf.Clean?new Before{Id=__instance.ThingID,Target=worker.ThingID,Ready=__instance.thickness,Natural=Natural,Capture=C.Core.Id}:null;}catch(Exception observationError){RecordFault(observationError);}}
  public static void ThinAfter(Filth __instance,Before __state)
  {try{if(__state!=null&&C!=null&&C.Core.Id==__state.Capture)C.Event("native_clean_thin","item",__state.Id,"actor",__state.Target,"natural",__state.Natural,"thickness_before",__state.Ready,"thickness_after",__instance.Destroyed?0:__instance.thickness,"destroyed",__instance.Destroyed);}catch(Exception observationError){RecordFault(observationError);}}
  public static void ResearchBefore(out Before __state)
  {__state=default(Before);try{var p=Find.ResearchManager.GetProject();__state=C==null||p==null?null:new Before{Id=p.defName,Value=Find.ResearchManager.GetProgress(p),Natural=Natural};}catch(Exception observationError){RecordFault(observationError);}}
  public static void ResearchAfter(float amount,Pawn researcher,Before __state)
  {try{if(__state!=null&&C!=null&&Watched(researcher)){var p=DefDatabase<ResearchProjectDef>.GetNamed(__state.Id);C.Event("native_research","actor",researcher.ThingID,"natural",__state.Natural,"project",p.defName,"amount",amount,"before",__state.Value,"after",Find.ResearchManager.GetProgress(p),"finished",p.IsFinished,"job",researcher.CurJobDef?.defName,"job_id",researcher.CurJob?.loadID.ToString());}}catch(Exception observationError){RecordFault(observationError);}}
  public static void UseBefore(CompUsable __instance,Pawn p,out Before __state)
  {__state=default(Before);try{if(C!=null&&Watched(p)&&Watched(__instance.parent))__state=new Before{Id=__instance.parent.ThingID,Target=p.ThingID,Capture=C.Core.Id,Natural=Natural&&worker==p,Value=new Dictionary<string,object>{{"item",ThingFact(__instance.parent)},{"health",ThingFact(p)},{"job",p.CurJobDef?.defName},{"job_id",p.CurJob?.loadID.ToString()}}};}catch(Exception observationError){RecordFault(observationError);}}
  public static void UseAfter(CompUsable __instance,Pawn p,Before __state)
  {try{if(__state!=null&&C!=null&&C.Core.Id==__state.Capture)C.Event("native_use_item","item",__state.Id,"actor",__state.Target,"natural",__state.Natural,"before",__state.Value,"destroyed",__instance.parent.Destroyed,"after",ThingFact(p));}catch(Exception observationError){RecordFault(observationError);}}
  public static void CrownEnter(RM_MapComponent_CrownMob __instance,out bool __state)
  {__state=false;try{__state=OurMap(__instance);if(__state)crownDepth++;}catch(Exception observationError){RecordFault(observationError);}}
  public static Exception CrownLeave(Exception __exception,bool __state){if(__state)crownDepth--;return __exception;}
  public static void CrownBefore(Pawn p,Thing stand,out Before __state)
  {__state=null;try{if(C!=null&&Watched(p)&&stand is Plant plant)__state=new Before{Id=plant.ThingID,Target=p.ThingID,Capture=C.Core.Id,Natural=Natural&&crownDepth>0,Value=new Dictionary<string,object>{{"plant",PlantFact(plant,plant.Map)},{"actor",ThingFact(p)}}};}catch(Exception observationError){RecordFault(observationError);}}
  public static void CrownAfter(Pawn p,bool __result,Before __state)
  {try{if(__state!=null&&C!=null&&C.Core.Id==__state.Capture){if(__state.Natural&&__result)Clock.CrownSends++;C.Event("native_crown_send","plant",__state.Id,"actor",__state.Target,"natural",__state.Natural,"accepted",__result,"before",__state.Value,"after",ThingFact(p),"job",p.CurJobDef?.defName,"job_id",p.CurJob?.loadID.ToString(),"target",p.CurJob?.targetA.IsValid==true?(object)new[]{p.CurJob.targetA.Cell.x,p.CurJob.targetA.Cell.z}:null);}}catch(Exception observationError){RecordFault(observationError);}}
  public static Dictionary<string,object> ThingFact(Thing t)
  {
   var row=new Dictionary<string,object>{{"id",t.ThingID},{"def",t.def.defName},{"present",!t.Destroyed},{"spawned",t.Spawned},{"at",new[]{t.PositionHeld.x,t.PositionHeld.z}},
    {"count",t.stackCount},{"hp",t.HitPoints},{"faction",t.Faction?.GetUniqueLoadID()},{"owner",RM_MapComponent_EconomyCapture.Owner(t)},{"compressible",t.def.saveCompressible}};
   if(t.ParentHolder is RM_CompHoard hoard)row["hoard_holder"]=hoard.parent.ThingID;
   if(t.def.category==ThingCategory.Item&&t.def.ingestible!=null&&!(t is Corpse))
   {row["nutrition"]=t.GetStatValue(StatDefOf.Nutrition);row["preferability"]=t.def.ingestible.preferability.ToString();}
   if(t is Filth filth){row["thickness"]=filth.thickness;row["age"]=filth.TicksSinceThickened;row["lifetime"]=filth.DisappearAfterTicks;var litter=t.def.GetModExtension<RM_ThornLitterExtension>();if(litter!=null)row["litter"]=new Dictionary<string,object>{{"damage",litter.damageAmount},{"interval",litter.contactIntervalTicks},{"damage_def",litter.damageDef?.defName}};}
   if(t is Corpse corpse){row["corpse_pawn"]=corpse.InnerPawn.ThingID;row["equipment"]=corpse.InnerPawn.equipment?.AllEquipmentListForReading.Select(e=>e.ThingID).ToArray();row["apparel"]=corpse.InnerPawn.apparel?.WornApparel.Select(e=>e.ThingID).ToArray();}
   if(t is Pawn pawn)
   {
    row["dead"]=pawn.Dead;row["downed"]=pawn.Downed;row["food"]=pawn.needs?.food?.CurLevelPercentage;row["rest"]=pawn.needs?.rest?.CurLevelPercentage;
    row["hidden"]=pawn.IsPsychologicallyInvisible();row["visible_tick"]=pawn.mindState.lastBecameVisibleTick;row["invisible_tick"]=pawn.mindState.lastBecameInvisibleTick;
    row["can_alert"]=pawn.Faction!=Faction.OfPlayer&&(pawn.RaceProps.Humanlike||pawn.HostileTo(Faction.OfPlayer));
    row["animal"]=pawn.RaceProps.Animal;row["predator"]=pawn.RaceProps.predator;row["eats_meat"]=pawn.RaceProps.Eats(FoodTypeFlags.Meat);
    row["body"]=pawn.BodySize;row["grounded"]=!pawn.Flying;row["wild"]=pawn.Faction==null;row["kind"]=pawn.kindDef.defName;
    row["food_eat_threshold"]=pawn.RaceProps.FoodLevelPercentageWantEat;row["food_max"]=pawn.needs?.food?.MaxLevel;
    row["food_max_fall"]=pawn.needs?.food==null?(float?)null:Enum.GetValues(typeof(HungerCategory)).Cast<HungerCategory>().Max(k=>pawn.needs.food.FoodFallPerTickAssumingCategory(k));
    row["work_priorities"]=pawn.workSettings==null?null:DefDatabase<WorkTypeDef>.AllDefsListForReading.Select(w=>(object)new Dictionary<string,object>{{"def",w.defName},{"priority",pawn.workSettings.GetPriority(w)}}).ToArray();
    row["health"]=pawn.health.hediffSet.hediffs.Select(h=>(object)new Dictionary<string,object>{{"id",h.GetUniqueLoadID()},{"def",h.def.defName},{"severity",h.Severity},
     {"remaining",h.TryGetComp<HediffComp_Disappears>()?.ticksToDisappear},{"full",h.TryGetComp<HediffComp_Disappears>()?.disappearsAfterTicks}}).ToArray();
   }
   return row;
  }
  public static void HarvestBefore(Plant __instance,Pawn by,PlantDestructionMode plantDestructionMode,out Before __state)
  {
   __state=null;try
   {if(Watched(__instance)&&Watched(by)&&by.CurJobDef==JobDefOf.Harvest)__state=new Before{Id=__instance.ThingID,Target=by.ThingID,Capture=C.Core.Id,Natural=Natural&&worker==by,Value=new Dictionary<string,object>{{"job_id",by.CurJob.loadID.ToString()},{"growth",__instance.Growth},{"configured_after",__instance.def.plant.harvestAfterGrowth},{"mode",plantDestructionMode.ToString()}}};}
   catch(Exception error){RecordFault(error);}
  }
  public static void HarvestAfter(Plant __instance,Before __state)
  {
   try
   {if(__state!=null&&C!=null&&C.Core.Id==__state.Capture)C.Event("native_harvest_collection","plant",__state.Id,"actor",__state.Target,"natural",__state.Natural,"before",__state.Value,"destroyed",__instance.Destroyed,"growth_after",__instance.Destroyed?(float?)null:__instance.Growth);}
   catch(Exception error){RecordFault(error);}
  }
  static object Pollution(RM_CompWeeper weeper)
  {return GenRadial.RadialCellsAround(weeper.parent.Position,weeper.Props.radius,true).Where(c=>c.InBounds(weeper.parent.Map)).Select(c=>(object)new Dictionary<string,object>{{"at",new[]{c.x,c.z}},{"polluted",weeper.parent.Map.pollutionGrid.IsPolluted(c)}}).ToArray();}
  static object PlantFact(Plant p,Map map)
  {
   var row=new Dictionary<string,object>{{"id",p.ThingID},{"def",p.def.defName},{"at",new[]{p.Position.x,p.Position.z}},{"growth",p.Growth},{"sown",p.sown},
    {"grow_days",p.def.plant.growDays},{"growth_per_tick",AccessTools.PropertyGetter(typeof(Plant),"GrowthPerTick").Invoke(p,null)},{"harvest_after",p.def.plant.harvestAfterGrowth},{"harvest_min",p.def.plant.harvestMinGrowth},{"harvest_def",p.def.plant.harvestedThingDef?.defName},
    {"cut",map.designationManager.DesignationOn(p,DesignationDefOf.CutPlant)!=null},{"harvest",map.designationManager.DesignationOn(p,DesignationDefOf.HarvestPlant)!=null},
    {"sow_available",Command_SetPlantToGrow.IsPlantAvailable(p.def,map)},{"state",RM_VineRoomsObservation.Plant(p)}};
   var hoard=p.TryGetComp<RM_CompHoard>();if(hoard!=null)row["hoard_resources"]=Hoard(hoard);
   var quench=p.TryGetComp<RM_CompQuench>();if(quench!=null)row["quench_min_growth"]=quench.Props.minGrowth;
   var lure=p.TryGetComp<RM_CompLure>();if(lure!=null)
   {
    row["fruit_nearby"]=AccessTools.Method(typeof(RM_CompLure),"FruitNearby").Invoke(lure,new object[]{map});
    row["fruit_nutrition"]=lure.Props.fruitDef.GetStatValueAbstract(StatDefOf.Nutrition);row["fruit_preferability"]=lure.Props.fruitDef.ingestible?.preferability.ToString();row["fruit_compressible"]=lure.Props.fruitDef.saveCompressible;
    var fruit=map.listerThings.ThingsOfDef(lure.Props.fruitDef).ToList();
    row["lure_animals"]=C==null?new object[0]:C.Things().Values.OfType<Pawn>().Where(a=>Watched(a)).Select(a=>(object)new Dictionary<string,object>{{"id",a.ThingID},{"can_eat",a.RaceProps.CanEverEat(lure.Props.fruitDef)},
     {"fruit_reach",fruit.Select(f=>(object)new Dictionary<string,object>{{"id",f.ThingID},{"reachable",a.CanReach(f,PathEndMode.ClosestTouch,Danger.Deadly)}}).ToArray()}}).ToArray();
   }
   var weeper=p.TryGetComp<RM_CompWeeper>();
   if(weeper!=null){row["pollution"]=Pollution(weeper);row["pollution_expected"]=GenRadial.NumCellsInRadius(weeper.Props.radius);}
   var shedding=p.TryGetComp<RM_CompShedding>();
   if(shedding!=null)row["shedding"]=new Dictionary<string,object>{{"min_growth",shedding.Props.minGrowth},{"litter_def",shedding.Props.litterDef?.defName},{"chance",shedding.Props.cellChance}};
   var crown=p.def.GetModExtension<RM_StallMobExtension>();
   if(crown!=null)
   {
    float settle=(crown.settleRadius+1f)*(crown.settleRadius+1f);
    var members=new List<object>();
    foreach(Pawn pawn in map.mapPawns.AllPawnsSpawned.Where(pawn=>pawn.def==crown.mobber))
    {
     bool member=(bool)AccessTools.Method(typeof(RM_MapComponent_CrownMob),"IsMobber").Invoke(null,new object[]{pawn,crown});
     bool idle=(bool)AccessTools.Method(typeof(RM_MapComponent_CrownMob),"IsIdle").Invoke(null,new object[]{pawn});
     bool heading=(bool)AccessTools.Method(typeof(RM_MapComponent_CrownMob),"HeadingTo").Invoke(null,new object[]{pawn,p,settle});
     members.Add(new Dictionary<string,object>{{"id",pawn.ThingID},{"member",member},{"idle",idle},{"heading",heading},{"resident",(pawn.Position-p.Position).LengthHorizontalSquared<=settle},
      {"at",new[]{pawn.Position.x,pawn.Position.z}},{"grounded",!pawn.Flying},{"job",pawn.CurJobDef?.defName},{"job_id",pawn.CurJob?.loadID.ToString()},
      {"target",pawn.CurJob?.targetA.IsValid==true?(object)new[]{pawn.CurJob.targetA.Cell.x,pawn.CurJob.targetA.Cell.z}:null}});
    }
    row["crown"]=new Dictionary<string,object>{{"mobber_def",crown.mobber?.defName},{"cap",crown.maxMobbers},{"draw_radius",crown.drawRadius},{"settle_radius",crown.settleRadius},{"members",members}};
   }
   return row;
  }
  // Investigator may add only originals that already exist in the native map.
  // This grows the bounded recorder, never the game world or any gameplay state.
  public static string Watch(string originals)
  {
   var c=C;if(c==null)return "FAIL no active native vine recorder";
   var all=c.Things();string[] ids=(originals??"").Split(',');
   if(ids.Length==0||ids.Any(id=>string.IsNullOrEmpty(id)||!all.ContainsKey(id)||all[id].MapHeld!=c.ObservedMap))return "FAIL original observation identity absent";
   foreach(string id in ids)if(!c.Core.Watch(id))return "FAIL native object observation overflow";
   c.Event("native_observe_originals","ids",ids);return Snapshot();
  }
  public static string Snapshot()
  {
   Map map=Find.CurrentMap;if(map==null)return "FAIL no current map";
   try
   {
    var capture=map.GetComponent<RM_MapComponent_StallFormsObservation>();var all=capture.Things();var clock=map.GetComponent<RM_MapComponent_VineFormsObservation>();
    var plants=all.Values.OfType<Plant>().Where(p=>p.Spawned&&p.def.defName.Contains("Venomvine")).ToList();
    var metadata=plants.Select(p=>PlantFact(p,map)).ToArray();
    var research=DefDatabase<ResearchProjectDef>.GetNamedSilentFail("RM_SwornHedgecraft");
    var observed=all.Values.Where(t=>capture.Core.Watched.Contains(t.ThingID)||t is Filth||t is Fire||t.def.category==ThingCategory.Item).Select(t=>(object)ThingFact(t)).ToArray();
    var absent=capture.Core.Watched.Where(id=>!all.ContainsKey(id)).ToArray();
    return RM_StallFormsObservation.Json(new Dictionary<string,object>{{"schema",1},{"source","native_vine_forms"},{"map",map.uniqueID},{"tick",Find.TickManager.TicksGame},{"errors",errors},{"assembly_mvid",typeof(RM_VineFormsObservation).Assembly.ManifestModule.ModuleVersionId.ToString()},
     {"filth_scan_ticks",(int)Math.Ceiling((double)map.Area/Math.Ceiling(map.Area*(double)(float)AccessTools.Field(typeof(SteadyEnvironmentEffects),"MapFractionCheckPerTick").GetRawConstantValue()))},{"plants",metadata},{"things",observed},{"absent",absent},{"fires",Fires(map)},{"weather",map.weatherManager.curWeather?.defName},{"biotech",ModsConfig.BiotechActive},
     {"rearing_alert",new Dictionary<string,object>{{"last",Read(map.GetComponent<RM_MapComponent_VenomvineForms>(),"lastRearMessageTick")},{"gap",Read(map.GetComponent<RM_MapComponent_VenomvineForms>(),"RearMessageGap")}}},
     {"counts",new Dictionary<string,object>{{"lash",clock.Lashes},{"rear",clock.Rears},{"quench",clock.Quenches},{"long",clock.Longs},{"harvest",clock.Harvests},{"haul",clock.Hauls},{"sow",clock.Sows},{"bill",clock.Bills},{"use",clock.Uses},{"crown_send",clock.CrownSends},{"hoard",clock.Hoards},{"release",clock.Releases},{"clean",clock.Cleans},{"eat",clock.Eats},{"eat_complete",clock.CompletedEats},{"strangler",clock.Strangles},{"weeper",clock.Weeps},{"lure",clock.Lures},{"shed",clock.Sheds}}},
     {"settings",new Dictionary<string,object>{{"master",RM_LeaningScrubSettings.modEnabled},{"lash",RM_LeaningScrubSettings.twitcherLashEnabled},{"lash_factor",RM_LeaningScrubSettings.twitcherLashDamageFactor},{"lash_recovery_factor",RM_LeaningScrubSettings.twitcherLashRecoveryFactor},{"rearing",RM_LeaningScrubSettings.rearingEnabled},{"rearing_hours",RM_LeaningScrubSettings.rearingHours},{"quench",RM_LeaningScrubSettings.quenchEnabled},{"quench_days",RM_LeaningScrubSettings.quenchRecoveryDays},{"hoard",RM_LeaningScrubSettings.hoardEnabled},{"hoard_hours",RM_LeaningScrubSettings.hoardGrowInHours},{"hoard_gear",RM_LeaningScrubSettings.hoardKeepsDeadGear},{"strangler",RM_LeaningScrubSettings.stranglerEnabled},{"strangler_trim",RM_LeaningScrubSettings.stranglerAutoTrim},{"weeper",RM_LeaningScrubSettings.weeperEnabled},{"pollution",RM_LeaningScrubSettings.weeperPollutes},{"lure",RM_LeaningScrubSettings.lureEnabled},{"shedding",RM_LeaningScrubSettings.sheddingEnabled},{"shedding_length",RM_LeaningScrubSettings.sheddingLength}}},
     {"forms_was_gale",Read(map.GetComponent<RM_MapComponent_VenomvineForms>(),"wasGale")},{"fast_research",DebugSettings.fastResearch},{"research",research==null?null:new Dictionary<string,object>{{"id",research.defName},{"progress",Find.ResearchManager.GetProgress(research)},{"cost",research.Cost},{"finished",research.IsFinished},{"current",Find.ResearchManager.GetProject()?.defName}}}});
   }
   catch(Exception e){return RM_StallFormsObservation.Json(new Dictionary<string,object>{{"schema",1},{"source","native_vine_forms"},{"errors",new[]{e.ToString()}}});}
  }
 }
 // Immutable facts from the real startup constructor, independent of the
 // later dialog WriteSettings path. No action, def or setting is changed.
 public static class RM_DrippingStartupObservation
 {
  static Dictionary<string,object> startup;static int writes;static string failure;
  public static void RecordStartup()
  {
   try
   {
    if(startup!=null)return;
    bool engine=!StaticConstructorOnStartupUtility.coreStaticAssetsLoaded&&new System.Diagnostics.StackTrace(false).GetFrames().Any(f=>f.GetMethod()?.DeclaringType==typeof(StaticConstructorOnStartupUtility)&&f.GetMethod().Name=="CallAll");
    int pid;using(var process=System.Diagnostics.Process.GetCurrentProcess())pid=process.Id;
    var defs=DefDatabase<ThingDef>.AllDefsListForReading.Where(d=>d.plant!=null&&d.HasModExtension<RM_RegrowingHarvestExtension>()).Select(d=>(object)new Dictionary<string,object>{{"id",d.defName},{"after",d.plant.harvestAfterGrowth},{"requested",d.GetModExtension<RM_RegrowingHarvestExtension>().harvestAfterGrowth}}).ToArray();
    startup=new Dictionary<string,object>{{"process",pid},{"engine_startup",engine},{"writes_before",writes},{"master",RM_LeaningScrubSettings.modEnabled},{"regrow",RM_LeaningScrubSettings.drippingRegrowEnabled},{"defs",defs},{"assembly_mvid",typeof(RM_RegrowingHarvest).Assembly.ManifestModule.ModuleVersionId.ToString()}};
   }
   catch(Exception error){failure="native startup capture: "+error.GetType().Name;}
  }
  public static void SettingsWrite()
  {try{writes=checked(writes+1);}catch(Exception error){failure="native settings-write capture: "+error.GetType().Name;}}
  public static string Snapshot()
  {return RM_StallFormsObservation.Json(new Dictionary<string,object>{{"schema",1},{"source","native_dripping_startup"},{"complete",failure==null&&startup!=null},{"failure",failure},{"startup",startup},{"current_writes",writes}});}
 }
}
