"""Exercise the shipped generic route decision, including permission leaks.

Ranges: 2^8 boolean combinations; strict size thresholds +/- and equality;
current versus mismatched pawn/map/job ids; cancelled/completed and stale jobs.
Real pathfinder, float menu and current-schema save integration remain live.
"""
from pathlib import Path
import subprocess
import tempfile
import os
import sys
import copy
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[3]
SOURCE = ROOT/'src/RimMandrake/EnvironmentalHazards/Source/RM_RoutePermissionKernel.cs'
PATCH_SOURCE = ROOT/'src/RimMandrake/EnvironmentalHazards/Source/RM_BodySizeBarrierPatches.cs'
PROGRAM = r'''
using System;
using RimMandrake.EnvironmentalHazards;
using Verse;
using Verse.AI;
namespace UnityEngine {
 public static class Mathf {
  public static int Clamp(int v, int lo, int hi) => v < lo ? lo : (v > hi ? hi : v);
  public static int RoundToInt(float f) => (int)Math.Round(f);
 }
}
namespace RimWorld {
 public class Faction { public static Faction OfPlayer = new Faction(); }
}
namespace Verse {
 public struct IntVec3 {}
 public class Map {
  public RM_MapComponent_RouteCapture Capture = new RM_MapComponent_RouteCapture();
  public RM_MapComponent_BodySizeBarrier Barrier = new RM_MapComponent_BodySizeBarrier();
  public MapComponent_ContactVenom Venom = new MapComponent_ContactVenom();
  public T GetComponent<T>() where T : class {
   if (typeof(T) == typeof(RM_MapComponent_RouteCapture)) return Capture as T;
   if (typeof(T) == typeof(RM_MapComponent_BodySizeBarrier)) return Barrier as T;
   if (typeof(T) == typeof(MapComponent_ContactVenom)) return Venom as T;
   return null;
  }
 }
 public class Pawn {
  public Map Map;
  public Job CurJob;
  public RimWorld.Faction Faction;
  public bool Flying;
  public float BodySize = 1f;
 }
}
namespace Verse.AI {
 public class Job { public int loadID; }
 public class PathRequest { public interface IPathGridCustomizer {} }
}
namespace RimMandrake.EnvironmentalHazards {
 public class StubCustomizer : PathRequest.IPathGridCustomizer {}
 public class RM_MapComponent_RouteCapture { public void Event(Pawn p, string k, int j, string n) {} }
 public static class RM_RouteSettings { public static bool enabled; }
 public static class RM_ExpeditionRoute { public static bool Allowed(Pawn p) => false; }
 public static class RM_RouteCellFilters { public static string KeyValue = ""; public static string Key(Pawn p) => KeyValue; }
 public static class RM_EnvironmentalHazardsSettings { public static bool bodySizeBarrierEnabled; public static float bodySizeBarrierThreadCostMultiplier = 1f; }
 public class RM_MapComponent_BodySizeBarrier {
  public bool AnyBarriers;
  public PathRequest.IPathGridCustomizer CustomizerFor(float bodySize, IntVec3 start, bool avoidRoutine, Pawn pawn) => new StubCustomizer();
  public int MoveCostFor(IntVec3 c, float bodySize) => 0;
 }
 public class MapComponent_ContactVenom { public bool Hazard; public bool AnyRoutineHazard() => Hazard; }
}
class Program {
 static int cases, faults;
 static void Check(bool ok) { cases++; if(!ok) faults++; }
 static void Main() {
  for(int bits=0;bits<256;bits++) {
   bool enabled=(bits&1)!=0, player=(bits&2)!=0, flying=(bits&4)!=0, armed=(bits&8)!=0;
   bool permit=(bits&16)!=0, physical=(bits&32)!=0, same=(bits&64)!=0, active=(bits&128)!=0;
   bool expected=!physical && !(enabled&&player&&!flying&&armed&&!(permit&&same&&active));
   Check(RM_RoutePermissionKernel.MayEnter(enabled,player,flying,armed,physical,permit&&same&&active)==expected);
  }
  for(int p=1;p<=3;p++) for(int m=1;m<=3;m++) for(int j=1;j<=3;j++) for(int phase=-1;phase<4;phase++)
   Check(RM_RoutePermissionKernel.Matches(1,2,3,p,m,j,phase)==(p==1&&m==2&&j==3&&(phase==0||phase==1)));
  foreach(float size in new[]{0f,0.8f,1.4999f,1.5f,1.5001f,100f})
   Check(RM_RoutePermissionKernel.PhysicallyBlocked(size,1.5f)==(size>1.5f));
  // the path request's one customizer slot is filled only when this kit has a cell to mark (2^4 combinations):
  // a routine colonist on a map with no armed hazard leaves it to the other mechanics (Direct Sun's sun-cost pathing)
  for(int bits=0;bits<16;bits++) {
   bool barriers=(bits&1)!=0, routine=(bits&2)!=0, hazard=(bits&4)!=0, filtered=(bits&8)!=0;
   Check(RM_RoutePermissionKernel.FillsPathSlot(barriers,routine,hazard,filtered)==(barriers||(routine&&hazard)||filtered));
  }
  // exercise the shipped CreateRequest_Prefix across all 2^5 combinations including bodySizeBarrierEnabled=false
  // with barrier plants present on the map: disabling barriers must not still fill the slot via barrier.AnyBarriers
  var map = new Map();
  var pawn = new Pawn { Map = map, Faction = RimWorld.Faction.OfPlayer, BodySize = 1f };
  for(int bits=0;bits<32;bits++) {
   bool barriersEnabled=(bits&1)!=0, anyBarriers=(bits&2)!=0, routine=(bits&4)!=0, hazard=(bits&8)!=0, filtered=(bits&16)!=0;
   RM_EnvironmentalHazardsSettings.bodySizeBarrierEnabled = barriersEnabled;
   map.Barrier.AnyBarriers = anyBarriers;
   RM_RouteSettings.enabled = routine;
   map.Venom.Hazard = hazard;
   RM_RouteCellFilters.KeyValue = filtered ? "f" : "";
   PathRequest.IPathGridCustomizer customizer = null;
   RM_BodySizeBarrierPatches.CreateRequest_Prefix(new IntVec3(), pawn, ref customizer);
   bool expected = (barriersEnabled && anyBarriers) || (routine && hazard) || filtered;
   Check((customizer != null) == expected);
  }
  Console.WriteLine("route permission worst="+faults+" forbidden decisions; limit=0; cases="+cases);
  Environment.Exit(faults==0?0:1);
 }
}'''

