// Read actual native callback IL without executing Verse/Find/Unity.
using System;
using System.IO;
using System.Linq;
using System.Collections.Generic;
using System.Reflection;
using System.Reflection.Emit;
using System.Reflection.Metadata;
using System.Reflection.Metadata.Ecma335;
using System.Reflection.PortableExecutable;
static class CrownCaller
{
 sealed class Instruction{public int At,End;public OpCode Op;public int Token,Branch;}
 static string TypeName(MetadataReader r,EntityHandle h)
 {
  if(h.Kind==HandleKind.TypeReference){var t=r.GetTypeReference((TypeReferenceHandle)h);return r.GetString(t.Namespace)+"."+r.GetString(t.Name);}
  if(h.Kind==HandleKind.TypeDefinition){var t=r.GetTypeDefinition((TypeDefinitionHandle)h);return r.GetString(t.Namespace)+"."+r.GetString(t.Name);}
  return "";
 }
 static (string,string) Member(MetadataReader r,int token)
 {
  EntityHandle h=MetadataTokens.EntityHandle(token);
  if(h.Kind==HandleKind.MemberReference){var m=r.GetMemberReference((MemberReferenceHandle)h);return (TypeName(r,m.Parent),r.GetString(m.Name));}
  if(h.Kind==HandleKind.MethodDefinition){var m=r.GetMethodDefinition((MethodDefinitionHandle)h);return (TypeName(r,m.GetDeclaringType()),r.GetString(m.Name));}
  if(h.Kind==HandleKind.FieldDefinition){var f=r.GetFieldDefinition((FieldDefinitionHandle)h);return (TypeName(r,f.GetDeclaringType()),r.GetString(f.Name));}
  return ("","");
 }
 static List<Instruction> Read(PEReader pe,MethodDefinition m)
 {
  var opcodes=typeof(OpCodes).GetFields(BindingFlags.Public|BindingFlags.Static).Where(f=>f.FieldType==typeof(OpCode)).Select(f=>(OpCode)f.GetValue(null)).ToDictionary(o=>o.Value);
  var bytes=pe.GetMethodBody(m.RelativeVirtualAddress).GetILBytes();var result=new List<Instruction>();int at=0;
  while(at<bytes.Length)
  {
   var row=new Instruction{At=at};short value=bytes[at++];if(value==254)value=(short)(0xfe00|bytes[at++]);row.Op=opcodes[value];
   switch(row.Op.OperandType)
   {
    case OperandType.InlineNone:break;
    case OperandType.ShortInlineBrTarget:row.Branch=at+1+(sbyte)bytes[at];at++;break;
    case OperandType.InlineBrTarget:row.Branch=at+4+BitConverter.ToInt32(bytes,at);at+=4;break;
    case OperandType.InlineMethod:case OperandType.InlineField:row.Token=BitConverter.ToInt32(bytes,at);at+=4;break;
    case OperandType.ShortInlineI:case OperandType.ShortInlineVar:at++;break;
    case OperandType.InlineVar:at+=2;break;
    case OperandType.InlineI8:case OperandType.InlineR:at+=8;break;
    case OperandType.InlineSwitch:at+=4+4*BitConverter.ToInt32(bytes,at);break;
    default:at+=4;break;
   }
   row.End=at;result.Add(row);
  }
  return result;
 }
 public static bool Check(string path)
 {
  int faults=0,cases=0;const string kernel="RimMandrake.LeaningScrub.RM_CrownMobKernel";
  using(var stream=File.OpenRead(path))using(var pe=new PEReader(stream))
  {
   var r=pe.GetMetadataReader();var rows=new Dictionary<string,List<Instruction>>();
   foreach(var typeHandle in r.TypeDefinitions)
   {
    if(TypeName(r,typeHandle)!="RimMandrake.LeaningScrub.RM_MapComponent_CrownMob")continue;
    foreach(var mh in r.GetTypeDefinition(typeHandle).GetMethods()){var m=r.GetMethodDefinition(mh);if(m.RelativeVirtualAddress!=0)rows[r.GetString(m.Name)]=Read(pe,m);}
   }
   foreach(var pair in new[]{("MapComponentTick","Holds"),("MapComponentTick","HasRoom"),("MapComponentTick","CanSend"),("IsMobber","IsMobber"),("IsIdle","IsIdle")})
   {
    cases++;if(!rows.TryGetValue(pair.Item1,out var body)||!body.Any(i=>i.Op.OperandType==OperandType.InlineMethod&&Member(r,i.Token)==(kernel,pair.Item2)))faults++;
   }
   if(rows.TryGetValue("MapComponentTick",out var tick))
   {
    int holds=tick.FindIndex(i=>i.Op.OperandType==OperandType.InlineMethod&&Member(r,i.Token)==(kernel,"Holds"));
    int canSend=tick.FindIndex(i=>i.Op.OperandType==OperandType.InlineMethod&&Member(r,i.Token)==(kernel,"CanSend"));
    int send=tick.FindIndex(i=>i.Op.OperandType==OperandType.InlineMethod&&Member(r,i.Token).Item2=="TrySendToStand");cases++;
    if(holds<0||send<0||holds>=send||holds+1>=tick.Count||tick[holds+1].Op.FlowControl!=FlowControl.Cond_Branch)faults++;
    else
    {
     var branch=tick[holds+1];cases++;
     // A false resident/transit membership must bypass the counted increment;
     // count gate is before dispatch, rather than an unused linked call.
     if(branch.Branch<=branch.End||branch.Branch>=tick[send].At||!tick.Any(i=>i.At>=branch.End&&i.At<branch.Branch&&i.Op==OpCodes.Add))faults++;
     // The Holds call must consume live in-flight Goto job and target facts,
     // not hardcoded false constants that omit en-route mobbers from held.
     var beforeHolds=tick.Take(holds).Where(i=>i.Op.OperandType==OperandType.InlineMethod||i.Op.OperandType==OperandType.InlineField).Select(i=>Member(r,i.Token).Item2).ToHashSet();
     cases++;
     if(!beforeHolds.Contains("get_CurJobDef")||!beforeHolds.Contains("Goto")||!beforeHolds.Contains("targetA")||!beforeHolds.Contains("get_IsValid")||!beforeHolds.Contains("get_Cell"))faults++;
    }
    cases++;
    // A false CanSend result must conditionally skip TrySendToStand.
    if(canSend<0||send<0||canSend>=send||canSend+1>=tick.Count||tick[canSend+1].Op.FlowControl!=FlowControl.Cond_Branch||tick[canSend+1].Branch<=tick[send].At)faults++;
   }
   if(rows.TryGetValue("IsIdle",out var idle))
   {
    cases++;if(!idle.Any(i=>i.Op.OperandType==OperandType.InlineField&&Member(r,i.Token).Item2=="playerForced")||!idle.Any(i=>i.Op.OperandType==OperandType.InlineMethod&&Member(r,i.Token).Item2=="get_InMentalState"))faults++;
   }
  }
  Console.WriteLine("compiled Crown caller worst="+faults+" unlinked/unused decision gates; limit=0; cases="+cases);return faults==0;
 }
}
