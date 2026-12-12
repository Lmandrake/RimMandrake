// Native APIs verified against the build's rw16/all source and the bridge's map/tick schemas.
// This observer invokes no job, tick, incident, resource or setting writer.
using System;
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
 // PURE_PRINT_LEDGER_BEGIN: this exact shipped class is compiled offline by the protocol test.
 public sealed class RM_PlantPrintVariant
 {
  public string Def,Path,Texture;
  public int Index;
  public string Key=>Def+"\t"+Index+"\t"+Path;
 }
 public sealed class RM_PlantPrintSubject
 {
  public string Id,Def;public int X,Z;
 }
 public sealed class RM_PlantPrintRow
 {
  public string Plant,Def,Texture,Path,DrawTexture;
  public int Sequence,Map,Tick,X,Z,Variant;
  public bool RolledFlip,ReturnedFlip,OriginalDrawFlip,DrawFlip,ModEnabled,LeanEnabled,PlantsEnabled;
  public double OriginalDrawAngle,DrawAngle,CenterX,CenterY,CenterZ;
  public RM_PlantPrintRow Copy()=>(RM_PlantPrintRow)MemberwiseClone();
 }
 public sealed class RM_PlantPrintLedger
 {
  private readonly List<RM_PlantPrintRow> records=new List<RM_PlantPrintRow>();
  private readonly Dictionary<string,RM_PlantPrintVariant> manifest=new Dictionary<string,RM_PlantPrintVariant>();
  private readonly Dictionary<string,RM_PlantPrintSubject> subjects=new Dictionary<string,RM_PlantPrintSubject>();
  public IReadOnlyList<RM_PlantPrintRow> Records=>records.AsReadOnly();
  public IReadOnlyCollection<RM_PlantPrintVariant> Manifest=>manifest.Values;
  public IReadOnlyCollection<RM_PlantPrintSubject> Subjects=>subjects.Values;
  public int Bound,Map,StartedTick,Dropped;
  public bool Active,Overflow,Started,ModEnabled,LeanEnabled,PlantsEnabled;
  public string Failure;
  public void Fail(string why){if(Failure==null)Failure=why;}
  public bool Begin(int bound,int map,int tick,IEnumerable<RM_PlantPrintVariant> variants,IEnumerable<RM_PlantPrintSubject> actors,bool modEnabled=false,bool leanEnabled=false,bool plantsEnabled=false)
  {
   if(Active)return false;
   records.Clear();manifest.Clear();subjects.Clear();Failure=null;Overflow=false;Dropped=0;Started=false;
   Bound=bound;Map=map;StartedTick=tick;ModEnabled=modEnabled;LeanEnabled=leanEnabled;PlantsEnabled=plantsEnabled;
   if(bound<=0||map<0||tick<0){Fail("invalid caller bound/map/tick");return false;}
   foreach(var v in variants)
   {
    if(v==null||string.IsNullOrEmpty(v.Def)||string.IsNullOrEmpty(v.Path)||string.IsNullOrEmpty(v.Texture)||v.Index<0||manifest.ContainsKey(v.Key))
     {Fail("loaded variant manifest absent/duplicate/invalid");return false;}
    manifest.Add(v.Key,new RM_PlantPrintVariant{Def=v.Def,Index=v.Index,Path=v.Path,Texture=v.Texture});
   }
   foreach(var a in actors)
   {
    if(a==null||string.IsNullOrEmpty(a.Id)||string.IsNullOrEmpty(a.Def)||subjects.ContainsKey(a.Id))
     {Fail("original plant manifest absent/duplicate/invalid");return false;}
    subjects.Add(a.Id,new RM_PlantPrintSubject{Id=a.Id,Def=a.Def,X=a.X,Z=a.Z});
   }
   if(manifest.Count==0||subjects.Count==0||!new HashSet<string>(manifest.Values.Select(v=>v.Def)).SetEquals(subjects.Values.Select(a=>a.Def)))
    {Fail("original fixtures do not cover loaded lean-plant roster");return false;}
   foreach(var group in manifest.Values.GroupBy(v=>v.Def))
    if(!group.Select(v=>v.Index).OrderBy(i=>i).SequenceEqual(Enumerable.Range(0,group.Count())))
     {Fail("loaded variant manifest index gap");return false;}
   Active=true;Started=true;return true;
  }
  private static bool Finite(double d)=>!double.IsNaN(d)&&!double.IsInfinity(d);
  public bool Append(RM_PlantPrintRow row)
  {
   if(!Active)return false;
   if(records.Count>=Bound){Overflow=true;Dropped++;Fail("caller print-record bound exceeded");return false;}
   if(row==null||row.Map!=Map||row.Tick<StartedTick||!subjects.TryGetValue(row.Plant??"",out var actor)
     ||actor.Def!=row.Def||actor.X!=row.X||actor.Z!=row.Z)
    {Fail("print changed original plant/map/cell/tick identity");return false;}
   if(row.ModEnabled!=ModEnabled||row.LeanEnabled!=LeanEnabled||row.PlantsEnabled!=PlantsEnabled)
    {Fail("actual print changed its declared native setting regime");return false;}
   string key=row.Def+"\t"+row.Variant+"\t"+row.Path;
   if(!manifest.TryGetValue(key,out var variant)||row.Texture!=variant.Texture||string.IsNullOrEmpty(row.DrawTexture))
    {Fail("actual selected texture/variant is outside loaded manifest");return false;}
   if(!Finite(row.OriginalDrawAngle)||!Finite(row.DrawAngle)||!Finite(row.CenterX)||!Finite(row.CenterY)||!Finite(row.CenterZ))
    {Fail("nonfinite actual draw observation");return false;}
   if(records.Count>0&&row.Tick<records[records.Count-1].Tick){Fail("native print ticks went backwards");return false;}
   var copy=row.Copy();copy.Sequence=records.Count+1;records.Add(copy);return true;
  }
  public string[] MissingVariants()=>manifest.Keys.Except(records.Select(r=>r.Def+"\t"+r.Variant+"\t"+r.Path)).OrderBy(x=>x).ToArray();
  public string[] MissingSubjects()=>subjects.Keys.Except(records.Select(r=>r.Plant)).OrderBy(x=>x).ToArray();
  public bool Complete=>Started&&!Active&&Failure==null&&!Overflow&&MissingVariants().Length==0&&MissingSubjects().Length==0;
  public void Stop(){Active=false;}
 }

 public class RM_PlantPrintScope
 {
  private readonly RM_PlantPrintLedger ledger;
  public RM_PlantPrintRow Pending;
  public int FaceDepth,Planes;
  public bool SawFace;
  private bool haveResult,haveOriginalDraw,haveFinalDraw;
  public RM_PlantPrintScope(RM_PlantPrintLedger ledger){this.ledger=ledger;}
  public void BeginFace(RM_PlantPrintRow row)
  {
   FaceDepth++;SawFace=true;
   if(Pending!=null)ledger.Fail("new Face call before preceding plane was observed");
   Pending=row;haveResult=false;haveOriginalDraw=false;haveFinalDraw=false;
  }
  public void EndFace(bool returned)
  {
   if(FaceDepth!=1||Pending==null){ledger.Fail("Face result has no unique original call");return;}
   FaceDepth--;Pending.ReturnedFlip=returned;haveResult=true;
  }
  public bool Select(int index,string path,string texture)
  {
   if(FaceDepth!=0||Pending==null||!haveResult)return false;
   if(Pending.Variant>=0){ledger.Fail("more than one native main-texture selection before plane");return false;}
   Pending.Variant=index;Pending.Path=path;Pending.Texture=texture;return true;
  }
  public void OriginalDraw(double angle,bool flip)
  {
   if(Pending==null||FaceDepth!=0)return;
   Pending.OriginalDrawAngle=angle;Pending.OriginalDrawFlip=flip;haveOriginalDraw=true;
  }
  public void FinalDraw(double angle,bool flip,double x,double y,double z,string texture)
  {
   if(Pending==null||FaceDepth!=0)return;
   Pending.DrawAngle=angle;Pending.DrawFlip=flip;Pending.CenterX=x;Pending.CenterY=y;Pending.CenterZ=z;Pending.DrawTexture=texture;haveFinalDraw=true;
  }
  public void Commit(bool nativeRan)
  {
   if(Pending==null||FaceDepth!=0)return;
   if(!nativeRan||!haveResult||!haveOriginalDraw||!haveFinalDraw)ledger.Fail("actual native draw call/result correlation incomplete");
   else ledger.Append(Pending);
   Planes++;Pending=null;
  }
  public void Close(bool nativeThrew)
  {
   if(nativeThrew||!SawFace||Planes==0||Pending!=null||FaceDepth!=0)ledger.Fail("actual plant/Face/plane correlation incomplete");
  }
 }
 // PURE_PRINT_LEDGER_END

 public static class RM_WeatherObservation
 {
  private static string Q(string value)=>RM_EconomyCaptureKernel.Quote(value);
  private static string N(double value)
  {
   if(double.IsNaN(value)||double.IsInfinity(value))throw new InvalidOperationException("nonfinite native observation");
   return value.ToString("R",CultureInfo.InvariantCulture);
  }
  private static string B(bool value)=>value?"true":"false";
  private static Map Current()
  {
   if(Verse.Current.ProgramState!=ProgramState.Playing||Find.CurrentMap==null)throw new InvalidOperationException("no loaded current map");
   return Find.CurrentMap;
  }
  public static string Snapshot()=>Snapshot("");
  public static string Snapshot(string ids)
  {
   try
   {
    Map map=Current();var wm=map.weatherManager;
    var lean=map.GetComponent<RM_MapComponent_Lean>();var ext=map.Biome.GetModExtension<RM_LeanExtension>();
    if(ext==null||lean==null||!map.Tile.Valid)throw new InvalidOperationException("current map is not a world-tiled Lean map");
    Vector2 ll=Find.WorldGrid.LongLatOf(map.Tile);
    var raw=AccessTools.Method(typeof(WindManager),"BaseWindSpeedAt",new[]{typeof(int)});
    var rangeField=AccessTools.Field(typeof(WindManager),"WindSpeedRange");
    if(raw==null||rangeField==null)throw new InvalidOperationException("native wind observation API missing");
    var range=(FloatRange)rangeField.GetValue(null);
    float baseWind=(float)raw.Invoke(map.windManager,new object[]{Find.TickManager.TicksAbs});
    var conditions=new List<GameCondition>();map.gameConditionManager.GetAllGameConditionsAffectingMap(map,conditions);
    float conditionWind=0;foreach(var c in conditions)conditionWind=Math.Max(conditionWind,c.MinWindSpeed());
    float sourceWind=0;foreach(var t in map.listerThings.ThingsInGroup(ThingRequestGroup.WindSource))
    {var comp=t.TryGetComp<CompWindSource>();if(comp!=null)sourceWind=Math.Max(sourceWind,comp.wind);}
    var pawns=new List<string>();
    foreach(string id in (ids??"").Split(',').Where(x=>x.Length>0))
    {
     var hits=map.mapPawns.AllPawnsSpawned.Where(p=>p.ThingID==id).ToList();
     if(hits.Count!=1)throw new InvalidOperationException("original pawn absent or duplicate: "+id);
     Pawn p=hits[0];
     pawns.Add("{\"id\":"+Q(id)+",\"x\":"+p.Position.x+",\"z\":"+p.Position.z+",\"roofed\":"+B(p.Position.Roofed(map))
       +",\"dead\":"+B(p.Dead)+",\"downed\":"+B(p.Downed)+",\"mechanoid\":"+B(p.RaceProps.IsMechanoid)
       +",\"hearing\":"+N(p.health.capacities.GetLevel(PawnCapacityDefOf.Hearing))
       +",\"talking\":"+N(p.health.capacities.GetLevel(PawnCapacityDefOf.Talking))
       +",\"hediffs\":["+string.Join(",",p.health.hediffSet.hediffs.Select(h=>Q(h.def.defName)))+"]}");
    }
    return "{\"schema\":1,\"map\":"+map.uniqueID+",\"tile\":"+map.Tile.tileId+",\"tick\":"+Find.TickManager.TicksGame
      +",\"ticks_abs\":"+Find.TickManager.TicksAbs+",\"biome\":"+Q(map.Biome.defName)
      +",\"lat\":"+N(ll.y)+",\"lon\":"+N(ll.x)+",\"substellar\":["+N(ext.substellarLatitude)+","+N(ext.substellarLongitude)+"]"
      +",\"heading\":"+N(lean.HeadingDegrees)+",\"wind\":["+N(lean.Downwind.x)+","+N(lean.Downwind.y)+"]"
      +",\"weather\":"+Q(wm.curWeather.defName)+",\"weather_age\":"+wm.curWeatherAge+",\"transition\":"+N(wm.TransitionLerpFactor)
      +",\"speed\":"+N(map.windManager.WindSpeed)+",\"raw\":"+N(baseWind)
      +",\"factor\":"+N(wm.CurWindSpeedFactor)+",\"offset\":"+N(wm.CurWindSpeedOffset)
      +",\"range\":["+N(range.min)+","+N(range.max)+"],\"condition_min\":"+N(conditionWind)+",\"source_max\":"+N(sourceWind)
      +",\"pawns\":["+string.Join(",",pawns)+"]}";
   }
   catch(Exception ex){return "{\"schema\":1,\"error\":"+Q((ex.InnerException??ex).Message)+"}";}
  }
  public static string Weight(string defName)
  {
   try
   {
    Map map=Current();var def=DefDatabase<IncidentDef>.GetNamedSilentFail(defName);
    if(def==null)throw new InvalidOperationException("incident def absent: "+defName);
    // ChanceFactorNow is a read of eligibility weight. CanFireNow/TryExecute/queue writers are never called.
    return "{\"schema\":1,\"def\":"+Q(defName)+",\"map\":"+map.uniqueID+",\"tick\":"+Find.TickManager.TicksGame
      +",\"worker\":"+Q(def.Worker.GetType().FullName)+",\"value\":"+N(def.Worker.ChanceFactorNow(map))+"}";
   }
   catch(Exception ex){return "{\"schema\":1,\"error\":"+Q((ex.InnerException??ex).Message)+"}";}
  }
  // Observer-only Harmony taps: arguments/results are never rewritten. Capture
  // the actual native selection, not a peek at Rand or a recomputed Face answer.
  private static readonly RM_PlantPrintLedger prints=new RM_PlantPrintLedger();
  private static readonly Harmony printHarmony=new Harmony("mandrake.rm.leaningscrub.print-observer");
  private static bool printHooks;
  [ThreadStatic] private static PrintContext currentPrint;
  private sealed class PrintContext : RM_PlantPrintScope
  {
   public PrintContext():base(prints){}
   public PrintContext Previous;public Plant Plant;public bool Selected;
  }
  private static HarmonyMethod Hook(string name,int priority=Priority.Normal)
   =>new HarmonyMethod(typeof(RM_WeatherObservation),name){priority=priority};
  private static void InstallPrintHooks()
  {
   if(printHooks)return;
   var print=AccessTools.Method(typeof(Plant),nameof(Plant.Print));
   var face=AccessTools.Method(typeof(RM_PlantLean),nameof(RM_PlantLean.Face),new[]{typeof(bool),typeof(Plant)});
   var variant=AccessTools.Method(typeof(Graphic_Random),nameof(Graphic_Random.SubGraphicAtIndex),new[]{typeof(int)});
   var plane=typeof(Printer_Plane).GetMethods(BindingFlags.Public|BindingFlags.Static).SingleOrDefault(m=>m.Name=="PrintPlane"&&m.GetParameters().Length==10);
   if(print==null||face==null||variant==null||plane==null)throw new InvalidOperationException("actual native print hook signature unavailable");
   var args=plane.GetParameters();
   if(args[1].ParameterType!=typeof(Vector3)||args[2].ParameterType!=typeof(Vector2)||args[3].ParameterType!=typeof(Material)
     ||args[4].ParameterType!=typeof(float)||args[5].ParameterType!=typeof(bool))throw new InvalidOperationException("native plane draw schema changed");
   // Install one method once. A partial installation is removed on failure;
   // another observer's owner/patches are untouched.
   try
   {
    printHarmony.Patch(print,prefix:Hook(nameof(PrintBefore)),finalizer:Hook(nameof(PrintAfter),Priority.Last));
    printHarmony.Patch(face,prefix:Hook(nameof(FaceBefore),Priority.First),postfix:Hook(nameof(FaceAfter),Priority.Last));
    printHarmony.Patch(variant,postfix:Hook(nameof(VariantAfter),Priority.Last));
    printHarmony.Patch(plane,prefix:Hook(nameof(PlaneOriginal),Priority.First));
    printHarmony.Patch(plane,prefix:Hook(nameof(PlaneFinal),Priority.Last),postfix:Hook(nameof(PlaneAfter),Priority.Last));
    printHooks=true;
   }
   catch{printHarmony.UnpatchAll(printHarmony.Id);throw;}
  }
  private static void PrintBefore(Plant __instance,out PrintContext __state)
  {
   __state=null;
   try
   {
    if(!prints.Active)return;
    bool selected=__instance?.Map!=null&&__instance.Map.uniqueID==prints.Map&&prints.Subjects.Any(s=>s.Id==__instance.ThingID);
    // Mask an outer selected print while a nested unselected Plant.Print runs.
    __state=new PrintContext{Previous=currentPrint,Plant=__instance,Selected=selected};currentPrint=__state;
   }
   catch(Exception ex){prints.Fail("print context observation failed: "+ex.Message);}
  }
  private static Exception PrintAfter(Exception __exception,PrintContext __state)
  {
   if(__state==null)return __exception;
   if(__state.Selected)
   {
    if(__exception!=null)prints.Fail("native plant print threw: "+__exception.GetType().Name);
    __state.Close(__exception!=null);
   }
   currentPrint=__state.Previous;return __exception;
  }
  private static void Observe(Action record)
  {
   try{record();}
   catch(Exception ex){prints.Fail("print observer failed: "+(ex.InnerException??ex).Message);}
  }
  private static void FaceBefore(bool rolled,Plant plant)
  {
   var c=currentPrint;if(c==null||!c.Selected||c.Plant!=plant)return;
   Observe(()=>c.BeginFace(new RM_PlantPrintRow{Plant=plant.ThingID,Def=plant.def.defName,X=plant.Position.x,Z=plant.Position.z,
     Map=plant.Map.uniqueID,Tick=Find.TickManager.TicksGame,RolledFlip=rolled,Variant=-1,ModEnabled=RM_LeaningScrubSettings.modEnabled,LeanEnabled=RM_LeaningScrubSettings.leanEnabled,PlantsEnabled=RM_LeaningScrubSettings.leanPlantsEnabled}));
  }
  private static void FaceAfter(Plant plant,bool __result)
  {
   var c=currentPrint;if(c==null||!c.Selected||c.Plant!=plant)return;
   Observe(()=>{
    c.EndFace(__result);
    if(!(plant.Graphic is Graphic_Random))c.Select(0,plant.Graphic.path,plant.Graphic.MatSingle?.mainTexture?.name);
   });
  }
  private static void VariantAfter(Graphic_Random __instance,int index,Graphic __result)
  {
   var c=currentPrint;
   // BuildWest enumerates the loaded manifest INSIDE Face; it must never count
   // as an actual native random selection. Only the post-Face native draw counts.
   if(c==null||c.FaceDepth!=0||c.Pending==null)return;
   Observe(()=>{if(ReferenceEquals(c.Plant.Graphic,__instance))c.Select(index,__result?.path,__result?.MatSingle?.mainTexture?.name);});
  }
  private static void PlaneOriginal(float __4,bool __5)
  {
   var c=currentPrint;if(c?.Pending==null||c.FaceDepth!=0)return;
   Observe(()=>c.OriginalDraw(__4,__5));
  }
  private static void PlaneFinal(object __0,Vector3 __1,Material __3,float __4,bool __5)
  {
   var c=currentPrint;if(c?.Pending==null||c.FaceDepth!=0)return;
   Observe(()=>{
    var layerMap=AccessTools.Field(__0.GetType(),"map")?.GetValue(__0) as Map;
    if(layerMap==null||layerMap.uniqueID!=prints.Map)prints.Fail("native draw layer map differs from original plant");
    c.FinalDraw(__4,__5,__1.x,__1.y,__1.z,__3?.mainTexture?.name);
   });
  }
  private static void PlaneAfter(bool __runOriginal)
  {
   var c=currentPrint;if(c?.Pending==null||c.FaceDepth!=0)return;
   Observe(()=>c.Commit(__runOriginal));
  }
  public static string BeginPrints(string request)
  {
   try
   {
    if(prints.Active)throw new InvalidOperationException("a print capture is already active");
    string[] parts=(request??"").Split(';');
    if(parts.Length!=2||!int.TryParse(parts[0],out int bound)||bound<=0)throw new InvalidOperationException("use positive_record_bound;originalPlantIDs");
    Map map=Current();var ext=map.Biome.GetModExtension<RM_LeanExtension>();
    if(ext?.leanPlants==null||ext.leanPlants.Count==0)throw new InvalidOperationException("loaded lean-plant roster absent");
    var actors=new List<RM_PlantPrintSubject>();
    var all=map.listerThings.ThingsInGroup(ThingRequestGroup.Plant).OfType<Plant>().ToList();
    var ids=parts[1].Split(',');if(ids.Length==0||ids.Any(string.IsNullOrEmpty)||ids.Distinct().Count()!=ids.Length)throw new InvalidOperationException("original plant IDs absent/duplicate");
    foreach(string id in ids)
    {
     var hits=all.Where(p=>p.ThingID==id).ToList();if(hits.Count!=1||!ext.Leans(hits[0].def))throw new InvalidOperationException("original listed plant absent: "+id);
     var p=hits[0];actors.Add(new RM_PlantPrintSubject{Id=id,Def=p.def.defName,X=p.Position.x,Z=p.Position.z});
    }
    var manifest=new List<RM_PlantPrintVariant>();
    foreach(ThingDef def in ext.leanPlants)
    {
     Graphic g=def.graphicData.Graphic;
     int count=g is Graphic_Random random?random.SubGraphicsCount:1;
     for(int i=0;i<count;i++)
     {
      Graphic selected=g is Graphic_Random r?r.SubGraphicAtIndex(i):g;
      manifest.Add(new RM_PlantPrintVariant{Def=def.defName,Index=i,Path=selected.path,Texture=selected.MatSingle?.mainTexture?.name});
     }
    }
    InstallPrintHooks();
    if(!prints.Begin(bound,map.uniqueID,Find.TickManager.TicksGame,manifest,actors,RM_LeaningScrubSettings.modEnabled,RM_LeaningScrubSettings.leanEnabled,RM_LeaningScrubSettings.leanPlantsEnabled))throw new InvalidOperationException(prints.Failure);
    return ReadPrints();
   }
   catch(Exception ex){if(!prints.Active)prints.Fail("print begin refused: "+(ex.InnerException??ex).Message);return "{\"schema\":1,\"error\":"+Q((ex.InnerException??ex).Message)+"}";}
  }
  public static string ReadPrints()
  {
   var variants=prints.Manifest.Select(v=>"{\"def\":"+Q(v.Def)+",\"index\":"+v.Index+",\"path\":"+Q(v.Path)+",\"texture\":"+Q(v.Texture)+"}");
   var subjects=prints.Subjects.Select(a=>"{\"id\":"+Q(a.Id)+",\"def\":"+Q(a.Def)+",\"x\":"+a.X+",\"z\":"+a.Z+"}");
   var rows=prints.Records.Select(r=>"{\"sequence\":"+r.Sequence+",\"map\":"+r.Map+",\"tick\":"+r.Tick+",\"plant\":"+Q(r.Plant)
    +",\"def\":"+Q(r.Def)+",\"x\":"+r.X+",\"z\":"+r.Z+",\"variant\":"+r.Variant+",\"path\":"+Q(r.Path)+",\"texture\":"+Q(r.Texture)
    +",\"mod_enabled\":"+B(r.ModEnabled)+",\"lean_enabled\":"+B(r.LeanEnabled)+",\"plants_enabled\":"+B(r.PlantsEnabled)
    +",\"rolled_flip\":"+B(r.RolledFlip)+",\"returned_flip\":"+B(r.ReturnedFlip)+",\"original_draw_flip\":"+B(r.OriginalDrawFlip)+",\"draw_flip\":"+B(r.DrawFlip)
    +",\"original_draw_angle\":"+N(r.OriginalDrawAngle)+",\"draw_angle\":"+N(r.DrawAngle)+",\"center\":["+N(r.CenterX)+","+N(r.CenterY)+","+N(r.CenterZ)+"],\"draw_texture\":"+Q(r.DrawTexture)+"}");
   return "{\"schema\":1,\"active\":"+B(prints.Active)+",\"complete\":"+B(prints.Complete)+",\"overflow\":"+B(prints.Overflow)+",\"bound\":"+prints.Bound
    +",\"mod_enabled\":"+B(prints.ModEnabled)+",\"lean_enabled\":"+B(prints.LeanEnabled)+",\"plants_enabled\":"+B(prints.PlantsEnabled)
    +",\"dropped\":"+prints.Dropped+",\"failure\":"+Q(prints.Failure)+",\"map\":"+prints.Map+",\"started_tick\":"+prints.StartedTick
    +",\"manifest\":["+string.Join(",",variants)+"],\"subjects\":["+string.Join(",",subjects)+"],\"records\":["+string.Join(",",rows)
    +"],\"missing_variants\":["+string.Join(",",prints.MissingVariants().Select(Q))+"],\"missing_subjects\":["+string.Join(",",prints.MissingSubjects().Select(Q))+"]}";
  }
  public static string StopPrints(){prints.Stop();return ReadPrints();}

 }
}
