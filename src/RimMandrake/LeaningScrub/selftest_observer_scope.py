"""Exercise the shipped capture scopes and ambush order gate without a game."""
from pathlib import Path
import os
import subprocess
import sys
import tempfile

SOURCE = Path(__file__).resolve().parent / "Source"

def method(file, signature):
    source = (SOURCE / file).read_text()
    start = source.index(signature)
    left = source.index("{", start)
    depth = 1
    end = left + 1
    while depth:
        depth += (source[end] == "{") - (source[end] == "}")
        end += 1
    return source[start:end]

def main():
    stop = method("RM_HomeRoutesObservation.cs", "public static string Stop()")
    stomp = method("RM_FireObservation.cs", "static void StompBegin(")
    ecology = "RM_ScrubEcology.cs"
    idle = next(
        line for line in (SOURCE / ecology).read_text().splitlines() if "private static bool Idle(" in line)
    ambush = method(ecology, "private void Ambush(")
    code = """
using System;
using System.Collections.Generic;
class Map {
 public T GetComponent<T>() where T:new()=>typeof(T)==typeof(RM_MapComponent_HomeRoutesObservation) && Program.Active?.ObservedMap==this ? (T)(object)Program.Active : new T();
}
class Find {public static Map CurrentMap;}
class Core {public bool Active=true; public void Stop(){Active=false;}}
class RM_MapComponent_HomeRoutesObservation {
 public Map ObservedMap; public Core Core=new Core();public string Read()=>"capture";
}
class Thing {public Map Map; public IntVec3 Position;}
class Pawn : Thing {
 public Job CurJob;public object CurJobDef=>CurJob?.def;
 public bool Dead,Downed,InMentalState;public object Faction;
 public bool Awake()=>true;
 public Jobs jobs=new Jobs(); public bool CanReach(IntVec3 c,PathEndMode mode,Danger danger)=>true;
}
class Jobs {public int Starts;public void StartJob(Job job,JobCondition condition){Starts++;}}
class Job {public object def;public bool playerForced;public int expiryInterval;}
static class JobDefOf {public static object Wait=new(),Wait_Wander=new(),GotoWander=new(),Wait_MaintainPosture=new();}
static class JobMaker {public static Job MakeJob(object def,params IntVec3[] cells)=>new Job{def=def};}
enum JobCondition {InterruptForced}
enum PathEndMode {OnCell}
enum Danger {Some}
struct IntVec3 {
 public bool IsValid=>true;public static IntVec3 Invalid=>default;
 public static bool operator ==(IntVec3 a,IntVec3 b)=>true;
 public static bool operator !=(IntVec3 a,IntVec3 b)=>false;
 public override bool Equals(object o)=>o is IntVec3;
 public override int GetHashCode()=>0;
}
class GenRadial {public static IntVec3[] RadialCellsAround(IntVec3 c,int radius,bool center)=>new[]{c};}
class RM_WindCalendar {public static bool On(bool enabled)=>enabled;}
class RM_LeaningScrubSettings {public static bool shokkaAmbushEnabled=true,fuzzviperAmbushEnabled=true;}
class RM_EcologyKernel {public static bool CanAct(bool a,bool b,bool c,bool d)=>a&&b&&c&&d;}
class Program {
 static Map map=new Map();
 public static RM_MapComponent_HomeRoutesObservation Active;
 static bool tap=true;
 static void StopDrawTap(){tap=false;}
 static bool Here=>true;
 static class rect {public static bool Contains(IntVec3 c)=>true;}
 public class Stomp {public Thing Fire;public Pawn Pawn;public IntVec3 Cell;public string Before;}
 static string Buildings(IntVec3 c)=>"buildings";
 static class Props {public static bool edgeAmbush=true;}
 Job holdJob;IntVec3 hold;
 bool NicheAt(Map m,IntVec3 c)=>true;
 void EndHold(Pawn p){holdJob=null;hold=IntVec3.Invalid;}
 %s
 %s
 %s
 %s
 static int Main(string[] args) {
  int failures=0;
  void Check(bool pass,string name){if(!pass){Console.WriteLine(name);failures++;}}
  if(args.Length==0||args[0]=="stop"){
   Active=new RM_MapComponent_HomeRoutesObservation{ObservedMap=map};
   Find.CurrentMap=new Map();Check(Stop().StartsWith("FAIL")&&tap&&Active.Core.Active,"foreign stop removed owning capture tap");
   Find.CurrentMap=map;Check(Stop()=="capture"&&!tap&&Active==null,"owning stop did not release tap");
  }
  if(args.Length==0||args[0]=="stomp"){
   var other=new Map();
   StompBegin(new Pawn{Map=other},new Thing{Map=other},out var foreign);
   Check(foreign==null,"foreign stomp captured");
   StompBegin(new Pawn{Map=map},new Thing{Map=map},out var local);
   Check(local!=null,"local stomp dropped");
  }
  if(args.Length==0||args[0]=="ambush"){
   var p=new Pawn{Map=map,CurJob=new Job{def=JobDefOf.Wait,playerForced=true}};
   var ambusher=new Program();ambusher.Ambush(p);
   Check(p.jobs.Starts==0,"forced Wait interrupted");
   p.CurJob.playerForced=false;ambusher.Ambush(p);
   Check(p.jobs.Starts==1,"ordinary idle Wait did not enter hold");
  }
  return failures!=0?1:0;
 }
}
""" % (stop, stomp, idle, ambush)
    with tempfile.TemporaryDirectory(prefix="scrub-observer-scope-") as tmp:
        root = Path(tmp)
        (root / "Program.cs").write_text(code)
        (root / "check.csproj").write_text(
            '<Project Sdk="Microsoft.NET.Sdk"><PropertyGroup><OutputType>Exe</OutputType>'
            '<TargetFramework>net10.0</TargetFramework></PropertyGroup></Project>')
        return subprocess.run([str(Path.home() / ".dotnet/dotnet"), "run", "--project",
                               str(root / "check.csproj"), "--", *sys.argv[1:]], env=dict(os.environ, DOTNET_SYSTEM_GLOBALIZATION_INVARIANT="1")).returncode

if __name__ == "__main__":
    sys.exit(main())
