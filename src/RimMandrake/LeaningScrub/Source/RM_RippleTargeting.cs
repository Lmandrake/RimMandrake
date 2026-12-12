// Narrow player attack/Hunt boundary for actual psychological Ripple concealment.
using HarmonyLib;
using RimWorld;
using Verse;
namespace RimMandrake.LeaningScrub
{
 [StaticConstructorOnStartup]
 public static class RM_RippleTargeting
 {
  static RM_RippleTargeting()
  {
   var harmony=new Harmony("mandrake.rm.leaningscrub.ripple-targeting");
   harmony.Patch(AccessTools.Method(typeof(Verb),nameof(Verb.CanHitTargetFrom),new[]{typeof(IntVec3),typeof(LocalTargetInfo)}),postfix:new HarmonyMethod(typeof(RM_RippleTargeting),nameof(ShotAfter)));
   harmony.Patch(AccessTools.Method(typeof(TargetingParameters),nameof(TargetingParameters.CanTarget),new[]{typeof(TargetInfo),typeof(ITargetingSource)}),postfix:new HarmonyMethod(typeof(RM_RippleTargeting),nameof(TargetAfter)));
   harmony.Patch(AccessTools.Method(typeof(Designator_Hunt),nameof(Designator_Hunt.CanDesignateThing),new[]{typeof(Thing)}),postfix:new HarmonyMethod(typeof(RM_RippleTargeting),nameof(DesignateAfter)));
   harmony.Patch(AccessTools.Method(typeof(WorkGiver_HunterHunt),nameof(WorkGiver_HunterHunt.HasJobOnThing),new[]{typeof(Pawn),typeof(Thing),typeof(bool)}),prefix:new HarmonyMethod(typeof(RM_RippleTargeting),nameof(HuntBefore)));
  }
  public static bool PlayerShot(Verb verb)=>verb!=null&&verb.Caster?.Faction?.IsPlayer==true&&!verb.IsMeleeAttack&&verb.HarmsHealth();
  public static bool Keep(bool engineAllows,bool playerAction,Pawn target)
  {
   if(!engineAllows||!playerAction||!RM_WindCalendar.On(RM_LeaningScrubSettings.rippleEnabled)||target?.health==null)return engineAllows;
   var own=target.health.hediffSet.GetFirstHediffOfDef(RM_LeaningScrubDefOf.RM_RippleHidden);
   var invisibility=own?.TryGetComp<HediffComp_Invisibility>();
   return RM_RippleTargetingKernel.KeepTarget(engineAllows,true,playerAction,own!=null,invisibility!=null&&!invisibility.PsychologicallyVisible);
  }
  public static void ShotAfter(Verb __instance,LocalTargetInfo targ,ref bool __result)
  {
   if(!__result)return;
   __result=Keep(__result,PlayerShot(__instance),targ.Pawn);
  }
  public static void TargetAfter(TargetInfo targ,ITargetingSource source,ref bool __result)
  {
   if(!__result)return;
   __result=Keep(__result,PlayerShot(source as Verb),targ.Thing as Pawn);
  }
  public static void DesignateAfter(Thing t,ref AcceptanceReport __result)
  {
   if(__result.Accepted&&!Keep(true,true,t as Pawn))__result=false;
  }
  public static bool HuntBefore(Pawn pawn,Thing t,ref bool __result)
  {
   if(Keep(true,pawn?.Faction?.IsPlayer==true,t as Pawn))return true;
   __result=false;return false;
  }
 }
}
