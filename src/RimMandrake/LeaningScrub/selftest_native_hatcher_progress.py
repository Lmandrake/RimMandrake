"""Run exact installed CompHatcher.CompTick; isolate Unity-dependent edge calls.

The full method (including damaged branch) is extracted unchanged. Hatch only
counts its edge call; spawned offspring remain the gated live observation.
"""
from pathlib import Path
import hashlib,json,os,subprocess,tempfile,xml.etree.ElementTree as ET
HERE=Path(__file__).resolve().parent


def method(text):
    start=text.index('public override void CompTick()');brace=text.index('{',start);depth=0
    for end in range(brace,len(text)):
        depth+=(text[end]=='{')-(text[end]=='}')
        if depth==0:return text[start:end+1]
    raise AssertionError('native CompTick body incomplete')


def run():
    durations=sorted({float(e.text) for e in ET.parse(HERE/'Defs/ThingDefs_Items/RM_Absorbed_Eggs.xml').iter('hatcherDaystoHatch')})
    assert durations==[3.],'update declared native incubation regimes for actual changed defs'
    sources=[]
    for version in ('1.6.4871','1.7.5028'):
        path=Path('/mnt/d/ClaudeWork/build/rimworld-source')/version/'Assembly-CSharp/RimWorld/CompHatcher.cs'
        body=method(path.read_text());sources.append(dict(version=version,path=str(path),sha256=hashlib.sha256(body.encode()).hexdigest()))
        program='''using System;
class Map{} struct IntVec3{} enum ThingPlaceMode{Near}
class Thing {public object ParentHolder;public IntVec3 Position,PositionHeld;public Map MapHeld;public int stackCount;public void Destroy(){}}
class Pawn_CarryTracker {public bool TryDropCarriedThing(IntVec3 p,ThingPlaceMode m,out Thing t){t=null;throw new Exception("unexpected Unity edge");}}
class Inner {public void Remove(Thing t){throw new Exception("unexpected Unity edge");}public void TryAdd(Thing t){throw new Exception("unexpected Unity edge");}}
class CompEggContainer {public Inner innerContainer;}
class CompProperties_EggLayer {public object eggUnfertilizedDef;}
class Race {public T GetCompProperties<T>() where T:class{return null;}}
class Kind {public Race race;}
class Props {public float hatcherDaystoHatch;public Kind hatcherPawn;}
class ThingMaker {public static Thing MakeThing(object d){throw new Exception("unexpected Unity edge");}}
class GenSpawn {public static Thing Spawn(object d,IntVec3 p,Map m){throw new Exception("unexpected Unity edge");}}
class Base {public virtual void CompTick(){}}
class Native:Base {public Props Props=new Props();public bool TemperatureDamaged;public float gestateProgress;public Thing parent=new Thing();public int hatched;void Hatch(){hatched++;}
BODY
}
class Program {static int cases,faults;static void C(bool b){cases++;if(!b)faults++;}
static int Main(){foreach(float days in new float[]{DAYS}) foreach(float start in new float[]{0f,.5f,.9f,1f-7200f/180000f}) {
 var n=new Native();n.Props.hatcherDaystoHatch=days;n.gestateProgress=start;int ticks=0;float previous=start;
 while(n.hatched==0 && ticks<days*60000*2){n.CompTick();ticks++;C(n.gestateProgress>previous);previous=n.gestateProgress;}
 C(n.hatched==1&&n.gestateProgress>1);double ideal=(1-(double)start)*days*60000;double allowance=ticks*Math.Pow(2,-24)*days*60000+1;
 C(Math.Abs(ticks-ideal)<=allowance);Console.WriteLine("native incubation days="+days+" start="+start+" observedTicks="+ticks+" nominalRemaining="+ideal+" roundingLimit="+allowance);
 var frozen=new Native();frozen.Props.hatcherDaystoHatch=days;frozen.TemperatureDamaged=true;frozen.gestateProgress=start;for(int i=0;i<6000;i++)frozen.CompTick();C(frozen.gestateProgress==start&&frozen.hatched==0);
 }
 Console.WriteLine("native incubation worst="+faults+" progress/boundary faults limit=0 cases="+cases);return faults==0?0:1;}}
'''.replace('BODY',body).replace('DAYS',','.join(str(d)+'f' for d in durations))
        with tempfile.TemporaryDirectory(prefix='native-hatcher-') as tmp:
            folder=Path(tmp);(folder/'Program.cs').write_text(program)
            (folder/'check.csproj').write_text('<Project Sdk="Microsoft.NET.Sdk"><PropertyGroup><OutputType>Exe</OutputType><TargetFramework>net10.0</TargetFramework><EnableDefaultCompileItems>false</EnableDefaultCompileItems><WarningLevel>0</WarningLevel></PropertyGroup><ItemGroup><Compile Include="Program.cs"/></ItemGroup></Project>')
            result=subprocess.run([str(Path.home()/'.dotnet/dotnet'),'run','--project',str(folder/'check.csproj'),'--verbosity','quiet'],env=dict(os.environ,DOTNET_SYSTEM_GLOBALIZATION_INVARIANT='1',DOTNET_CLI_TELEMETRY_OPTOUT='1'))
            if result.returncode:return result.returncode
    print(json.dumps(dict(native_sources=sources,covered='actual CompTick non-damaged float progress and damaged no-conversion when no unfertilized def; four starting progress regions',omitted='Unity spawn/offspring, damaged-egg conversion and normal live three-day passage require actual game facts'),sort_keys=True))
    return 0


def t_actual_native_progress():
    assert run()==0,'actual installed native incubation source failed'


def main():
    t_actual_native_progress();return 0


if __name__=='__main__':raise SystemExit(main())
