"""Compile the exact bounded native timing ledger and lifecycle cleanup, without a player or clock warp."""
from pathlib import Path
import os,re,subprocess,tempfile
HERE=Path(__file__).resolve().parent

def _method(source,signature):
    at=source.index(signature);left=source.index('{',at);depth=1;end=left+1
    while depth:
        depth+=(source[end]=='{')-(source[end]=='}');end+=1
    return source[at:end]

def run():
    source=(HERE/'Source/RM_ProductionTimingObservation.cs').read_text()
    pure=source.split('// PURE_TIMING_LEDGER_BEGIN')[1].split('// PURE_TIMING_LEDGER_END')[0]
    state_line=re.search(r'^\s*static Map target;[^\n]+$',source,re.M).group(0)
    watch_src=_method(source,'static void Watch()')
    end_src=_method(source,'static void End(string why)')
    stop_src=_method(source,'public static string StopTiming()')
    program='''using System;using System.Collections.Generic;using System.Linq;using System.Reflection;
namespace RimMandrake.LeaningScrub {
%s
 public class Map {}
 public class Game {}
 public static class Current {public static Game Game;}
 public class TickClock {public int TicksGame;}
 public static class Find {public static List<Map> Maps=new List<Map>();public static TickClock TickManager=new TickClock();}
 public static class Stopwatch {public static long Stamp=100;public static long GetTimestamp()=>Stamp;}
 public sealed class Harmony {public static int Unpatches;public static string LastUnpatched;public Harmony(string id){}public void UnpatchAll(string id){Unpatches++;LastUnpatched=id;}}
 public static class ObsHarness
 {
  const string Id="mandrake.rm.leaningscrub.production-timing";
  static readonly RM_ProductionTimingLedger ledger=new RM_ProductionTimingLedger();
#pragma warning disable 0169, 0414
  %s
#pragma warning restore 0169, 0414
  %s
  %s
  %s
  public static string ReadTiming(){Watch();return ended??"";}
  public static void Arm(Map m,Game g,int tick,long stamp,int ticks,int rows,long real)
  {
   Current.Game=g;Find.Maps=new List<Map>{m};Find.TickManager.TicksGame=tick;Stopwatch.Stamp=stamp;
   Harmony.Unpatches=0;Harmony.LastUnpatched=null;ended=null;target=m;game=g;gameDepth=0;
   typeof(ObsHarness).GetField("armed",BindingFlags.Static|BindingFlags.NonPublic)?.SetValue(null,true);
   ledger.Stop();if(!ledger.Begin(tick,stamp,ticks,rows,real,7))throw new InvalidOperationException("arm failed");
  }
  public static RM_ProductionTimingLedger Ledger=>ledger;
  public static bool HasRefs=>target!=null||game!=null;
  public static string Ended=>ended;
  public static void RunWatch()=>Watch();
 }
}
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
  l.Stop();C(l.Begin(10,100,cap,cap,1000,7));a=l.Enter(true,7,150);l.Leave("backwards",a,149,null);C(l.Samples.Count==0&&l.Failure!=null&&l.Depth==0);
  l.Stop();C(l.Begin(10,100,cap,cap,1000,7));a=l.Enter(true,7,150);l.Leave("once",a,151,null);l.Leave("underflow",a,152,null);C(l.Orphans==1&&l.Failure!=null&&l.Samples.Count==1&&l.Depth==0);
 }
 var b=new RimMandrake.LeaningScrub.RM_ProductionTimingLedger();C(b.Begin(10,100,20,20,1000,7));C(b.Expired(9,101)&&b.Failure!=null);b.Stop();C(b.Begin(10,100,20,20,1000,7));C(b.Expired(11,99)&&b.Failure!=null);
 var z=new RimMandrake.LeaningScrub.RM_ProductionTimingLedger();C(!z.Begin(0,0,0,1,1,1));C(!z.Begin(0,0,1,0,1,1));C(!z.Begin(0,0,1,1,0,1));
 // Exact Watch/StopTiming/End cleanup after overflow and backwards-clock expiry.
 var m=new RimMandrake.LeaningScrub.Map();var g=new RimMandrake.LeaningScrub.Game();
 RimMandrake.LeaningScrub.ObsHarness.Arm(m,g,10,100,10,1,1000);
 long s1=RimMandrake.LeaningScrub.ObsHarness.Ledger.Enter(true,7,101);RimMandrake.LeaningScrub.ObsHarness.Ledger.Leave("c1",s1,102,null);
 long s2=RimMandrake.LeaningScrub.ObsHarness.Ledger.Enter(true,7,103);RimMandrake.LeaningScrub.ObsHarness.Ledger.Leave("c2",s2,104,null);
 C(RimMandrake.LeaningScrub.ObsHarness.Ledger.Overflow&&!RimMandrake.LeaningScrub.ObsHarness.Ledger.Active);
 RimMandrake.LeaningScrub.ObsHarness.RunWatch();
 C(RimMandrake.LeaningScrub.Harmony.Unpatches==1&&!RimMandrake.LeaningScrub.ObsHarness.HasRefs&&RimMandrake.LeaningScrub.ObsHarness.Ended=="overflow");
 RimMandrake.LeaningScrub.ObsHarness.Arm(m,g,10,100,10,1,1000);
 s1=RimMandrake.LeaningScrub.ObsHarness.Ledger.Enter(true,7,101);RimMandrake.LeaningScrub.ObsHarness.Ledger.Leave("c1",s1,102,null);
 s2=RimMandrake.LeaningScrub.ObsHarness.Ledger.Enter(true,7,103);RimMandrake.LeaningScrub.ObsHarness.Ledger.Leave("c2",s2,104,null);
 RimMandrake.LeaningScrub.ObsHarness.StopTiming();
 C(RimMandrake.LeaningScrub.Harmony.Unpatches==1&&!RimMandrake.LeaningScrub.ObsHarness.HasRefs&&RimMandrake.LeaningScrub.ObsHarness.Ended=="overflow");
 RimMandrake.LeaningScrub.ObsHarness.Arm(m,g,10,100,10,5,1000);
 RimMandrake.LeaningScrub.Find.TickManager.TicksGame=9;RimMandrake.LeaningScrub.Stopwatch.Stamp=105;
 RimMandrake.LeaningScrub.ObsHarness.RunWatch();
 C(RimMandrake.LeaningScrub.Harmony.Unpatches==1&&!RimMandrake.LeaningScrub.ObsHarness.HasRefs&&RimMandrake.LeaningScrub.ObsHarness.Ended=="fault");
 Console.WriteLine("native timing ledger worst="+faults+" incorrect samples/scope/cleanup limit=0 cases="+cases);return faults==0?0:1;
}}
'''%(pure,state_line,watch_src,end_src,stop_src)
    with tempfile.TemporaryDirectory(prefix='scrub-native-timing-') as tmp:
        p=Path(tmp);(p/'Program.cs').write_text(program)
        (p/'check.csproj').write_text('<Project Sdk="Microsoft.NET.Sdk"><PropertyGroup><OutputType>Exe</OutputType><TargetFramework>net10.0</TargetFramework><EnableDefaultCompileItems>false</EnableDefaultCompileItems></PropertyGroup><ItemGroup><Compile Include="Program.cs"/></ItemGroup></Project>')
        return subprocess.run([str(Path.home()/'.dotnet/dotnet'),'run','--project',str(p/'check.csproj'),'--verbosity','quiet'],env=dict(os.environ,DOTNET_SYSTEM_GLOBALIZATION_INVARIANT='1',DOTNET_CLI_TELEMETRY_OPTOUT='1')).returncode

if __name__=='__main__':raise SystemExit(run())
