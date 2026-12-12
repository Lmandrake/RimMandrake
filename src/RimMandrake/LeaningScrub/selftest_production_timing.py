"""Compile the exact bounded native timing ledger, without a player or clock warp."""
from pathlib import Path
import os,subprocess,tempfile
HERE=Path(__file__).resolve().parent

def run():
    source=(HERE/'Source/RM_ProductionTimingObservation.cs').read_text()
    pure=source.split('// PURE_TIMING_LEDGER_BEGIN')[1].split('// PURE_TIMING_LEDGER_END')[0]
    program='''using System;using System.Collections.Generic;using System.Linq;
namespace RimMandrake.LeaningScrub {%s}
class Program {static int cases,faults;static void C(bool v){cases++;if(!v)faults++;}
static int Main(){
 for(int cap=1;cap<=64;cap++) {
  var l=new RimMandrake.LeaningScrub.RM_ProductionTimingLedger();C(l.Begin(10,100,cap,cap*2,1000,7));
  C(!l.Begin(10,100,cap,cap*2,1000,7));
  long a=l.Enter(true,7,101);long n=l.Enter(true,7,102);C(n==-2);l.Leave("nested",n,104,null);l.Leave("outer",a,106,null);
  C(l.Samples.Count==1&&l.Samples[0].Duration==5&&l.Depth==0);
  C(l.Enter(false,7,107)==-1&&l.OtherMaps==1);
  C(l.Enter(true,8,108)==-1&&l.Foreign==1&&l.Failure!=null);
  l.Stop();C(!l.Active&&l.Enter(true,7,109)==-1);
  C(l.Begin(10,100,cap,cap,1000,7));
  for(int i=0;i<cap;i++){a=l.Enter(true,7,100+i*2);l.Leave("native",a,101+i*2,null);}
  C(l.Samples.Count==cap);a=l.Enter(true,7,500);l.Leave("overflow",a,501,null);C(l.Overflow&&l.Failure!=null&&!l.Active);
  C(l.Begin(10,100,cap,cap,1000,7));C(!l.Expired(10,100));C(l.Expired(10+cap,101));
  C(l.Begin(10,100,cap,cap,1000,7)==false);l.Stop();C(l.Begin(10,100,cap,cap,1000,7));C(l.Expired(11,1100));
  l.Stop();C(l.Begin(10,100,cap,cap,1000,7));l.Leave("orphan",0,101,null);C(l.Orphans==1&&l.Failure!=null);
  l.Stop();C(l.Begin(10,100,cap,cap,1000,7));a=l.Enter(true,7,120);l.Leave("throw",a,123,"InvalidOperationException");C(l.Samples[0].Error=="InvalidOperationException"&&l.Failure!=null);
 }
 var b=new RimMandrake.LeaningScrub.RM_ProductionTimingLedger();C(b.Begin(10,100,20,20,1000,7));C(b.Expired(9,101)&&b.Failure!=null);b.Stop();C(b.Begin(10,100,20,20,1000,7));C(b.Expired(11,99)&&b.Failure!=null);
 var z=new RimMandrake.LeaningScrub.RM_ProductionTimingLedger();C(!z.Begin(0,0,0,1,1,1));C(!z.Begin(0,0,1,0,1,1));C(!z.Begin(0,0,1,1,0,1));
 Console.WriteLine("native timing ledger worst="+faults+" incorrect samples/scope/cleanup limit=0 cases="+cases);return faults==0?0:1;
}}
'''%pure
    with tempfile.TemporaryDirectory(prefix='scrub-native-timing-') as tmp:
        p=Path(tmp);(p/'Program.cs').write_text(program)
        (p/'check.csproj').write_text('<Project Sdk="Microsoft.NET.Sdk"><PropertyGroup><OutputType>Exe</OutputType><TargetFramework>net10.0</TargetFramework><EnableDefaultCompileItems>false</EnableDefaultCompileItems></PropertyGroup><ItemGroup><Compile Include="Program.cs"/></ItemGroup></Project>')
        return subprocess.run([str(Path.home()/'.dotnet/dotnet'),'run','--project',str(p/'check.csproj'),'--verbosity','quiet'],env=dict(os.environ,DOTNET_SYSTEM_GLOBALIZATION_INVARIANT='1',DOTNET_CLI_TELEMETRY_OPTOUT='1')).returncode

if __name__=='__main__':raise SystemExit(run())