def route_metadata():
    """Apply the shipped thicket patch to the real shared def, preserving the desert form."""
    doc=ET.parse(ROOT/'src/RimMandrake/EnvironmentalHazards/Defs/ThingDefs_Plants/RM_Venomvine.xml').getroot()
    patch=ROOT/'src/RimMandrake/LeaningScrub/Patches/RM_ThicketRoutineRoute.xml'
    cases=0
    if patch.exists():
        for operation in ET.parse(patch).getroot():
            if not isinstance(operation.tag,str):continue
            assert operation.get('Class')=='PatchOperationAdd','unsupported thicket routing patch operation'
            xpath=operation.findtext('xpath')
            assert xpath.startswith('Defs/'),'thicket patch must address the native Defs document'
            targets=doc.findall('./'+xpath.removeprefix('Defs/'));cases+=1
            assert len(targets)==1,'thicket routing patch does not select exactly its actual comp'
            for child in operation.find('value'):targets[0].append(copy.deepcopy(child))
    cls='RimMandrake.EnvironmentalHazards.CompProperties_ContactVenom'
    for name,want in [('RM_VenomvineThicket',True),('RM_Venomvine',False)]:
        comp=doc.findall('./ThingDef[defName="'+name+'"]/comps/li[@Class="'+cls+'"]')
        cases+=1
        assert len(comp)==1 and (comp[0].findtext('avoidRoutine','false').lower()=='true')==want,name+' routine route opt-in is incorrect'
    print('route metadata worst=0 unsafe shared-thicket or changed desert policy; limit=0; cases='+str(cases))


def main():
    try:route_metadata()
    except AssertionError as error:
        print("route metadata worst=1 unsafe/misdirected policy; limit=0; cases=1; "+str(error));return 1
    if not SOURCE.exists():
        print('route permission worst=1 missing shipped decision; limit=0; cases=1')
        return 1
    # the shipped prefix takes the slot decision from the kernel that the cases above read
    prefix=(ROOT/'src/RimMandrake/EnvironmentalHazards/Source/RM_BodySizeBarrierPatches.cs').read_text(encoding='utf-8')
    if prefix.count('RM_RoutePermissionKernel.FillsPathSlot(')!=1 or '!barrier.AnyBarriers && !routine' in prefix:
        print('route permission worst=1 path slot decided outside the kernel; limit=0; cases=1')
        return 1
    with tempfile.TemporaryDirectory(prefix='scrub-route-') as tmp:
        p=Path(tmp)
        (p/'Program.cs').write_text(PROGRAM)
        (p/'check.csproj').write_text(f'<Project Sdk="Microsoft.NET.Sdk"><PropertyGroup><OutputType>Exe</OutputType><TargetFramework>net10.0</TargetFramework><EnableDefaultCompileItems>false</EnableDefaultCompileItems></PropertyGroup><ItemGroup><Compile Include="Program.cs"/><Compile Include="{SOURCE}"/><Compile Include="{PATCH_SOURCE}"/></ItemGroup></Project>')
        return subprocess.run([str(Path.home()/'.dotnet/dotnet'),'run','--project',str(p/'check.csproj'),'--verbosity','quiet'],env=dict(os.environ,DOTNET_CLI_TELEMETRY_OPTOUT='1',DOTNET_SYSTEM_GLOBALIZATION_INVARIANT='1')).returncode
if __name__=='__main__':sys.exit(main())
