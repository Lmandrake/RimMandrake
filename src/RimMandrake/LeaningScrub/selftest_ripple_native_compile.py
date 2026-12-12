"""Compile the shipped narrow targeting edges against real game APIs."""
from pathlib import Path
from xml.sax.saxutils import escape
import subprocess,tempfile,os
HERE=Path(__file__).resolve().parent

def source(name,kernel=False):
    return HERE/'Source'/('Kernel' if kernel else '')/name


def run():
    for version,framework in [('1.6.4871','net472'),('1.7.5028','net10.0')]:
        base=Path('/mnt/d/ClaudeWork/build/rimworld-source/inputs');refs=base/version
        harmony=base/'harmony-1.6/0Harmony.dll' if framework=='net472' else Path('/mnt/c/Program Files (x86)/Steam/steamapps/workshop/content/294100/2009463077/1.7/Assemblies/0Harmony.dll')
        files=[refs/'Assembly-CSharp.dll',harmony,HERE/'Assemblies/RimMandrake.LeaningScrub.dll']+[refs/n for n in (('UnityEngine.dll','UnityEngine.CoreModule.dll') if framework=='net472' else ('UnityStubs.dll',))]
        assert all(f.is_file() for f in files),'actual '+version+' references unread'
        sources=[source('RM_RippleTargeting.cs'),source('RM_RippleTargetingKernel.cs',True)]
        observer=source('RM_RippleObservation.cs')
        if observer.exists():sources.append(observer)
        with tempfile.TemporaryDirectory(prefix='ripple-api-') as tmp:
            p=Path(tmp)
            if observer.exists():
                abi=p/'Abi.cs';abi.write_text("""using System;using Verse;using RimWorld;using RimMandrake.LeaningScrub;
public class RippleAbi {
 public Func<string> roster=RM_RippleObservation.Roster,read=RM_RippleObservation.ReadDraws,stop=RM_RippleObservation.StopDraws;
 public Func<string,string> snapshot=RM_RippleObservation.Snapshot,begin=RM_RippleObservation.BeginDraws;
 // Compile signatures only. Never invoke the actual RNG-consuming work giver.
 public static void Native(Verb v,IntVec3 c,LocalTargetInfo t,TargetingParameters p,TargetInfo ti,ITargetingSource s,Designator_Hunt d,Thing thing,WorkGiver_HunterHunt w,Pawn pawn) {
  bool shot=v.CanHitTargetFrom(c,t),target=p.CanTarget(ti,s),hunt=w.HasJobOnThing(pawn,thing,false);AcceptanceReport designate=d.CanDesignateThing(thing);
 }
}
""")
                sources_with_abi=sources+[abi]
            else:sources_with_abi=sources
            # Keep only the dependencies from the existing shipped assembly.
            # The three types under test must bind to their current source,
            # without duplicate global types or suppressing compiler warnings.
            aliases=p/'ShippedAliases.cs'
            dependencies=('RM_StallFormsObservation','RM_LeaningScrubSettings','RM_LeaningScrubDefOf','RM_RippleKernel','RM_MapComponent_Ripple','RM_WindCalendar')
            aliases.write_text('extern alias Shipped;\n'+''.join('global using '+name+'=Shipped::RimMandrake.LeaningScrub.'+name+';\n' for name in dependencies))
            sources_with_abi.append(aliases)
            items=''.join('<Compile Include="'+escape(str(f))+'"/>' for f in sources_with_abi)+''.join('<Reference Include="'+escape(f.stem)+'"><HintPath>'+escape(str(f))+'</HintPath><Private>false</Private>'+('<Aliases>Shipped</Aliases>' if f==HERE/'Assemblies/RimMandrake.LeaningScrub.dll' else '')+'</Reference>' for f in files)
            if framework=='net472':items+='<PackageReference Include="Microsoft.NETFramework.ReferenceAssemblies" Version="1.0.3" PrivateAssets="all"/>'
            (p/'check.csproj').write_text('<Project Sdk="Microsoft.NET.Sdk"><PropertyGroup><TargetFramework>'+framework+'</TargetFramework><LangVersion>latest</LangVersion><TreatWarningsAsErrors>true</TreatWarningsAsErrors><EnableDefaultCompileItems>false</EnableDefaultCompileItems></PropertyGroup><ItemGroup>'+items+'</ItemGroup></Project>')
            r=subprocess.run([str(Path.home()/'.dotnet/dotnet'),'build',str(p/'check.csproj'),'--verbosity','quiet'],capture_output=True,text=True,env=dict(os.environ,DOTNET_SYSTEM_GLOBALIZATION_INVARIANT='1',DOTNET_CLI_TELEMETRY_OPTOUT='1'))
            print(version,r.stdout,r.stderr)
            if r.returncode:return r.returncode
    print('native Ripple API worst=0 unresolved signatures limit=0 cases=2');return 0

if __name__=='__main__':raise SystemExit(run())
