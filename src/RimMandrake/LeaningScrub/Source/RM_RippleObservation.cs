// Read-only native Ripple observations. No original WorkGiver call, RNG, job,
// render, hediff, setting or clock writer is invoked by a snapshot.
using System;
using System.Collections;
using System.Collections.Generic;
using System.Globalization;
using System.Linq;
using System.Reflection;
using HarmonyLib;
using RimWorld;
using UnityEngine;
using Verse;
namespace RimMandrake.LeaningScrub
{
 [StaticConstructorOnStartup] public static class RM_RippleObservation
 {
  static readonly List<string> errors=new List<string>();
  static readonly List<object> draws=new List<object>(),hunts=new List<object>();
  static readonly HashSet<string> wanted=new HashSet<string>(),drawn=new HashSet<string>();
  static Game game;static Map map;static string observer,huntTarget;static int bound,huntBound,startTick,tickLimit;static bool active;static string failure;
  [ThreadStatic] static Scope current;
  public sealed class Scope { public Scope Previous;public string Pawn;public int Count; }
  static RM_RippleObservation()
  {
   var h=new Harmony("mandrake.rm.leaningscrub.ripple-observation");
   try
   {
    h.Patch(AccessTools.Method(typeof(PawnRenderTree),"Draw",new[]{typeof(PawnDrawParms)}),new HarmonyMethod(typeof(RM_RippleObservation),nameof(DrawBefore)),null,null,new HarmonyMethod(typeof(RM_RippleObservation),nameof(DrawEnd)));
    h.Patch(AccessTools.Method(typeof(GenDraw),"DrawMeshNowOrLater",new[]{typeof(Mesh),typeof(Matrix4x4),typeof(Material),typeof(bool),typeof(MaterialPropertyBlock)}),null,new HarmonyMethod(typeof(RM_RippleObservation),nameof(MeshAfter)));
    h.Patch(AccessTools.Method(typeof(WorkGiver_HunterHunt),"HasJobOnThing",new[]{typeof(Pawn),typeof(Thing),typeof(bool)}),null,new HarmonyMethod(typeof(RM_RippleObservation),nameof(HuntAfter)));
   }catch(Exception e){errors.Add(e.GetType().Name+": "+e.Message);}
  }
  static Dictionary<string,object> D(params object[] cells){var d=new Dictionary<string,object>();for(int i=0;i<cells.Length;i+=2)d.Add((string)cells[i],cells[i+1]);return d;}
  static Map Current(){if(Verse.Current.ProgramState!=ProgramState.Playing||Find.CurrentMap==null)throw new InvalidOperationException("no playing current map");return Find.CurrentMap;}
  static Pawn Pawn(Map m,string id){var found=m.mapPawns.AllPawnsSpawned.Where(p=>p.ThingID==id).ToArray();if(found.Length!=1)throw new InvalidOperationException("original pawn absent/duplicate: "+id);return found[0];}
  static string Json(object value)=>RM_StallFormsObservation.Json(value);
  static bool Valid()
  {
   if(!active)return false;
   if(!ReferenceEquals(game,Verse.Current.Game)||map==null||!Find.Maps.Contains(map)){Fail("original game/map changed");return false;}
   if(Find.TickManager.TicksGame-startTick>tickLimit){Fail("caller native-tick limit exceeded");return false;}return true;
  }
  static void Fail(string why){if(failure==null)failure=why;active=false;game=null;map=null;}
  static object Packet()=>D("schema",1,"source","native_ripple_observation","active",active,"failure",failure,"install_errors",errors.ToArray(),"bound",bound,"hunt_bound",huntBound,"originals",wanted.OrderBy(x=>x).ToArray(),"drawn",drawn.OrderBy(x=>x).ToArray(),"draws",draws.ToArray(),"hunts",hunts.ToArray());
  public static string Roster()
  {
   try{return Json(D("schema",1,"source","native_ripple_roster","max_body",RM_LeaningScrubSettings.rippleMaxBodySize,"check_interval",RM_RippleKernel.CheckInterval,"wake_length",RM_RippleKernel.WakeLength,"fade_ticks",RM_LeaningScrubDefOf.RM_RippleHidden.comps.OfType<HediffCompProperties_Invisibility>().Single().fadeDurationTicks,
    "kinds",DefDatabase<PawnKindDef>.AllDefsListForReading.Where(k=>k.race?.race!=null).Select(k=>(object)D("kind",k.defName,"race",k.race.defName,"animal",k.race.race.Animal,"predator",k.race.race.predator,"body",k.race.race.baseBodySize,"flight",k.race.GetStatValueAbstract(StatDefOf.MaxFlightTime),"speed",k.race.GetStatValueAbstract(StatDefOf.MoveSpeed),"swimmer",k.race.modExtensions?.Any(e=>e.GetType().FullName=="RimMandrake.CreatureBehaviors.RM_SandSwimExtension")==true,"save_compressible",k.race.saveCompressible)).ToArray()));}
   catch(Exception e){return Json(D("error",e.Message));}
  }
  static bool Bound(Type type,string name,Type[] args)=>Harmony.GetPatchInfo(AccessTools.Method(type,name,args))?.Owners.Contains("mandrake.rm.leaningscrub.ripple-targeting")==true;
  public static string Snapshot(string ids)
  {
   try
   {
    var m=Current();var actors=ids.Split(';');if(actors.Length<2||actors.Distinct().Count()!=actors.Length)throw new ArgumentException("observer;original subjects required");
    var shooter=Pawn(m,actors[0]);var v=shooter.equipment?.PrimaryEq?.PrimaryVerb;
    if(v==null||!v.Available()||v.verbProps.onlyManualCast||v.IsMeleeAttack||!v.HarmsHealth())throw new InvalidOperationException("available actual ranged primary required");
    var comp=m.GetComponent<RM_MapComponent_Ripple>();var designator=new Designator_Hunt();
    var rows=new List<object>();
    foreach(string id in actors.Skip(1))
    {
     var p=Pawn(m,id);var inv=p.GetInvisibilityComp();var requests=AccessTools.Field(typeof(PawnRenderTree),"drawRequests").GetValue(p.Drawer.renderer.renderTree) as ICollection;
     var target=new LocalTargetInfo(p);var tinfo=new TargetInfo(p);
     rows.Add(D("id",p.ThingID,"def",p.def.defName,"cell",new[]{p.Position.x,p.Position.z},"speed",p.GetStatValue(StatDefOf.MoveSpeed),"body",p.BodySize,"wild",p.Faction==null,"animal",p.RaceProps.Animal,"dead",p.Dead,"downed",p.Downed,"mental",p.InMentalState,"mental_def",p.MentalStateDef?.defName,"job",p.CurJobDef?.defName,"moving",p.pather.Moving,
      "flight_capable",p.flight?.CanEverFly??false,"flying",p.Flying,"cover",RM_MapComponent_Ripple.OnCover(p),"lee",comp.InWindbreakLee(p.Position),"ripple",p.health.hediffSet.HasHediff(RM_LeaningScrubDefOf.RM_RippleHidden),"hidden",p.IsPsychologicallyInvisible(),"hidden_player",p.IsHiddenFromPlayer(),"alpha",InvisibilityUtility.GetAlpha(p),"invisibility_alpha",inv==null?(object)null:inv.GetAlpha(),"swimmer",RM_MapComponent_Ripple.IsCrustSwimmer(p.def),"draw_requests",requests?.Count,
      "shot",v.CanHitTargetFrom(shooter.Position,target),"target",v.verbProps.targetParams.CanTarget(tinfo,v),"designate",designator.CanDesignateThing(p).Accepted,"hunt_designated",m.designationManager.DesignationOn(p,DesignationDefOf.Hunt)!=null,
      "hunt_policy_keep",RM_RippleTargeting.Keep(true,shooter.Faction?.IsPlayer==true,p),"hunt_snapshot_called",false));
    }
    return Json(D("schema",1,"source","native_ripple_snapshot","camera_size",Find.Camera.orthographicSize,"camera_zoom",Find.CameraDriver.CurrentZoom.ToString(),"map",m.uniqueID,"tile",(int)m.Tile,"size",new[]{m.Size.x,m.Size.z},"tick",Find.TickManager.TicksGame,"weather",m.weatherManager.curWeather.defName,"observer",shooter.ThingID,"observer_cell",new[]{shooter.Position.x,shooter.Position.z},"weapon",shooter.equipment.Primary.ThingID,"mod_on",RM_LeaningScrubSettings.modEnabled,"ripple_on",RM_LeaningScrubSettings.rippleEnabled,"wakes_on",RM_LeaningScrubSettings.leanWakesEnabled,"max_body",RM_LeaningScrubSettings.rippleMaxBodySize,"pawns",rows,"install_errors",errors.ToArray(),"bindings",D("shot",Bound(typeof(Verb),"CanHitTargetFrom",new[]{typeof(IntVec3),typeof(LocalTargetInfo)}),"target",Bound(typeof(TargetingParameters),"CanTarget",new[]{typeof(TargetInfo),typeof(ITargetingSource)}),"designate",Bound(typeof(Designator_Hunt),"CanDesignateThing",new[]{typeof(Thing)}),"hunt",Bound(typeof(WorkGiver_HunterHunt),"HasJobOnThing",new[]{typeof(Pawn),typeof(Thing),typeof(bool)}))));
   }catch(Exception e){return Json(D("error",e.GetType().Name+": "+e.Message));}
  }
  // Caller provides bound;tickLimit;huntBound;observer;Hunt target;draw target IDs.
  public static string BeginDraws(string args)
  {
   if(active)return Json(D("error","recorder already active"));
   try
   {
    var a=args.Split(';');if(a.Length<6)throw new ArgumentException("bound;tickLimit;huntBound;observer;Hunt target;draw originals required");
    bound=int.Parse(a[0],CultureInfo.InvariantCulture);tickLimit=int.Parse(a[1],CultureInfo.InvariantCulture);huntBound=int.Parse(a[2],CultureInfo.InvariantCulture);
    if(bound<=0||tickLimit<=0||tickLimit>6000||huntBound<=0)throw new ArgumentException("caller bounds positive");
    var m=Current();observer=Pawn(m,a[3]).ThingID;huntTarget=Pawn(m,a[4]).ThingID;wanted.Clear();drawn.Clear();draws.Clear();hunts.Clear();failure=null;
    foreach(string id in a.Skip(5)){Pawn(m,id);if(!wanted.Add(id))throw new ArgumentException("duplicate original");}
    if(errors.Count!=0)throw new InvalidOperationException("native hooks incomplete");game=Verse.Current.Game;map=m;startTick=Find.TickManager.TicksGame;active=true;return Json(Packet());
   }catch(Exception e){Fail(e.Message);return Json(Packet());}
  }
  public static string ReadDraws(){Valid();return Json(Packet());}
  public static string StopDraws(){Valid();active=false;game=null;map=null;return Json(Packet());}
  public static void DrawBefore(PawnRenderTree __instance,PawnDrawParms parms,out Scope __state)
  {
   __state=null;if(!active&&current==null)return;
   Scope previous=current;current=null;
   if(!Valid()||parms.Portrait||parms.Cache||__instance.pawn.Map!=map||!wanted.Contains(__instance.pawn.ThingID)||drawn.Contains(__instance.pawn.ThingID))
   {if(previous!=null)__state=new Scope{Previous=previous};return;}
   __state=new Scope{Previous=previous,Pawn=__instance.pawn.ThingID};current=__state;
  }
  public static Exception DrawEnd(Exception __exception,Scope __state)
  {
   if(__state!=null){current=__state.Previous;if(__state.Pawn==null)return __exception;if(__exception!=null)Fail("native original draw threw");else if(__state.Count==0)Fail("original draw dispatched no native mesh");else drawn.Add(__state.Pawn);}return __exception;
  }
  public static void MeshAfter(Mesh mesh,Material mat,bool drawNow,MaterialPropertyBlock properties)
  {
   try{
   if(current==null||!Valid())return;
   if(draws.Count>=bound){Fail("caller mesh-record bound exceeded");return;}
   var p=Pawn(map,current.Pawn);current.Count++;
   draws.Add(D("sequence",draws.Count+1,"id",p.ThingID,"map",map.uniqueID,"tick",Find.TickManager.TicksGame,"frame",Time.frameCount,"cell",new[]{p.Position.x,p.Position.z},"camera_size",Find.Camera.orthographicSize,"camera_zoom",Find.CameraDriver.CurrentZoom.ToString(),"mesh",mesh?.name,"material",mat?.name,"shader",mat?.shader?.name,"texture",mat?.mainTexture?.name,"noise",mat!=null&&mat.HasProperty("_NoiseTex")?mat.GetTexture("_NoiseTex")?.name:null,"color",mat==null||!mat.HasProperty("_Color")?null:(object)new[]{mat.color.r,mat.color.g,mat.color.b,mat.color.a},"draw_now",drawNow,"property_block",properties!=null,"hidden",p.IsPsychologicallyInvisible(),"alpha",InvisibilityUtility.GetAlpha(p)));
   }catch(Exception e){Fail("native mesh observation: "+e.Message);}
  }
  [HarmonyPriority(Priority.Last)] public static void HuntAfter(Pawn pawn,Thing t,bool __result,bool __runOriginal)
  {
   try{
   if(!Valid()||pawn?.ThingID!=observer||t?.Map!=map||t.ThingID!=huntTarget)return;
   if(hunts.Count>=huntBound){Fail("caller natural-Hunt record bound exceeded");return;}
   hunts.Add(D("actor",pawn.ThingID,"target",t.ThingID,"map",map.uniqueID,"tick",Find.TickManager.TicksGame,"result",__result,"body_ran",__runOriginal,"policy_keep",RM_RippleTargeting.Keep(true,pawn.Faction?.IsPlayer==true,t as Pawn),"hidden",(t as Pawn)?.IsPsychologicallyInvisible(),"designated",map.designationManager.DesignationOn(t,DesignationDefOf.Hunt)!=null));
   }catch(Exception e){Fail("native Hunt observation: "+e.Message);}
  }
 }
}
