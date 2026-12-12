// Observation only. This wrapper forwards the original delegate exactly once.
using System;
using System.Collections.Generic;
using System.Linq;
using System.Reflection;
using System.Reflection.Emit;
using HarmonyLib;

namespace RimMandrake.LeaningScrub
{
 public sealed class RM_HomeChanceObservation
 {
  public int Index;public int[] Stand;public float Probability;public bool Result;public float[] Draws;
 }
 public static class RM_HomeWalkTap
 {
  [ThreadStatic] public static Action<RM_HomeChanceObservation> Sink;
  [ThreadStatic] public static string Failure;
  [ThreadStatic] private static List<float> draws;
  public static void NativeDraw(float value)
  {
   if(draws==null)return;
   // Native Chance consumes at most one Value. Retain one extra value to
   // diagnose a violated call contract without permitting unbounded memory.
   if(draws.Count<2)draws.Add(value);
   if(draws.Count>1)Failure="native chance consumed more than one random value";
  }
  public static bool Chance(Func<float,bool> original,float probability,int index,List<int> stand)
  {
   if(Sink==null)return original(probability);
   var previous=draws;draws=new List<float>();bool result;
   try
   {
    result=original(probability);
    try{Sink(new RM_HomeChanceObservation{Index=index,Stand=stand.ToArray(),Probability=probability,Result=result,Draws=draws.ToArray()});}
    catch(Exception e){Failure="tail observation failed: "+e.Message;}
   }
   finally{draws=previous;}
   return result;
  }
  private static CodeInstruction Clone(CodeInstruction c)
  {
   var x=new CodeInstruction(c.opcode,c.operand);x.labels.AddRange(c.labels);x.blocks.AddRange(c.blocks);return x;
  }
  private static bool LocalLoad(CodeInstruction c)=>c.opcode.Name.StartsWith("ldloc",StringComparison.Ordinal);
  public static IEnumerable<CodeInstruction> RewriteNativeChance(IEnumerable<CodeInstruction> instructions)
  {
   var code=instructions.Select(Clone).ToList();int found=0;
   for(int i=0;i<code.Count;i++)
   {
    if(!(code[i].operand is MethodInfo getter)||getter.Name!="get_Value"||getter.DeclaringType.FullName!="Verse.Rand")continue;
    // Duplicate the value already on the evaluation stack. Never invoke a
    // getter again: this remains valid if the JIT inlines the native getter.
    code.Insert(i+1,new CodeInstruction(OpCodes.Dup));
    code.Insert(i+2,new CodeInstruction(OpCodes.Call,typeof(RM_HomeWalkTap).GetMethod(nameof(NativeDraw))));i+=2;found++;
   }
   if(found!=1)throw new InvalidOperationException("native Chance value read count changed: "+found);
   return code;
  }
  public static IEnumerable<CodeInstruction> Rewrite(IEnumerable<CodeInstruction> instructions)
  {
   var code=instructions.Select(Clone).ToList();int found=0;
   var invoke=typeof(Func<float,bool>).GetMethod("Invoke");var count=typeof(List<int>).GetProperty("Count").GetGetMethod();
   var wrapper=typeof(RM_HomeWalkTap).GetMethod(nameof(Chance));
   for(int i=0;i<code.Count;i++)
   {
    if(!(code[i].operand is MethodInfo m)||m!=invoke)continue;
    if(i<3||code[i-1].opcode!=OpCodes.Ldelem_R4||!LocalLoad(code[i-2]))throw new InvalidOperationException("Walking chance source-index instruction pattern changed");
    int stand=-1;
    for(int j=i-3;j>0;j--)if(code[j].operand is MethodInfo getter&&getter==count){stand=j-1;break;}
    if(stand<0||!LocalLoad(code[stand]))throw new InvalidOperationException("Walking chance stand instruction pattern changed");
    var index=new CodeInstruction(code[i-2].opcode,code[i-2].operand);
    index.labels.AddRange(code[i].labels);index.blocks.AddRange(code[i].blocks);
    var members=new CodeInstruction(code[stand].opcode,code[stand].operand);
    code[i]=new CodeInstruction(OpCodes.Call,wrapper);code.Insert(i,index);code.Insert(i+1,members);i+=2;found++;
   }
   if(found!=1)throw new InvalidOperationException("Walking chance call count changed: "+found);
   return code;
  }
 }
}
