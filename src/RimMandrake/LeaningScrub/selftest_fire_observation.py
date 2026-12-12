"""Compile the exact observer ledger and shipped movement producer offline.

Ranges: caller bounds1..16, native/context combinations, overflow, cancellation;
actual continuous changed-cell loopbacks vs unchanged-position notifications.
No game, Unity player, copied witness decision or live call is used.
"""
from pathlib import Path
import os,subprocess,tempfile
HERE=Path(__file__).resolve().parent

def method(source,name):
    start=source.index('public void '+name+'(');left=source.index('{',start);depth=1;end=left+1
    while depth:
        depth += (source[end]=='{')-(source[end]=='}');end+=1
    return source[start:end]

def run():
    source=(HERE/'Source/RM_FireObservation.cs').read_text()
    pure=source.split('// PURE_FIRE_LEDGER_BEGIN')[1].split('// PURE_FIRE_LEDGER_END')[0]
    moved=method((HERE.parent/'EnvironmentalHazards/Source/RM_WitnessEvidence.cs').read_text(),'Moved')
    program='''using System;using System.Collections.Generic;using System.Linq;
namespace RimMandrake.LeaningScrub { %s }
class IntVec3 {public int x,z;public IntVec3(int a,int b){x=a;z=b;}public static bool operator==(IntVec3 a,IntVec3 b)=>a.x==b.x&&a.z==b.z;public static bool operator!=(IntVec3 a,IntVec3 b)=>!(a==b);public override bool Equals(object o)=>o is IntVec3 c&&this==c;public override int GetHashCode()=>x*31+z;}
class Pawn{}
class Act {public int id;public Pawn maker;}
class Trace {public int act,sequence,tick,previous;public IntVec3 cell;}
static class RM_WitnessSettings {public static bool enabled=true;public static int sampleTicks=30;}
static class RM_WitnessKernel {public static bool Continuous(int x,int z,int a,int b)=>Math.Max(Math.Abs(a-x),Math.Abs(b-z))==1;}
class Producer {public List<Act> acts=new List<Act>();public List<Trace> traces=new List<Trace>();public int Now;
bool Present(Pawn p)=>p!=null;bool Valid(Act a)=>true;void Prune(){} void AddTrace(Act a,IntVec3 c,int prev){traces.Add(new Trace{act=a.id,sequence=traces.Count+1,tick=Now,cell=c,previous=prev});}
%s
}
class Program {static int cases,faults;static void Check(bool ok){cases++;if(!ok)faults++;}
static int Main(){
 for(int bound=1;bound<=16;bound++)for(int ctx=0;ctx<4;ctx++) {
  var l=new RimMandrake.LeaningScrub.RM_FireObservationLedger();Check(l.Begin(bound,bound));
  for(int i=0;i<bound;i++)Check(l.Frame("frame"));
  Check(!l.Frame("overflow")&&l.Overflow&&l.Failure!=null);l.Stop();Check(!l.Active);
  Check(l.Begin(bound,bound));
  l.GameDepth=(ctx&1);l.MapDepth=(ctx>>1);
  Check(l.Caller("call")== (ctx==3));
  if(ctx!=3)Check(l.Failure!=null);else {for(int i=1;i<bound;i++)Check(l.Caller("call"));Check(!l.Caller("overflow")&&l.Overflow);}
  l.Stop();Check(!l.Caller("stopped"));
  Check(l.Begin(bound,bound));
  l.GameDepth=ctx&1;l.MapDepth=ctx>>1;
  Check(l.Caller("spread",false)==((ctx&1)!=0));
 }
 var p=new Pawn();var q=new Producer();q.acts.Add(new Act{id=1,maker=p});
 q.Now=1;q.Moved(p,new IntVec3(0,0),new IntVec3(1,0));
 q.Now=2;q.Moved(p,new IntVec3(1,0),new IntVec3(2,0));
 Check(q.traces.Count==2&&q.traces[1].previous==q.traces[0].sequence); // changed-cell continuity, not global30tick throttle
 q.Now=3;q.Moved(p,new IntVec3(2,0),new IntVec3(1,0));Check(q.traces.Count==3&&q.traces[2].previous==q.traces[1].sequence);
 q.Now=4;q.Moved(p,new IntVec3(1,0),new IntVec3(0,0));Check(q.traces.Count==4&&q.traces[3].previous==q.traces[2].sequence);
 q.Now=5;q.Moved(p,new IntVec3(0,0),new IntVec3(1,0));Check(q.traces.Count==5&&q.traces[4].previous==q.traces[3].sequence);
 for(int tick=6;tick<=65;tick++){q.Now=tick;q.Moved(p,new IntVec3(1,0),new IntVec3(1,0));Check(q.traces.Count==5);}
 q.Now=66;q.Moved(p,new IntVec3(1,0),new IntVec3(2,0));Check(q.traces.Count==6&&q.traces[5].previous==q.traces[4].sequence);
 Console.WriteLine("fire producer worst="+faults+" incorrect captures limit=0 cases="+cases);return faults==0?0:1;}}
'''%(pure,moved)
    with tempfile.TemporaryDirectory(prefix='scrub-fire-producer-') as tmp:
        p=Path(tmp);(p/'Program.cs').write_text(program)
        (p/'check.csproj').write_text('<Project Sdk="Microsoft.NET.Sdk"><PropertyGroup><OutputType>Exe</OutputType><TargetFramework>net10.0</TargetFramework><EnableDefaultCompileItems>false</EnableDefaultCompileItems></PropertyGroup><ItemGroup><Compile Include="Program.cs"/></ItemGroup></Project>')
        return subprocess.run([str(Path.home()/'.dotnet/dotnet'),'run','--project',str(p/'check.csproj'),'--verbosity','quiet'],env=dict(os.environ,DOTNET_CLI_TELEMETRY_OPTOUT='1',DOTNET_SYSTEM_GLOBALIZATION_INVARIANT='1')).returncode

if __name__=='__main__':raise SystemExit(run())
