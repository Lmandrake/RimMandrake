"""Compile the native split timer against both installed reference contracts."""
from pathlib import Path
from xml.sax.saxutils import escape
import subprocess,tempfile,os
HERE=Path(__file__).resolve().parent

def run():
    for version,framework in [('1.6.4871','net472'),('1.7.5028','net10.0')]:
        base=Path('/mnt/d/ClaudeWork/build/rimworld-source/inputs');refs=base/version
        harmony=base/'harmony-1.6/0Harmony.dll' if framework=='net472' else Path('/mnt/c/Program Files (x86)/Steam/steamapps/workshop/content/294100/2009463077/1.7/Assemblies/0Harmony.dll')
        files=[refs/'Assembly-CSharp.dll',harmony,HERE/'Assemblies/RimMandrake.LeaningScrub.dll']+[refs/n for n in (('UnityEngine.dll','UnityEngine.CoreModule.dll') if framework=='net472' else ('UnityStubs.dll',))]
        assert all(f.is_file() for f in files),'actual '+version+' references unread'
        with tempfile.TemporaryDirectory(prefix='scrub-timing-api-') as tmp:
            p=Path(tmp);items='<Compile Include="'+escape(str(HERE/'Source/RM_ProductionTimingObservation.cs'))+'"/>'+''.join('<Reference Include="'+escape(f.stem)+'"><HintPath>'+escape(str(f))+'</HintPath><Private>false</Private></Reference>' for f in files)
            if framework=='net472':items+='<PackageReference Include="Microsoft.NETFramework.ReferenceAssemblies" Version="1.0.3" PrivateAssets="all"/>'
            (p/'check.csproj').write_text('<Project Sdk="Microsoft.NET.Sdk"><PropertyGroup><TargetFramework>'+framework+'</TargetFramework><LangVersion>latest</LangVersion><EnableDefaultCompileItems>false</EnableDefaultCompileItems></PropertyGroup><ItemGroup>'+items+'</ItemGroup></Project>')
            r=subprocess.run([str(Path.home()/'.dotnet/dotnet'),'build',str(p/'check.csproj'),'--verbosity','quiet'],capture_output=True,text=True,env=dict(os.environ,DOTNET_SYSTEM_GLOBALIZATION_INVARIANT='1',DOTNET_CLI_TELEMETRY_OPTOUT='1'))
            print(version,r.stdout,r.stderr);assert r.returncode==0,'actual native timer API compile failed'
    print('native timing API worst=0 unresolved signatures limit=0 cases=2')

if __name__=='__main__':run()
