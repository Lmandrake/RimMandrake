// Read-only native callers. No decision/job/resource/settings writer is invoked.
using System;
using System.Collections.Generic;
using System.Globalization;
using System.Linq;
using HarmonyLib;
using RimWorld;
using Verse;
using Verse.AI;
using RimMandrake.EnvironmentalHazards;
namespace RimMandrake.LeaningScrub
{
 // PURE_FIRE_LEDGER_BEGIN
 public sealed class RM_FireObservationLedger
 {
  public readonly List<string> Frames=new List<string>(),Calls=new List<string>();
  public int FrameBound,CallBound,GameDepth,MapDepth;public bool Active,Overflow;public string Failure;
  public void Fail(string why){if(Failure==null)Failure=why;}
  public bool Begin(int frames,int calls){if(Active)return false;Frames.Clear();Calls.Clear();Failure=null;Overflow=false;GameDepth=MapDepth=0;FrameBound=frames;CallBound=calls;Active=frames>0&&calls>0;if(!Active)Fail("positive explicit frame/caller bounds required");return Active;}
  bool Add(List<string> list,int bound,string row){if(!Active)return false;if(list.Count>=bound){Overflow=true;Fail("explicit native capture bound exceeded");return false;}list.Add(row);return true;}
  public bool Frame(string row)=>Add(Frames,FrameBound,row);
  public bool Caller(string row,bool mapRequired=true){if(!Active)return false;if(GameDepth<=0||(mapRequired&&MapDepth<=0)){Fail("caller outside native game/map tick");return false;}return Add(Calls,CallBound,row);}
  public void Stop(){Active=false;}
 }
 // PURE_FIRE_LEDGER_END
 [StaticConstructorOnStartup]
 public static class RM_FireObservation
 {
  static readonly RM_FireObservationLedger ledger=new RM_FireObservationLedger();
  static readonly HashSet<int> ids=new HashSet<int>();static Map map;static Game game;static CellRect rect;
  static Pursuit pursuit;static Spread spread;static int startDepth;
  static string Q(string v)=>RM_RuntimeEvidenceExports.Quote(v);
  static string B(bool b)=>b?"true":"false";
  static string C(IntVec3 c)=>RM_RuntimeEvidenceExports.Cell(c);
  static readonly Func<ulong> rand=(Func<ulong>)Delegate.CreateDelegate(typeof(Func<ulong>),AccessTools.PropertyGetter(typeof(Rand),"StateCompressed"));
  static string N(float v)=>v.ToString("R",CultureInfo.InvariantCulture);
  static string Id(Thing t)=>t==null?"null":Q(t.thingIDNumber.ToString());
  static int Tick=>Find.TickManager.TicksGame;
  static bool Here=>ledger.Active&&Find.CurrentMap==map&&Verse.Current.Game==game;
  static RM_FireObservation()
  {
   var h=new Harmony("mandrake.rm.leaningscrub.fire-observation");
   Patch(h,typeof(TickManager),"DoSingleTick",nameof(GameBegin),nameof(GameEnd),nameof(GameError));
   Patch(h,typeof(RM_MapComponent_FireStamp),"MapComponentTick",nameof(MapBegin),null,nameof(MapEnd));
   Patch(h,typeof(RM_FireWitnessAdapter),nameof(RM_FireWitnessAdapter.Pursue),nameof(PursueBegin),nameof(PursueEnd),nameof(PursueError));
   h.Patch(AccessTools.Method(typeof(RM_MapComponent_WitnessEvidence),"Destination"),postfix:new HarmonyMethod(typeof(RM_FireObservation),nameof(DestinationEnd)));
   Patch(h,typeof(Pawn_MeleeVerbs),nameof(Pawn_MeleeVerbs.TryMeleeAttack),nameof(MeleeBegin),nameof(MeleeEnd),null);
   Patch(h,typeof(RM_MapComponent_FireStamp),"Stomp",nameof(StompBegin),nameof(StompEnd),nameof(StompError));
   Patch(h,typeof(Fire),"TrySpread",nameof(SpreadBegin),nameof(SpreadEnd),nameof(SpreadError));
   h.Patch(AccessTools.Method(typeof(FireUtility),nameof(FireUtility.ChanceToStartFireIn)),postfix:new HarmonyMethod(typeof(RM_FireObservation),nameof(ChanceEnd)));
   Patch(h,typeof(FireUtility),nameof(FireUtility.TryStartFireIn),nameof(StartBegin),nameof(StartEnd),nameof(StartError));
  }
  static void Patch(Harmony h,Type t,string name,string pre,string post,string final)
  {
   HarmonyMethod Method(string n)=>n==null?null:new HarmonyMethod(typeof(RM_FireObservation),n);
   h.Patch(AccessTools.Method(t,name),prefix:Method(pre),postfix:Method(post),finalizer:Method(final));
  }
  public static string Begin(string argument)
  {
   if(ledger.Active)throw new InvalidOperationException("fire capture already active");
   string[] a=(argument??"").Split(';');
   if(a.Length!=4)throw new ArgumentException("use originalNumericPawnIDs;positiveFrames;positiveCalls;x,z,width,height");
   map=Find.CurrentMap;game=Verse.Current.Game;
   if(map==null||game==null)throw new InvalidOperationException("no loaded current game/map");
   ids.Clear();foreach(string s in a[0].Split(',')){if(!int.TryParse(s,out int id)||!ids.Add(id))throw new ArgumentException("numeric unique original pawnIDs required");}
   int[] r=a[3].Split(',').Select(int.Parse).ToArray();
   if(r.Length!=4||r[2]<=0||r[3]<=0)throw new ArgumentException("actual bounded rect required");
   rect=new CellRect(r[0],r[1],r[2],r[3]);if(!rect.Min.InBounds(map)||!rect.Max.InBounds(map))throw new ArgumentException("capture rect outside actual map");
   if(ids.Count==0||!ids.SetEquals(map.mapPawns.AllPawnsSpawned.Where(p=>ids.Contains(p.thingIDNumber)).Select(p=>p.thingIDNumber)))throw new ArgumentException("original pawn census changed");
   if(!ledger.Begin(int.Parse(a[1]),int.Parse(a[2])))throw new ArgumentException(ledger.Failure);
   pursuit=null;spread=null;startDepth=0;return Read();
  }
  static string Pawns()=>"["+string.Join(",",map.mapPawns.AllPawnsSpawned.Where(p=>ids.Contains(p.thingIDNumber)).OrderBy(p=>p.thingIDNumber).Select(p=>
   "{\"id\":"+Id(p)+",\"cell\":"+C(p.Position)+",\"alive\":"+B(!p.Dead)+",\"downed\":"+B(p.Downed)+",\"awake\":"+B(p.Awake())+
   ",\"wild\":"+B(p.Faction==null)+",\"mental\":"+B(p.InMentalState)+",\"marker\":"+B(RM_MapComponent_FireStamp.IsStamper(p))+",\"kind\":"+Q(p.kindDef.defName)+
   ",\"job\":"+Q(p.CurJobDef?.defName)+",\"job_id\":"+Q(p.CurJob?.loadID.ToString())+",\"job_target\":"+Target(p)+"}"))+ "]";
  static string Target(Pawn p){var j=p.CurJob;if(j==null||!j.targetA.IsValid)return "null";return j.targetA.HasThing?Id(j.targetA.Thing):C(j.targetA.Cell);}
  static string Fires()=>"["+string.Join(",",map.listerThings.ThingsOfDef(ThingDefOf.Fire).Where(f=>rect.Contains(f.Position)).OrderBy(f=>f.thingIDNumber).Select(f=>
   "{\"id\":"+Id(f)+",\"cell\":"+C(f.Position)+",\"roofed\":"+B(f.Position.Roofed(map))+",\"outdoors\":"+B(f.Position.GetRoom(map)==null||f.Position.GetRoom(map).PsychologicallyOutdoors)+",\"size\":"+N(((Fire)f).fireSize)+"}"))+"]";
  static string Frame()=>"{\"tick\":"+Tick+",\"map\":"+Q(map.uniqueID.ToString())+",\"pawns\":"+Pawns()+",\"fires\":"+Fires()+"}";
  public static string Snapshot(string originalIDs)
  {
   Map current=Find.CurrentMap;if(current==null)throw new InvalidOperationException("no current map");
   var wanted=new HashSet<int>((originalIDs??"").Split(',').Select(int.Parse));
   // Snapshot has no capture/settings side effect and reads original current identities.
   var old=ids.ToArray();Map prior=map;try{ids.Clear();foreach(int x in wanted)ids.Add(x);map=current;
    if(!ids.SetEquals(map.mapPawns.AllPawnsSpawned.Where(p=>ids.Contains(p.thingIDNumber)).Select(p=>p.thingIDNumber)))throw new InvalidOperationException("snapshot original pawn missing");
    return "{\"tick\":"+Tick+",\"map\":"+Q(map.uniqueID.ToString())+",\"production\":"+RM_RuntimeEvidenceExports.Read()+",\"pawns\":"+Pawns()+"}";
   }finally{map=prior;ids.Clear();foreach(int x in old)ids.Add(x);}
  }
  public static string Read()=>"{\"schema\":1,\"source\":\"native_fire_observation\",\"map\":"+Q(map?.uniqueID.ToString())+",\"active\":"+B(ledger.Active)+",\"overflow\":"+B(ledger.Overflow)+",\"failure\":"+Q(ledger.Failure)+",\"frames\":["+string.Join(",",ledger.Frames)+"],\"calls\":["+string.Join(",",ledger.Calls)+"]}";
  public static string Stop(){ledger.Stop();return Read();}
  static void GameBegin(){if(Here)ledger.GameDepth++;}
  [HarmonyPriority(Priority.Last)] static void GameEnd(){if(!ledger.Active)return;if(Here)ledger.Frame(Frame());else ledger.Fail("loaded game/current map changed during fire capture");}
  static Exception GameError(Exception __exception){if(ledger.Active&&ledger.GameDepth>0)ledger.GameDepth--;if(__exception!=null&&ledger.Active)ledger.Fail("native game tick threw");return __exception;}
  static void MapBegin(RM_MapComponent_FireStamp __instance){if(Here&&__instance.map==map)ledger.MapDepth++;}
  static Exception MapEnd(RM_MapComponent_FireStamp __instance,Exception __exception){if(Here&&__instance.map==map&&ledger.MapDepth>0)ledger.MapDepth--;if(__exception!=null&&Here)ledger.Fail("native stamp map tick threw");return __exception;}
  public sealed class Pursuit {public Pawn Pawn;public bool Destination,HaveDestination;public IntVec3 Cell;public Pawn Maker;public string Melee="null";}
  static void PursueBegin(Pawn p,out Pursuit __state){__state=null;if(!Here||!ids.Contains(p.thingIDNumber))return;if(pursuit!=null)ledger.Fail("nested native pursuit");pursuit=__state=new Pursuit{Pawn=p};}
  [HarmonyPriority(Priority.Last)] static void DestinationEnd(Pawn observer,string kind,IntVec3 cell,Pawn visibleMaker,bool __result){if(pursuit==null||pursuit.Pawn!=observer||kind!="fire")return;pursuit.HaveDestination=true;pursuit.Destination=__result;pursuit.Cell=cell;pursuit.Maker=visibleMaker;}
  public sealed class Melee {public Pursuit Scope;public Thing Target;public IntVec3 AttackerCell,TargetCell;}
  static void MeleeBegin(Pawn_MeleeVerbs __instance,Thing target,out Melee __state)
  {
   __state=null;if(!Here||pursuit==null||__instance.Pawn!=pursuit.Pawn||target==null)return;
   __state=new Melee{Scope=pursuit,Target=target,AttackerCell=__instance.Pawn.Position,TargetCell=target.Position};
  }
  [HarmonyPriority(Priority.Last)] static void MeleeEnd(Melee __state,bool __result)
  {
   if(__state==null)return;
   __state.Scope.Melee="{\"target\":"+Id(__state.Target)+",\"returned\":"+B(__result)+",\"attacker_cell\":"+C(__state.AttackerCell)+",\"target_cell\":"+C(__state.TargetCell)+"}";
  }
  [HarmonyPriority(Priority.Last)] static void PursueEnd(Pursuit __state,bool __result)
  {
   if(__state==null)return;var p=__state.Pawn;
   if(!__state.HaveDestination)ledger.Fail("pursuit never called the native shared destination");
   ledger.Caller("{\"event\":\"pursue\",\"tick\":"+Tick+",\"observer\":"+Id(p)+",\"returned\":"+B(__result)+",\"destination_returned\":"+B(__state.Destination)+",\"destination\":"+(__state.Destination?C(__state.Cell):"null")+",\"visible_maker\":"+Id(__state.Maker)+",\"melee\":"+__state.Melee+",\"job\":"+Q(p.CurJobDef?.defName)+",\"job_target\":"+Target(p)+",\"game_tick\":"+B(ledger.GameDepth>0)+",\"map_tick\":"+B(ledger.MapDepth>0)+"}");
  }
  static Exception PursueError(Pursuit __state,Exception __exception){if(__state!=null)pursuit=null;if(__exception!=null&&__state!=null)ledger.Fail("native pursuit threw");return __exception;}
  public sealed class Stomp {public Thing Fire;public string Before;public IntVec3 Cell;public Pawn Pawn;}
  static string Buildings(IntVec3 c)=>"["+string.Join(",",c.GetThingList(map).Where(t=>t.def.category==ThingCategory.Building&&t.def.useHitPoints).Select(t=>"{\"id\":"+Id(t)+",\"hp\":"+t.HitPoints+"}"))+"]";
  static void StompBegin(Pawn stamper,Thing fire,out Stomp __state){__state=null;if(Here&&fire.Map==map&&stamper.Map==map&&rect.Contains(fire.Position))__state=new Stomp{Fire=fire,Pawn=stamper,Cell=fire.Position,Before=Buildings(fire.Position)};}
  static void StompEnd(Stomp __state){if(__state==null)return;ledger.Caller("{\"event\":\"stomp\",\"tick\":"+Tick+",\"observer\":"+Id(__state.Pawn)+",\"fire\":"+Id(__state.Fire)+",\"cell\":"+C(__state.Cell)+",\"destroyed\":"+B(__state.Fire.Destroyed)+",\"before\":"+__state.Before+",\"after\":"+Buildings(__state.Cell)+",\"game_tick\":"+B(ledger.GameDepth>0)+",\"map_tick\":"+B(ledger.MapDepth>0)+"}");}
  static Exception StompError(Stomp __state,Exception __exception){if(__state!=null&&__exception!=null)ledger.Fail("native stomp threw");return __exception;}
  public sealed class Spread {public Fire Fire;public IntVec3 Cell;public string Rand;public readonly List<string> Candidates=new List<string>(),Starts=new List<string>();}
  [HarmonyPriority(Priority.First)] static void SpreadBegin(Fire __instance,out Spread __state){__state=null;if(!Here||__instance.Map!=map||!rect.Contains(__instance.Position))return;if(spread!=null)ledger.Fail("nested native spread");spread=__state=new Spread{Fire=__instance,Cell=__instance.Position,Rand=rand().ToString(CultureInfo.InvariantCulture)};}
  [HarmonyPriority(Priority.Last)] static void ChanceEnd(IntVec3 c,Map map,float __result){if(spread!=null&&map==RM_FireObservation.map&&startDepth==0)spread.Candidates.Add("{\"cell\":"+C(c)+",\"chance\":"+N(__result)+"}");}
  static void StartBegin(){if(spread!=null)startDepth++;}
  [HarmonyPriority(Priority.Last)] static void StartEnd(IntVec3 c,Map map,Thing instigator,bool __result){if(spread!=null&&map==RM_FireObservation.map)spread.Starts.Add("{\"cell\":"+C(c)+",\"instigator\":"+Id(instigator)+",\"returned\":"+B(__result)+"}");}
  static Exception StartError(Exception __exception){if(spread!=null&&startDepth>0)startDepth--;if(__exception!=null&&spread!=null)ledger.Fail("native ignition threw");return __exception;}
  static void SpreadEnd(Spread __state,bool __runOriginal){if(__state==null)return;ledger.Caller("{\"event\":\"spread\",\"tick\":"+Tick+",\"fire\":"+Id(__state.Fire)+",\"cell\":"+C(__state.Cell)+",\"native_body\":"+B(__runOriginal)+",\"rand_before\":"+Q(__state.Rand)+",\"rand_after\":"+Q(rand().ToString(CultureInfo.InvariantCulture))+",\"candidates\":["+string.Join(",",__state.Candidates)+"],\"starts\":["+string.Join(",",__state.Starts)+"],\"game_tick\":"+B(ledger.GameDepth>0)+"}",false);}
  static Exception SpreadError(Spread __state,Exception __exception){if(__state!=null)spread=null;if(__state!=null&&__exception!=null)ledger.Fail("native spread threw");return __exception;}
 }
}
