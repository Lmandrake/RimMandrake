"""Compile native read-only prototype against both locally verified game APIs."""
from pathlib import Path
from xml.sax.saxutils import escape
import subprocess,tempfile,os
HERE=Path(__file__).resolve().parent

def run():
    for v in ('1.6.4871','1.7.5028'):
        refs=Path('/mnt/d/ClaudeWork/build/rimworld-source/inputs')/v
        modern=v.startswith('1.7')
        hs=Path('/mnt/c/Program Files (x86)/Steam/steamapps/workshop/content/294100/2009463077/1.7/Assemblies/0Harmony.dll') if modern else Path('/mnt/d/ClaudeWork/build/rimworld-source/inputs/harmony-1.6/0Harmony.dll')
        files=[refs/n for n in (('Assembly-CSharp.dll','UnityStubs.dll') if modern else ('Assembly-CSharp.dll','UnityEngine.dll','UnityEngine.CoreModule.dll'))]+[hs,HERE/'Assemblies/RimMandrake.LeaningScrub.dll',HERE.parent/'EnvironmentalHazards/Assemblies/RimMandrake.EnvironmentalHazards.dll']
        assert all(f.is_file() for f in files),'actual '+v+' input unread'
        with tempfile.TemporaryDirectory(prefix='scrub-fire-abi-') as tmp:
            p=Path(tmp);includes='<Compile Include="'+escape(str(HERE/'Source/RM_FireObservation.cs'))+'"/>'+''.join('<Reference Include="'+escape(f.stem)+'"><HintPath>'+escape(str(f))+'</HintPath><Private>false</Private></Reference>' for f in files)
            package='' if modern else '<PackageReference Include="Microsoft.NETFramework.ReferenceAssemblies" Version="1.0.3" PrivateAssets="all"/>'
            (p/'check.csproj').write_text('<Project Sdk="Microsoft.NET.Sdk"><PropertyGroup><TargetFramework>'+('net10.0' if modern else 'net472')+'</TargetFramework><LangVersion>latest</LangVersion><EnableDefaultCompileItems>false</EnableDefaultCompileItems></PropertyGroup><ItemGroup>'+includes+package+'</ItemGroup></Project>')
            r=subprocess.run([str(Path.home()/'.dotnet/dotnet'),'build',str(p/'check.csproj'),'--verbosity','quiet'],capture_output=True,text=True,env=dict(os.environ,DOTNET_SYSTEM_GLOBALIZATION_INVARIANT='1',DOTNET_CLI_TELEMETRY_OPTOUT='1'))
            print(v,r.stdout,r.stderr);assert r.returncode==0,'actual '+v+' compile refused'
    print('native fire API worst=0 unresolved signatures limit=0 cases=2')

if __name__=='__main__':run()
