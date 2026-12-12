"""Check compiled bridge export arity against the native static_call grammar."""
import os
from pathlib import Path
import subprocess
import tempfile

API_PROGRAM = r'''
using System;
using System.IO;
using System.Reflection;
using System.Reflection.Metadata;
using System.Reflection.PortableExecutable;
using System.Collections.Generic;
class Api {
 static int Main(string[] args) {
  var want=new Dictionary<string,int>();
  foreach(var entry in args[2].Split(',')) {var pair=entry.Split(':');want[pair[0]]=int.Parse(pair[1]);}
  int faults=0,cases=want.Count;
  var matches=new Dictionary<string,int>();
  foreach(var name in want.Keys)matches[name]=0;
  using(var stream=File.OpenRead(args[0])) using(var pe=new PEReader(stream)) {
   var reader=pe.GetMetadataReader();
   foreach(var handle in reader.TypeDefinitions) {
    var type=reader.GetTypeDefinition(handle);
    if(reader.GetString(type.Namespace)+"."+reader.GetString(type.Name)!=args[1])continue;
    foreach(var methodHandle in type.GetMethods()) {
     var method=reader.GetMethodDefinition(methodHandle); var name=reader.GetString(method.Name);
     if(!want.ContainsKey(name))continue;
     var blob=reader.GetBlobReader(method.Signature);var header=blob.ReadSignatureHeader();
     if(header.IsGeneric)blob.ReadCompressedInteger();
     var count=blob.ReadCompressedInteger();
     if(count==want[name] && (method.Attributes&(MethodAttributes.Public|MethodAttributes.Static))==(MethodAttributes.Public|MethodAttributes.Static))matches[name]++;
    }
   }
  }
  foreach(var count in matches.Values)if(count!=1)faults++;
  Console.WriteLine("runtime bridge API worst="+faults+" uncallable signatures; limit=0; cases="+cases);
  return faults==0?0:1;
 }
}'''

def check_static_api(dll,type_name,methods):
    """Read the shipped DLL's public static parameter counts without loading game code."""
    with tempfile.TemporaryDirectory(prefix='scrub-runtime-api-') as tmp:
        p=Path(tmp)
        (p/'Program.cs').write_text(API_PROGRAM)
        (p/'check.csproj').write_text('<Project Sdk="Microsoft.NET.Sdk"><PropertyGroup><OutputType>Exe</OutputType><TargetFramework>net10.0</TargetFramework></PropertyGroup></Project>')
        result=subprocess.run([str(Path.home()/'.dotnet/dotnet'),'run','--project',str(p/'check.csproj'),'--verbosity','quiet','--',str(dll),type_name,','.join(name+':'+str(count) for name,count in methods.items())],
            env=dict(os.environ,DOTNET_SYSTEM_GLOBALIZATION_INVARIANT='1',DOTNET_CLI_TELEMETRY_OPTOUT='1'))
        assert result.returncode==0,type_name+' does not match native static_call argument grammar'
    return len(methods)

