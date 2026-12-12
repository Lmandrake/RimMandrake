"""Compile shipped native vine edges; never execute Verse or Unity offline."""
from pathlib import Path
from xml.sax.saxutils import escape
import os, subprocess, tempfile, re
HERE=Path(__file__).resolve().parent
GUARD_READER=r'''using System;using System.IO;using System.Linq;using System.Reflection.Metadata;using System.Reflection.PortableExecutable;
class Program{static int Main(string[]args){int faults=0,cases=0;using(var stream=File.OpenRead(args[0]))using(var pe=new PEReader(stream)){var r=pe.GetMetadataReader();foreach(string key in args[1].Split(',')){cases++;var pair=key.Split('.');var type=r.TypeDefinitions.Select(h=>r.GetTypeDefinition(h)).Single(t=>r.GetString(t.Name)==pair[0]);var matches=type.GetMethods().Select(h=>r.GetMethodDefinition(h)).Where(m=>r.GetString(m.Name)==pair[1]).ToList();if(matches.Count!=1||matches[0].RelativeVirtualAddress==0||!pe.GetMethodBody(matches[0].RelativeVirtualAddress).ExceptionRegions.Any(e=>e.Kind==ExceptionRegionKind.Catch))faults++;}}Console.WriteLine("native observer own-failure guards worst="+faults+" escaping callbacks; limit=0; cases="+cases);return faults==0?0:1;}}
'''

def run():
    sources=[HERE/'Source'/n for n in ('RM_VineFormsObservation.cs','RM_NativeProgressScope.cs')]
    sources.append(HERE/'Source/Kernel/RM_ProgressScopeKernel.cs')
    for version,framework in [('1.6.4871','net472'),('1.7.5028','net10.0')]:
        inputs=Path('/mnt/d/ClaudeWork/build/rimworld-source/inputs');native=inputs/version
        harmony=inputs/'harmony-1.6/0Harmony.dll' if framework=='net472' else Path('/mnt/c/Program Files (x86)/Steam/steamapps/workshop/content/294100/2009463077/1.7/Assemblies/0Harmony.dll')
        refs=[native/'Assembly-CSharp.dll',harmony,HERE/'Assemblies/RimMandrake.LeaningScrub.dll']+[native/n for n in (('UnityEngine.dll','UnityEngine.CoreModule.dll') if framework=='net472' else ('UnityStubs.dll',))]
        assert all(p.is_file() for p in sources+refs),'actual candidate source/native references missing'
        with tempfile.TemporaryDirectory(prefix='vine-native-api-') as tmp:
            project=Path(tmp)/'check.csproj'
            items=''.join('<Compile Include="'+escape(str(p))+'"/>' for p in sources)
            items+=''.join('<Reference Include="'+escape(p.stem)+'"><HintPath>'+escape(str(p))+'</HintPath><Private>false</Private></Reference>' for p in refs)
            if framework=='net472':items+='<PackageReference Include="Microsoft.NETFramework.ReferenceAssemblies" Version="1.0.3" PrivateAssets="all"/>'
            project.write_text('<Project Sdk="Microsoft.NET.Sdk"><PropertyGroup><TargetFramework>'+framework+'</TargetFramework><LangVersion>latest</LangVersion><EnableDefaultCompileItems>false</EnableDefaultCompileItems><NoWarn>CS0436</NoWarn></PropertyGroup><ItemGroup>'+items+'</ItemGroup></Project>')
            result=subprocess.run([str(Path.home()/'.dotnet/dotnet'),'build',str(project),'--verbosity','quiet','--nologo'],capture_output=True,text=True,env=dict(os.environ,DOTNET_SYSTEM_GLOBALIZATION_INVARIANT='1',DOTNET_CLI_TELEMETRY_OPTOUT='1'))
            print(version,result.stdout,result.stderr,flush=True)
            assert result.returncode==0,'native vine/scope API compile failed'
            code=sources[0].read_text();owners=list(re.finditer(r'public static class (\w+)',code))
            names=[next(c.group(1) for c in reversed(owners) if c.start()<m.start())+'.'+m.group(1) for m in re.finditer(r'public static void (\w+)\(',code)]
            guard=Path(tmp)/'guard';guard.mkdir();(guard/'Program.cs').write_text(GUARD_READER)
            (guard/'guard.csproj').write_text('<Project Sdk="Microsoft.NET.Sdk"><PropertyGroup><OutputType>Exe</OutputType><TargetFramework>net10.0</TargetFramework></PropertyGroup></Project>')
            result=subprocess.run([str(Path.home()/'.dotnet/dotnet'),'run','--project',str(guard/'guard.csproj'),'--',str(Path(tmp)/'bin'/ 'Debug'/framework/'check.dll'),','.join(names)],capture_output=True,text=True,env=dict(os.environ,DOTNET_SYSTEM_GLOBALIZATION_INVARIANT='1',DOTNET_CLI_TELEMETRY_OPTOUT='1'))
            print(result.stdout,result.stderr,flush=True);assert result.returncode==0,'native observer callback can escape into gameplay'
    print('native vine shipped edges worst=0 unresolved signatures; limit=0; cases=2',flush=True)

if __name__=='__main__':run()
