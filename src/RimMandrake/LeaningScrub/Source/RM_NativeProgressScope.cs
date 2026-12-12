// Separate opt-in native scheduling scope. No observed gameplay field is set.
// The physical rate/elapsed getters are scaled only inside the real game tick,
// on named originals while their native capture and hands session are alive.
using System;
using System.Collections.Generic;
using System.Globalization;
using System.Linq;
using System.Reflection;
using HarmonyLib;
using RimWorld;
using Verse;
namespace RimMandrake.LeaningScrub
{
 [StaticConstructorOnStartup]
 public static class RM_NativeProgressScope
 {
  sealed class Entry
  {public string Kind,Id;public double Factor;public int OriginAge;public object Full;}
  sealed class Scope
  {public Game Game;public Map Map;public string Session,Capture;public int Start,End;public Dictionary<string,Entry> Entries=new Dictionary<string,Entry>();}
  static Scope active;
  static string lastFailure,ended;
  static readonly List<string> errors=new List<string>();
  [ThreadStatic] static int tickDepth,plantDepth,environmentDepth,hediffDepth;
  static string SessionId
  {
   get
   {
    Type type=AccessTools.TypeByName("JawaBench.BridgeTools.JawaBenchHands");
    MethodInfo getter=type==null?null:AccessTools.PropertyGetter(type,"SessionId");
    return getter?.Invoke(null,null) as string;
   }
  }
  static bool Active()
  {
   if(active==null)return false;
   var c=RM_StallFormsObservation.Active;
   bool ok=RM_ProgressScopeKernel.Open(ReferenceEquals(Current.Game,active.Game),ReferenceEquals(Find.CurrentMap,active.Map),
    SessionId==active.Session,c?.Core.Active==true&&c.Core.Id==active.Capture,active.Start,active.End,Find.TickManager.TicksGame);
   if(!ok){ended="native game/map/session/capture/clock ended";active=null;}
   return ok;
  }
  static bool Take(string kind,string id,out Entry entry)
  {entry=null;return Active()&&active.Entries.TryGetValue(kind+":"+id,out entry);}
  static void Fail(Exception e)
  {
   lastFailure=e.GetType().Name+": "+e.Message;
   if(RM_StallFormsObservation.Active?.Core.Active==true)RM_StallFormsObservation.Active.Core.Failure="native progress scope: "+lastFailure;
   active=null;
  }
  static RM_NativeProgressScope()
  {
   var h=new Harmony("mandrake.rm.leaningscrub.native-progress-scope");
   try
   {
    h.Patch(AccessTools.Method(typeof(TickManager),"DoSingleTick"),prefix:new HarmonyMethod(typeof(RM_NativeProgressScope),nameof(TickEnter)),finalizer:new HarmonyMethod(typeof(RM_NativeProgressScope),nameof(TickLeave)));
    h.Patch(AccessTools.Method(typeof(Plant),"TickLong"),prefix:new HarmonyMethod(typeof(RM_NativeProgressScope),nameof(PlantEnter)),finalizer:new HarmonyMethod(typeof(RM_NativeProgressScope),nameof(PlantLeave)));
    h.Patch(AccessTools.PropertyGetter(typeof(Plant),"GrowthPerTick"),postfix:new HarmonyMethod(typeof(RM_NativeProgressScope),nameof(GrowthAfter)));
    h.Patch(AccessTools.Method(typeof(SteadyEnvironmentEffects),"DoCellSteadyEffects"),prefix:new HarmonyMethod(typeof(RM_NativeProgressScope),nameof(EnvironmentEnter)),finalizer:new HarmonyMethod(typeof(RM_NativeProgressScope),nameof(EnvironmentLeave)));
    h.Patch(AccessTools.PropertyGetter(typeof(Filth),"TicksSinceThickened"),postfix:new HarmonyMethod(typeof(RM_NativeProgressScope),nameof(AgeAfter)));
    h.Patch(AccessTools.Method(typeof(Filth),"ThickenFilth"),postfix:new HarmonyMethod(typeof(RM_NativeProgressScope),nameof(Thickened)));
    h.Patch(AccessTools.Method(typeof(HediffComp_Disappears),"CompPostTick"),prefix:new HarmonyMethod(typeof(RM_NativeProgressScope),nameof(HediffEnter)),finalizer:new HarmonyMethod(typeof(RM_NativeProgressScope),nameof(HediffLeave)));
    h.Patch(AccessTools.PropertyGetter(typeof(HediffComp_Disappears),"TicksLostPerTick"),postfix:new HarmonyMethod(typeof(RM_NativeProgressScope),nameof(LossAfter)));
   }
   catch(Exception e){errors.Add(e.GetType().Name+": "+e.Message);}
  }
  public static string Begin(string request)
  {
   if(Active())return "FAIL native progress scope already active";
   try
   {
    if(errors.Count!=0)throw new InvalidOperationException(string.Join(";",errors));
    var c=RM_StallFormsObservation.Active;Map map=Find.CurrentMap;string session=SessionId;
    if(c?.Core.Active!=true||map==null||string.IsNullOrEmpty(session))throw new InvalidOperationException("actual native capture/hands session absent");
    string[] parts=(request??"").Split('|');
    if(parts.Length!=2||parts[0]!=c.Core.Id)throw new ArgumentException("capture|kind=factor:originalID,...;...");
    int start=Find.TickManager.TicksGame;
    if(start<0||start>int.MaxValue-RM_ProgressScopeKernel.PhaseLimit)throw new InvalidOperationException("native clock has no complete bounded phase");
    var next=new Scope{Game=Current.Game,Map=map,Session=session,Capture=c.Core.Id,Start=start,End=start+RM_ProgressScopeKernel.PhaseLimit};
    var things=c.Things();
    foreach(string group in parts[1].Split(';'))
    {
     string[] pair=group.Split('=');string[] fields=pair.Length==2?pair[1].Split(':'):new string[0];
     if(pair.Length!=2||fields.Length!=2||!double.TryParse(fields[0],NumberStyles.Float,CultureInfo.InvariantCulture,out double factor))throw new ArgumentException("kind=factor:originalID,...");
     RM_ProgressScopeKernel.Factor(factor);string kind=pair[0];
     foreach(string id in fields[1].Split(','))
     {
      var entry=new Entry{Kind=kind,Id=id,Factor=factor};
      if(kind=="growth")
      {
       if(!c.Core.Watched.Contains(id)||!things.TryGetValue(id,out Thing thing)||!(thing is Plant plant)||plant.Map!=map)throw new ArgumentException("original watched plant absent");
       float original=(float)AccessTools.PropertyGetter(typeof(Plant),"GrowthPerTick").Invoke(plant,null);
       if(!(original>0f))throw new InvalidOperationException("native uncompressed plant growth is not positive");
       RM_ProgressScopeKernel.Growth(original,factor);entry.Full=plant.def.plant.growDays*60000d;
      }
      else if(kind=="filth")
      {
       if(!c.Core.Watched.Contains(id)||!things.TryGetValue(id,out Thing thing)||!(thing is Filth filth)||filth.Map!=map||filth.DisappearAfterTicks<=0)throw new ArgumentException("original naturally expiring watched filth absent");
       entry.OriginAge=filth.TicksSinceThickened;entry.Full=filth.DisappearAfterTicks;
       RM_ProgressScopeKernel.Age(entry.OriginAge,RM_ProgressScopeKernel.PhaseLimit,factor);
      }
      else if(kind=="hediff")
      {
       var matches=things.Values.OfType<Pawn>().Where(p=>c.Core.Watched.Contains(p.ThingID)).SelectMany(p=>p.health.hediffSet.hediffs).Where(hd=>hd.GetUniqueLoadID()==id).ToList();
       if(matches.Count!=1||!(matches[0] is HediffWithComps marked)||marked.TryGetComp<HediffComp_Disappears>()==null)throw new ArgumentException("original watched pawn timed condition absent");
       var disappearing=marked.TryGetComp<HediffComp_Disappears>();entry.Full=disappearing.disappearsAfterTicks;
       RM_ProgressScopeKernel.Loss(disappearing.TicksLostPerTick,factor);
      }
      else throw new ArgumentException("only growth,filth,hediff scopes exist");
      string key=kind+":"+id;if(string.IsNullOrEmpty(id)||next.Entries.ContainsKey(key))throw new ArgumentException("duplicate/missing original scope ID");next.Entries.Add(key,entry);
     }
    }
    if(next.Entries.Count==0)throw new ArgumentException("no original progress scope");
    active=next;lastFailure=null;ended=null;
    c.Event("native_progress_begin","capture",next.Capture,"session",session,"from",next.Start,"until",next.End,
     "entries",next.Entries.Values.Select(e=>(object)new Dictionary<string,object>{{"kind",e.Kind},{"id",e.Id},{"factor",e.Factor},{"full",e.Full},{"origin_age",e.OriginAge}}).ToArray());
    return Read();
   }
   catch(Exception e){lastFailure=e.GetType().Name+": "+e.Message;active=null;return Read();}
  }
  public static string Read()
  {
   bool on=Active();return RM_StallFormsObservation.Json(new Dictionary<string,object>{{"schema",1},{"source","native_progress_scope"},{"active",on},{"complete",errors.Count==0&&lastFailure==null},
    {"failure",lastFailure},{"ended",ended},{"errors",errors},{"tick",Find.TickManager.TicksGame},{"capture",active?.Capture},{"session",active?.Session},{"from",active?.Start},{"until",active?.End},
    {"entries",active?.Entries.Values.Select(e=>(object)new Dictionary<string,object>{{"kind",e.Kind},{"id",e.Id},{"factor",e.Factor},{"full",e.Full},{"origin_age",e.OriginAge}}).ToArray()}});
  }
  public static string Stop(){active=null;ended="explicit stop; computed values restored";return Read();}
  public static void TickEnter(){tickDepth++;}
  public static Exception TickLeave(Exception __exception){tickDepth--;if(__exception!=null)Fail(__exception);return __exception;}
  public static void PlantEnter(){plantDepth++;}
  public static Exception PlantLeave(Exception __exception){plantDepth--;if(__exception!=null)Fail(__exception);return __exception;}
  public static void EnvironmentEnter(){environmentDepth++;}
  public static Exception EnvironmentLeave(Exception __exception){environmentDepth--;if(__exception!=null)Fail(__exception);return __exception;}
  public static void HediffEnter(){hediffDepth++;}
  public static Exception HediffLeave(Exception __exception){hediffDepth--;if(__exception!=null)Fail(__exception);return __exception;}
  public static void GrowthAfter(Plant __instance,ref float __result)
  {
   if(tickDepth<=0||plantDepth<=0||!Take("growth",__instance.ThingID,out Entry entry))return;
   try{float original=__result;__result=RM_ProgressScopeKernel.Growth(original,entry.Factor);RM_StallFormsObservation.Active.Event("native_progress_growth","id",entry.Id,"factor",entry.Factor,"original",original,"scaled",__result);}
   catch(Exception e){Fail(e);}
  }
  public static void AgeAfter(Filth __instance,ref int __result)
  {
   if(tickDepth<=0||environmentDepth<=0||!Take("filth",__instance.ThingID,out Entry entry))return;
   try{int original=__result;if(original<entry.OriginAge)throw new InvalidOperationException("native filth clock reset without observed ThickenFilth");__result=RM_ProgressScopeKernel.Age(entry.OriginAge,original-entry.OriginAge,entry.Factor);RM_StallFormsObservation.Active.Event("native_progress_age","id",entry.Id,"factor",entry.Factor,"original",original,"scaled",__result,"full",__instance.DisappearAfterTicks);}
   catch(Exception e){Fail(e);}
  }
  public static void Thickened(Filth __instance){if(Take("filth",__instance.ThingID,out Entry entry)){entry.OriginAge=__instance.TicksSinceThickened;RM_StallFormsObservation.Active.Event("native_progress_thickened","id",entry.Id,"origin_age",entry.OriginAge);}}
  public static void LossAfter(HediffComp_Disappears __instance,ref int __result)
  {
   if(tickDepth<=0||hediffDepth<=0||!Take("hediff",__instance.parent.GetUniqueLoadID(),out Entry entry))return;
   try{int original=__result;__result=RM_ProgressScopeKernel.Loss(original,entry.Factor);RM_StallFormsObservation.Active.Event("native_progress_loss","id",entry.Id,"factor",entry.Factor,"original",original,"scaled",__result,"full",__instance.disappearsAfterTicks);}
   catch(Exception e){Fail(e);}
  }
 }
}
