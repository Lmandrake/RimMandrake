// Native entry/exit timings only. No clock, speed, job or gameplay writer.
using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Linq;
using System.Reflection;
using System.Threading;
using HarmonyLib;
using Verse;
namespace RimMandrake.LeaningScrub
{
 // PURE_TIMING_LEDGER_BEGIN
 public sealed class RM_ProductionTimingSample
 {
  public string Key,Error;public long Duration;
 }
 public sealed class RM_ProductionTimingLedger
 {
  public readonly List<RM_ProductionTimingSample> Samples=new List<RM_ProductionTimingSample>();
  public volatile bool Active;public bool Overflow;public string Failure;
  public int StartTick,LastTick,TickBound,RowBound,Thread,Depth,Foreign,OtherMaps,Orphans;
  public long StartStamp,LastStamp,RealBound;
  public void Fail(string why){System.Threading.Interlocked.CompareExchange(ref Failure,why,null);}
  public bool Begin(int tick,long stamp,int ticks,int rows,long real,int thread)
  {
   if(Active)return false;Samples.Clear();Failure=null;Overflow=false;Depth=Foreign=OtherMaps=Orphans=0;
   StartTick=LastTick=tick;StartStamp=LastStamp=stamp;TickBound=ticks;RowBound=rows;RealBound=real;Thread=thread;
   Active=tick>=0&&stamp>=0&&ticks>0&&rows>0&&real>0;
   if(!Active)Fail("positive caller tick/sample/real-time bounds required");return Active;
  }
  public long Enter(bool map,int thread,long stamp)
  {
   if(!Active)return -1;
   if(thread!=Thread){System.Threading.Interlocked.Increment(ref Foreign);Fail("foreign-thread component tick");return -1;}
   if(!map){OtherMaps++;return -1;}
   Depth++;return Depth==1?stamp+1:-2;
  }
  public void Leave(string key,long state,long stamp,string error)
  {
   if(!Active||state==-1)return;
   if(state==0){Orphans++;Fail("native finalizer prefix never ran");return;}
   if(Depth<=0){Orphans++;Fail("native scope underflow");return;}
   Depth--;if(state==-2)return;
   if(stamp<state-1){Fail("native monotonic clock went backwards");return;}
   if(Samples.Count>=RowBound){Overflow=true;Fail("caller native sample bound exceeded");Stop();return;}
   Samples.Add(new RM_ProductionTimingSample{Key=key,Duration=stamp-(state-1),Error=error});
   if(error!=null)Fail("native component threw: "+error);
  }
  public bool Expired(int tick,long stamp){if(tick<LastTick||stamp<LastStamp){Fail("native game/monotonic clock went backwards");return true;}LastTick=tick;LastStamp=stamp;return tick-StartTick>=TickBound||stamp-StartStamp>=RealBound;}
  public void Stop(){Active=false;Depth=0;}
 }
 // PURE_TIMING_LEDGER_END
 [StaticConstructorOnStartup]
 public static class RM_ProductionTimingObservation
 {
  const string Id="mandrake.rm.leaningscrub.production-timing";
  static readonly RM_ProductionTimingLedger ledger=new RM_ProductionTimingLedger();
  static readonly Dictionary<string,Type> types=new Dictionary<string,Type>();
  static Map target;static Game game;static bool armed;static int mapId=-1,gameDepth,patched,candidates;static string ended;
  static readonly List<string> failures=new List<string>();
  static RM_ProductionTimingObservation()
  {
   // A paused game still updates its TickManager. The watchdog removes dynamic
   // timers when a caller disappears without Stop; it never advances that game.
   new Harmony(Id+".watch").Patch(AccessTools.Method(typeof(TickManager),nameof(TickManager.TickManagerUpdate)),
    prefix:new HarmonyMethod(typeof(RM_ProductionTimingObservation),nameof(Watch)));
  }
  static void Watch()
  {
   if(!ledger.Active&&!armed)return;
   try
   {
    if(!ledger.Active){End(ledger.Overflow?"overflow":"fault");return;}
    if(Current.Game!=game||target==null||!Find.Maps.Contains(target)){ledger.Fail("original sampled game/map left");End("identity_changed");return;}
    if(ledger.Failure!=null){End("fault");return;}
    if(ledger.Expired(Find.TickManager.TicksGame,Stopwatch.GetTimestamp()))End(ledger.Failure!=null?"fault":Find.TickManager.TicksGame-ledger.StartTick>=ledger.TickBound?"tick_bound":"real_time_bound");
   }
   catch(Exception error){ledger.Fail("watch: "+error.GetType().Name);End("watch_fault");}
  }
  public static string BeginTiming(string argument)
  {
   if(ledger.Active||armed)throw new InvalidOperationException("production timing already active");
   string[] p=(argument??"").Split(';');
   if(p.Length!=3||!int.TryParse(p[0],out int map)||!int.TryParse(p[1],out int ticks)||!int.TryParse(p[2],out int seconds)||ticks<=0||seconds<=0)throw new ArgumentException("use originalMapId;positiveNativeTicks;positiveRealSeconds");
   Map found=Find.Maps.SingleOrDefault(m=>m.uniqueID==map);Game current=Current.Game;
   if(found==null||current==null)throw new InvalidOperationException("original loaded game/map absent");
   int rows=checked(ticks*found.components.Count);long real=checked((long)seconds*Stopwatch.Frequency);
   if(!ledger.Begin(Find.TickManager.TicksGame,Stopwatch.GetTimestamp(),ticks,rows,real,Thread.CurrentThread.ManagedThreadId))throw new InvalidOperationException(ledger.Failure);
   target=found;game=current;armed=true;mapId=map;ended=null;patched=candidates=gameDepth=0;types.Clear();failures.Clear();
   try
   {
    var h=new Harmony(Id);var methods=new HashSet<MethodInfo>();
    foreach(MapComponent c in target.components)
    {
     if(c==null)continue;Type t=c.GetType();types[t.FullName]=t;
     MethodInfo m=t.GetMethod("MapComponentTick",BindingFlags.Public|BindingFlags.Instance,null,Type.EmptyTypes,null);
     if(m!=null&&m.DeclaringType!=typeof(MapComponent)&&!m.IsAbstract)methods.Add(m);
    }
    candidates=methods.Count;
    foreach(var method in methods)
    {
     try{h.Patch(method,prefix:new HarmonyMethod(typeof(RM_ProductionTimingObservation),nameof(Pre)),finalizer:new HarmonyMethod(typeof(RM_ProductionTimingObservation),nameof(Fin)));patched++;}
     catch(Exception e){failures.Add(method.DeclaringType.FullName+": "+e.GetType().Name);}
    }
    h.Patch(AccessTools.Method(typeof(TickManager),nameof(TickManager.DoSingleTick)),prefix:new HarmonyMethod(typeof(RM_ProductionTimingObservation),nameof(TickBegin)),finalizer:new HarmonyMethod(typeof(RM_ProductionTimingObservation),nameof(TickEnd)));
    if(patched==0||failures.Count>0){ledger.Fail("native timing hook coverage incomplete");End("hook_refused");}
    return ReadTiming();
   }
   catch(Exception error){ledger.Fail("native timer setup: "+error.GetType().Name);End("setup_fault");throw;}
  }
  static void TickBegin(){if(ledger.Active&&Current.Game==game)gameDepth++;}
  static Exception TickEnd(Exception __exception)
  {
   if(gameDepth>0)gameDepth--;if(ledger.Active&&__exception!=null)ledger.Fail("native game tick threw: "+__exception.GetType().Name);
   Watch();return __exception;
  }
  static void Pre(MapComponent __instance,out long __state)
  {
   __state=-1;if(!ledger.Active)return;
   try
   {
    if(Current.Game!=game){ledger.Fail("original game changed");return;}
    if(gameDepth<=0){ledger.Fail("component tick outside native DoSingleTick");return;}
    __state=ledger.Enter(__instance!=null&&__instance.map==target,Thread.CurrentThread.ManagedThreadId,Stopwatch.GetTimestamp());
   }
   catch(Exception error){ledger.Fail("timer prefix: "+error.GetType().Name);}
  }
  static Exception Fin(MapComponent __instance,long __state,Exception __exception)
  {
   long stamp=Stopwatch.GetTimestamp();
   try{ledger.Leave(__instance?.GetType().FullName??"null",__state,stamp,__exception?.GetType().FullName);}
   catch(Exception error){ledger.Fail("timer finalizer: "+error.GetType().Name);}
   return __exception; // Never suppress or replace a production exception.
  }
  static void End(string why)
  {
   ledger.Stop();armed=false;ended=why;
   try{new Harmony(Id).UnpatchAll(Id);}
   catch(Exception error){ledger.Fail("native timer cleanup: "+error.GetType().Name);}
   target=null;game=null;gameDepth=0;
  }
  public static string StopTiming(){if(ledger.Active||armed)End(ledger.Active?"caller_stop":ledger.Overflow?"overflow":"fault");return ReadTiming();}
  public static string ReadTiming()
  {
   Watch();var packages=new Dictionary<Assembly,string>();
   foreach(var mod in LoadedModManager.RunningModsListForReading)
    if(mod.assemblies?.loadedAssemblies!=null)foreach(var a in mod.assemblies.loadedAssemblies)if(!packages.ContainsKey(a))packages[a]=mod.PackageId;
   double ms=1000.0/Stopwatch.Frequency;int elapsed=ledger.LastTick-ledger.StartTick;
   var rows=new List<object>();
   foreach(var group in ledger.Samples.GroupBy(s=>s.Key))
   {
    types.TryGetValue(group.Key,out Type type);var times=group.Select(s=>s.Duration*ms).ToArray();
    rows.Add(new Dictionary<string,object>{{"type",group.Key},{"assembly",type?.Assembly.GetName().Name},{"packageId",type!=null&&packages.TryGetValue(type.Assembly,out string pkg)?pkg:type?.Assembly==typeof(MapComponent).Assembly?"ludeon (Assembly-CSharp)":"?"},
     {"calls",times.Length},{"totalMs",times.Sum()},{"maxMs",times.Max()},{"msPerTick",times.Sum()/Math.Max(1,elapsed)},{"samplesMs",times},{"exceptions",group.Where(s=>s.Error!=null).Select(s=>s.Error).ToArray()}});
   }
   return RM_StallFormsObservation.Json(new Dictionary<string,object>{{"schema",1},{"source","native_mapcomponent_timing"},{"map",mapId},{"active",ledger.Active},{"ended",ended},{"tickFrom",ledger.StartTick},{"tick",ledger.LastTick},{"ticksElapsed",elapsed},
    {"declaredTicks",ledger.TickBound},{"sampleBound",ledger.RowBound},{"realSeconds",(Stopwatch.GetTimestamp()-ledger.StartStamp)/(double)Stopwatch.Frequency},{"coverage",ledger.Failure==null&&failures.Count==0?"ok":"degraded"},{"failure",ledger.Failure},{"overflow",ledger.Overflow},
    {"patchedMethods",patched},{"candidateMethods",candidates},{"patchFailures",failures.ToArray()},{"foreignThreadCalls",ledger.Foreign},{"otherMapCalls",ledger.OtherMaps},{"orphanExits",ledger.Orphans},{"components",rows}});
  }
 }
}
