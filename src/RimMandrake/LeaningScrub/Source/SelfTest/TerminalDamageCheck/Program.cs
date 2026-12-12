// deliberately NOT in the adjacent csproj; selftest_terminal_damage_native.py builds this generated native fixture.
// Run shipped pure decisions and inspect native callback links without executing Find or Unity.
using System;
using System.IO;
using System.Linq;
using System.Collections.Generic;
using System.Reflection;
using System.Reflection.Emit;
using System.Reflection.Metadata;
using System.Reflection.Metadata.Ecma335;
using System.Reflection.PortableExecutable;
using RimMandrake.LeaningScrub;
class Program
{
 static int cases;static void Check(bool ok,string why){cases++;if(!ok)throw new Exception(why);}
 static string TypeName(MetadataReader r,EntityHandle h)
 {
  if(h.Kind==HandleKind.TypeDefinition){var t=r.GetTypeDefinition((TypeDefinitionHandle)h);return r.GetString(t.Namespace)+"."+r.GetString(t.Name);}
  if(h.Kind==HandleKind.TypeReference){var t=r.GetTypeReference((TypeReferenceHandle)h);return r.GetString(t.Namespace)+"."+r.GetString(t.Name);}
  return "";
 }
 static string Target(MetadataReader r,EntityHandle h)
 {
  if(h.Kind==HandleKind.MethodSpecification)return Target(r,r.GetMethodSpecification((MethodSpecificationHandle)h).Method);
  if(h.Kind==HandleKind.MethodDefinition){var m=r.GetMethodDefinition((MethodDefinitionHandle)h);return TypeName(r,m.GetDeclaringType())+"."+r.GetString(m.Name);}
  if(h.Kind==HandleKind.MemberReference){var m=r.GetMemberReference((MemberReferenceHandle)h);return TypeName(r,m.Parent)+"."+r.GetString(m.Name);}
  return "";
 }
 static HashSet<string> Calls(PEReader pe,MetadataReader r,MethodDefinition method)
 {
  var ops=typeof(OpCodes).GetFields(BindingFlags.Public|BindingFlags.Static).Where(f=>f.FieldType==typeof(OpCode)).Select(f=>(OpCode)f.GetValue(null)).ToDictionary(c=>c.Value);
  var calls=new HashSet<string>();var bytes=pe.GetMethodBody(method.RelativeVirtualAddress).GetILBytes();int at=0;
  while(at<bytes.Length)
  {
   short code=bytes[at++];if(code==254)code=(short)(0xfe00|bytes[at++]);var op=ops[code];
   if(op.OperandType==OperandType.InlineMethod)calls.Add(Target(r,MetadataTokens.EntityHandle(BitConverter.ToInt32(bytes,at))));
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
  return calls;
 }
 static int Main(string[] args)
 {
  try
  {
   var capture=new object();var replacement=new object();
   foreach(bool watched in new[]{false,true})foreach(bool sameCapture in new[]{false,true})
   foreach(bool active in new[]{false,true})foreach(bool sameId in new[]{false,true})
   {
    var state=RM_DamageObservationKernel.Before(capture,"before","original-target",watched);
    Check((state!=null)==watched,"unwatched target entered damage channel");
    Check(RM_DamageObservationKernel.Retains(state,sameCapture?capture:replacement,active,sameId?"before":"replacement")==
          (watched&&sameCapture&&active&&sameId),"capture lifetime or original token/ID boundary");
    if(state!=null)Check(state.Target=="original-target","terminal target identity was lost");
   }
   // Invoke the exact shipped callback bodies with controlled edge facts.
   // The target's native watch/map fact disappears between prefix and postfix.
   foreach(bool watched in new[]{false,true})foreach(bool sameCapture in new[]{false,true})
   foreach(bool active in new[]{false,true})foreach(bool sameId in new[]{false,true})
   {
    var original=new RM_MapComponent_StallFormsObservation{Watched=watched};var target=new Thing();
    RM_StallFormsObservation.Active=original;
    RM_StallFormsObservation.DamageBefore(target,out var state);
    target.Destroyed=true;original.Core.Active=active;original.Core.Id=sameId?"before":"after";
    RM_StallFormsObservation.Active=sameCapture?original:new RM_MapComponent_StallFormsObservation{Watched=true};
    RM_StallFormsObservation.DamageAfter(target,new DamageInfo{Amount=3},new DamageWorker.DamageResult{totalDamageDealt=2},state);
    bool emitted=watched&&sameCapture&&active&&sameId;
    Check(original.Events.Count==(emitted?1:0),"native callback lost terminal event or retained a foreign/closed capture");
    if(emitted)Check((string)original.Events[0][0]=="target"&&(string)original.Events[0][1]=="original-target","native terminal event lost original identity");
   }
   Check(RM_DamageObservationKernel.Before(null,"id","target",true)==null,"absent capture accepted");
   Check(!RM_DamageObservationKernel.Retains(null,capture,true,"before"),"absent original state accepted");
   using(var stream=File.OpenRead(args[0]))using(var pe=new PEReader(stream))
   {
    var r=pe.GetMetadataReader();var type=r.TypeDefinitions.Single(h=>TypeName(r,h)=="RimMandrake.LeaningScrub.RM_StallFormsObservation");
    foreach(var pair in new[]{("DamageBefore","Before"),("DamageAfter","Retains")})
    {
     var method=r.GetMethodDefinition(r.GetTypeDefinition(type).GetMethods().Single(h=>r.GetString(r.GetMethodDefinition(h).Name)==pair.Item1));
     var calls=Calls(pe,r,method);Check(calls.Contains("RimMandrake.LeaningScrub.RM_DamageObservationKernel."+pair.Item2),"shipped native callback bypasses pure damage decision");
     if(pair.Item1=="DamageAfter")Check(!calls.Any(c=>new[]{".Watches",".get_MapHeld",".get_Map",".get_Spawned"}.Any(c.EndsWith)),"post-damage callback rechecks a destroyed target's map");
    }
   }
   Console.WriteLine("terminal damage decision worst=0 lost or foreign events; limit=0; cases="+cases);return 0;
  }
  catch(Exception error){Console.WriteLine("terminal damage decision worst=1 lost or foreign events; limit=0; cases="+cases+" "+error);return 1;}
 }
}
