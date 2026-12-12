"""Compile native read-only prototype against both locally verified game APIs."""
from pathlib import Path
from xml.sax.saxutils import escape
import subprocess,tempfile,os,re
HERE=Path(__file__).resolve().parent

# Resolve the named targets from the observer itself. PE metadata keeps this
# check independent of Unity and of the reference assemblies' method bodies.
METADATA_CHECK = r"""
using System;
using System.IO;
using System.Linq;
using System.Reflection.Metadata;
using System.Reflection.PortableExecutable;

var files = args[1..];
foreach (var target in File.ReadLines(args[0]))
{
    var pair = target.Split('.');
    int matches = 0;
    foreach (var file in files)
    {
        using var pe = new PEReader(File.OpenRead(file));
        var reader = pe.GetMetadataReader();
        foreach (var id in reader.TypeDefinitions)
        {
            var type = reader.GetTypeDefinition(id);
            if (reader.GetString(type.Name) != pair[0]) continue;
            matches += type.GetMethods().Count(m => reader.GetString(reader.GetMethodDefinition(m).Name) == pair[1]);
        }
    }
    if (matches != 1)
    {
        Console.Error.WriteLine($"{target}: expected one reflected target, found {matches}");
        return 1;
    }
}
return 0;
"""

def check_targets(root, source, files, dotnet, env):
    targets = re.findall(r'(?:Patch\(h,|AccessTools\.Method\()typeof\((\w+)\),'
                         r'(?:"(\w+)"|nameof\(\w+\.(\w+)\))', source)
    assert targets, 'fire observer has no reflected patch targets'
    probe = root/'metadata'
    probe.mkdir()
    (probe/'check.csproj').write_text('<Project Sdk="Microsoft.NET.Sdk"><PropertyGroup>'
                                      '<TargetFramework>net10.0</TargetFramework><OutputType>Exe</OutputType>'
                                      '</PropertyGroup></Project>')
    (probe/'Program.cs').write_text(METADATA_CHECK)
    targets_file = probe/'targets.txt'
    targets_file.write_text(''.join(f'{owner}.{literal or member}\n' for owner,literal,member in targets))
    subprocess.run([dotnet,'run','--project',str(probe/'check.csproj'),'--verbosity','quiet','--',
                    str(targets_file),*(str(f) for f in files)], env=env, check=True)

def run():
    dotnet = str(Path.home()/'.dotnet/dotnet')
    env = dict(os.environ,DOTNET_SYSTEM_GLOBALIZATION_INVARIANT='1',DOTNET_CLI_TELEMETRY_OPTOUT='1')
    source = (HERE/'Source/RM_FireObservation.cs').read_text()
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
            r=subprocess.run([dotnet,'build',str(p/'check.csproj'),'--verbosity','quiet'],capture_output=True,text=True,env=env)
            print(v,r.stdout,r.stderr);assert r.returncode==0,'actual '+v+' compile refused'
            check_targets(p, source, [files[0], *files[-2:]], dotnet, env)
    print('native fire API worst=0 unresolved signatures limit=0 cases=2')

if __name__=='__main__':run()
