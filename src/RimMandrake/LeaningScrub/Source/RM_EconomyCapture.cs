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
 // Investigator-only observation. No jobs, settings, resources, clocks, or game saves are written here.
 public sealed class RM_MapComponent_EconomyCapture : MapComponent
 {
  public Map CapturedMap=>map;
  public RM_EconomyCaptureKernel Core=new RM_EconomyCaptureKernel();
  public List<string> Actors=new List<string>(), Required=new List<string>();
  public string Before;
  public int Reloads;
  private readonly Dictionary<string,Thing> transient=new Dictionary<string,Thing>();
  public static bool ObserveItem(Thing t)=>t!=null&&RM_EconomyCaptureKernel.ObserveItem(t.def.category==ThingCategory.Item,t.def.saveCompressible);
  private void RequireIdentity(ThingDef def)
  {
   if(def==null)Core.Failure="required observed resource def is absent";
   else if(def.saveCompressible)Core.Failure="observed resource cannot retain native ThingID across save: "+def.defName;
  }
  private void ValidateScope(Dictionary<string,Thing> things)
  {
   foreach(string name in new[]{"RM_SmotherBlanket","RM_DeadVenomvine","RM_FuzzFiber","RM_SweetlineWool","RM_VisslerArm"})
    RequireIdentity(DefDatabase<ThingDef>.GetNamedSilentFail(name));
   foreach(string id in Actors)if(things.TryGetValue(id,out Thing t))
   {
    RequireIdentity(t.def);
    var coat=t.TryGetComp<CompShearable>();if(coat!=null)RequireIdentity(coat.Props.woolDef);
    var bank=t.TryGetComp<RM_CompSweetlineStation>();if(bank!=null)RequireIdentity(bank.Props.woolThing);
    var fuel=t.TryGetComp<CompRefuelable>();
    if(fuel?.Props.fuelFilter!=null)foreach(ThingDef allowed in fuel.Props.fuelFilter.AllowedThingDefs)RequireIdentity(allowed);
   }
  }
  public RM_MapComponent_EconomyCapture(Map map):base(map){}
  public string Begin(string argument)
  {
   string[] p=(argument??"").Split(';');
   if(p.Length!=3)return "FAIL use captureId,eventLimit,objectLimit;actorThingIds;requiredFamilies";
   string[] head=p[0].Split(',');
   if(head.Length!=3||!int.TryParse(head[1],out int events)||!int.TryParse(head[2],out int objects))return "FAIL capture header";
   if(RM_EconomyCapture.Active!=null&&RM_EconomyCapture.Active!=this&&RM_EconomyCapture.Active.Core.Active)return "FAIL another map has an active capture";
   if(!Core.Begin(head[0],events,objects))return "FAIL invalid request or capture already active";
   Actors=p[1].Split(',').Where(s=>!string.IsNullOrEmpty(s)).Distinct().ToList();
   Required=p[2].Split(',').Where(s=>!string.IsNullOrEmpty(s)).Distinct().ToList();Reloads=0;transient.Clear();
   RM_EconomyCapture.Active=this;
   var things=Things();
   foreach(string id in Actors)if(!things.ContainsKey(id))Core.Failure="selected holder absent: "+id;
   foreach(Thing t in things.Values)if(ObserveItem(t))Core.Watch(t.ThingID);
   Before=Snapshot(things);return Read();
  }
  public Dictionary<string,Thing> Things()
  {
   var all=new List<Thing>();ThingOwnerUtility.GetAllThingsRecursively(map,ThingRequest.ForGroup(ThingRequestGroup.Everything),all);
   var result=new Dictionary<string,Thing>();
   foreach(Thing t in all)if(t!=null&&!t.Destroyed)
   {
    if(result.TryGetValue(t.ThingID,out Thing prior)&&prior!=t)Core.Failure="duplicate actual ThingID: "+t.ThingID;
    result[t.ThingID]=t;
   }
   foreach(var pair in transient)if(!pair.Value.Destroyed&&!result.ContainsKey(pair.Key))result[pair.Key]=pair.Value;
   return result;
  }
  public void Watch(Thing t)
  {
   if(!ObserveItem(t)||!Core.Active||Core.Failure!=null)return;
   if(Core.Watch(t.ThingID))transient[t.ThingID]=t;
  }
  public bool Watches(Thing t)=>t!=null&&Core.Active&&Core.Watched.Contains(t.ThingID);
  public bool Selects(Thing t)=>t!=null&&Core.Active&&Actors.Contains(t.ThingID);
  public void Event(string kind,string id,double amount,string owner=null,string reason=null)
  {
   if(!Core.Active||Core.Failure!=null||(amount==0&&kind!="transfer"&&kind!="resource_owner"))return;
   int sequence=Core.Events.Count+1;
   Core.Append("{\"sequence\":"+sequence+",\"tick\":"+Find.TickManager.TicksGame+",\"kind\":"+Q(kind)+",\"id\":"+Q(id)
    +",\"amount\":"+N(amount)+",\"owner\":"+Q(owner)+",\"reason\":"+Q(reason)+"}");
  }
  public string Snapshot(Dictionary<string,Thing> things)
  {
   ValidateScope(things);
   var rows=new List<string>();
   foreach(string id in Core.Watched)
    if(things.TryGetValue(id,out Thing t)&&!t.Destroyed&&t.stackCount>0)
    {
     if(!ObserveItem(t))Core.Failure="observed item became save-compressible: "+id;
     rows.Add(Row(id,t.def.defName,t.stackCount,Owner(t),null,null,new[]{"stackCount"},t.def.defName=="RM_VisslerArm"?"arms":"items","{}"));
    }
   foreach(string id in Actors)if(things.TryGetValue(id,out Thing t))rows.AddRange(Resources(t));
   if(rows.Count>Core.ObjectLimit)Core.Failure="snapshot object overflow";
   return "{\"tick\":"+Find.TickManager.TicksGame+",\"map\":"+map.uniqueID+",\"objects\":["+string.Join(",",rows)+"]}";
  }
  public static string Owner(Thing t)
  {
   if(t.ParentHolder is Pawn_CarryTracker carry)return "carry:"+carry.pawn.ThingID;
   if(t.ParentHolder is Pawn_InventoryTracker inventory)return "inventory:"+inventory.pawn.ThingID;
   if(t.ParentHolder is Thing holder)return "holder:"+holder.ThingID;
   return t.Faction!=null?"faction:"+t.Faction.GetUniqueLoadID():"map:"+(t.MapHeld?.uniqueID.ToString()??"detached");
  }
  public static string FactionOwner(Thing t)=>t.Faction?.GetUniqueLoadID();
  private static string Q(string v)=>RM_EconomyCaptureKernel.Quote(v);
  private static string N(double v)=>v.ToString("R",CultureInfo.InvariantCulture);
  public static string Row(string id,string def,double count,string owner,long? due,double? fraction,string[] fields,string family,string meta)
  {
   return "{\"id\":"+Q(id)+",\"def\":"+Q(def)+",\"count\":"+N(count)+",\"owner\":"+Q(owner)+",\"due\":"+(due.HasValue?due.Value.ToString():"null")
    +",\"fraction\":"+(fraction.HasValue?N(fraction.Value):"null")+",\"fields\":["+string.Join(",",fields.Select(Q))+"]"
    +",\"family\":"+Q(family)+",\"meta\":"+meta+"}";
  }
  public static string ArmId(Pawn p,Hediff_MissingPart wound)=>p.ThingID+":arm:"+wound.GetUniqueLoadID();
  internal static readonly FieldInfo Parts=AccessTools.Field(typeof(RM_CompNativeEcology),"shedParts"), Times=AccessTools.Field(typeof(RM_CompNativeEcology),"shedAt"),Wounds=AccessTools.Field(typeof(RM_CompNativeEcology),"shedWounds");
  private static readonly FieldInfo ClaimStart=AccessTools.Field(typeof(RM_CompSmotherable),"smotherStartTick"),ClaimSchedule=AccessTools.Field(typeof(RM_CompSmotherable),"smotherScheduledTicks");
  public static IEnumerable<string> Resources(Thing t)
  {
   string owner=FactionOwner(t);
   var claim=t.TryGetComp<RM_CompSmotherable>();
   if(claim?.Smothered==true)
    yield return Row(t.ThingID+":claim",t.def.defName,1,owner,claim.FrozenDueTick,null,
     new[]{"rmSmotherStartTick","rmSmotherDurationTicks","rmSmotherScheduledTicks","rmSmotherDueTick"},"claims",
     "{\"start\":"+ClaimStart.GetValue(claim)+",\"duration\":"+claim.FrozenDurationTicks+",\"scheduled_duration\":"+ClaimSchedule.GetValue(claim)+",\"proof_clock_scale\":"+N(RM_CompSmotherable.ProofClockScale)+",\"valid\":"+(claim.ValidClaim?"true":"false")+"}");
   var coat=t.TryGetComp<CompShearable>();
   if(coat!=null)yield return Row(t.ThingID+":coat",t.def.defName,1,owner,null,coat.Fullness,new[]{"woolGrowth"},"coat","{}");
   var bank=t.TryGetComp<RM_CompSweetlineStation>();
   if(bank!=null)yield return Row(t.ThingID+":bank",t.def.defName,1,owner,null,bank.FeltStore,new[]{"rmSweetlineFeltStore"},"bank","{}");
   var arms=t.TryGetComp<RM_CompNativeEcology>();
   if(arms?.Props.finiteArms==true&&t is Pawn p)
   {
    var indices=(List<int>)Parts.GetValue(arms);var times=(List<long>)Times.GetValue(arms);var wounds=(List<Hediff_MissingPart>)Wounds.GetValue(arms);
    if(indices.Count!=times.Count||indices.Count!=wounds.Count)throw new InvalidOperationException("arm capture fields disagree");
    for(int i=0;i<indices.Count;i++)
    {
     if(wounds[i]==null)throw new InvalidOperationException("arm capture lost original wound identity");
     yield return Row(ArmId(p,wounds[i]),t.def.defName,1,owner,times[i]+RM_EcologyKernel.SeasonTicks,null,
      new[]{"rmShedParts","rmShedAt","rmShedWounds"},"arms","{\"part\":"+indices[i]+",\"shed_at\":"+times[i]+",\"wound\":"+Q(wounds[i].GetUniqueLoadID())
      +",\"missing\":"+(p.health.hediffSet.hediffs.Contains(wounds[i])?"true":"false")+"}");
    }
   }
   var ledger=t.TryGetComp<RM_CompMaterialFuel>();var fuel=t.TryGetComp<CompRefuelable>();
   if(ledger!=null&&fuel!=null)
   {
    string segments=string.Join(",",ledger.Credits.Select(c=>"{\"material\":"+Q(c.Material)+",\"remaining\":"+N(c.Remaining)+",\"units\":"+N(c.UnitsPerItem)+",\"premium\":"+(c.Premium?"true":"false")+"}"));
    yield return Row(t.ThingID+":fuel",t.def.defName,1,owner,null,fuel.Fuel,new[]{"fuel","rmMaterialFuelCredits","rmFuelBurnedSinceHeat","rmPremiumBurnedSinceHeat","rmFuelClippedCredit"},"fuel",
     "{\"segments\":["+segments+"],\"valid\":"+(RM_FuelKernel.Valid(ledger.Credits,fuel.Fuel)?"true":"false")+"}");
   }
  }
  public string Read()
  {
   string after,excluded="[]";
   try
   {
    var things=Things();after=Snapshot(things);
    excluded="["+string.Join(",",things.Values.Where(t=>t.def.category==ThingCategory.Item&&t.def.saveCompressible).Select(t=>t.def.defName).Distinct().OrderBy(n=>n).Select(Q))+"]";
   }
   catch(Exception e){Core.Failure="snapshot unreadable: "+e.Message;after="null";}
   return "{\"schema\":1,\"source\":\"production\",\"capture\":"+Q(Core.Id)+",\"active\":"+(Core.Active?"true":"false")
    +",\"complete\":"+(Core.Failure==null?"true":"false")+",\"failure\":"+Q(Core.Failure)+",\"reloads\":"+Reloads+",\"required\":["+string.Join(",",Required.Select(Q))+"]"
    +",\"scope\":{\"items\":\"all_noncompressible_map_and_held_items\",\"excluded_compressible_defs\":"+excluded+"}"
    +",\"before\":"+(Before??"null")+",\"after\":"+after+",\"events\":["+string.Join(",",Core.Events)+"]}";
  }
  public override void ExposeData()
  {
   Scribe_Values.Look(ref Core.Active,"rmEconomyCaptureActive");Scribe_Values.Look(ref Core.Id,"rmEconomyCaptureId");Scribe_Values.Look(ref Core.Failure,"rmEconomyCaptureFailure");
   Scribe_Values.Look(ref Core.EventLimit,"rmEconomyEventLimit");Scribe_Values.Look(ref Core.ObjectLimit,"rmEconomyObjectLimit");Scribe_Values.Look(ref Before,"rmEconomyBefore");Scribe_Values.Look(ref Reloads,"rmEconomyReloads");
   Scribe_Collections.Look(ref Core.Events,"rmEconomyEvents",LookMode.Value);Scribe_Collections.Look(ref Core.Watched,"rmEconomyWatched",LookMode.Value);
   Scribe_Collections.Look(ref Actors,"rmEconomyActors",LookMode.Value);Scribe_Collections.Look(ref Required,"rmEconomyRequired",LookMode.Value);
   if(Scribe.mode==LoadSaveMode.PostLoadInit)
   {
    Core.Events=Core.Events??new List<string>();Core.Watched=Core.Watched??new List<string>();Actors=Actors??new List<string>();Required=Required??new List<string>();
    if(Core.Active){Reloads++;RM_EconomyCapture.Active=this;}
   }
  }
  public override void MapRemoved(){if(RM_EconomyCapture.Active==this)RM_EconomyCapture.Active=null;transient.Clear();base.MapRemoved();}
 }

 [StaticConstructorOnStartup]
 public static class RM_EconomyCapture
 {
  public static RM_MapComponent_EconomyCapture Active;
  [ThreadStatic] private static int ingestDepth;
  public static string Begin(string request)=>Find.CurrentMap==null?"FAIL no current map":Find.CurrentMap.GetComponent<RM_MapComponent_EconomyCapture>().Begin(request);
  public static string Read()=>Find.CurrentMap==null?"FAIL no current map":Find.CurrentMap.GetComponent<RM_MapComponent_EconomyCapture>().Read();
  public static string Stop()
  {
   if(Find.CurrentMap==null)return "FAIL no current map";var c=Find.CurrentMap.GetComponent<RM_MapComponent_EconomyCapture>();c.Core.Stop();if(Active==c)Active=null;return c.Read();
  }
  private static RM_MapComponent_EconomyCapture Capture(Thing t)=>Active?.Core.Active==true&&t!=null&&(Active.Watches(t)||Active.Selects(t)||t.MapHeld==Active.CapturedMap&&RM_MapComponent_EconomyCapture.ObserveItem(t))?Active:null;
  static RM_EconomyCapture()
  {
   var h=new Harmony("mandrake.rm.leaningscrub.economy-capture");
   h.Patch(AccessTools.Method(typeof(GenSpawn),"Spawn",new[]{typeof(Thing),typeof(IntVec3),typeof(Map),typeof(Rot4),typeof(WipeMode),typeof(bool),typeof(bool)}),postfix:new HarmonyMethod(typeof(RM_EconomyCapture),nameof(Spawned)));
   h.Patch(AccessTools.Method(typeof(Thing),"Ingested"),prefix:new HarmonyMethod(typeof(RM_EconomyCapture),nameof(IngestBefore)),finalizer:new HarmonyMethod(typeof(RM_EconomyCapture),nameof(IngestFinally)));
   h.Patch(AccessTools.Method(typeof(Thing),"SplitOff"),prefix:new HarmonyMethod(typeof(RM_EconomyCapture),nameof(CountBefore)),postfix:new HarmonyMethod(typeof(RM_EconomyCapture),nameof(Split)));
   h.Patch(AccessTools.Method(typeof(Thing),"TryAbsorbStack"),prefix:new HarmonyMethod(typeof(RM_EconomyCapture),nameof(AbsorbBefore)),postfix:new HarmonyMethod(typeof(RM_EconomyCapture),nameof(Absorbed)));
   h.Patch(AccessTools.Method(typeof(Thing),"Destroy"),prefix:new HarmonyMethod(typeof(RM_EconomyCapture),nameof(CountBefore)),postfix:new HarmonyMethod(typeof(RM_EconomyCapture),nameof(Destroyed)));
   h.Patch(AccessTools.Method(typeof(ThingOwner<Thing>),"TryAdd",new[]{typeof(Thing),typeof(bool)}),postfix:new HarmonyMethod(typeof(RM_EconomyCapture),nameof(HolderAdded)));
   h.Patch(AccessTools.Method(typeof(Thing),"SetFaction"),postfix:new HarmonyMethod(typeof(RM_EconomyCapture),nameof(FactionChanged)));
   foreach(string name in new[]{"CompTick","Gathered"})h.Patch(AccessTools.Method(typeof(CompHasGatherableBodyResource),name),prefix:new HarmonyMethod(typeof(RM_EconomyCapture),nameof(CoatBefore)),postfix:new HarmonyMethod(typeof(RM_EconomyCapture),nameof(CoatAfter)));
   h.Patch(AccessTools.Method(typeof(RM_SweetlineScratching),"Rub"),prefix:new HarmonyMethod(typeof(RM_EconomyCapture),nameof(RubBefore)),postfix:new HarmonyMethod(typeof(RM_EconomyCapture),nameof(RubAfter)));
   foreach(string name in new[]{"Notify_Scratched","GetAdditionalHarvestYield"})h.Patch(AccessTools.Method(typeof(RM_CompSweetlineStation),name),prefix:new HarmonyMethod(typeof(RM_EconomyCapture),nameof(BankBefore)),postfix:new HarmonyMethod(typeof(RM_EconomyCapture),nameof(BankAfter)));
   h.Patch(AccessTools.Method(typeof(RM_CompSmotherable),"StartSmotherAt"),prefix:new HarmonyMethod(typeof(RM_EconomyCapture),nameof(ClaimBefore)),postfix:new HarmonyMethod(typeof(RM_EconomyCapture),nameof(ClaimAfter)));
   foreach(string name in new[]{"ShedOne","Regrow"})h.Patch(AccessTools.Method(typeof(RM_CompNativeEcology),name),prefix:new HarmonyMethod(typeof(RM_EconomyCapture),nameof(ArmsBefore)),postfix:new HarmonyMethod(typeof(RM_EconomyCapture),nameof(ArmsAfter)));
   foreach(string name in new[]{"Refuel","ConsumeFuel"})h.Patch(AccessTools.Method(typeof(CompRefuelable),name,new[]{typeof(float)}),prefix:new HarmonyMethod(typeof(RM_EconomyCapture),nameof(FuelBefore)),postfix:new HarmonyMethod(typeof(RM_EconomyCapture),nameof(FuelAfter)));
  }
  public static void Spawned(Thing __result,bool respawningAfterLoad)
  {
   if(respawningAfterLoad||Active?.Core.Active!=true||!RM_MapComponent_EconomyCapture.ObserveItem(__result)||__result.MapHeld!=Active.CapturedMap)return;
   bool known=Active.Watches(__result);Active.Watch(__result);
   if(!known)Active.Event("produce",__result.ThingID,__result.stackCount,reason:"native spawn");
   Active.Event("transfer",__result.ThingID,0,RM_MapComponent_EconomyCapture.Owner(__result),"native spawn holder");
  }
  public static void IngestBefore(){ingestDepth++;}
  public static Exception IngestFinally(Exception __exception){ingestDepth--;return __exception;}
  public sealed class CountState{public bool Alive;public int Count;public List<string> Resources;}
  public static void CountBefore(Thing __instance,out CountState __state)
  {
   var c=Capture(__instance);__state=c==null?null:new CountState{Alive=!__instance.Destroyed,Count=__instance.stackCount,
    Resources=c.Selects(__instance)?RM_MapComponent_EconomyCapture.Resources(__instance).ToList():null};
  }
  public static void Split(Thing __instance,Thing __result,CountState __state)
  {
   var c=Capture(__instance);if(c==null||__state==null||!c.Watches(__instance)||__result==null||__result==__instance)return;
   int changed=__state.Count-__instance.stackCount;if(changed<=0)return;
   c.Event("consume",__instance.ThingID,changed,reason:"native split");
   if(ingestDepth==0){c.Watch(__result);c.Event("produce",__result.ThingID,__result.stackCount,reason:"native split from "+__instance.ThingID);}
  }
  public sealed class AbsorbState{public int Target,Other;public bool Watched;}
  public static void AbsorbBefore(Thing __instance,Thing other,out AbsorbState __state)
  {
   var c=Capture(__instance)??Capture(other);__state=c==null?null:new AbsorbState{Target=__instance.stackCount,Other=other.stackCount,Watched=c.Watches(other)};
  }
  public static void Absorbed(Thing __instance,Thing other,AbsorbState __state)
  {
   var c=Capture(__instance)??Capture(other);if(c==null||__state==null)return;
   int added=__instance.stackCount-__state.Target;if(added<=0)return;
   if(!c.Watches(__instance)){c.Core.Failure="merge destination absent from initial item census";return;}
   c.Event("produce",__instance.ThingID,added,reason:"native absorb from "+other.ThingID);
   if(__state.Watched)c.Event("consume",other.ThingID,Math.Min(added,__state.Other),reason:"native absorbed into "+__instance.ThingID);
  }
  public static void Destroyed(Thing __instance,CountState __state)
  {
   var c=Capture(__instance);if(c==null||__state==null||!__state.Alive||!__instance.Destroyed)return;
   if(c.Watches(__instance))c.Event("consume",__instance.ThingID,__state.Count,reason:"native destroy");
   if(__state.Resources!=null)foreach(string row in __state.Resources)c.Event("resource_destroy",__instance.ThingID,1,reason:row);
  }
  public static void HolderAdded(Thing item,bool __result)
  {
   var c=Capture(item);if(__result&&c?.Watches(item)==true)c.Event("transfer",item.ThingID,0,RM_MapComponent_EconomyCapture.Owner(item),"native holder add");
  }
  public static void FactionChanged(Thing __instance)
  {
   var c=Capture(__instance);if(c==null)return;
   if(c.Watches(__instance))c.Event("transfer",__instance.ThingID,0,RM_MapComponent_EconomyCapture.Owner(__instance),"native faction");
   if(c.Selects(__instance))c.Event("resource_owner",__instance.ThingID,0,RM_MapComponent_EconomyCapture.FactionOwner(__instance),"native faction");
  }
  public static void CoatBefore(CompHasGatherableBodyResource __instance,out float? __state){__state=Active?.Selects(__instance.parent)==true&&__instance is CompShearable?(float?)__instance.Fullness:null;}
  public static void CoatAfter(CompHasGatherableBodyResource __instance,float? __state){if(__state.HasValue)Active?.Event("accrue",__instance.parent.ThingID+":coat",(double)__instance.Fullness-__state.Value,reason:"native coat tick/gather");}
  public static void RubBefore(Pawn pawn,out float? __state){__state=Active?.Selects(pawn)==true?pawn.TryGetComp<CompShearable>()?.Fullness:null;}
  public static void RubAfter(Pawn pawn,float? __state){if(__state.HasValue)Active?.Event("accrue",pawn.ThingID+":coat",(double)(pawn.TryGetComp<CompShearable>()?.Fullness??0)-__state.Value,reason:"completed rub");}
  public static void BankBefore(RM_CompSweetlineStation __instance,out float? __state){__state=Active?.Selects(__instance.parent)==true?(float?)__instance.FeltStore:null;}
  public static void BankAfter(RM_CompSweetlineStation __instance,float? __state){if(__state.HasValue)Active?.Event("accrue",__instance.parent.ThingID+":bank",(double)__instance.FeltStore-__state.Value,reason:"native bank credit/debit");}
  public static void ClaimBefore(RM_CompSmotherable __instance,out bool __state){__state=__instance.Smothered;}
  public static void ClaimAfter(RM_CompSmotherable __instance,bool __state){if(!__state&&__instance.Smothered&&Active?.Selects(__instance.parent)==true)Active.Event("produce",__instance.parent.ThingID+":claim",1,reason:"completed smother claim");}
  public static void ArmsBefore(RM_CompNativeEcology __instance,out List<string> __state)
  {
   __state=Active?.Selects(__instance.parent)==true?((List<Hediff_MissingPart>)RM_MapComponent_EconomyCapture.Wounds.GetValue(__instance)).Where(w=>w!=null).Select(w=>RM_MapComponent_EconomyCapture.ArmId((Pawn)__instance.parent,w)).ToList():null;
  }
  public static void ArmsAfter(RM_CompNativeEcology __instance,List<string> __state)
  {
   if(__state==null||Active==null)return;
   var after=((List<Hediff_MissingPart>)RM_MapComponent_EconomyCapture.Wounds.GetValue(__instance)).Where(w=>w!=null).Select(w=>RM_MapComponent_EconomyCapture.ArmId((Pawn)__instance.parent,w)).ToList();
   foreach(string id in after.Except(__state))Active.Event("produce",id,1,reason:"actual anatomical shed");
   foreach(string id in __state.Except(after))Active.Event("consume",id,1,reason:"actual anatomical restoration");
  }
  public static void FuelBefore(CompRefuelable __instance,out float? __state){__state=Active?.Selects(__instance.parent)==true&&__instance.parent.TryGetComp<RM_CompMaterialFuel>()!=null?(float?)__instance.Fuel:null;}
  public static void FuelAfter(CompRefuelable __instance,float? __state){if(__state.HasValue)Active?.Event("accrue",__instance.parent.ThingID+":fuel",(double)__instance.Fuel-__state.Value,reason:"native refuel/consume");}
 }
}
