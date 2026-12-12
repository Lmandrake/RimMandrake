// deliberately NOT in the adjacent csproj; selftest_home_walk_tap_native.py compiles this standalone harness.
// Offline harness: compile the shipped kernel and the exact observation wrapper.
using System;
using System.Collections.Generic;
using System.Linq;
using System.Reflection;
using System.Runtime.CompilerServices;
using HarmonyLib;
using RimMandrake.LeaningScrub;
namespace Verse
{
 public static class Rand
 {
  public static int Reads,Calls,Seed;
  public static float Value{[MethodImpl(MethodImplOptions.NoInlining)]get{Reads++;return ((Reads+Seed)%4+.25f)/4f;}}
  [MethodImpl(MethodImplOptions.NoInlining)] public static bool Chance(float probability){Calls++;if(probability<=0)return false;if(probability>=1)return true;return Value<probability;}
 }
}
class TapCheck
{
 sealed class Fixture
 {
  public int N,Cap,Seed;public float X,Z;public bool Covered;
  public RM_FormsKernel.WalkResult Run()
  {
   Verse.Rand.Reads=Verse.Rand.Calls=0;Verse.Rand.Seed=Seed;
   var r=new RM_FormsKernel.WalkResult();
   RM_FormsKernel.Walk(N,Enumerable.Range(0,N).ToArray(),new int[N],Enumerable.Repeat(1f,N).ToArray(),Enumerable.Repeat(true,N).ToArray(),
    Enumerable.Range(0,N).Select(i=>Covered&&i==0).ToArray(),Enumerable.Repeat(2,N).ToArray(),Enumerable.Repeat(.5f,N).ToArray(),X,Z,Cap,
    (from,x,z)=>true,(lo,hi)=>lo,Verse.Rand.Chance,r);return r;
  }
 }
 static string Shape(RM_FormsKernel.WalkResult r)=>string.Join(",",r.SpawnX)+";"+string.Join(",",r.SpawnZ)+";"+string.Join(",",r.SpawnFrom)+";"+string.Join(",",r.SpawnK)+";"+string.Join(",",r.Kills);
 static int Main(string[] args)
 {
  int cases=0,faults=0;var fixtures=new List<Fixture>();
  foreach(int n in new[]{1,2,4,8})foreach(var d in new[]{new[]{1f,0f},new[]{-1f,0f},new[]{0f,1f},new[]{.70710677f,.70710677f}})
   foreach(int cap in new[]{0,n,n+3})foreach(bool covered in new[]{false,true})foreach(int seed in new[]{1,9})fixtures.Add(new Fixture{N=n,Cap=cap,X=d[0],Z=d[1],Covered=covered,Seed=seed});
  var original=fixtures.Select(f=>{var result=f.Run();return Tuple.Create(Shape(result),Verse.Rand.Reads,Verse.Rand.Calls);}).ToArray();
  var method=typeof(RM_FormsKernel).GetMethod(nameof(RM_FormsKernel.Walk));var originalIl=PatchProcessor.GetOriginalInstructions(method).ToList();
  try{RM_HomeWalkTap.Rewrite(originalIl.Where(c=>!(c.operand is MethodInfo m&&m==typeof(Func<float,bool>).GetMethod("Invoke")))).ToList();faults++;}catch(InvalidOperationException){}cases++;
  if(args.Length!=2)throw new ArgumentException("compiled mod and build-reference game assemblies required");
  var shipped=Assembly.LoadFrom(args[0]).GetType("RimMandrake.LeaningScrub.RM_FormsKernel",true).GetMethod("Walk");
  RM_HomeWalkTap.Rewrite(PatchProcessor.GetOriginalInstructions(shipped)).ToList();cases++;
  var native=Assembly.LoadFrom(args[1]).GetType("Verse.Rand",true).GetMethod("Chance",new[]{typeof(float)});
  RM_HomeWalkTap.RewriteNativeChance(PatchProcessor.GetOriginalInstructions(native)).ToList();cases++;
  var h=new Harmony("rm.home-tap-offline-test");
  h.Patch(typeof(Verse.Rand).GetMethod(nameof(Verse.Rand.Chance)),transpiler:new HarmonyMethod(typeof(RM_HomeWalkTap),nameof(RM_HomeWalkTap.RewriteNativeChance)));
  h.Patch(method,transpiler:new HarmonyMethod(typeof(RM_HomeWalkTap),nameof(RM_HomeWalkTap.Rewrite)));
  for(int i=0;i<fixtures.Count;i++)
  {
   var seen=new List<RM_HomeChanceObservation>();RM_HomeWalkTap.Failure=null;RM_HomeWalkTap.Sink=o=>seen.Add(o);var f=fixtures[i];var result=f.Run();
   if(Shape(result)!=original[i].Item1||Verse.Rand.Reads!=original[i].Item2||Verse.Rand.Calls!=original[i].Item3||seen.Count!=Verse.Rand.Calls||RM_HomeWalkTap.Failure!=null)faults++;
   foreach(var o in seen)if(o.Index<0||o.Index>=f.N||o.Stand.Length<2||o.Stand.Distinct().Count()!=o.Stand.Length||!o.Stand.Contains(o.Index)||o.Draws.Length!=1||o.Result!=(o.Draws[0]<o.Probability))faults++;
   if(f.N==2&&seen.Any(o=>!o.Stand.OrderBy(member=>member).SequenceEqual(new[]{0,1})))faults++;
   cases++;
  }
  int calls=0;RM_HomeWalkTap.Sink=o=>throw new Exception("planted sink fault");RM_HomeWalkTap.Failure=null;
  bool answer=RM_HomeWalkTap.Chance(p=>{calls++;RM_HomeWalkTap.NativeDraw(.2f);return true;},.5f,0,new List<int>{0,1});
  if(!answer||calls!=1||RM_HomeWalkTap.Failure==null)faults++;cases++;
  RM_HomeWalkTap.Sink=o=>{if(o.Draws.Length!=2)faults++;};RM_HomeWalkTap.Failure=null;
  RM_HomeWalkTap.Chance(p=>{Verse.Rand.Chance(p);return Verse.Rand.Chance(p);},.5f,0,new List<int>{0,1});
  if(RM_HomeWalkTap.Failure==null){Console.WriteLine("two native draws accepted");faults++;}cases++;
  RM_HomeWalkTap.Sink=null;
  Console.WriteLine("home native tap worst="+faults+" changed decisions/draws/missing source; limit=0; cases="+cases);return faults==0?0:1;
 }
}
