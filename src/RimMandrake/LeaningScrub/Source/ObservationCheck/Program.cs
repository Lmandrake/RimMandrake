// deliberately NOT in the shipping csproj; selftest_observer_readonly.py compiles this standalone program.
// Inspect the actual shipped callbacks without executing a Unity player.
using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Reflection;
using System.Reflection.Emit;
using System.Reflection.Metadata;
using System.Reflection.Metadata.Ecma335;
using System.Reflection.PortableExecutable;

static class Program
{
 static MetadataReader reader;
 static string TypeName(EntityHandle handle)
 {
  if(handle.Kind==HandleKind.TypeReference){var t=reader.GetTypeReference((TypeReferenceHandle)handle);return reader.GetString(t.Namespace)+"."+reader.GetString(t.Name);}
  if(handle.Kind==HandleKind.TypeDefinition){var t=reader.GetTypeDefinition((TypeDefinitionHandle)handle);return reader.GetString(t.Namespace)+"."+reader.GetString(t.Name);}
  return "";
 }
 static bool Observation(TypeDefinitionHandle handle)
 {
  var t=reader.GetTypeDefinition(handle);string name=reader.GetString(t.Name),ns=reader.GetString(t.Namespace);
  if(ns=="RimMandrake.LeaningScrub"&&(name.Contains("Observation")||name=="RM_LoadedMapFlights"||name=="RM_HomeWalkTap"))return true;
  var parent=t.GetDeclaringType();return !parent.IsNil&&Observation(parent);
 }
 static (string,string) Method(EntityHandle handle)
 {
  if(handle.Kind==HandleKind.MethodSpecification)return Method(reader.GetMethodSpecification((MethodSpecificationHandle)handle).Method);
  if(handle.Kind==HandleKind.MemberReference){var m=reader.GetMemberReference((MemberReferenceHandle)handle);return (TypeName(m.Parent),reader.GetString(m.Name));}
  if(handle.Kind==HandleKind.MethodDefinition){var m=reader.GetMethodDefinition((MethodDefinitionHandle)handle);return (TypeName(m.GetDeclaringType()),reader.GetString(m.Name));}
  return ("","");
 }
 static bool Mutates(string type,string name) =>
  type=="RimWorld.Plant"&&name=="YieldNow" ||
  type=="Verse.GenMath"&&name=="RoundRandom" ||
  type=="Verse.Rand"&&new[]{"get_Value","get_Bool","Range","RangeInclusive","Chance","set_Seed","PushState","PopState"}.Contains(name) ||
  type=="UnityEngine.Random" ||
  type=="Verse.Thing"&&name=="Destroy" ||
  type=="Verse.ThingMaker"&&name=="MakeThing" || type=="Verse.GenSpawn"&&name=="Spawn" ||
  type=="Verse.AI.Pawn_JobTracker"&&new[]{"StartJob","TryTakeOrderedJob"}.Contains(name);
 static int Main(string[] args)
 {
  var codes=typeof(OpCodes).GetFields(BindingFlags.Public|BindingFlags.Static).Where(f=>f.FieldType==typeof(OpCode)).Select(f=>(OpCode)f.GetValue(null)).ToDictionary(c=>c.Value);
  int faults=0,cases=0;
  using(var stream=File.OpenRead(args[0]))using(var pe=new PEReader(stream))
  {
   reader=pe.GetMetadataReader();
   foreach(var typeHandle in reader.TypeDefinitions)
   {
    if(!Observation(typeHandle))continue;
    foreach(var methodHandle in reader.GetTypeDefinition(typeHandle).GetMethods())
    {
     var method=reader.GetMethodDefinition(methodHandle);if(method.RelativeVirtualAddress==0)continue;cases++;
     var bytes=pe.GetMethodBody(method.RelativeVirtualAddress).GetILBytes();int at=0;
     while(at<bytes.Length)
     {
      short value=bytes[at++];if(value==254)value=(short)(0xfe00|bytes[at++]);var op=codes[value];
      if(op.OperandType==OperandType.InlineMethod)
      {
       var target=Method(MetadataTokens.EntityHandle(BitConverter.ToInt32(bytes,at)));
       if(Mutates(target.Item1,target.Item2)){faults++;Console.WriteLine("FORBIDDEN "+TypeName(typeHandle)+"."+reader.GetString(method.Name)+" -> "+target.Item1+"."+target.Item2);}
      }
      switch(op.OperandType)
      {
       case OperandType.InlineNone:break;
       case OperandType.ShortInlineBrTarget:case OperandType.ShortInlineI:case OperandType.ShortInlineVar:at++;break;
       case OperandType.InlineVar:at+=2;break;
       case OperandType.InlineI8:case OperandType.InlineR:at+=8;break;
       case OperandType.InlineSwitch:at+=4+4*BitConverter.ToInt32(bytes,at);break;
       default:at+=4;break;
      }
     }
    }
   }
  }
  if(cases==0)faults++;
  Console.WriteLine("shipped observation callbacks worst="+faults+" direct random/gameplay writers; limit=0; cases="+cases);
  return faults==0?0:1;
 }
}
