#!/usr/bin/env python3
"""Compile the shipped generic map/pawn selector without a Unity player."""
import os
from pathlib import Path
import subprocess
import tempfile

HERE=Path(__file__).resolve().parent
CORE=HERE/'JawaBench.BridgeTools/JawaBenchRangeMapCore.cs'


def main():
    if not CORE.is_file():
        print('FAIL missing shipped map/needs selector; worst=1 limit=0 cases=1');return 1
    program=r'''using System;
using System.Collections.Generic;
using System.Linq;
using JawaBench.BridgeTools;
class Pawn {public string Id;public string Number;public int Map;}
class Program {
 static int cases;
 static void Check(bool ok) {cases++;if(!ok)throw new Exception("selection mismatch case"+cases);}
 static List<Pawn> Select(List<Pawn> values,params string[] ids)=>JawaBenchRangeMapCore.Resolve(values,ids,p=>p.Id,p=>p.Number);
 static void Refuse(List<Pawn> values,params string[] ids) {bool refused=false;try{Select(values,ids);}catch(InvalidOperationException){refused=true;}Check(refused);}
 static void Main() {
  for(int left=0;left<8;left++)for(int right=0;right<8;right++) {
   var values=new List<Pawn>();int id=0;
   for(int map=0;map<2;map++)for(int j=0;j<(map==0?left:right);j++) {id++;values.Add(new Pawn{Id="Human"+id,Number=id.ToString(),Map=map});}
   foreach(var p in values) {Check(Select(values,p.Id).Single()==p);Check(Select(values,p.Number).Single()==p);}
   Check(Select(values,values.Select(p=>p.Id).ToArray()).Count==values.Count);
   Check(Select(values).Count==0);Refuse(values,"absent");
  }
  var a=new Pawn{Id="Human1",Number="1",Map=0};var b=new Pawn{Id="Human2",Number="2",Map=1};
  var both=new List<Pawn>{a,b};Check(Select(both,"Human1","2").SequenceEqual(new[]{a,b}));
  Check(Select(both,"Human1","1").SequenceEqual(new[]{a}));
  Refuse(new List<Pawn>{a,new Pawn{Id="Human1",Number="3",Map=2}},"Human1");
  Refuse(both,"Human1","missing");
  for(int map=0;map<32;map++)for(int excluded=-1;excluded<32;excluded++)
   Check(JawaBenchRangeMapCore.Held(map,excluded)==(map!=excluded));
  Console.WriteLine("native map/needs selection worst=0 lost/ambiguous selections limit=0 cases="+cases);
 }
}'''
    with tempfile.TemporaryDirectory(prefix='range-map-selector-') as td:
        root=Path(td);(root/'Program.cs').write_text(program)
        from xml.sax.saxutils import escape
        (root/'Probe.csproj').write_text('<Project Sdk="Microsoft.NET.Sdk"><PropertyGroup><TargetFramework>net10.0</TargetFramework><OutputType>Exe</OutputType></PropertyGroup><ItemGroup><Compile Include="'+escape(str(CORE))+'" /></ItemGroup></Project>')
        env=dict(os.environ,DOTNET_SYSTEM_GLOBALIZATION_INVARIANT='1',DOTNET_CLI_TELEMETRY_OPTOUT='1')
        result=subprocess.run([str(Path.home()/'.dotnet/dotnet'),'run','--project',str(root/'Probe.csproj'),'-c','Release'],
                              env=env,text=True,capture_output=True,timeout=120)
        print(result.stdout,end='');print(result.stderr,end='')
        return result.returncode


if __name__=='__main__':raise SystemExit(main())
